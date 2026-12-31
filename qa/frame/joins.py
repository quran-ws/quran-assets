"""Where two pieces of a frame or a heading meet, every line goes on, at the same place and as wide.

The lines are measured from a render of the slice files on both sides of each seam, so it holds for
pieces drawn with strokes and for pieces drawn as filled shapes. Finding no line is a failure.
`qa validate` and tests/test_page_joins.py both measure with this."""
import inspect
import io
import re
import shutil
import subprocess

import numpy as np
from PIL import Image

from qa.frame import border, build, path, pieces

LIMIT = 0.35        # units: the most a line may move or change its width across a cut
OFF = 0.03          # units from the cut to the column that is measured
SCALE = 20          # pixels per unit across the line
THIN = 0.15         # units; a run thinner than this is the tip of a shape, not a line
TOUCH = 1.0         # units; thinner than any pen line: a run this thin with no partner is an outline touching the cut
ALONG = 5.0         # units; a run this long is a line running along the cut, which a column cannot place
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
    step_of = lambda name: (drawing.step(name, upright) if takes(drawing.step, "upright") else drawing.step(name))
    # A link shorter than two joint halves holds the whole meeting: its own drawing reaches from the
    # piece before it to the piece after it, and the joints at its two ends only lie inside it.
    short = {name: step_of(name) for name in links if isinstance(name, str) and step_of(name) < 2 * cut}
    ends = [at + d for name, at, _, _ in chain if name in short for d in (0, short[name])]
    for name, at, mirrored, stretch in chain:
        sign = -stretch if mirrored else stretch
        if name.startswith("joint") and any(abs(at - end) < 0.02 for end in ends):
            continue
        if name in short:
            lo, hi = -cut, short[name] + cut
        elif name.startswith("joint"):
            lo, hi = -cut, cut
        elif name.startswith(BAR):
            lo, hi = 0, pieces.BAR_LENGTH
        elif name.startswith(border.PLAQUE):
            lo, hi = cut, drawing.plaque["end"]
        else:
            link = "edge" if name == "edge-side" else name
            lo, hi = cut, step_of(link) - cut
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


def compare(one, two, where, limit=LIMIT):
    """What differs between the lines left and right of one seam."""
    if not one or not two:
        return [f"{where}: {len(one)} and {len(two)} lines, nothing to compare"]
    if len(one) != len(two):
        return [f"{where}: {len(one)} lines against {len(two)}: {[round(y, 1) for y, _ in one]} {[round(y, 1) for y, _ in two]}"]
    wrong = []
    for (y, w), (z, v) in zip(one, two):
        if max(w, v) > ALONG and abs(w - v) > limit and abs(y - z) < (w + v) / 2:
            continue
        if abs(y - z) > limit or abs(w - v) > limit:
            wrong.append(f"{where}: line at {y:.2f} width {w:.2f} goes on at {z:.2f} width {v:.2f}")
    return wrong


def paired(one, two, ink, names, inward):
    """Both lists without what only touches the seam, when they differ in number."""
    if len(one) == len(two):
        return one, two
    return [[(y, w) for y, w in mine
             if any(abs(y - z) <= LIMIT for z, _ in theirs) or not touches(ink[name], inward[k], y, w, *names[2])]
            for k, (mine, theirs, name) in enumerate(((one, two, names[0]), (two, one, names[1])))]


def depth(svgs):
    boxes = [[float(v) for v in re.search(r'viewBox="([^"]*)"', svg)[1].split()] for svg in svgs]
    return min(box[1] for box in boxes), max(box[1] + box[3] for box in boxes)


def faults(job, shift=0.0, drop=False):
    """`(joins measured, lines measured, what is wrong)` of a page frame. To show that the measure finds them,
    `shift` moves the second piece of every join and `drop` takes one line from it."""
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
        y0, y1 = depth([ink[left], ink[right]])
        one, two = paired(lines(ink[left], a, y0, y1), lines(ink[right], b, y0, y1), ink,
                          (left, right, (y0, y1)), (left_in, right_in))
        two = [(y + shift, width) for y, width in (two[1:] if drop else two)]
        seen += len(one)
        wrong += compare(one, two, f"{left} at {a:.1f} | {right} at {b:.1f}")
    return len(meetings), seen, wrong


def strip_faults(job, shift=0.0, drop=False):
    """The same for a margin frame (cap, bar, foot, one under the other) and a heading (end and `end2`, each
    beside its bar; `end2` is stored turned over, so both are measured as left ends)."""
    geometry, folder = job["drawing"], build.folder(job) / "slices"
    names = [n for n in ("cap", "cap2", "foot", "end", "end2") if (folder / f"{n}.svg").exists()]
    if not (folder / "bar.svg").exists() or not names:
        return 0, 0, []
    upright = "cap" in names
    ink = {n: lines_only((folder / f"{n}.svg").read_text()) for n in [*names, "bar"]}
    if upright:
        ink = {n: turned(svg) for n, svg in ink.items()}
    middle = pieces.BAR_LENGTH / 2                  # the bar is straight lines, the same all along it
    end = geometry["cap"] if upright else geometry["end"]           # where the cap or the end gives over to the bar
    seams = [(n, end - OFF, "bar", middle) for n in names if n in ("cap", "end", "end2")]
    if "foot" in names:
        seams.append(("foot", OFF, "bar", middle))
    wrong, seen = [], 0
    for left, a, right, b in seams:
        y0, y1 = depth([ink[left], ink[right]])
        one, two = lines(ink[left], a, y0, y1), lines(ink[right], b, y0, y1)
        two = [(y + shift, width) for y, width in (two[1:] if drop else two)]
        seen += len(one)
        wrong += compare(one, two, f"{left} at {a:.1f} | {right}")
    return len(seams), seen, wrong


def measurable():
    """`(name, job, measure)` of every frame and heading that is put together from slices. A page frame that is a run
    is left to tests/test_run_joins.py."""
    for job in build.jobs():
        if not (build.folder(job) / "slices").is_dir():
            continue
        name = str(build.folder(job).relative_to(build.ROOT / "assets"))
        if name.startswith("page-frames/"):
            if "run" not in job["drawing"]:
                yield name, job, faults
        elif name.startswith(("margin-frames/", "surah-headers/")):
            yield name, job, strip_faults
