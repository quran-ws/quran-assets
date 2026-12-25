"""`python -m qa build --type page-frames`: every file of a page frame, from its drawing.

The drawing is the source. It lives in `assets/page-frames/<style>/slices/` as SVG files that
any editor opens, and `qa/jobs/page-frames.json` says how the pieces go together and which
printed page they belong to. This stage needs no PDF and no network. It writes

    color.svg   the border at the counts of the printed page
    line.svg    its pen lines and ink shapes, `currentColor`
    mono.svg    the same with the grounds filled, `currentColor`
    meta.json   palette, slots, geometry, provenance
"""
import json
import time

from qa import JOBS_DIR, ROOT, git_rev, style_id
from qa.frame import border, path, pieces

FRAMES = ROOT / "assets/page-frames"
SLOT_ROLES = {("top", 2): ("surah-name", "juz-name"), ("top", 1): ("surah-name",), ("bottom", 1): ("page-number",)}


def jobs():
    return json.loads((JOBS_DIR / "page-frames.json").read_text())["jobs"]


def more_sources(job):
    """The other prints a frame was made from: `of` names another job, whose page is meant."""
    pages = {other["mushaf"]: other["provenance"] for other in jobs()}
    return [{"use": source["use"], **pages[source["of"]]} if "of" in source else source for source in job.get("more_sources", ())]


def links(value):
    """`4` is four plain edges; a list names them, `{"plaque": length}` among them."""
    if isinstance(value, int):
        return [border.EDGE] * value
    return [(border.PLAQUE, link["plaque"]) if isinstance(link, dict) else link for link in value]


def load(job, directory=None):
    """The drawing of one job, read from its slices."""
    directory = directory or FRAMES / style_id("scan", job["mushaf"]) / "slices"
    geometry = job["drawing"]
    return border.Drawing(
        pieces={name: pieces.read((directory / f"{name}.svg").read_text()) for name in geometry["pieces"]},
        axis=geometry["axis"], repeat=geometry["repeat"], cut=geometry["cut"],
        repeat_short=geometry.get("repeat_short", 0.0), plaque=geometry.get("plaque", {}),
        printed={side: links(value) for side, value in geometry["printed"].items()})


def roles(frame):
    """What each plaque of a border is for, in the order of `Border.plaques`."""
    out = []
    for side, row in (("top", frame.top), ("bottom", frame.bottom)):
        count = sum(isinstance(link, tuple) for link in row)
        out += SLOT_ROLES.get((side, count), ()) if count else ()
    return out


def slots(frame, scale, x=0.0, y=0.0):
    """`[(role, x, y, width, height)]` in the units of the finished SVG, the text area first."""
    boxes = [("text-area", *frame.text_area)] + [(role, *box[1:]) for role, box in zip(roles(frame), frame.plaques())]
    return [(role, bx * scale + x, by * scale + y, w * scale, h * scale) for role, bx, by, w, h in boxes]


def recolored(layers, solid, color):
    """The pen lines and the listed layers, all in one colour."""
    out = []
    for layer in layers:
        if layer.kind == "stroke" or layer.kind == "fill" and layer.order in solid:
            part = "line" if layer.kind == "stroke" else "ink"
            out.append(pieces.Layer(layer.order, part, layer.kind, color, layer.paths, layer.width))
    return out


def ink_first(layers):
    """Fills in one group, then the lines: a border in one colour needs no other order."""
    fills = [layer for layer in layers if layer.kind == "fill"]
    merged = [pieces.Layer(0, "ink", "fill", fills[0].color, [p for layer in fills for p in layer.paths])] if fills else []
    return merged + [layer for layer in layers if layer.kind == "stroke"]


def whole(frame, layers, attributes, provenance):
    """One finished frame, 100 units high, with its `<g class="slot">` below the artwork."""
    x, y, w, h = frame.box
    scale = 100 / h
    places = slots(frame, scale, -x * scale, -y * scale)
    n = pieces.number
    attributes = {**attributes, "data-slot": " ".join(n(v, 4) for v in places[0][1:]),
                  "viewBox": f"0 0 {n(w * scale, 4)} 100"}
    tx, ty, tw, th = frame.text_area
    area = [([((tx, ty), (tx + tw, ty)), ((tx + tw, ty), (tx + tw, ty + th)), ((tx + tw, ty + th), (tx, ty + th)), ((tx, ty + th), (tx, ty))], True)]
    defs, groups = pieces.layers_svg(layers, f'g-{attributes["data-style"]}-{attributes["data-variant"]}')
    body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + [
        f'<g transform="scale({n(scale, 6)}) translate({n(-x)} {n(-y)})">',
        f'<g class="slot" data-part="slot" fill="none"><path d="{path.write(area)}"/></g>', "".join(groups), "</g>"]
    return pieces.root_svg(attributes, provenance, body), places


