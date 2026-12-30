"""Path data of the page frames: one compact form, and the few things done to it.

A subpath is `(segments, closed)`. A segment is a tuple of points: two for a straight line,
four for a cubic curve. The written form uses four commands only: `M` with absolute numbers
at the start of every subpath, then `l`, `c` and `z` with relative ones. The browser version
in `qa/common/dist.py` reads exactly this form.
"""
import math
import re

import numpy as np

SKIP = re.compile(r"[\s,]*")
NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
FLAG = re.compile(r"[01]")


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


def arc(start, rx, ry, tilt, large, sweep, end):
    """The segments of an SVG arc from `start` to `end` (the endpoint form of the SVG specification)."""
    if start == end:
        return []
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry:
        return [(start, end)]
    turn = math.radians(tilt)
    cos, sin = math.cos(turn), math.sin(turn)
    dx, dy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    x, y = cos * dx + sin * dy, -sin * dx + cos * dy
    grow = max(1.0, math.sqrt((x / rx) ** 2 + (y / ry) ** 2))     # radii too small for the chord are scaled up
    rx, ry = rx * grow, ry * grow
    below = (rx * y) ** 2 + (ry * x) ** 2
    out = math.sqrt(max(0.0, ((rx * ry) ** 2 - below) / below)) * (-1 if large == sweep else 1)
    cx, cy = out * rx * y / ry, -out * ry * x / rx
    mid = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    centre = (cos * cx - sin * cy + mid[0], sin * cx + cos * cy + mid[1])
    first = math.atan2((y - cy) / ry, (x - cx) / rx)
    span = math.atan2((-y - cy) / ry, (-x - cx) / rx) - first
    if sweep and span < 0:
        span += 2 * math.pi
    elif not sweep and span > 0:
        span -= 2 * math.pi
    count = max(1, math.ceil(abs(span) / (math.pi / 2) - 1e-9))
    step = span / count
    handle = 4 / 3 * math.tan(step / 4)

    def place(px, py):
        return (centre[0] + cos * rx * px - sin * ry * py, centre[1] + sin * rx * px + cos * ry * py)

    segments, at = [], start
    for i in range(count):
        a, b = first + i * step, first + (i + 1) * step
        to = end if i == count - 1 else place(math.cos(b), math.sin(b))
        segments.append((at, place(math.cos(a) - handle * math.sin(a), math.sin(a) + handle * math.cos(a)),
                         place(math.cos(b) + handle * math.sin(b), math.sin(b) - handle * math.cos(b)), to))
        at = to
    return segments


ARGUMENTS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


def commands(data):
    """`(letter, numbers)` for every command of path data, a repeated command each time.

    The whole text must be path data: a letter that is not a command, an argument too few and any
    other character raise. The two flags of an arc may stand without a separator.
    """
    at, end, letter, numbers, used = 0, len(data), None, [], False
    while True:
        at = SKIP.match(data, at).end()
        if at >= end:
            break
        char = data[at]
        if char.isalpha():
            if char.upper() not in ARGUMENTS or numbers or letter and ARGUMENTS[letter.upper()] and not used:
                raise ValueError(f"path data not read at {at}: {data[max(at - 20, 0):at + 20]!r}")
            if letter is None and char not in "Mm":
                raise ValueError(f"path data must begin with M: {data[:40]!r}")
            letter, used, at = char, False, at + 1
            if char in "Zz":
                yield char, []
            continue
        if letter is None or letter in "Zz":
            raise ValueError(f"a number without a command at {at}: {data[max(at - 20, 0):at + 20]!r}")
        flag = letter in "Aa" and len(numbers) in (3, 4)
        found = (FLAG if flag else NUMBER).match(data, at)
        if not found:
            raise ValueError(f"path data not read at {at}: {data[max(at - 20, 0):at + 20]!r}")
        numbers.append(float(found[0]))
        at = found.end()
        if len(numbers) == ARGUMENTS[letter.upper()]:
            yield letter, numbers
            numbers, used = [], True
            letter = {"M": "L", "m": "l"}.get(letter, letter)
    if numbers or letter and ARGUMENTS[letter.upper()] and not used:
        raise ValueError(f"path data ends inside a command: {data[-40:]!r}")


