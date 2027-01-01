"""Frames for page numbers, made from the ayah markers.

A marker is laid on its side and its middle is drawn out, so that a page number of one to three figures has room. Nothing is
traced again: every outline is the marker's own, cut at the height where its sides run straight, and lengthened there
with straight lines. Two types are made this way:

    sided-page-number-frames   the two ends differ. The marker's upper ornament is on the outer side of the page, so the
                               frame shows which page of the opening it belongs to. `color.svg` is for the right page,
                               `color-2.svg` for the left one, its mirror image.
    page-number-frames         the upper ornament is at both ends. One drawing for every page.

A job in qa/jobs/<type>.json has a `number_frame`:

    marker   the ayah marker that is used, when it is not that of the print itself
    colours  {"c2": "#…"}: other colours for its parts. A shade has two, and its stops run from one to the other
    ground   the part and colour that fill the whole outline of the marker, below everything else
    opening  how far the marker's opening reaches above and below its middle, in units of its viewBox
    round    the inner end is a half circle that carries the marker's ring on: {} or {"c1": ["c3", "#…"]} for a ring whose
             end has a colour of its own; a line is then drawn where the colour changes

The drawings are not printed forms. The note in their provenance says so.
"""
import json
import time
from dataclasses import replace

from qa import ROOT, TYPE_DIR, git_rev, load_jobs, style_id
from qa.frame import build as drawn
from qa.frame import path, pieces

SIDED, PLAIN = "sided-page-number-frame", "page-number-frame"
LENGTH = 2.196                                      # length of every frame over its height, so that they can take each other's place
CUT = 0.8                                           # the cut is this far above the middle of the number's place, in viewBox units
EDGE = 0.04                                         # blank on each side, of the height of the artwork
PLACE = (0.72, 0.6)                                 # the number's place, of the length and the height of the opening
NOTES = {
    SIDED: "Composed by Mobin (mobin.app) from the ayah marker; this drawing is not a printed form. The upper ornament of the marker is on the outer side of the page.",
    PLAIN: "Composed by Mobin (mobin.app) from the ayah marker; this drawing is not a printed form. The upper ornament of the marker is at both ends.",
}
TO_RIGHT, TO_LEFT = (0, -1, -1, 0, 0, 0), (0, -1, 1, 0, 0, 0)     # the marker laid with its top to the right, and to the left


def jobs(asset=None, mushaf=None):
    return [job for job in load_jobs()["jobs"] if "number_frame" in job and asset in (None, job["asset"]) and mushaf in (None, job["mushaf"])]


def folder(job):
    return ROOT / "assets" / TYPE_DIR[job["asset"]] / style_id("scan", job["mushaf"])


def marker_job(job):
    """The job of the ayah marker that is used."""
    name = job["number_frame"].get("marker", job["mushaf"])
    return next(j for j in drawn.jobs("ayah-marker") if drawn.style_name(j) == name)


# --- cutting outlines ------------------------------------------------------------------------

def _split(segment, t):
    """A line or a cubic curve as two (de Casteljau)."""
    rows = [segment]
    while len(rows[-1]) > 1:
        rows.append(tuple(tuple(a + (b - a) * t for a, b in zip(p, q)) for p, q in zip(rows[-1], rows[-1][1:])))
    return tuple(r[0] for r in rows), tuple(r[-1] for r in rows[::-1])


def _height(segment, t):
    return _split(segment, t)[0][-1][1]


def _crossings(segment, cut, steps=32):
    """Where a segment goes through the height `cut`."""
    out, values = [], [_height(segment, i / steps) - cut for i in range(steps + 1)]
    for i, (a, b) in enumerate(zip(values, values[1:])):
        if (a < 0) == (b < 0):
            continue
        low, high = i / steps, (i + 1) / steps
        for _ in range(40):
            middle = (low + high) / 2
            low, high = (middle, high) if (_height(segment, middle) < cut) == (a < 0) else (low, middle)
        if 1e-9 < high < 1 - 1e-9:
            out.append(high)
    return out


