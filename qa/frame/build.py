"""`python -m qa build`: every file of an asset that is drawn, from its drawing.

The drawing is the source. It lives in `assets/<type>/<style>/slices/` as SVG files that any
editor opens. A job in `qa/jobs/<type>.json` with a `drawing` says how the pieces go together,
and which printed page they belong to. This stage needs no PDF and no network. It writes

    color.svg   the asset at the size of the print
    line.svg    its pen lines and ink shapes, `currentColor`
    mono.svg    the same with the grounds filled, `currentColor`
    meta.json   palette, slots, geometry, provenance
"""
import json
import time
from dataclasses import dataclass, field, replace

from qa import ROOT, TYPE_DIR, git_rev, load_jobs, style_id
from qa.frame import border, path, pieces, strip

SLOT_ROLES = {("top", 2): ("surah-name", "juz-name"), ("top", 1): ("surah-name",), ("bottom", 1): ("page-number",)}
MARKER_EDGE = 0.12                                  # blank on each side of an ayah marker, of the height of its box


@dataclass
class Finished:
    """A drawing put together at the size of the print, in its own units."""
    layers: list
    box: tuple                                          # x, y, width, height of the artwork
    places: list                                        # [(role, x, y, width, height)]: where an app draws
    slices: dict = field(default_factory=dict)          # what an app needs to build it at another size
    pages: list = field(default_factory=list)           # an opening frame: one `Finished` for each page
    printed_box: tuple = ()                             # x, y, width, height of what `data-source-box` covers


def jobs(asset=None):
    """The jobs that have a drawing; of one asset, or of all."""
    return [job for job in load_jobs()["jobs"] if "drawing" in job and asset in (None, job["asset"])]


def style_name(job):
    """The print's name, and for a further drawing of one of its ornaments (`variant`) that name too."""
    return job["mushaf"] + ("-" + job["variant"] if "variant" in job else "")


def key(job):
    """`<mushaf>`, or `<mushaf>/<form>` for a further form of the same asset (`form` in the job)."""
    return "/".join(filter(None, [job["mushaf"], job.get("form")]))


def folder(job):
    return ROOT / "assets" / TYPE_DIR[job["asset"]] / style_id("scan", style_name(job)) / job.get("form", "")


def read_slices(job):
    """The pieces of one drawing: name -> layers."""
    out = {name: pieces.read((folder(job) / "slices" / f"{name}.svg").read_text()) for name in job["drawing"]["pieces"] if not (name == "edge-bottom" and "narrow" in job["drawing"])}
    drawing = job["drawing"]
    if "narrow" in drawing:                             # made from `edge`, never drawn by hand
        out["edge-bottom"] = border.narrowed(out["edge"], drawing["narrow"], drawing["repeat"] - drawing["lengths"]["edge-bottom"])
    return out


def more_sources(job):
    """The other prints a drawing was made from: `of` names another job of the same type, whose page is meant."""
    pages = {other["mushaf"]: other["provenance"] for other in jobs(job["asset"]) if "variant" not in other and "form" not in other}
    return [{"use": source["use"], **pages[source["of"]]} if "of" in source else source for source in job.get("more_sources", ())]


# --- page frames -----------------------------------------------------------------------------

def links(value):
    """`4` is four plain edges; a list names them, `{"plaque": length}` among them."""
    if isinstance(value, int):
        return [border.EDGE] * value
    return [(border.PLAQUE, link["plaque"]) if isinstance(link, dict) else link for link in value]


def load(job):
    """The drawing of one page frame."""
    geometry = job["drawing"]
    return border.Drawing(
        pieces=read_slices(job), axis=geometry["axis"], repeat=geometry["repeat"], cut=geometry["cut"],
        repeat_short=geometry.get("repeat_short", 0.0),
        axis_side=geometry.get("axis_side", 0.0), repeat_side=geometry.get("repeat_side", 0.0), plaque=geometry.get("plaque", {}), run=geometry.get("run", {}), lengths=geometry.get("lengths", {}),
        printed={side: links(value) for side, value in geometry["printed"].items()})


def roles(frame):
    """What each plaque of a border is for, in the order of `Border.plaques`."""
    out = []
    for side, row in (("top", frame.top), ("bottom", frame.bottom)):
        count = sum(isinstance(link, tuple) or link in frame.drawing.run.get("text", {}) for link in row)
        out += SLOT_ROLES.get((side, count), ()) if count else ()
    return out


