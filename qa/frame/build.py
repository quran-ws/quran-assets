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
from dataclasses import dataclass, field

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


def jobs(asset=None):
    """The jobs that have a drawing; of one asset, or of all."""
    return [job for job in load_jobs()["jobs"] if "drawing" in job and asset in (None, job["asset"])]


def folder(job):
    return ROOT / "assets" / TYPE_DIR[job["asset"]] / style_id("scan", job["mushaf"])


def read_slices(job):
    """The pieces of one drawing: name -> layers."""
    return {name: pieces.read((folder(job) / "slices" / f"{name}.svg").read_text()) for name in job["drawing"]["pieces"]}


def more_sources(job):
    """The other prints a drawing was made from: `of` names another job of the same type, whose page is meant."""
    pages = {other["mushaf"]: other["provenance"] for other in jobs(job["asset"])}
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
        repeat_short=geometry.get("repeat_short", 0.0), plaque=geometry.get("plaque", {}),
        printed={side: links(value) for side, value in geometry["printed"].items()})


def roles(frame):
    """What each plaque of a border is for, in the order of `Border.plaques`."""
    out = []
    for side, row in (("top", frame.top), ("bottom", frame.bottom)):
        count = sum(isinstance(link, tuple) for link in row)
        out += SLOT_ROLES.get((side, count), ()) if count else ()
    return out


def places(frame):
    """`[(role, x, y, width, height)]` in a border, the text area first."""
    return [("text-area", *frame.text_area)] + [(role, *box[1:]) for role, box in zip(roles(frame), frame.plaques())]


def page_frame(job):
    drawing, geometry = load(job), job["drawing"]
    frame = border.printed(drawing)
    slices = {"outset": round(drawing.outset([border.EDGE]), 2), "inset": round(drawing.inset, 2), "solid": job["solid"],
              **{key: geometry[key] for key in ("axis", "repeat", "repeat_short", "cut", "printed") if key in geometry}}
    if drawing.plaque:
        slices["plaque"] = {**drawing.plaque, "outset": round(drawing.outset([(border.PLAQUE, 0)]), 2)}
    return Finished(frame.layers(), frame.box, places(frame), slices)


# --- everything else that is drawn -----------------------------------------------------------

def load_margin_frame(job):
    geometry = job["drawing"]
    return strip.Strip(read_slices(job), geometry["cap"], geometry["foot"], geometry["text"])


def margin_frame(job):
    frame, geometry = load_margin_frame(job), job["drawing"]
    ends, length = geometry["printed"]["ends"], geometry["printed"]["length"]
    slices = {"width": round(frame.width, 2), **{key: geometry[key] for key in ("cap", "foot", "text", "points", "printed")}, "solid": job["solid"]}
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
    return Finished(mark["mark"], (x0 - edge, y0 - edge, x1 - x0 + 2 * edge, y1 - y0 + 2 * edge),
                    [("ayah-number", *job["drawing"]["slot"])])


FINISH = {"page-frame": page_frame, "margin-frame": margin_frame, "surah-header": surah_header, "ayah-marker": ayah_marker}


# --- the files -------------------------------------------------------------------------------

def recolored(layers, solid, color):
    """The pen lines and the listed layers, all in one colour."""
    out = []
    for layer in layers:
        if layer.kind == "stroke" or layer.kind == "fill" and layer.order in solid:
            part = "line" if layer.kind == "stroke" else "ink"
            out.append(pieces.Layer(layer.order, part, layer.kind, color, layer.paths, layer.width))
    return out


def ink_first(layers):
    """Fills in one group, then the lines: a drawing in one colour needs no other order."""
    fills = [layer for layer in layers if layer.kind == "fill"]
    merged = [pieces.Layer(0, "ink", "fill", fills[0].color, [p for layer in fills for p in layer.paths])] if fills else []
    return merged + [layer for layer in layers if layer.kind == "stroke"]


def variants(job, layers):
    """The three stacks of a finished asset, by name."""
    return {"color": layers, **{name: ink_first(recolored(layers, job["solid"][name], "currentColor")) for name in ("line", "mono")}}


