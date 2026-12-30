"""Page frames: where two pieces of a side meet, every line goes on, at the same place and as wide.

The lines are measured from a render of the slice files on both sides of each cut, so it holds for
pieces drawn with strokes and for pieces drawn as filled shapes. Finding no line is a failure.

Run it in tests/ of a quran-assets tree, or from anywhere with FRAMES_ROOT=<that tree>."""
import hashlib
import inspect
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(os.environ.get("FRAMES_ROOT") or Path(__file__).resolve().parents[1])
sys.path.insert(0, str(ROOT))
from qa import style_id
from qa.frame import border, build, path, pieces  # noqa: E402

LIMIT = 0.35        # units: the most a line may move or change its width across a cut
OFF = 0.03          # units from the cut to the column that is measured
SCALE = 20          # pixels per unit across the line
THIN = 0.15         # units; a run thinner than this is the tip of a shape, not a line
TOUCH = 1.0         # units; thinner than any pen line: a run this thin with no partner is an outline touching the cut
ALONG = 5.0         # units; a run this long is a line running along the cut, which a column cannot place
JOBS = {build.key(job) if hasattr(build, "key") else job["mushaf"]: job for job in build.jobs("page-frame") if "run" not in job["drawing"]}
BAR = getattr(border, "BAR", "plaque-bar")


def slice_text(job, name):
    folder = build.folder(job) if hasattr(build, "folder") else ROOT / "assets/page-frames" / style_id("scan", job["mushaf"])
    return (folder / "slices" / f"{name}.svg").read_text()


def lines_only(text):
    """The piece with its pen lines alone, in black."""
    parts = set(re.findall(r'<g [^>]*data-part="([^"]*)"', text))
    keep = {"line"} if "line" in parts else {"ink"} & parts
    assert keep, f"no layer of lines, only {sorted(parts)}"
    head = text[:text.index("<g ")]
    groups = [g for g in re.findall(r"<g [^>]*>.*?</g>", text, re.S)
              if re.search(r'data-part="([^"]*)"', g.split(">")[0])[1] in keep]
    groups = [re.sub(r'(fill|stroke)="#[0-9a-fA-F]+"', r'\1="#000000"', g) for g in groups]
    return head + "".join(groups) + "</svg>"


def turned(svg):
    """The drawing flipped over its diagonal: its second arm lies along x."""
    x, y, w, h = map(float, re.search(r'viewBox="([^"]*)"', svg)[1].split())
    head, body = svg.split(">", 1) if svg.startswith("<svg") else svg[svg.index("<svg"):].split(">", 1)
    head = re.sub(r'viewBox="[^"]*"', f'viewBox="{y} {x} {h} {w}"', head)
    head = re.sub(r'\s(width|height)="[^"]*"', "", head)

    def swap(match):
        subpaths = [([[(p[1], p[0]) for p in seg] for seg in segments], closed)
                    for segments, closed in path.read(match[1])]
        return f' d="{path.write(subpaths, 3)}"'

    return f'{head}>' + re.sub(r' d="([^"]*)"', swap, body)


def render(svg):
    try:
        import cairosvg
        png = cairosvg.svg2png(bytestring=svg.encode(), background_color="white")
    except ImportError:
        assert shutil.which("rsvg-convert"), "needs cairosvg or rsvg-convert"
        png = subprocess.run(["rsvg-convert", "-b", "white"], input=svg.encode(), capture_output=True, check=True).stdout
    return np.asarray(Image.open(io.BytesIO(png)).convert("L"), dtype=float)


def run_on(svg, x):
    """Carry every pen line that stops at the column `x` straight on past it.

    A column through a slanting line right at its end meets only part of the line and its round cap,
    which reads as a step of up to a unit where the two pieces in fact make one smooth line."""
    def onward(end, others):
        for other in others:
            dx, dy = end[0] - other[0], end[1] - other[1]
            size = (dx * dx + dy * dy) ** 0.5
            if size > 1e-6:
                return end[0] + 4 * dx / size, end[1] + 4 * dy / size

    def longer(match):
        subpaths = []
        for segments, closed in path.read(match[1]):
            segments = list(segments)
            if not closed and segments:
                first, last = tuple(segments[0]), tuple(segments[-1])
                if abs(first[0][0] - x) < 0.2 and (on := onward(first[0], first[1:])):
                    segments.insert(0, (on, first[0]))
                if abs(last[-1][0] - x) < 0.2 and (on := onward(last[-1], last[-2::-1])):
                    segments.append((last[-1], on))
            subpaths.append((segments, closed))
        return f' d="{path.write(subpaths, 3)}"'

    return re.sub(r'<g [^>]*stroke="#[^>]*>.*?</g>', lambda g: re.sub(r' d="([^"]*)"', longer, g[0]), svg, flags=re.S)