def places(frame):
    """`[(role, x, y, width, height)]` in a border, the text area first."""
    return [("text-area", *frame.text_area)] + [(role, *box[1:]) for role, box in zip(roles(frame), frame.plaques())]


def stretched(layers, matrix):
    """The layers as a print shows them that does not have one scale for both directions."""
    return [replace(layer, paths=path.mapped(layer.paths, matrix, layer.kind != "stroke"),
                    gradient=layer.gradient.under(matrix) if layer.gradient else None) for layer in layers]


def page_frame(job):
    drawing, geometry = load(job), job["drawing"]
    # `turn`: the print of the page does not mirror exactly the second half of a side
    frame = border.printed(replace(drawing, turn=geometry.get("turn", 0)))
    slices = {"outset": round(drawing.outset([] if drawing.run else [border.EDGE]), 2), "inset": round(drawing.inset, 2), "solid": job["solid"],
              **{key: geometry[key] for key in ("axis", "repeat", "repeat_short", "axis_side", "repeat_side", "cut", "lengths", "run", "printed") if key in geometry},
              **({"holes": job["holes"]} if "holes" in job else {}),
              **({"pointed": True} if job.get("pointed") else {}), **({"one_outline": True} if job.get("one_outline") else {})}
    if drawing.plaque:
        slices["plaque"] = {**drawing.plaque, "outset": round(drawing.outset([(border.PLAQUE, 0)]), 2)}
    if drawing.run:                             # pieces that stand out over the outer line: a cartouche
        over = {name: round(value, 2) for name, (value, _) in drawing.reach.items() if value > 0.01 and name in drawing.run["steps"]}
        if over:
            slices["run"] = {**slices["run"], "over": over}
    # `stretch`: the print shows the drawing higher than wide. The asset at the size of the print does
    # the same; the pieces, and a border of another size, have one scale.
    high = geometry.get("stretch", 1.0)
    if high == 1.0:
        return Finished(frame.layers(), frame.box, places(frame), slices, printed_box=tuple(geometry.get("printed_box", ())))
    x, y, w, h = frame.box
    return Finished(stretched(frame.layers(), (1, 0, 0, high, 0, 0)), (x, y * high, w, h * high),
                    [(role, bx, by * high, bw, bh * high) for role, bx, by, bw, bh in places(frame)],
                    {**slices, "stretch": high})


# --- everything else that is drawn -----------------------------------------------------------

def load_margin_frame(job):
    geometry = job["drawing"]
    return strip.Strip(read_slices(job), geometry["cap"], geometry["foot"], join=geometry.get("join", 0.0), pair=geometry.get("pair", False), text=geometry["text"])


def margin_frame(job):
    frame, geometry = load_margin_frame(job), job["drawing"]
    ends, length = geometry["printed"]["ends"], geometry["printed"]["length"]
    slices = {"width": round(frame.width, 2), **{key: geometry[key] for key in ("cap", "foot", "join", "pair", "text", "points", "printed") if key in geometry}, "solid": job["solid"],
              **({"holes": job["holes"]} if "holes" in job else {}),
              **({"pointed": True} if job.get("pointed") else {}), **({"one_outline": True} if job.get("one_outline") else {})}
    return Finished(pieces.joined(frame.pieces, frame.placed(length, ends)), frame.box(length),
                    [("margin-mark", *frame.place(length, ends))], slices)


def surah_header(job):
    geometry = job["drawing"]
    band = strip.Strip(read_slices(job), geometry["end"])
    length = geometry["length"]
    return Finished(pieces.joined(band.pieces, band.placed(length)), band.box(length), [("surah-name", *geometry["slot"])])


def ayah_marker(job):
    """The traced markers of the other mushafs have a blank edge in their boxes, and this one gets the
    same. So a page that takes another mushaf's marker at the same height keeps its size."""
    mark = read_slices(job)
    x0, y0, x1, y1 = pieces.extent(mark["mark"])
    edge = (y1 - y0) * MARKER_EDGE / (1 - 2 * MARKER_EDGE)
    # `box`: a marker that takes the place of a traced one keeps its box, so an app sees no shift
    box = job["drawing"].get("box") or (x0 - edge, y0 - edge, x1 - x0 + 2 * edge, y1 - y0 + 2 * edge)
    return Finished(mark["mark"], tuple(box),
                    [("ayah-number", *job["drawing"]["slot"])])