def runs(subpath, cut):
    """`[(above, segments)]`: an outline in the stretches it has above and below the cut, in its own order."""
    segments, closed = subpath
    parts = []
    for segment in segments:
        done = 0.0
        for t in _crossings(segment, cut):
            first, segment = _split(segment, (t - done) / (1 - done))
            parts.append(first)
            done = t
        parts.append(segment)
    out = []
    for part in parts:
        above = _height(part, 0.5) < cut
        if out and out[-1][0] == above:
            out[-1][1].append(part)
        else:
            out.append((above, [part]))
    if closed and len(out) > 1 and out[0][0] == out[-1][0]:
        out[0] = (out[0][0], out.pop()[1] + out[0][1])
    return out


def moved(segments, by):
    return [tuple((x, y + by) for x, y in s) for s in segments]


def turned(segments, axis):
    """Mirrored in the height `axis`, and run the other way, so that a loop keeps its direction."""
    return [tuple((x, 2 * axis - y) for x, y in s[::-1]) for s in segments[::-1]]


def line(a, b):
    return [(a, b)] if max(abs(p - q) for p, q in zip(a, b)) > 1e-9 else []


def lengthened(subpath, cut, by):
    """The whole outline, with what is below the cut moved down and straight lines between."""
    parts = runs(subpath, cut)
    out = []
    for i, (above, segments) in enumerate(parts):
        segments = segments if above else moved(segments, by)
        if i:
            out += line(out[-1][-1], segments[0][0])
        out += segments
    if subpath[1]:
        out += line(out[-1][-1], out[0][0])
    return [(out, subpath[1])]


def doubled(subpath, cut, by):
    """What is above the cut, and its mirror image at the other end."""
    axis, parts = cut + by / 2, runs(subpath, cut)
    if len(parts) == 1:
        return [subpath, (turned(parts[0][1], axis), subpath[1])] if parts[0][0] else []
    out = []
    for i, (above, segments) in enumerate(parts):
        if not above:
            continue
        back = turned(segments, axis)
        if not subpath[1] and i == 0:               # an open line that begins above
            out.append((segments + line(segments[-1][-1], back[0][0]) + back, False))
        elif not subpath[1] and i == len(parts) - 1:
            out.append((back + line(back[-1][-1], segments[0][0]) + segments, False))
        else:
            out.append((segments + line(segments[-1][-1], back[0][0]) + back + line(back[-1][-1], segments[0][0]), True))
    return out


def drawn_down(subpath, cut, by, fill):
    """What is above the cut, its sides drawn down by `by`; a filled one is closed there."""
    parts = runs(subpath, cut)
    if len(parts) == 1:
        return [subpath] if parts[0][0] else []
    out = []
    for i, (above, segments) in enumerate(parts):
        if not above:
            continue
        first, last = segments[0][0], segments[-1][-1]
        down = lambda p: (p[0], p[1] + by)
        begins, ends = subpath[1] or i > 0, subpath[1] or i < len(parts) - 1
        whole = (line(down(first), first) if begins else []) + segments + (line(last, down(last)) if ends else [])
        out.append((whole + (line(down(last), down(first)) if fill else []), fill))
    return out


def sides(layer, cut):
    """How far from the middle a layer's outlines go through the cut, on the right: in pairs, ring by ring."""
    ends = [p for subpath in layer.paths for above, segments in runs(subpath, cut) if above for p in (segments[0][0], segments[-1][-1])]
    return sorted(x for x, y in ends if x > 0 and abs(y - cut) < 1e-6)


def half_circle(radius, y, back=False):
    """From the right to the left below the height `y`, or back."""
    ends = (radius, y), (-radius, y)
    return path.arc(ends[back], radius, radius, 0, False, not back, ends[not back])


def round_end(layer, cut, y, colours):
    """The marker's ring carried round as a half circle whose middle is at the height `y`."""
    radii = sides(layer, cut)
    if not radii:
        return None
    if layer.kind == "stroke":
        return replace(layer, paths=[(half_circle(r, y), False) for r in radii])
    loops = []
    if len(radii) % 2:                              # the ground within the ring
        loops.append((half_circle(radii[0], y) + [((-radii[0], y), (radii[0], y))], True))
        radii = radii[1:]
    for inner, outer in zip(radii[::2], radii[1::2]):
        loops.append((half_circle(outer, y) + [((-outer, y), (-inner, y))] + half_circle(inner, y, True) + [((inner, y), (outer, y))], True))
    part, colour = colours.get(layer.part, (layer.part, layer.color))
    return replace(layer, part=part, color=colour, paths=loops)


