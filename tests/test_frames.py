"""Page frames: the drawings, and the border around a page at any size."""
import json
import dataclasses
import math

import pytest

from qa import ROOT, style_id
from qa.frame import border, build, path, pieces

CATALOG = {asset["id"]: asset for asset in json.loads((ROOT / "catalog.json").read_text())["assets"]}
JOBS = {build.key(job): job for job in build.jobs("page-frame")}       # every form, not one a book
DRAWINGS = {mushaf: build.load(job) for mushaf, job in JOBS.items()}
SIZES = [(300, 420), (420, 300), (393, 852), (1024, 1366), (1920, 1080), (2560, 1080), (1000, 1000)]
frames = pytest.mark.parametrize("mushaf", JOBS)


def misfits(drawing):
    """The units of a `run` that do not begin at 0 or end at their step. Fills are exact; a pen line that
    ends on the join reaches half its width past it."""
    def span(layers):
        edges = []
        for layer in layers:
            x0, _, x1, _ = path.bounds(layer.paths)
            half = layer.width / 2 if layer.kind == "stroke" else 0
            edges.append((x0 + half, x1 - half, x0, x1, half))
        return edges
    def off(name, at_left, at_right):
        layers = span(drawing.pieces[name])
        left, right = min(e[2] for e in layers), max(e[3] for e in layers)
        half = max(e[4] for e in layers)
        return not (-half - 0.3 < left - at_left < 0.3 and -0.3 < right - at_right < half + 0.3)
    bad = [name for name, step in drawing.run["steps"].items() if off(name, 0, step)]
    corner = max(e[3] for e in span(drawing.pieces["corner"]))
    half = max(e[4] for e in span(drawing.pieces["corner"]))
    if not -0.3 < corner - drawing.axis < half + 0.3:
        bad.append("corner")
    return bad


def test_a_gap_or_a_step_between_the_units_is_found():
    """Planted faults: one unit pulled short of its step (a gap), one moved by half a line (a step)."""
    drawing = next((d for d in DRAWINGS.values() if d.run and any(layer.kind == "stroke" for layer in d.pieces["corner"])), None)
    if drawing is None:
        pytest.skip("no drawing with a run and pen lines")
    name, step = next(iter(drawing.run["steps"].items()))
    pen = max(layer.width for layer in drawing.pieces[name])
    for scale, move in (((step - pen) / step, 0.0), (1.0, pen / 2 + 0.4)):
        moved = [pieces.Layer(l.order, l.part, l.kind, l.color, path.mapped(l.paths, (scale, 0, 0, 1, move, 0)), l.width) for l in drawing.pieces[name]]
        planted = dataclasses.replace(drawing, pieces={**drawing.pieces, name: moved})
        assert name in misfits(planted), (scale, move)


def ink_at(drawing, piece, x):
    """The ink of the outlines along the cut line at `x`: (from, width) of each interval, from the outer line inwards."""
    found = []
    for layer in drawing.pieces[piece]:
        if layer.part != "line" or layer.kind == "stroke":
            continue
        for segments, _ in layer.paths:
            points = []
            for segment in segments:
                for k in range(65):
                    p = list(segment)
                    while len(p) > 1:
                        p = [((1 - k / 64) * a[0] + k / 64 * b[0], (1 - k / 64) * a[1] + k / 64 * b[1]) for a, b in zip(p, p[1:])]
                    points.append(p[0])
            found += [y0 + (x - x0) / (x1 - x0) * (y1 - y0)
                      for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]) if (x0 <= x) != (x1 <= x)]
    found.sort()
    return [(a, b - a) for a, b in zip(found[::2], found[1::2])]


def ink_misfits(drawing):
    """Joint and edge at the cut: the same intervals of ink, each at the same place and as wide, within 0.1 unit."""
    def at_cut(piece, side):                    # carried on to the cut itself from two places beside it: a line may slope
        near, far = (ink_at(drawing, piece, drawing.cut + side * d) for d in (0.02, 0.05))
        return [(a + (a - b) * 2 / 3, v + (v - w) * 2 / 3) for (a, v), (b, w) in zip(near, far)] if len(near) == len(far) else []
    joint, edge = at_cut("joint", -1), at_cut("edge", 1)
    same = len(joint) == len(edge) and all(abs(a - b) <= 0.1 and abs(v - w) <= 0.1 for (a, v), (b, w) in zip(joint, edge))
    return [] if joint and same else [(joint, edge)]


OUTLINED = [mushaf for mushaf, d in DRAWINGS.items()
            if not d.run and "edge" in d.pieces and not any(layer.kind == "stroke" for layer in d.pieces["edge"])]


@pytest.mark.parametrize("mushaf", OUTLINED)
def test_a_shifted_edge_of_outlines_is_found(mushaf):
    """Planted fault: the edge of an outline frame moved down by half a unit no longer meets its joint."""
    drawing = DRAWINGS[mushaf]
    moved = [pieces.Layer(l.order, l.part, l.kind, l.color, path.mapped(l.paths, (1, 0, 0, 1, 0, 0.5)), l.width)
             for l in drawing.pieces["edge"]]
    assert ink_misfits(dataclasses.replace(drawing, pieces={**drawing.pieces, "edge": moved}))