def read(data):
    """The subpaths of any path data (M L H V C S Q T A Z, absolute and relative).

    Arcs and quadratic curves come back as cubic ones. A command repeated after `M` is a line.
    """
    subpaths, segments, at, start, moved = [], [], (0.0, 0.0), (0.0, 0.0), False
    cubic = quad = None                                 # the last control point, for S and for T

    def flush(closed=False):
        nonlocal segments
        if closed and segments and max(abs(a - b) for a, b in zip(at, start)) > 1e-9:
            segments.append((at, start))
        if segments:
            subpaths.append((segments, closed))
        segments = []

    previous = None
    for letter, numbers in commands(data):
        kind = letter.upper()
        base = at if letter.islower() else (0.0, 0.0)

        def point(i):
            return (numbers[i] + base[0], numbers[i + 1] + base[1])

        if kind == "Z":
            flush(True)
            at = start
        elif kind == "M" and previous not in ("M", "m"):
            flush()
            at = start = point(0)
        elif kind in "ML":
            flush() if kind == "M" else None
            if kind == "M":
                at = start = point(0)
            else:
                segments.append((at, point(0)))
                at = point(0)
        elif kind in "HV":
            value = numbers[0] + (base[0] if kind == "H" else base[1])
            to = (value, at[1]) if kind == "H" else (at[0], value)
            segments.append((at, to))
            at = to
        elif kind == "A":
            rx, ry, tilt, large, sweep = numbers[:5]
            to = point(5)
            segments.extend(arc(at, rx, ry, tilt, bool(large), bool(sweep), to))
            at = to
        elif kind in "CS":
            first = point(0) if kind == "C" else (2 * at[0] - cubic[0], 2 * at[1] - cubic[1]) if cubic else at
            second, to = (point(2), point(4)) if kind == "C" else (point(0), point(2))
            segments.append((at, first, second, to))
            at = to
        else:
            control = point(0) if kind == "Q" else (2 * at[0] - quad[0], 2 * at[1] - quad[1]) if quad else at
            to = point(2) if kind == "Q" else point(0)
            segments.append((at, *(tuple(end + 2 * (c - end) / 3 for end, c in zip(e, control)) for e in (at, to)), to))
            at = to
        cubic = second if kind in "CS" else None
        quad = control if kind in "QT" else None
        previous = letter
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


def _twin(one, other, near):
    """True when two segments leave the same stretch of line in opposite directions: two straight lines that
    share a length of at least `near`, or one curve and the same curve run backwards."""
    if len(one) != len(other):
        return False
    if len(one) == 4:
        # the handles may differ by what rounding leaves, the ends may not
        return all(abs(a - b) <= near * (1 if n in (0, 3) else 3) for n, (p, q) in enumerate(zip(one, other[::-1])) for a, b in zip(p, q))
    (ax, ay), (bx, by) = one
    size = math.hypot(bx - ax, by - ay)
    if size <= near:
        return False
    ux, uy = (bx - ax) / size, (by - ay) / size
    if any(abs((y - ay) * ux - (x - ax) * uy) > near for x, y in other):
        return False
    start, end = ((x - ax) * ux + (y - ay) * uy for x, y in other)
    return end < start and min(size, start) - max(0.0, end) > near


def flat(segments, steps=8):
    """The corners of a polygon that follows an outline."""
    out = []
    for s in segments:
        if len(s) == 2:
            out.append(s[0])
        else:
            for i in range(steps):
                t = i / steps
                u = 1 - t
                out.append(tuple(u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d for a, b, c, d in zip(*s)))
    return out


def signed_area(segments):
    points = flat(segments, 4)
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def turned_round(segments):
    """The same outline run the other way."""
    return [s[::-1] for s in segments[::-1]]