def opening_frame(job):
    """The frames of mushaf pages 1 and 2, one drawing for each, with their places left empty.

    The pieces are whole pages in one box, so nothing is put together. `layers` is page 1, `places`
    those of both pages, page 1 first, and `pages` has each page by itself."""
    geometry, drawn = job["drawing"], read_slices(job)
    x, y, w, h = geometry["box"]
    pages = [Finished(drawn[name], (x, y, w, h), [(role, *box) for role, box in geometry["places"][name].items()]) for name in geometry["pieces"]]
    return Finished(pages[0].layers, pages[0].box, [place for page in pages for place in page.places], pages=pages)


FINISH = {"opening-frame": opening_frame, "page-frame": page_frame, "margin-frame": margin_frame, "surah-header": surah_header, "ayah-marker": ayah_marker}


def under_the_switches(read):
    """`read(job, ...)` with the job's `pointed` and `one_outline`, as the builder composes it."""
    def run(job, *args, **kwargs):
        before = path.POINTED, path.ONE_OUTLINE
        path.POINTED, path.ONE_OUTLINE = job.get("pointed", False), job.get("one_outline", False)
        try:
            return read(job, *args, **kwargs)
        finally:
            path.POINTED, path.ONE_OUTLINE = before
    return run


load, load_margin_frame = under_the_switches(load), under_the_switches(load_margin_frame)
FINISH = {asset: under_the_switches(finish) for asset, finish in FINISH.items()}


# --- the files -------------------------------------------------------------------------------

def area(subpath):
    points = [segment[0] for segment in subpath[0]]
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def holed(shape, holes, together=False):
    """A filled shape with the outlines of `holes` cut out of it: those run the other way round."""
    way = area(max(shape, key=lambda s: abs(area(s))))
    if together:                                        # the job's `holes_together`: an island in a hole stays one
        if area(max(holes, key=lambda s: abs(area(s)))) * way > 0:
            holes = [([segment[::-1] for segment in segments[::-1]], closed) for segments, closed in holes]
        return shape + holes
    turned = [([segment[::-1] for segment in segments[::-1]], closed) if area((segments, closed)) * way > 0 else (segments, closed)
              for segments, closed in holes]
    return shape + turned


def recolored(layers, solid, color, holes=(), nested={}, together=False):
    """The pen lines and the listed layers, all in one colour.

    `holes` names layers that are cut out of the ink instead: a traced drawing can have its ink as
    one silhouette with the light fields lying on it. `nested` is for fields that lie one inside
    the other: {layer: the layer cut out of it}.
    """
    out = []
    for layer in layers:
        if layer.kind == "stroke" or layer.kind in ("fill", "shade") and layer.order in solid:
            part = "line" if layer.kind == "stroke" else "ink"
            paths = layer.paths
            if layer.kind == "fill" and layer.part == "line" and not layer.patch:
                part = "line"
                if together:                                    # one hole layer at a time, each turned as a whole
                    for other in layers:
                        if other.order in holes:
                            paths = holed(paths, other.paths, True)
                else:
                    cut = [subpath for other in layers if other.order in holes for subpath in other.paths]
                    paths = holed(paths, cut) if cut else paths
            elif layer.order in nested:                 # a traced field with its own islands: all of the next one runs backwards
                above = next(other for other in layers if other.order == nested[layer.order])
                paths = paths + [([segment[::-1] for segment in segments[::-1]], closed) for segments, closed in above.paths]
            out.append(pieces.Layer(layer.order, part, "fill" if layer.kind == "shade" else layer.kind, color, paths, layer.width, patch=layer.patch, rule=layer.rule))
    return out


def ink_first(layers):
    """Fills in one group, then the lines: a drawing in one colour needs no other order."""
    fills = [layer for layer in layers if layer.kind == "fill" and not (layer.patch or layer.rule)]
    apart = [layer for layer in layers if layer.kind == "fill" and (layer.patch or layer.rule)]
    part = "line" if any(layer.part == "line" for layer in fills) else "ink"
    merged = [pieces.Layer(0, part, "fill", fills[0].color, [p for layer in fills for p in layer.paths])] if fills else []
    return merged + [pieces.Layer(0, part, "fill", l.color, l.paths, patch=True, rule=l.rule) for l in apart] + [layer for layer in layers if layer.kind == "stroke"]


