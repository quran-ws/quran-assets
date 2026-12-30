"""A page frame that is a run: its pieces must meet. At every cut the ink on one side of it and on the other are
the same, up to 0.3 of the drawn line; a step, a shifted half of a flower or a rule that changes its width fails."""
import pytest

from qa.frame import border, build

LINE = 6.0          # the drawn line, in drawing units
STEP = 0.3 * LINE
NEAR = 0.3          # how far from the cut a piece is looked at

DRAWINGS = {job["mushaf"]: build.load(job) for job in build.jobs("page-frame") if "run" in job["drawing"]}


def ink(layers, at, along=0):
    """The stretches of ink on the straight line `x = at` (`along=1`: `y = at`), nonzero filling, all layers together."""
    spans = []
    for layer in layers:
        crossings = []
        for segments, _ in layer.paths:
            points = []
            for segment in segments:
                p = [(x, y) if along == 0 else (y, x) for x, y in segment]
                for i in range(17):
                    t = i / 16
                    if len(p) == 2:
                        points.append(tuple(p[0][k] + t * (p[1][k] - p[0][k]) for k in (0, 1)))
                    else:
                        points.append(tuple((1 - t) ** 3 * p[0][k] + 3 * t * (1 - t) ** 2 * p[1][k]
                                            + 3 * t * t * (1 - t) * p[2][k] + t ** 3 * p[3][k] for k in (0, 1)))
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (x0 <= at) != (x1 <= at):
                    crossings.append((y0 + (at - x0) / (x1 - x0) * (y1 - y0), 1 if x1 > x0 else -1))
        winding = 0
        for y, turn in sorted(crossings):
            if winding == 0:
                start = y
            winding += turn
            if winding == 0:
                spans.append((start, y))
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 0.05:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def unlike(one, other, depth):
    """The stretches, down to `depth`, where exactly one of two cuts has ink."""
    edges = sorted({0.0, depth, *(v for span in one + other for v in span if 0 < v < depth)})
    inside = lambda spans, y: any(a <= y <= b for a, b in spans)
    return [(round(a, 1), round(b, 1)) for a, b in zip(edges, edges[1:])
            if b - a > STEP and inside(one, (a + b) / 2) != inside(other, (a + b) / 2)]


def joins(drawing):
    """Every pair of cuts that meet, on the printed page and on a border half as large again."""
    printed = border.printed(drawing)
    longer, *_ = border.fit(drawing, printed.width * 1.5, printed.height * 1.5, 1.0)
    steps = drawing.run["steps"]
    found = set()
    for frame in (printed, longer):
        for side in ("top", "bottom", "side"):
            row = getattr(frame, side)
            turned = [2 * i + 1 > len(row) for i in range(len(row))]
            found.add((("corner", "side" if side == "side" else "top"), (row[0], "start")))
            for i in range(len(row) // 2 + 1):
                left = (row[i], "start" if turned[i] else "end")
                right = (row[i + 1], "end" if turned[i + 1] else "start") if i + 1 < len(row) else None
                if right:
                    found.add((left, right))
    return sorted(found), steps


def cut(drawing, steps, piece, end):
    """The ink at one cut, with the straight lines that the frame draws under every side."""
    if piece == "corner":
        along = 1 if end == "side" else 0
        spans = ink(drawing.pieces[piece], (drawing.run["axis_side"] if along else drawing.axis) - NEAR, along)
    else:
        spans = ink(drawing.pieces[piece], NEAR if end == "start" else steps[piece] - NEAR)
    out = []
    for low, high in sorted(spans + ink(drawing.pieces["rail"], 5.0)):
        if out and low <= out[-1][1] + 0.05:
            out[-1][1] = max(out[-1][1], high)
        else:
            out.append([low, high])
    return out


@pytest.mark.parametrize("mushaf", DRAWINGS)
def test_the_pieces_of_a_run_meet(mushaf):
    drawing = DRAWINGS[mushaf]
    pairs, steps = joins(drawing)
    faults = {}
    for one, other in pairs:
        found = unlike(cut(drawing, steps, *one), cut(drawing, steps, *other), drawing.inset)
        if found:
            faults[f"{one[0]} {one[1]} | {other[0]} {other[1]}"] = found
    assert not faults, faults


@pytest.mark.parametrize("mushaf", DRAWINGS)
def test_a_step_at_a_cut_is_found(mushaf):
    drawing = DRAWINGS[mushaf]
    pairs, steps = joins(drawing)
    one, other = pairs[-1]
    spans = cut(drawing, steps, *one)
    assert unlike(spans, [[a + 3, b + 3] for a, b in spans], drawing.inset)