def lines(svg, x, y0, y1):
    """`[(middle, width)]` of the lines that the column at `x` of a piece goes through."""
    root = svg[svg.index("<svg"):svg.index(">", svg.index("<svg")) + 1]
    new = re.sub(r' (width|height|preserveAspectRatio|viewBox)="[^"]*"', "", root)
    new = new[:-1] + (f' viewBox="{x - 0.01:.4f} {y0:.4f} 0.02 {y1 - y0:.4f}" preserveAspectRatio="none"'
                      f' width="4" height="{round((y1 - y0) * SCALE)}">')
    column = render(run_on(svg.replace(root, new, 1), x))[:, 1] < 128
    out, i = [], 0
    while i < len(column):
        j = i
        while j < len(column) and column[j] == column[i]:
            j += 1
        if column[i] and (j - i) / SCALE >= THIN:
            out.append((y0 + (i + j) / 2 / SCALE, (j - i) / SCALE))
        i = j
    return out


def takes(function, name):
    return name in inspect.signature(function).parameters


def spans(drawing, links, upright):
    """`[(piece, from, to, place)]` along one side; `place` turns a side position into the piece's own."""
    chain = border.chain(drawing, links, upright) if takes(border.chain, "upright") else border.chain(drawing, links)
    if hasattr(drawing, "start"):
        start = (drawing.start(links, upright) if takes(drawing.start, "links") else drawing.start(upright))
    else:
        start = drawing.axis
    length = drawing.length(links, upright) if takes(drawing.length, "upright") else drawing.length(links)
    cut = drawing.cut
    out = [("corner", -1e9, start + cut, lambda u: u), ("corner", length - start - cut, 1e9, lambda u: length - u)]
    for name, at, mirrored, stretch in chain:
        sign = -stretch if mirrored else stretch
        if name.startswith("joint"):
            lo, hi = -cut, cut
        elif name.startswith(BAR):
            lo, hi = 0, pieces.BAR_LENGTH
        elif name.startswith(border.PLAQUE):
            lo, hi = cut, drawing.plaque["end"]
        else:
            link = "edge" if name == "edge-side" else name
            step = drawing.step(link, upright) if takes(drawing.step, "upright") else drawing.step(link)
            lo, hi = cut, step - cut
        a, b = sorted((at + sign * lo, at + sign * hi))
        # a bar is straight lines, the same all along it, and stretched: it is measured at its middle
        place = (lambda u: pieces.BAR_LENGTH / 2) if name.startswith(BAR) else (lambda u, at=at, sign=sign: (u - at) / sign)
        out.append((name, a, b, place))
    return sorted(out, key=lambda span: span[1])


def joins(drawing):
    """Every different meeting of two pieces in the printed border, and in a plain one of four edges.

    Each is `(left, x, right, x, left_in, right_in)`; the last two give the x `d` units into the piece."""
    rows = [(drawing.printed[side], side == "side") for side in ("top", "side", "bottom") if side in drawing.printed]
    rows += [([border.EDGE] * 4, False), ([border.EDGE] * 4, True)]
    out = {}
    for links, upright in rows:
        row = spans(drawing, links, upright)
        if upright:      # on a side the corner runs down its own second arm
            row = [((name + "|up") if name == "corner" else name, *rest) for name, *rest in row]
        for one, other in zip(row, row[1:]):
            assert abs(one[2] - other[1]) < 0.02, f"{one[0]} ends at {one[2]:.2f}, {other[0]} begins at {other[1]:.2f}"
            a, b = one[3](one[2] - OFF), other[3](other[1] + OFF)
            inward = (lambda d, at=one[3], end=one[2]: at(end - OFF - d),      # x, `d` units into each piece
                      lambda d, at=other[3], end=other[1]: at(end + OFF + d))
            out.setdefault((one[0], round(a, 2), other[0], round(b, 2)), (one[0], a, other[0], b, *inward))
    return list(out.values())