def variants(job, layers):
    """The three stacks of a finished asset, by name."""
    out = {"color": layers}
    for name in ("line", "mono"):
        nested = {int(k): v for k, v in job.get("nested", {}).items()}
        stack = ink_first(recolored(layers, job["solid"][name], "currentColor", job.get("holes", {}).get(name, ()), nested, job.get("holes_together", False)))
        if name == "mono":                              # one colour is one ink, whatever its shapes are
            stack = [pieces.Layer(l.order, "ink", l.kind, l.color, l.paths, l.width, patch=l.patch, rule=l.rule) if l.kind == "fill" else l for l in stack]
        out[name] = stack
    return {name: pieces.welded(stack) for name, stack in out.items()}      # one outline where units meet


variants = under_the_switches(variants)


def whole(finished, layers, attributes, provenance, show_tint=False):
    """One finished asset, 100 units high, with its `<g class="slot">` below the artwork, and its slots."""
    n = pieces.number
    x, y, w, h = finished.printed_box or finished.box
    scale = across = 100 / h
    width = w * scale
    if finished.printed_box:                            # measured on the page: this rectangle is the source box, which
        crop = provenance["crop_box_px"]                # may be a hair off square units, so the two scales differ
        width = 100 * (crop[2] - crop[0]) / (crop[3] - crop[1])
        across = width / w
    slots = [(role, (bx - x) * across, (by - y) * scale, bw * across, bh * scale) for role, bx, by, bw, bh in finished.places]
    attributes = {**attributes, "data-slot": " ".join(n(v, 4) for v in slots[0][1:]), "viewBox": f"0 0 {n(width, 4)} 100"}
    _, tx, ty, tw, th = finished.places[0]
    area = [([((tx, ty), (tx + tw, ty)), ((tx + tw, ty), (tx + tw, ty + th)), ((tx + tw, ty + th), (tx, ty + th)), ((tx, ty + th), (tx, ty))], True)]
    defs, groups = pieces.layers_svg(layers, id_prefix(attributes, attributes["data-variant"]), show_tint=show_tint)
    body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + [
        f'<g transform="scale({n(across, 6)}{f" {n(scale, 6)}" if finished.printed_box else ""}) translate({n(-x)} {n(-y)})">',
        f'<g class="slot" data-part="slot" fill="none"><path d="{path.write(area)}"/></g>', "".join(groups), "</g>"]
    return pieces.root_svg(attributes, provenance, body), slots


def id_prefix(attributes, name):
    """No id may stand in two files, so an id names its asset. Those of a page frame leave the type out."""
    asset = attributes["data-asset"]
    return "-".join(["g", *([] if asset == "page-frame" else [asset]), attributes["data-style"], *filter(None, [attributes.get("data-form")]), name])


def palette(layers):
    out = {"slot": {"class": "slot", "hex": "none", "paths": 1}}
    for layer in sorted(layers, key=lambda l: (l.kind == "stroke", l.kind == "shade", int(l.part[1:]) if l.part[1:].isdigit() else 0)):
        entry = out.setdefault(layer.part, {"class": layer.part, "hex": layer.color, "paths": 0,
                                            **({"stroke": True} if layer.kind == "stroke" else {}),
                                            **({"shade": True} if layer.kind == "shade" else {})})
        entry["paths"] += 1
    return list(out.values())


def view(name, layers, asset):
    """The view box of one piece. An edge of a page frame starts at the outer line, whatever stands on it."""
    if asset != "page-frame":
        return pieces.extent(layers)
    boxes = [path.bounds(layer.paths) for layer in layers]
    (out, deep), x0, x1 = border.reach(layers), min(b[0] for b in boxes), max(b[2] for b in boxes)
    return (-out, -out, x1, max(b[3] for b in boxes)) if name == "corner" else (x0, -out, x1, deep)