def under(layer, matrix):
    return replace(layer, paths=path.mapped(layer.paths, matrix, layer.kind != "stroke"), gradient=layer.gradient and layer.gradient.under(matrix))


# --- putting a frame together ------------------------------------------------------------------

def _mixed(one, other, t):
    return "#" + "".join(f"{round(int(one[i:i + 2], 16) * (1 - t) + int(other[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))


def dressed(layers, job):
    """The marker's layers in the colours of the job."""
    spec, out = job["number_frame"], []
    colours = spec.get("colours", {})
    for layer in layers:
        new = colours.get(layer.part)
        if layer.kind == "shade" and new:
            stops = tuple((offset, _mixed(*new, offset), strength) for offset, _, strength in layer.gradient.stops)
            layer = replace(layer, color=new[0], gradient=replace(layer.gradient, stops=stops))
        elif new:
            layer = replace(layer, color=new)
        out.append(layer)
    if "ground" in spec:
        part, colour = spec["ground"]
        whole = max((p for l in layers if l.part == "line" for p in l.paths), key=lambda p: abs(path.signed_area(p[0])))
        out.insert(0, pieces.Layer(0, part, "fill", colour, [whole]))
    return out


def compose(job):
    """`(layers, place, box)` of the frame, still upright: the outer end of the page is at the top."""
    spec, marker = job["number_frame"], marker_job(job)
    mark = drawn.FINISH["ayah-marker"](marker)
    layers = dressed(mark.layers, job)
    unit = mark.box[3] / 100                        # drawing units in one unit of the marker's viewBox
    _, y, _, h = mark.places[0][1:]
    middle, cut = y + h / 2, y + h / 2 - CUT * unit
    x0, y0, x1, y1 = pieces.extent(layers)
    wide, top = x1 - x0, cut - y0
    up, down = (v * unit for v in spec["opening"])
    rounded = job["asset"] == SIDED and "round" in spec
    if job["asset"] == PLAIN:
        low, down = top, up - 2 * CUT * unit
    elif rounded:
        ring = max(max(sides(l, cut), default=0) + l.width / 2 for l in layers)
        low = ring + CUT * unit
    else:
        low = y1 - cut
    by = LENGTH * wide - top - low                  # the length that is put in
    bend = middle + by                              # the middle of the round end
    out = []
    for layer in layers:
        if layer.kind == "shade":
            a, b = path.bounds(layer.paths)[1::2]
            if a < cut < b:
                raise ValueError(f"{job['mushaf']}: a shade lies across the cut")
            if b <= cut:
                out.append(layer)
                if job["asset"] == PLAIN:
                    out.append(under(layer, (1, 0, 0, -1, 0, 2 * cut + by)))
            elif job["asset"] == SIDED and not rounded:
                out.append(under(layer, (1, 0, 0, 1, 0, by)))
            continue
        if job["asset"] == PLAIN:
            paths = [p for s in layer.paths for p in doubled(s, cut, by)]
        elif rounded:
            paths = [p for s in layer.paths for p in drawn_down(s, cut, bend - cut, layer.kind == "fill")]
        else:
            paths = [p for s in layer.paths for p in lengthened(s, cut, by)]
        if paths:
            out.append(replace(layer, paths=paths))
        if rounded:
            end = round_end(layer, cut, bend, spec["round"])
            if end and end.part == layer.part:
                out[-1] = replace(out[-1], paths=out[-1].paths + end.paths)
            elif end:
                out.append(end)
            if layer.kind == "stroke" and spec["round"]:          # the line where the ring changes its colour
                radii = sides(layer, cut)
                out[-1] = replace(out[-1], paths=out[-1].paths + [([((s * radii[0], bend), (s * radii[-1], bend))], False) for s in (1, -1)])
    centre = middle + (by + down - up) / 2
    inner = min(r for l in layers if l.kind != "shade" for r in sides(l, cut))
    long, high = (up + by + down) * PLACE[0], 2 * inner * PLACE[1]
    edge = wide * EDGE
    a, b = pieces.extent(out)[1::2]
    half = max(centre - a, b - centre) + edge       # the number is in the middle of the box, so both pages have it at one place
    return out, (-high / 2, centre - long / 2, high, long), (x0 - edge, centre - half, wide + 2 * edge, 2 * half)


def _laid(box, matrix):
    """A box `x y w h` under one of the two quarter turns."""
    x, y, w, h = box
    corners = [(matrix[0] * u + matrix[2] * v, matrix[1] * u + matrix[3] * v) for u in (x, x + w) for v in (y, y + h)]
    left, top = (min(c[i] for c in corners) for i in (0, 1))
    return left, top, h, w


def finished(job):
    """One `Finished` for each page: the right and the left one, or a single one."""
    layers, place, box = compose(job)
    out = []
    for matrix in (TO_RIGHT, TO_LEFT) if job["asset"] == SIDED else (TO_RIGHT,):
        x, y, w, h = _laid(box, matrix)
        laid = [under(layer, matrix) for layer in layers]
        home = (1, 0, 0, 1, -x, -y)
        out.append(drawn.Finished([under(layer, home) for layer in laid], (0, 0, w, h),
                                  [("page-number", *(v + o for v, o in zip(_laid(place, matrix), (-x, -y, 0, 0))))]))
    return out


def files(job, provenance):
    """`({file name: text}, slots of every page, colour layers)`."""
    asset, mushaf = job["asset"], job["mushaf"]
    common = {"data-style": style_id("scan", mushaf), "data-lineage": "scan", "data-mushaf": mushaf, "data-asset": asset,
              "data-source-file": provenance["file"], "data-source-page": str(provenance["pdf_page"]),
              "data-source-box": " ".join(map(str, provenance["crop_box_px"])), "data-symmetry": "1"}
    texts, slots, pages = {}, [], finished(job)
    for number, page in enumerate(pages, 1):
        side = {"data-page": str(number), "data-side": ("right", "left")[number - 1]} if len(pages) > 1 else {}
        for variant, layers in drawn.variants(marker_job(job), page.layers).items():
            name = variant if number == 1 else f"{variant}-{number}"
            texts[name], found = drawn.whole(page, layers, {**common, **side, "data-variant": name}, provenance, show_tint=True)
        slots.append(found[0])
    return texts, slots, pages[0].layers


def source_of(job):
    """The print whose ornament this is, and the print the outline was taken from when that is another."""
    style = style_id("scan", job["mushaf"])
    read = lambda name: json.loads((ROOT / "assets/ayah-markers" / name / "meta.json").read_text())["provenance"]
    own = {**read(style), "note": NOTES[job["asset"]], "pipeline": "quran-assets " + git_rev()}
    other = job["number_frame"].get("marker")
    more = [{**{k: v for k, v in read(other).items() if not k.startswith("pipeline")}, "use": "drawing"}] if other else []
    return own, more


def write(job):
    directory = folder(job)
    directory.mkdir(parents=True, exist_ok=True)
    old = json.loads((directory / "meta.json").read_text()) if (directory / "meta.json").exists() else {}
    provenance, more = source_of(job)
    texts, slots, layers = files(job, provenance)
    for name, text in texts.items():
        (directory / f"{name}.svg").write_text(text)
    boxes = [{"role": role, **dict(zip("xywh", (round(v, 4) for v in box))), **({"page": n} if len(slots) > 1 else {})} for n, (role, *box) in enumerate(slots, 1)]
    meta = {"mushaf": job["mushaf"], "asset": job["asset"], "page": provenance["pdf_page"], "source": provenance["file"],
            "riwayah": provenance["riwayah"], "generated": old.get("generated", time.strftime("%Y-%m-%d %H:%M")),
            "provenance": provenance, "more_sources": more, "symmetry": {"folds": 1}, "stroke_widths_px": [],
            "viewBox": texts["color"].split('viewBox="')[1].split('"')[0],
            "slot": " ".join(pieces.number(v, 4) for v in slots[0][1:]), "slots": boxes,
            "palette": drawn.palette(layers), "mono_paths": texts["mono"].count("<path") - 1}
    (directory / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta


def build(mushaf=None, asset=None):
    todo = jobs(asset, mushaf)
    for job in todo:
        write(job)
        print(f"[{job['mushaf']} / {job['asset']}]")
    return todo