def touches(svg, inward, y, w, y0, y1):
    """Whether a run with no partner across the cut is an outline that only touches it.

    It is thinner than a pen line, or it grows fast a little further in (the round of an oval turning along the
    cut). A line that crosses the cut keeps its width."""
    near = [v for z, v in lines(svg, inward(0.5), y0, y1) if abs(z - y) <= max(w, 1.0)]
    return w < TOUCH or bool(near) and max(near) > (1.2 * w if w > ALONG else 1.5 * w + 0.3)


def faults(job, shift=0.0):
    """`(joins measured, lines measured, what is wrong)`; `shift` moves the second piece of every join."""
    drawing = build.load(job)
    ink = {}
    wrong, seen, meetings = [], 0, joins(drawing)
    for left, a, right, b, left_in, right_in in meetings:
        for name in (left, right):
            if name not in ink:
                ink[name] = lines_only(slice_text(job, name.split("|")[0]))
                if name.endswith("|up"):
                    ink[name] = turned(ink[name])
        # the depth of both pieces: a plaque's rails reach past the band of the edge
        boxes = [[float(v) for v in re.search(r'viewBox="([^"]*)"', ink[name])[1].split()] for name in (left, right)]
        y0, y1 = min(box[1] for box in boxes), max(box[1] + box[3] for box in boxes)
        one, two = lines(ink[left], a, y0, y1), lines(ink[right], b, y0, y1)
        if len(one) != len(two):      # leave out what only touches the cut
            one, two = ([(y, w) for y, w in mine
                         if any(abs(y - z) <= LIMIT for z, _ in theirs) or not touches(ink[name], inward, y, w, y0, y1)]
                        for mine, theirs, name, inward in ((one, two, left, left_in), (two, one, right, right_in)))
        two = [(y + shift, width) for y, width in two]
        where = f"{left} at {a:.1f} | {right} at {b:.1f}"
        seen += len(one)
        if not one or not two:
            wrong.append(f"{where}: {len(one)} and {len(two)} lines, nothing to compare")
        elif len(one) != len(two):
            wrong.append(f"{where}: {len(one)} lines against {len(two)}: "
                         f"{[round(y, 1) for y, _ in one]} {[round(y, 1) for y, _ in two]}")
        else:
            for (y, w), (z, v) in zip(one, two):
                if max(w, v) > ALONG and abs(w - v) > LIMIT and abs(y - z) < (w + v) / 2:
                    continue
                if abs(y - z) > LIMIT or abs(w - v) > LIMIT:
                    wrong.append(f"{where}: line at {y:.2f} width {w:.2f} goes on at {z:.2f} width {v:.2f}")
    return len(meetings), seen, wrong


@pytest.mark.parametrize("mushaf", JOBS)
def test_the_lines_go_on_across_every_cut(mushaf):
    meetings, seen, wrong = faults(JOBS[mushaf])
    assert meetings and seen, "nothing was measured"
    assert not wrong, f"{len(wrong)} faults at {meetings} joins:\n" + "\n".join(wrong)


@pytest.mark.parametrize("mushaf", JOBS)
def test_a_step_of_one_unit_is_found(mushaf):
    meetings, _, wrong = faults(JOBS[mushaf], shift=1.0)
    found = {line.split(":")[0] for line in wrong}
    assert meetings and len(found) == meetings, f"a planted step is missed at {meetings - len(found)} of {meetings} joins"


def line_ends(svg):
    """`[(end, direction out of the line there, which subpath)]` of the open pen strokes of a piece."""
    out, k = [], 0
    for group in re.findall(r'<g [^>]*stroke="#[^>]*>.*?</g>', svg, re.S):
        for d in re.findall(r' d="([^"]*)"', group):
            for segments, closed in path.read(d):
                k += 1
                if closed or not segments:
                    continue
                for seg, turn in ((segments[0], 1), (segments[-1], -1)):
                    points = [np.array(p, dtype=float) for p in seg][::turn]
                    away = next((points[0] - p for p in points[1:] if np.linalg.norm(points[0] - p) > 1e-3), None)
                    if away is not None:
                        out.append((points[0], away / np.linalg.norm(away), k))
    return out