def write_slices(stacks, directory, attributes, provenance, show_tint=False):
    """The drawing itself, in one fixed form. Reading and writing it again changes nothing."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, layers in stacks.items():
        x0, y0, x1, y1 = view(name, layers, attributes["data-asset"])
        defs, groups = pieces.layers_svg(pieces.welded(layers), id_prefix(attributes, name), numbered=True, show_tint=show_tint)
        box = " ".join(pieces.number(v) for v in (x0, y0, x1 - x0, y1 - y0))
        body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + groups
        text = pieces.root_svg({**attributes, "data-variant": "color", "data-slice": name, "viewBox": box}, provenance, body)
        (directory / f"{name}.svg").write_text(text)


def write(job):
    asset, mushaf, directory = job["asset"], job["mushaf"], folder(job)
    style = style_id("scan", style_name(job))
    old = json.loads((directory / "meta.json").read_text()) if (directory / "meta.json").exists() else {}
    finished = FINISH[asset](job)
    provenance = {**job["provenance"], "pipeline": "quran-assets " + git_rev()}
    common = {"data-style": style, "data-lineage": "scan", "data-mushaf": mushaf, "data-asset": asset,
              "data-source-file": provenance["file"], "data-source-page": str(provenance["pdf_page"]),
              "data-source-box": " ".join(map(str, provenance["crop_box_px"]))}
    if provenance.get("url"):
        common["data-source-url"] = provenance["url"]
    if "form" in job:
        common["data-form"] = job["form"]
    write_slices(read_slices(job), directory / "slices", common, provenance, show_tint=job.get("tint_on", False))
    common["data-symmetry"] = "1"                       # nothing is mirrored by the file: it holds the whole drawing
    pages = finished.pages or [finished]
    every = []
    for number, page in enumerate(pages, 1):
        more = {"data-page": str(number)} if finished.pages else {}
        for variant, stack in variants(job, page.layers).items():
            name = variant if number == 1 else f"{variant}-{number}"
            text, slots = whole(page, stack, {**common, **more, "data-variant": name}, provenance, show_tint=job.get("tint_on", False))
            (directory / f"{name}.svg").write_text(text)
        every.append(slots)
    slots = every[0]
    _, _, w, h = finished.printed_box or finished.box
    scale, n = 100 / h, lambda v: round(v, 4)
    crop = provenance["crop_box_px"]
    if finished.printed_box:
        w = h * (crop[2] - crop[0]) / (crop[3] - crop[1])
    widths = sorted({layer.width for layer in finished.layers if layer.kind == "stroke"})
    meta = {
        "mushaf": mushaf, "asset": asset, **({"form": job["form"]} if "form" in job else {}), "page": provenance["pdf_page"], "source": provenance["file"],
        "riwayah": provenance["riwayah"], "generated": old.get("generated", time.strftime("%Y-%m-%d %H:%M")),
        "provenance": provenance, "more_sources": more_sources(job), "symmetry": {"folds": 1},
        **{key: job[key] for key in ("ground", "differences") if key in job},   # the page's own tint behind the holes; known departures from the print
        "stroke_widths_px": [round(v * (crop[2] - crop[0]) / w, 2) for v in widths],
        "viewBox": f"0 0 {pieces.number(w * scale, 4)} 100", "slot": " ".join(pieces.number(v, 4) for v in slots[0][1:]),
        "slots": [{"role": role, **dict(zip("xywh", map(n, box))), **({"page": number} if finished.pages else {})}
                  for number, found in enumerate(every, 1) for role, *box in found],
        "palette": palette([layer for page in pages for layer in page.layers]) if finished.pages else palette(finished.layers), "mono_paths": 1,
    }
    if "no_page_frame" in job:                          # a margin frame whose page frame is still to come, and why
        meta["no_page_frame"] = job["no_page_frame"]
    if "license_key" in job:
        meta["license_key"] = job["license_key"]
    if "variant" in job:
        meta["variant"] = job["variant"]
    if "label_layout" in job:
        meta["label_layout"] = job["label_layout"]
    if finished.slices:
        meta["slices"] = {"files": {name: f"slices/{name}.svg" for name in job["drawing"]["pieces"]}, "scale": round(scale, 6), **finished.slices}
    if "notes" in old:
        meta["notes"] = old["notes"]                    # written by hand: what the drawing does not say of the print
    (directory / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta


write = under_the_switches(write)


def build(mushaf=None, asset=None):
    todo = [job for job in jobs(asset) if mushaf in (None, job["mushaf"], style_name(job))]
    for job in todo:
        started = time.time()
        write(job)
        print(f"[{key(job)} / {job['asset']}] {time.time() - started:.1f}s")
    return todo