def palette(layers):
    out = {"slot": {"class": "slot", "hex": "none", "paths": 1}}
    for layer in sorted(layers, key=lambda l: (l.kind == "stroke", l.kind == "shade", int(l.part[1:]) if l.part[1:].isdigit() else 0)):
        entry = out.setdefault(layer.part, {"class": layer.part, "hex": layer.color, "paths": 0,
                                            **({"stroke": True} if layer.kind == "stroke" else {}),
                                            **({"shade": True} if layer.kind == "shade" else {})})
        entry["paths"] += 1
    return list(out.values())


def write_slices(drawing, directory, attributes, provenance):
    """The drawing itself, in one fixed form. Reading and writing it again changes nothing."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, layers in drawing.pieces.items():
        boxes = [path.bounds(layer.paths) for layer in layers]
        x0, y0 = min(b[0] for b in boxes), -drawing.reach[name][0]
        x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        if name == "corner":
            x0 = y0
        else:
            y1 = drawing.reach[name][1]
        defs, groups = pieces.layers_svg(layers, f'g-{attributes["data-style"]}-{name}', numbered=True)
        box = " ".join(pieces.number(v) for v in (x0, y0, x1 - x0, y1 - y0))
        body = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + groups
        text = pieces.root_svg({**attributes, "data-variant": "color", "data-slice": name, "viewBox": box}, provenance, body)
        (directory / f"{name}.svg").write_text(text)


def write(job):
    style, mushaf = style_id("scan", job["mushaf"]), job["mushaf"]
    directory = FRAMES / style
    old = json.loads((directory / "meta.json").read_text()) if (directory / "meta.json").exists() else {}
    drawing = load(job)
    frame = border.printed(drawing)
    layers = frame.layers()
    provenance = {**job["provenance"], "pipeline": "quran-assets " + git_rev()}
    common = {"data-style": style, "data-lineage": "scan", "data-mushaf": mushaf, "data-asset": "page-frame",
              "data-source-file": provenance["file"], "data-source-page": str(provenance["pdf_page"]),
              "data-source-box": " ".join(map(str, provenance["crop_box_px"]))}
    if provenance.get("url"):
        common["data-source-url"] = provenance["url"]
    write_slices(drawing, directory / "slices", common, provenance)
    common["data-symmetry"] = "1"                       # nothing is mirrored by the file: it holds the whole border
    stacks = {"color": layers, "line": ink_first(recolored(layers, job["solid"]["line"], "currentColor")),
              "mono": ink_first(recolored(layers, job["solid"]["mono"], "currentColor"))}
    for variant, stack in stacks.items():
        text, places = whole(frame, stack, {**common, "data-variant": variant}, provenance)
        (directory / f"{variant}.svg").write_text(text)
    x, y, w, h = frame.box
    scale, n = 100 / h, lambda v: round(v, 4)
    crop = provenance["crop_box_px"]
    widths = sorted({layer.width for layer in layers if layer.kind == "stroke"})
    geometry = job["drawing"]
    meta = {
        "mushaf": mushaf, "asset": "page-frame", "page": provenance["pdf_page"], "source": provenance["file"],
        "riwayah": provenance["riwayah"], "generated": old.get("generated", time.strftime("%Y-%m-%d %H:%M")),
        "provenance": provenance, "more_sources": more_sources(job), "symmetry": {"folds": 1},
        "stroke_widths_px": [round(v * (crop[2] - crop[0]) / w, 2) for v in widths],
        "viewBox": f"0 0 {pieces.number(w * scale, 4)} 100", "slot": " ".join(pieces.number(v, 4) for v in places[0][1:]),
        "slots": [{"role": role, **dict(zip("xywh", map(n, box)))} for role, *box in places],
        "palette": palette(layers), "mono_paths": 1, "label_layout": job["label_layout"],
        "slices": {"files": {name: f"slices/{name}.svg" for name in drawing.pieces}, "scale": round(scale, 6),
                   "outset": round(drawing.outset([border.EDGE]), 2), "inset": round(drawing.inset, 2), "solid": job["solid"],
                   **{key: geometry[key] for key in ("axis", "repeat", "repeat_short", "cut", "printed") if key in geometry}},
    }
    if "license_key" in job:
        meta["license_key"] = job["license_key"]
    if drawing.plaque:
        meta["slices"]["plaque"] = {**drawing.plaque, "outset": round(drawing.outset([(border.PLAQUE, 0)]), 2)}
    (directory / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta


def build(mushaf=None):
    todo = [job for job in jobs() if not mushaf or job["mushaf"] == mushaf]
    if not todo:
        raise SystemExit(f"no page frame for {mushaf!r} in qa/jobs/page-frames.json")
    for job in todo:
        started = time.time()
        write(job)
        print(f"[{job['mushaf']} / page-frame] {time.time() - started:.1f}s")
    return todo
