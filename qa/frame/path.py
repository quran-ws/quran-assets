"""Path data of the page frames: one compact form, and the few things done to it.

A subpath is `(segments, closed)`. A segment is a tuple of points: two for a straight line,
four for a cubic curve. The written form uses four commands only: `M` with absolute numbers
at the start of every subpath, then `l`, `c` and `z` with relative ones. The browser version
in `qa/common/dist.py` reads exactly this form.
"""
import re

TOKEN = re.compile(r"[MLCZlcz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")


def _number(value, digits):
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text.startswith("0."):
        return text[1:]
    if text.startswith("-0."):
        return "-" + text[2:]
    return "0" if text in ("", "-0") else text


def _join(numbers):
    """Numbers with no more separators than a reader needs."""
    out = ""
    for text in numbers:
        previous = out.rsplit(" ", 1)[-1].rsplit("-", 1)[-1]
        glued = text.startswith("-") or (text.startswith(".") and "." in previous)
        out += text if not out or glued else " " + text
    return out


def write(subpaths, digits=2):
    """Path data. Points are rounded where they stand, so rounding never adds up."""
    out = []
    for segments, closed in subpaths:
        at = tuple(round(v, digits) for v in segments[0][0])
        first = at
        out.append("M" + _join(_number(v, digits) for v in at))
        command, numbers = None, []
        last = len(segments) - 1
        for i, segment in enumerate(segments):
            points = [tuple(round(v, digits) for v in p) for p in segment[1:]]
            if closed and i == last and len(points) == 1 and points[0] == first:
                break                                   # `z` draws the last straight line
            if len(points) == 1 and points[0] == at:
                continue
            letter = "l" if len(points) == 1 else "c"
            if letter != command:
                if command:
                    out.append(command + _join(numbers))
                command, numbers = letter, []
            numbers += [_number(v - o, digits) for p in points for v, o in zip(p, at)]
            at = points[-1]
        if command:
            out.append(command + _join(numbers))
        if closed:
            out.append("z")
    return "".join(out)


def read(data):
    """The subpaths of path data written by `write` (or by hand with M L C Z, absolute or relative)."""
    subpaths, segments, at, start, command, numbers = [], [], (0.0, 0.0), (0.0, 0.0), None, []

    def flush(closed=False):
        nonlocal segments
        if closed and segments and max(abs(a - b) for a, b in zip(at, start)) > 1e-9:
            segments.append((at, start))
        if segments:
            subpaths.append((segments, closed))
        segments = []

    for token in TOKEN.findall(data):
        if token.isalpha():
            if token in "zZ":
                flush(True)
                at = start
            command, numbers = token, []
            continue
        numbers.append(float(token))
        if len(numbers) < {"m": 2, "l": 2, "c": 6}[command.lower()]:
            continue
        origin = at if command.islower() else (0.0, 0.0)
        points = [(numbers[i] + origin[0], numbers[i + 1] + origin[1]) for i in range(0, len(numbers), 2)]
        numbers = []
        if command in "mM":
            flush()
            at = start = points[0]
            command = "l" if command == "m" else "L"
            continue
        segments.append((at, *points))
        at = points[-1]
    flush()
    return subpaths


def mapped(subpaths, matrix, fills=True):
    """Subpaths under a matrix `(a, b, c, d, e, f)`.

    A mirror turns loops round. Loops of one shape are drawn in one path, where two that
    overlap must run the same way, so `fills` gives a mirrored loop its old direction back.
    """
    a, b, c, d, e, f = matrix
    turned = fills and a * d - b * c < 0
    out = []
    for segments, closed in subpaths:
        new = [tuple((a * x + c * y + e, b * x + d * y + f) for x, y in s) for s in segments]
        out.append(([s[::-1] for s in new[::-1]] if turned else new, closed))
    return out


def times(first, second):
    """The matrix that applies `second`, then `first`."""
    a, b, c, d, e, f = first
    g, h, i, j, k, l = second
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l + e, b * k + d * l + f)


def _span(values):
    """Lowest and highest value of one coordinate along a segment."""
    if len(values) == 2:
        return min(values), max(values)
    p0, p1, p2, p3 = values
    out = [p0, p3]
    a, b, c = -p0 + 3 * p1 - 3 * p2 + p3, 2 * (p0 - 2 * p1 + p2), p1 - p0
    if abs(a) < 1e-12:
        roots = [-c / b] if abs(b) > 1e-12 else []
    else:
        rest = b * b - 4 * a * c
        roots = [(-b + sign * rest ** 0.5) / (2 * a) for sign in (1, -1)] if rest >= 0 else []
    for t in roots:
        if 0 < t < 1:
            u = 1 - t
            out.append(u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3)
    return min(out), max(out)


def bounds(subpaths, grow=0.0):
    """`(x0, y0, x1, y1)` of the outlines themselves, not of their control points."""
    spans = [(_span([p[0] for p in s]), _span([p[1] for p in s])) for segments, _ in subpaths for s in segments]
    return (min(x[0] for x, _ in spans) - grow, min(y[0] for _, y in spans) - grow,
            max(x[1] for x, _ in spans) + grow, max(y[1] for _, y in spans) + grow)


def strung(subpaths, near=0.03):
    """Open lines whose ends meet become one line, and straight runs become one segment."""
    done = [(s, True) for s, closed in subpaths if closed]
    lines = [list(s) for s, closed in subpaths if not closed]
    ends = [(line[0][0], line[-1][-1]) for line in lines]
    cells = {}
    cell = lambda p: (int(p[0] // near), int(p[1] // near))
    for i, pair in enumerate(ends):
        for end, p in enumerate(pair):
            cells.setdefault(cell(p), []).append((i, end))

    def partner(i, end):
        """The one other line end at this place, if there is exactly one."""
        p = ends[i][end]
        x, y = cell(p)
        found = [(j, e) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j, e in cells.get((x + dx, y + dy), ())
                 if (j, e) != (i, end) and abs(ends[j][e][0] - p[0]) < near and abs(ends[j][e][1] - p[1]) < near]
        return found[0] if len(found) == 1 and found[0][0] != i else None

    links = {(i, end): partner(i, end) for i in range(len(lines)) for end in (0, 1)}
    links = {k: v for k, v in links.items() if v and links.get(v) == k}
    seen = set()

    def walk(i, end):
        """The line from this end on, through every joint."""
        out = []
        while True:
            seen.add(i)
            out += lines[i] if end == 0 else [s[::-1] for s in lines[i][::-1]]
            following = links.get((i, 1 - end))
            if following is None:
                return out, False
            if following[0] in seen:
                return out, True
            i, end = following

    for i in range(len(lines)):                       # first the lines with a free end, then rings
        for end in (0, 1):
            if i not in seen and (i, end) not in links:
                done.append(walk(i, end))
    for i in range(len(lines)):
        if i not in seen:
            done.append(walk(i, 0))
    return [(straightened(s), closed) for s, closed in done]


def straightened(segments, near=0.004):
    """Neighbouring straight segments on one line become one segment."""
    out = []
    for s in segments:
        if out and len(s) == 2 and len(out[-1]) == 2:
            (ax, ay), (bx, by), (cx, cy) = out[-1][0], s[0], s[1]
            dx, dy = cx - ax, cy - ay
            length = (dx * dx + dy * dy) ** 0.5
            if length > 1e-9 and abs((bx - ax) * dy - (by - ay) * dx) / length < near \
                    and (bx - ax) * dx + (by - ay) * dy > 0 and (cx - bx) * dx + (cy - by) * dy > 0:
                out[-1] = (out[-1][0], s[1])
                continue
        out.append(tuple(s))
    return out
