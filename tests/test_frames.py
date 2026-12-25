"""Page frames: the drawings, the border around a page at any size, and the committed files."""
import json
import math

import pytest

from qa import ROOT, style_id
from qa.frame import border, build, path, pieces

CATALOG = {asset["id"]: asset for asset in json.loads((ROOT / "catalog.json").read_text())["assets"]}
JOBS = {job["mushaf"]: job for job in build.jobs()}
DRAWINGS = {mushaf: build.load(job) for mushaf, job in JOBS.items()}
SIZES = [(300, 420), (420, 300), (393, 852), (1024, 1366), (1920, 1080), (2560, 1080), (1000, 1000)]
frames = pytest.mark.parametrize("mushaf", JOBS)


def folder(mushaf):
    return build.FRAMES / style_id("scan", mushaf)


@frames
def test_reading_and_writing_a_piece_changes_nothing(mushaf):
    for file in (folder(mushaf) / "slices").glob("*.svg"):
        layers = pieces.read(file.read_text())
        again = pieces.read(pieces.root_svg({}, {}, ["<defs>", *pieces.layers_svg(layers, "x", numbered=True)[0], "</defs>",
                                                     *pieces.layers_svg(layers, "x", numbered=True)[1]]))
        assert again == layers, file.name


@frames
def test_the_committed_files_are_built_from_the_drawing(mushaf):
    """`color.svg`, `line.svg` and `mono.svg` are never edited: an edit belongs in slices/."""
    job, drawing = JOBS[mushaf], DRAWINGS[mushaf]
    layers = border.printed(drawing).layers()
    line, mono = (build.ink_first(build.recolored(layers, job["solid"][name], "currentColor")) for name in ("line", "mono"))
    for variant, stack in (("color", layers), ("line", line), ("mono", mono)):
        text = (folder(mushaf) / f"{variant}.svg").read_text()
        for layer in stack[:3] + stack[-3:]:
            assert path.write(layer.paths) in text, f"{variant}.svg is not up to date: run `qa build --type page-frames`"


@frames
def test_pieces_meet_exactly(mushaf):
    """Where two pieces meet, each pen line of one goes on in the other: same depth, same width."""
    drawing = DRAWINGS[mushaf]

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
    assert max(gaps) < 0.032 * short, f"blank strip of {max(gaps) / short:.1%} of the short side"
    assert gaps[0] == pytest.approx(gaps[2]) and gaps[1] == pytest.approx(gaps[3])
    # Every piece is turned, mirrored and moved, and nothing else.
    for name, (a, b, c, d, *_) in frame.placed():
        if name != border.BAR:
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
    drawing = DRAWINGS["hafs-madinah-kabir"]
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
    """Four borders were printed twice in other colours. An edit to one has to reach the other."""
    outline = lambda drawing: {name: sorted((layer.kind, layer.width, path.write(layer.paths)) for layer in layers if layer.kind == "stroke")
                               for name, layers in drawing.pieces.items()}
    for one, other in (("douri", "hafs-adi"), ("douri", "sousi"), ("qalon", "warsh")):
        assert outline(DRAWINGS[one]) == outline(DRAWINGS[other]), f"{one} and {other}"


@frames
def test_the_catalog_tells_how_to_build_the_border(mushaf):
    slices, drawing = CATALOG[f"page-frames/{style_id('scan', mushaf)}"]["slices"], DRAWINGS[mushaf]
    assert set(slices["files"]) == set(drawing.pieces)
    assert slices["inset"] == pytest.approx(drawing.inset, abs=0.01)
    assert slices["outset"] == pytest.approx(drawing.outset([border.EDGE]), abs=0.01)
    assert ("plaque" in slices) == bool(drawing.plaque)