def _windings(polygon, points):
    """The winding number of a polygon round each of the points; `polygon` is an (n, 2) array."""
    if not len(points):
        return np.zeros(0, int)
    x, y = (np.array(points, float)[:, n, None] for n in (0, 1))
    near = (polygon[:, 1].min() <= y[:, 0].max()) and (polygon[:, 1].max() >= y[:, 0].min())
    if not near:
        return np.zeros(len(points), int)
    low, high = y.min(), y.max()
    ends = np.roll(polygon, -1, axis=0)
    keep = (np.minimum(polygon[:, 1], ends[:, 1]) <= high) & (np.maximum(polygon[:, 1], ends[:, 1]) >= low)
    (ax, ay), (bx, by) = polygon[keep].T, ends[keep].T
    out = np.empty(len(points), int)
    step = max(1, 1_000_000 // max(len(ax), 1))        # in blocks: a long outline has thousands of edges and samples
    for at in range(0, len(points), step):
        u, v = x[at:at + step], y[at:at + step]
        cross = (bx - ax) * (v - ay) - (u - ax) * (by - ay)
        out[at:at + step] = ((ay <= v) & (v < by) & (cross > 0)).sum(1) - ((by <= v) & (v < ay) & (cross < 0)).sum(1)
    return out


def _winding(polygon, point):
    x, y = point
    count = 0
    (ax, ay) = polygon[-1]
    for bx, by in polygon:
        if ay <= y:
            if y < by and (bx - ax) * (y - ay) > (x - ax) * (by - ay):
                count += 1
        elif by <= y and (bx - ax) * (y - ay) < (x - ax) * (by - ay):
            count -= 1
        ax, ay = bx, by
    return count


def oriented(subpaths, near=0.02, evenodd=False):
    """The same fill with every outline running the way that lets neighbours be joined.

    A unit that was drawn or stored mirrored runs the other way round. Where it meets another, both edges
    then run in one direction: the renderer takes one half-covered pixel from the other instead of adding
    them, and the line shows. Here every filled stretch that stands by itself is made to run one way, its
    holes the other way, so shared edges are always opposite. A group is turned as a whole (an outline with
    all that lies in it as far as the next empty hole, or outlines that cross), which leaves the filled area
    exactly as it was. With `evenodd` the direction means nothing, and it simply alternates with depth.
    """
    polygons = [flat(segments, 4) for segments, _ in subpaths]
    areas = [signed_area(segments) for segments, _ in subpaths]
    boxes = [(min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)) for p in polygons]

    arrays = [None] * len(subpaths)

    def windings(j, points):
        if len(polygons[j]) <= 48:
            return [_winding(polygons[j], point) for point in points]
        if arrays[j] is None:
            arrays[j] = np.array(polygons[j], float)
        return _windings(arrays[j], points)

    def samples(i):
        """Points just inside outline i, spread along its whole length."""
        polygon, out = polygons[i], []
        sign = 1 if areas[i] > 0 else -1
        edges = list(zip(polygon, polygon[1:] + polygon[:1]))
        every = sum(math.dist(a, b) for a, b in edges) / 24 or 1
        for (ax, ay), (bx, by) in edges:
            size = math.hypot(bx - ax, by - ay)
            if size < 4 * near:
                continue
            count = max(1, round(size / every))
            for k in range(count):
                t = (k + 0.5) / count
                out.append([(ax + (bx - ax) * t - sign * (by - ay) / size * d, ay + (by - ay) * t + sign * (bx - ax) / size * d)
                            for d in (4 * near, -4 * near, 1.2 * near, -1.2 * near)])       # an outline that crosses itself turns both ways
        hit = windings(i, [point for four in out for point in four])
        picked = (next((point for k, point in enumerate(four) if hit[4 * n + k]), None) for n, four in enumerate(out))
        return [point for point in picked if point is not None]

    cell = max((max(b[2] - b[0], b[3] - b[1]) for b in boxes), default=1) / 24 or 1
    grid = {}

    def cells(box):
        for x in range(int(box[0] // cell), int(box[2] // cell) + 1):
            for y in range(int(box[1] // cell), int(box[3] // cell) + 1):
                yield x, y

    edges = [None] * len(subpaths)

    def cross(i, j):
        """True when an edge of one goes clearly through an edge of the other."""
        low = [max(boxes[i][n], boxes[j][n]) for n in (0, 1)]
        high = [min(boxes[i][n + 2], boxes[j][n + 2]) for n in (0, 1)]
        if high[0] - low[0] <= near or high[1] - low[1] <= near:
            return False                                # their boxes only touch
        found = []
        for k in (i, j):
            if edges[k] is None:
                one = np.array(polygons[k], float)
                edges[k] = one, np.roll(one, -1, axis=0)
            a, b = edges[k]
            keep = (np.maximum(a, b) >= np.subtract(low, near)).all(1) & (np.minimum(a, b) <= np.add(high, near)).all(1)
            found.append((a[keep], b[keep]))
        (a, b), (c, d) = found

        def off(a, b, c):                               # how far points c lie from the lines a-b
            along = b - a
            size = np.hypot(along[..., 0], along[..., 1])
            to = c - a
            return (along[..., 0] * to[..., 1] - along[..., 1] * to[..., 0]) / np.where(size == 0, 1, size)

        c, d = c[None], d[None]
        step = max(1, 200_000 // max(c.shape[1], 1))     # a few hundred thousand pairs at a time: an opening has millions
        for at in range(0, len(a), step):
            one, two = a[at:at + step, None], b[at:at + step, None]
            e, f, g, h = off(one, two, c), off(one, two, d), off(c, d, one), off(c, d, two)
            if ((np.minimum(e, f) < -near) & (np.maximum(e, f) > near) & (np.minimum(g, h) < -near) & (np.maximum(g, h) > near)).any():
                return True
        return False

    group = list(range(len(subpaths)))                  # outlines that have to be turned together

    def find(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    order = sorted(range(len(subpaths)), key=lambda i: -abs(areas[i]))       # the larger ones first
    depth = [0] * len(subpaths)
    for i in order:
        box = boxes[i]
        points = samples(i)
        containers, crossing = [], []
        near_by = {j for key in cells(box) for j in grid.get(key, ())}
        for j in near_by:
            other = boxes[j]
            if other[0] > box[2] or other[2] < box[0] or other[1] > box[3] or other[3] < box[1]:
                continue
            found = sum(1 for w in windings(j, points) if w)
            if points and found == len(points):
                containers.append(j)
            elif found or cross(i, j):
                crossing.append(j)
        depth[i] = len(containers)
        # inside a filled stretch it belongs to what is round it; in a hole it stands by itself
        if containers and sum(windings(j, points[:1])[0] for j in containers):
            crossing += containers
        else:
            crossing += [j for j in containers if cross(i, j)]
        for j in crossing:
            group[find(i)] = find(j)
        for key in cells(box):
            grid.setdefault(key, []).append(i)

    turn = {}
    for i in order:                                     # each group by its largest outline
        turn.setdefault(find(i), areas[i] < 0)
    flips = [turn[find(i)] for i in range(len(subpaths))]
    if evenodd:
        flips = [(areas[i] < 0) != (depth[i] % 2 == 1) for i in range(len(subpaths))]
    return [(turned_round(segments), closed) if back else (segments, closed) for (segments, closed), back in zip(subpaths, flips)]


def _clashing(subpaths, near):
    """True when two edges lie on each other, run the same way, and the filled ground on their two sides winds
    in opposite directions: only then does a direction have to change."""
    cell, grid = max(near, 1.0) * 16, {}
    polygons = [flat(segments, 4) for segments, _ in subpaths]
    boxes = np.array([(min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)) for p in polygons], float)
    arrays = [None] * len(polygons)

    def winding(x, y):
        total = 0
        for n in np.flatnonzero((boxes[:, 0] <= x) & (x <= boxes[:, 2]) & (boxes[:, 1] <= y) & (y <= boxes[:, 3])):
            if len(polygons[n]) <= 48:
                total += _winding(polygons[n], (x, y))
            else:
                if arrays[n] is None:
                    arrays[n] = np.array(polygons[n], float)
                total += int(_windings(arrays[n], [(x, y)])[0])
        return total

    for segments, _ in subpaths:
        for one in segments:
            xs, ys = zip(*one)
            keys = [(x, y) for x in range(int((min(xs) - near) // cell), int((max(xs) + near) // cell) + 1)
                    for y in range(int((min(ys) - near) // cell), int((max(ys) + near) // cell) + 1)]
            for other in {other for key in keys for other in grid.get(key, ())}:
                if not _twin(one, other[::-1], near):
                    continue
                (ax, ay), (bx, by) = one[0], one[-1]
                size = math.hypot(bx - ax, by - ay) or 1        # a curve may end where it starts
                ux, uy = (bx - ax) / size, (by - ay) / size
                low, high = sorted((x - ax) * ux + (y - ay) * uy for x, y in (other[0], other[-1]))
                middle = (max(0.0, low) + min(size, high)) / 2
                x, y = ax + ux * middle, ay + uy * middle
                if len(one) == 4:                       # a curve: its own middle, and across it
                    x, y = ((a + 3 * b + 3 * c + d) / 8 for a, b, c, d in zip(*one))
                    ux, uy = one[2][0] + one[3][0] - one[0][0] - one[1][0], one[2][1] + one[3][1] - one[0][1] - one[1][1]
                    ux, uy = (v / (math.hypot(ux, uy) or 1) for v in (ux, uy))
                if winding(x - uy * 2.5 * near, y + ux * 2.5 * near) * winding(x + uy * 2.5 * near, y - ux * 2.5 * near) < 0:
                    return True
            for key in keys:
                grid.setdefault(key, []).append(one)
    return False


def _straight(segment, near):
    """A curve that is a straight line: its handles lie on the chord, between its ends."""
    (ax, ay), (bx, by) = segment[0], segment[-1]
    dx, dy = bx - ax, by - ay
    size = math.hypot(dx, dy)
    if size <= near:
        return False
    return all(abs((px - ax) * dy - (py - ay) * dx) <= near * size and -near * size <= (px - ax) * dx + (py - ay) * dy <= (size + near) * size
               for px, py in segment[1:-1])


def welded(subpaths, near=0.02, evenodd=False):
    """`_welded` until nothing is left to join: a join can make two outlines one, which may turn again.

    A curve that is a straight line counts as that line, so a joint of one is found when its two edges
    have different lengths. With no joint at all, the subpaths come back as they are."""
    current = [([(s[0], s[-1]) if len(s) == 4 and _straight(s, near) else s for s in segments], closed)
               for segments, closed in subpaths]
    total = 0
    while True:
        current, joints = _welded(current, near, evenodd)
        total += joints
        if not joints:
            return (current if total else subpaths), total


def _welded(subpaths, near, evenodd):
    """`(subpaths, joints)`: the outlines of one fill with every shared edge taken out.

    Two pieces that meet in an edge are two outlines whose edges lie on each other, and a renderer leaves a
    thin light line there. At each such joint the two edges are taken out and their ends connected, so the
    two outlines become one (or one outline becomes an outer and an inner loop). Where one edge is longer,
    the connections are what is left of it. The winding number of every point stays what it was, and no
    point moves. `joints` counts the joints; with none, the subpaths come back as they are.
    """
    segments, after = [], []                            # every segment, and the one that follows it
    closed_up = [(one, closed) for one, closed in subpaths if one]
    if _clashing(closed_up, near):
        closed_up = oriented(closed_up, near, evenodd)
    for one, _ in closed_up:                            # a fill closes every outline
        loop = list(one)
        if math.dist(loop[-1][-1], loop[0][0]) > 1e-9:
            loop.append((loop[-1][-1], loop[0][0]))
        first = len(segments)
        segments += loop
        after += [*range(first + 1, first + len(loop)), first]
    before = [0] * len(segments)
    for i, j in enumerate(after):
        before[j] = i
    alive = [True] * len(segments)

    cell = max(near, 1.0) * 16
    grid = {}

    def cells(i):
        xs, ys = zip(*segments[i])
        for x in range(int((min(xs) - near) // cell), int((max(xs) + near) // cell) + 1):
            for y in range(int((min(ys) - near) // cell), int((max(ys) + near) // cell) + 1):
                yield x, y

    def add(i):
        for key in cells(i):
            grid.setdefault(key, []).append(i)

    for i in range(len(segments)):
        add(i)

    touched, joints, waiting = set(), 0, list(range(len(segments)))[::-1]
    while waiting:
        a = waiting.pop()
        if not alive[a]:
            continue
        b = next((j for key in cells(a) for j in grid.get(key, ()) if j != a and alive[j] and _twin(segments[a], segments[j], near)), None)
        if b is None:
            continue
        joints += 1
        c, d = len(segments), len(segments) + 1         # a's start to b's end, b's start to a's end
        segments += [(segments[a][0], segments[b][-1]), (segments[b][0], segments[a][-1])]
        new = {a: c, b: d}
        follow = [new.get(after[b], after[b]), new.get(after[a], after[a])]
        lead = [(before[a], c), (before[b], d)]
        after += follow
        before += [0, 0]
        alive += [True, True]
        alive[a] = alive[b] = False
        for i, j in lead:
            if alive[i]:
                after[i] = j
        for i in (c, d):
            before[after[i]] = i
        for i, j in lead:
            if alive[i]:
                before[j] = i
        for i in (c, d):
            if math.dist(*segments[i]) <= near:         # nothing is left of the edge here
                alive[i] = False
                if after[i] != i:
                    after[before[i]] = after[i]
                    before[after[i]] = before[i]
                    touched.add(after[i])
            else:
                add(i)
                touched.add(i)
                waiting.append(i)
    if not joints:
        return subpaths, 0

    out, seen = [], set()
    for start in range(len(segments)):
        if not alive[start] or start in seen:
            continue
        loop, i = [], start
        while i not in seen:
            seen.add(i)
            loop.append(i)
            i = after[i]
        changed = not touched.isdisjoint(loop)
        kept = [segments[i] for i in loop]
        if changed:
            kept = _straight_on(kept, near)
            if all(len(s) == 2 for s in kept) and len(kept) < 3:
                continue                                # there and back: no area
        out.append((kept, True))
    return out, joints


def _straight_on(loop, near):
    """A closed outline with straight lines that go on in one direction made into one, its start included."""
    def goes_on(one, two):
        if len(one) != 2 or len(two) != 2:
            return False
        (ax, ay), (cx, cy) = one[0], two[1]
        bx, by = one[1]
        size = math.hypot(cx - ax, cy - ay)
        return size > near and abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / size < 0.004 \
            and (bx - ax) * (cx - bx) + (by - ay) * (cy - by) >= 0

    out = []
    for segment in loop:
        if out and goes_on(out[-1], segment):
            out[-1] = (out[-1][0], segment[1])
        else:
            out.append(segment)
    while len(out) > 2 and goes_on(out[-1], out[0]):
        out[0] = (out.pop()[0], out[0][1])
    return out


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


def _pointed(one, end, other, far, half=0.45):
    """Two lines that meet in a point sharper than 53 degrees. Joined, the pen would draw a long mitre
    past the point, which the slices (two round ends) do not have."""
    def away(line, at):
        points = line[0] if at == 0 else line[-1][::-1]
        x0, y0 = points[0]
        for x, y in points[1:]:
            size = ((x - x0) ** 2 + (y - y0) ** 2) ** 0.5
            if size > 1e-3:
                return (x - x0) / size, (y - y0) / size
        return 0.0, 0.0

    a, b = away(one, end), away(other, far)
    return 0.125 < max(0.0, (1 - a[0] * b[0] - a[1] * b[1]) / 2) ** 0.5 < half


ONE_OUTLINE = False    # the job's `one_outline`: units of one paint that meet are drawn as one outline
POINTED = False        # the job's `pointed`: two lines that meet in a sharp point stay two lines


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
    if POINTED:
        links = {k: v for k, v in links.items() if not _pointed(lines[k[0]], k[1], lines[v[0]], v[1])}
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