@frames
def test_pieces_meet_exactly(mushaf):
    """Where two pieces meet, each pen line of one goes on in the other: same depth, same width."""
    drawing = DRAWINGS[mushaf]
    if drawing.run:                             # every unit fills its own length; a pen line may reach half a pen past it
        assert not misfits(drawing), misfits(drawing)
        return

    def ends(name, at):
        found = []
        for layer in drawing.pieces[name]:
            if layer.kind == "stroke":
                for segments, closed in layer.paths:
                    if not closed:
                        found += [(layer.width, round(y, 1)) for x, y in (segments[0][0], segments[-1][-1]) if abs(x - at) < 0.12]
        return sorted(found)

    cut = drawing.cut
    middle = drawing.repeat / 2
    if not any(layer.kind == "stroke" for layer in drawing.pieces["edge"]):
        assert not ink_misfits(drawing), ink_misfits(drawing)   # outlines: the ink at the cut
        return
    joint, edge = ends("joint", cut), ends("edge", cut)
    assert joint and len(joint) == len(edge)
    for (width, depth), (other_width, other_depth) in zip(joint, edge):
        assert width == other_width and abs(depth - other_depth) <= 0.11
    assert ends("edge", middle) or ends("edge", drawing.repeat - cut)      # a half edge, or a whole one


@frames
@pytest.mark.parametrize("size", SIZES, ids=str)
def test_a_border_fills_its_box_without_stretching(mushaf, size):
    width, height = size
    drawing = DRAWINGS[mushaf]
    frame, scale, x, y = border.fit(drawing, width, height)
    left, top, w, h = (v * scale for v in frame.box)
    gaps = (x + left, y + top, width - (x + left + w), height - (y + top + h))
    short = min(size)
    assert min(gaps) > -1e-6 * short, "the border stands out over its box"
    assert min(gaps) < 1e-6 * short, "the border could be larger"
    # a run has only the units of the print to grow by, coarser than a repeating tile
    # A print with one long side and no shorter one leaves a little more over at a few sizes.
    limit = 0.045 if drawing.run else 0.032 if drawing.repeat_short or drawing.repeat < 409.1 else 0.035
    assert max(gaps) < limit * short, f"blank strip of {max(gaps) / short:.1%} of the short side"
    assert gaps[0] == pytest.approx(gaps[2]) and gaps[1] == pytest.approx(gaps[3])
    # Every piece is turned, mirrored and moved, and nothing else.
    for name, (a, b, c, d, *_) in frame.placed():
        if name not in (border.BAR, border.RAIL):      # a run of straight lines takes up a length
            assert abs(abs(a * d - b * c) - 1) < 1e-9 and a * c + b * d == 0


@frames
def test_the_band_keeps_the_weight_of_the_print(mushaf):
    drawing = DRAWINGS[mushaf]
    printed = border.printed(drawing).box[2]
    for width, height in SIZES:
        _, scale, _, _ = border.fit(drawing, width, height)
        assert abs(math.log(scale * printed / min(width, height))) < 0.27, f"{width}x{height}"


@pytest.mark.parametrize("counts", [(0, 1), (1, 0), (2, 0), (1, 1), (2, 1)])
@pytest.mark.parametrize("size", SIZES, ids=str)
def test_every_label_place_is_optional(size, counts):
    drawing = DRAWINGS["hafs-kfgqpc-1440-large"]
    frame, scale, _, _ = border.fit(drawing, *size, plaques=counts)
    assert [side for side, *_ in frame.plaques()] == ["top"] * counts[0] + ["bottom"] * counts[1]
    for side, x, y, w, h in frame.plaques():
        assert w > (2 if side == "top" else 1) * h, "a name needs a long place, a number a square one"
        assert 0 < x and x + w < frame.width
    for row in (frame.top, frame.bottom):
        assert row == row[::-1], "a row with plaques is the same from both sides"
        for link in row:
            if isinstance(link, tuple):
                assert link[1] >= drawing.plaque["least"]


def test_shared_drawings_are_the_same_drawing():
    """Some borders were printed twice in other colours. An edit to one has to reach the other."""
    # al-Susi was once the same drawing as al-Duri; it is now fitted to its own print, which has its own spacing.
    outline = lambda drawing: {name: sorted((layer.kind, layer.width, path.write(layer.paths)) for layer in layers if layer.kind == "stroke")
                               for name, layers in drawing.pieces.items()}
    for one, other in (("qalun-kfgqpc-1441", "warsh-kfgqpc-1440"),):
        assert outline(DRAWINGS[one]) == outline(DRAWINGS[other]), f"{one} and {other}"


@frames
def test_the_catalog_tells_how_to_build_the_border(mushaf):
    slices, drawing = CATALOG[f"page-frames/{style_id('scan', mushaf)}"]["slices"], DRAWINGS[mushaf]
    assert set(slices["files"]) == set(drawing.pieces)
    assert slices["inset"] == pytest.approx(drawing.inset, abs=0.01)
    assert slices["outset"] == pytest.approx(drawing.outset([] if drawing.run else [border.EDGE]), abs=0.01)
    assert ("plaque" in slices) == bool(drawing.plaque)