def whole(finished, layers, attributes, provenance):
    """One finished asset, 100 units high, with its `<g class="slot">` below the artwork, and its slots."""
    x, y, w, h = finished.box
    scale = 100 / h
    n = pieces.number
    slots = [(role, (bx - x) * scale, (by - y) * scale, bw * scale, bh * scale) for role, bx, by, bw, bh in finished.places]
    attributes = {**attributes, "data-slot": " ".join(n(v, 4) for v in slots[0][1:]), "viewBox": f"0 0 {n(w * scale, 4)} 100"}
    _, tx, ty, tw, th = finished.places[0]
    area = [([((tx, ty), (tx + tw, ty)), ((tx + tw, ty), (tx + tw, ty + th)), ((tx + tw, ty + th), (tx, ty + th)), ((tx, ty + th), (tx, ty))], True)]
    defs, groups = pieces.layers_svg(layers, id_prefix(attributes, attributes["data-variant"]))
    body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + [
        f'<g transform="scale({n(scale, 6)}) translate({n(-x)} {n(-y)})">',
        f'<g class="slot" data-part="slot" fill="none"><path d="{path.write(area)}"/></g>', "".join(groups), "</g>"]
    return pieces.root_svg(attributes, provenance, body), slots


def id_prefix(attributes, name):
    """No id may stand in two files, so an id names its asset. Those of a page frame leave the type out."""
    asset = attributes["data-asset"]
    return "-".join(["g", *([] if asset == "page-frame" else [asset]), attributes["data-style"], name])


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


def write_slices(stacks, directory, attributes, provenance):
    """The drawing itself, in one fixed form. Reading and writing it again changes nothing."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, layers in stacks.items():
        x0, y0, x1, y1 = view(name, layers, attributes["data-asset"])
        defs, groups = pieces.layers_svg(layers, id_prefix(attributes, name), numbered=True)
        box = " ".join(pieces.number(v) for v in (x0, y0, x1 - x0, y1 - y0))
        body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + groups
        text = pieces.root_svg({**attributes, "data-variant": "color", "data-slice": name, "viewBox": box}, provenance, body)
        (directory / f"{name}.svg").write_text(text)


def write(job):
    asset, mushaf, directory = job["asset"], job["mushaf"], folder(job)
    style = style_id("scan", mushaf)
    old = json.loads((directory / "meta.json").read_text()) if (directory / "meta.json").exists() else {}
    finished = FINISH[asset](job)
    provenance = {**job["provenance"], "pipeline": "quran-assets " + git_rev()}
    common = {"data-style": style, "data-lineage": "scan", "data-mushaf": mushaf, "data-asset": asset,
              "data-source-file": provenance["file"], "data-source-page": str(provenance["pdf_page"]),
              "data-source-box": " ".join(map(str, provenance["crop_box_px"]))}
    if provenance.get("url"):
        common["data-source-url"] = provenance["url"]
    write_slices(read_slices(job), directory / "slices", common, provenance)
    common["data-symmetry"] = "1"                       # nothing is mirrored by the file: it holds the whole drawing
    for variant, stack in variants(job, finished.layers).items():
        text, slots = whole(finished, stack, {**common, "data-variant": variant}, provenance)
        (directory / f"{variant}.svg").write_text(text)
    _, _, w, h = finished.box
    scale, n = 100 / h, lambda v: round(v, 4)
    crop = provenance["crop_box_px"]
    widths = sorted({layer.width for layer in finished.layers if layer.kind == "stroke"})
    meta = {
        "mushaf": mushaf, "asset": asset, "page": provenance["pdf_page"], "source": provenance["file"],
        "riwayah": provenance["riwayah"], "generated": old.get("generated", time.strftime("%Y-%m-%d %H:%M")),
        "provenance": provenance, "more_sources": more_sources(job), "symmetry": {"folds": 1},
        "stroke_widths_px": [round(v * (crop[2] - crop[0]) / w, 2) for v in widths],
        "viewBox": f"0 0 {pieces.number(w * scale, 4)} 100", "slot": " ".join(pieces.number(v, 4) for v in slots[0][1:]),
        "slots": [{"role": role, **dict(zip("xywh", map(n, box)))} for role, *box in slots],
        "palette": palette(finished.layers), "mono_paths": 1,
    }
    if "label_layout" in job:
        meta["label_layout"] = job["label_layout"]
    if finished.slices:
        meta["slices"] = {"files": {name: f"slices/{name}.svg" for name in job["drawing"]["pieces"]}, "scale": round(scale, 6), **finished.slices}
    if "license_key" in job:
        meta["license_key"] = job["license_key"]
    (directory / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta


def build(mushaf=None, asset=None):
    todo = [job for job in jobs(asset) if mushaf in (None, job["mushaf"])]
    for job in todo:
        started = time.time()
        write(job)
        print(f"[{job['mushaf']} / {job['asset']}] {time.time() - started:.1f}s")
    return todo