def broken(svg, shift=0.0):
    """Places inside a piece where a line stops and takes up again beside itself: a step no cut shows.

    Two stroke ends that run at each other, less than 1.5 units apart and more than LIMIT off to the side.
    `shift` moves the second end aside, to show that such a step is found."""
    ends = line_ends(svg)
    pairs = []
    for i, (p, t, k) in enumerate(ends):
        for j in range(i + 1, len(ends)):
            q, u, m = ends[j]
            if k != m and np.linalg.norm(q - p) <= 1.5 and float(t @ u) <= -0.9:
                pairs.append((i, j, abs(float((q - p)[0] * t[1] - (q - p)[1] * t[0])) + shift))
    # an end that another takes up in line is not broken, whatever else runs beside it
    carried = {n for i, j, aside in pairs if aside <= LIMIT for n in (i, j)}
    return [(round(float(ends[i][0][0]), 1), round(float(ends[i][0][1]), 1), round(aside, 2))
            for i, j, aside in pairs if aside > LIMIT and i not in carried and j not in carried]


@pytest.mark.parametrize("mushaf", JOBS)
def test_no_line_is_broken_inside_a_piece(mushaf):
    folder = ROOT / "assets/page-frames" / style_id("scan", mushaf) / "slices"
    wrong = [f"{piece.stem}: at {x}, {y} the line steps {aside}"
             for piece in sorted(folder.glob("*.svg")) for x, y, aside in broken(piece.read_text())]
    assert not wrong, "\n".join(wrong)


def test_a_broken_line_is_found():
    piece = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10"><g data-part="line" stroke="#000000" '
             'fill="none"><path d="M 0 5 L 10 5"/><path d="M %s %s L 20 %s"/></g></svg>')
    assert broken(piece % (9.8, 5.8, 5.8))
    assert not broken(piece % (10, 5, 5))


# -- fills against their outlines (o1441) ---------------------------------------------------------
INKED = ("duri-kfgqpc-1443", "shubah-kfgqpc-1442", "hafs-kfgqpc-1441", "susi-kfgqpc-1437")   # frames drawn with ink between white and colour


def bare(svg, height=6000):
    """Spots where white touches a flat colour with no line between: a fill that crosses, or stops short of, its outline."""
    import subprocess
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    png = subprocess.run(["rsvg-convert", "-b", "white", "-h", str(height)], input=svg.encode(), capture_output=True, check=True).stdout
    picture = cv2.imdecode(np.frombuffer(png, np.uint8), 1).astype(np.int16)
    near = cv2.dilate((picture.min(2) >= 252).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    hit = np.zeros(near.shape, bool)
    for colour in set(re.findall(r'<g [^>]*\bfill="#([0-9a-fA-F]{6})"', svg)):
        bgr = np.array([int(colour[i:i + 2], 16) for i in (4, 2, 0)])
        if bgr.min() > 245 or bgr.max() < 90:                       # white itself, and the ink
            continue
        hit |= near & (np.abs(picture - bgr).max(2) <= 4)
    count, _, stats, middle = cv2.connectedComponentsWithStats(hit.astype(np.uint8), connectivity=8)
    return [(int(middle[i][0]), int(middle[i][1]), int(stats[i, 4])) for i in range(1, count) if stats[i, 4] >= 12]


def composed(mushaf):
    file = ROOT / "assets" / "page-frames" / style_id("scan", mushaf) / "color.svg"
    if not file.exists():
        pytest.skip("no such frame here")
    return file.read_text()


@pytest.mark.parametrize("mushaf", INKED)
def test_no_colour_touches_white_without_a_line(mushaf):
    assert not bare(composed(mushaf))[:8]


def test_a_fill_across_its_line_is_found():
    svg = composed("duri-kfgqpc-1443")
    assert bare(re.sub(r'(<g class="c4"[^>]*)>', r'\1 transform="translate(1.2 0)">', svg))


# -- white beside colour as the print has it (compared with the prints on 29 December 2026) ----------
# By layer and flat colour, and where: anything else beside white is a fault, as is one of these elsewhere.
# `where` takes the distance of a spot from the nearest edge of the picture, in pixels at a height of 6000.
PRINTED_SO = {
    "hafs-kfgqpc-1405": {
        ("c2", "#cce2bf"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
        ("c3", "#5b9e65"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
        ("c4", "#93773c"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
    },
    "hafs-kfgqpc-1443-premium": {
        ("c6", "#d6675a"): (lambda d: True, "the red drop of each bud and petal lies in the white with no line"),
    },
    "hafs-kfgqpc-1414": {
        ("c4", "#b09068"): (lambda d: d <= 135, "gold finials outside the outer rule, on bare paper"),
        ("c3", "#2fbcc0"): (lambda d: d <= 135, "the knots of the finials"),
        ("c1", "#fbd3c2"): (lambda d: d <= 135, "the dot inside a knot"),
    },
}


def bare_by_layer(svg, height=6000):
    """`[(part, colour, x, y, pixels)]` where a flat colour, the topmost paint there, touches white."""
    cv2 = pytest.importorskip("cv2")

    def draw(text):
        png = subprocess.run(["rsvg-convert", "-b", "white", "-h", str(height)], input=text.encode(), capture_output=True, check=True).stdout
        return cv2.imdecode(np.frombuffer(png, np.uint8), 1).astype(np.int16)

    picture = draw(svg)
    near = cv2.dilate((picture.min(2) >= 252).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    # the same drawing with every layer in a colour of its own says which layer is on top at each pixel
    layers = []

    def numbered(match):
        head, body = match[1], match[2]
        layers.append((re.search(r'data-part="([^"]*)"', head)[1], (re.search(r'\bfill="(#[0-9a-fA-F]{6})"', head) or [None, None])[1]))
        ink = f"#{len(layers):02x}0000"
        paint = lambda t: re.sub(r'\b(fill|stroke)="(?!none)[^"]*"', rf'\1="{ink}"', t)
        return paint(head) + paint(body) + "</g>"

    ids = re.sub(r'(<g [^>]*data-part="(?!slot)[^"]*"[^>]*>)((?:(?!<g [^>]*data-part=).)*)</g>', numbered, svg, flags=re.S)
    top = draw(ids.replace("<svg ", '<svg shape-rendering="crispEdges" ', 1))[:, :, 2]
    high, wide = near.shape
    out = []
    for number, (part, colour) in enumerate(layers, 1):
        if colour is None:
            continue
        bgr = np.array([int(colour[i:i + 2], 16) for i in (5, 3, 1)])
        if bgr.min() > 245 or bgr.max() < 90:                       # white itself, and the ink
            continue
        hit = near & (top == number) & (np.abs(picture - bgr).max(2) <= 4)
        count, _, stats, middle = cv2.connectedComponentsWithStats(hit.astype(np.uint8), connectivity=8)
        out += [(part, colour.lower(), int(x), int(y), int(stats[i, 4]))
                for i, (x, y) in enumerate(middle) if i and i < count and stats[i, 4] >= 12]
    return out, wide, high


def chips(mushaf, svg):
    """The spots that the print does not explain."""
    found, wide, high = bare_by_layer(svg)
    allowed = PRINTED_SO[mushaf]
    return [(part, colour, x, y, n) for part, colour, x, y, n in found
            if (part, colour) not in allowed or not allowed[part, colour][0](min(x, y, wide - x, high - y))]


# Faults of frames as main publishes them, corrected in the release of their own mushaf and not in that of
# another: (sha256 of the slice files in name order, how many chips, their colour). A changed drawing, one
# chip more or less, or another colour is tested like any other.
KNOWN_CHIPS = {
    # mumtaza-1414 on main: the paper field c4 shows at the joins of the pieces along the whole border
    "hafs-kfgqpc-1414": ("1f0954c2d94bcfec433e4a10ef8de702b4362e6962702de2e3828e46bc4f8093", 247, ("c4", "#a98a62")),
}


def as_known(mushaf, found):
    if mushaf not in KNOWN_CHIPS:
        return False
    files = sorted((ROOT / "assets/page-frames" / style_id("scan", mushaf) / "slices").glob("*.svg"))
    digest = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
    return (digest, len(found), {spot[:2] for spot in found}) == (KNOWN_CHIPS[mushaf][0], KNOWN_CHIPS[mushaf][1], {KNOWN_CHIPS[mushaf][2]})

@pytest.mark.parametrize("mushaf", PRINTED_SO)
def test_white_touches_colour_only_as_printed(mushaf):
    found = chips(mushaf, composed(mushaf))
    assert as_known(mushaf, found) or not found[:8]


@pytest.mark.parametrize("mushaf", PRINTED_SO)
def test_a_chip_where_the_print_has_none_is_found(mushaf):
    # planted: a small square of one of the allowed colours in the middle of the page, away from its place
    part, colour = next(iter(PRINTED_SO[mushaf])) if mushaf != "hafs-kfgqpc-1443-premium" else ("c4", "#76b695")
    svg = composed(mushaf)
    width = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg)[1])
    square = f'<g class="{part}" data-part="{part}" fill="{colour}"><path d="M{width / 2} 50h1v1h-1z"/></g></svg>'
    assert [spot for spot in chips(mushaf, svg.rstrip().removesuffix("</svg>") + square) if spot[0] == part and abs(spot[3] - 3030) < 60]
