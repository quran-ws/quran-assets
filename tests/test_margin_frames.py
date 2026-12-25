"""Margin frames: the pieces, and the frame around the words of a mark."""
import json

import pytest

from qa import ROOT, style_id
from qa.frame import build, path, strip

CATALOG = json.loads((ROOT / "catalog.json").read_text())
ASSETS = {asset["id"]: asset for asset in CATALOG["assets"]}
JOBS = {job["mushaf"]: job for job in build.jobs("margin-frame")}
FRAMES = {mushaf: build.load_margin_frame(job) for mushaf, job in JOBS.items()}
frames = pytest.mark.parametrize("mushaf", JOBS)


def marks(mushaf):
    """`(words, medallion)`: every mark that goes with a frame, and the plain medallion of its print."""
    sets = CATALOG["label_layouts"][JOBS[mushaf]["label_layout"]]["sets"]
    read = lambda name: json.loads((ROOT / "assets" / name / "labels.json").read_text())["labels"]
    medallions = {label["id"]: label for name in sets["margin-medallions"] for label in read(name)}
    return [(label, medallions[label["medallion"]]) for name in sets["margin-marks"] for label in read(name)]


def test_every_page_frame_has_a_margin_frame():
    of = lambda kind: {asset["style"] for asset in CATALOG["assets"] if asset["type"] == kind}
    assert of("margin-frames") == of("page-frames")


@frames
def test_pieces_meet_exactly(mushaf):
    """At both ends of the bar every line of one piece goes on in the other: same place, same width."""
    frame = FRAMES[mushaf]

    def ends(name, at):
        return sorted((layer.width, round(x, 2)) for layer in frame.pieces[name] if layer.kind == "stroke"
                      for segments, closed in layer.paths if not closed
                      for x, y in (segments[0][0], segments[-1][-1]) if abs(y - at) < 0.006)

    lines = ends("bar", 0.0)
    assert lines and lines == ends("bar", strip.BAR_LENGTH)
    assert lines == ends("cap", frame.end) == ends("foot", 0.0)
    assert lines == sorted((width, -x) for width, x in lines), "a second cap needs both sides alike"


@frames
def test_the_bar_is_straight(mushaf):
    """Only straight lines along the axis may be stretched."""
    for layer in FRAMES[mushaf].pieces["bar"]:
        for segments, _ in layer.paths:
            for segment in segments:
                (x0, y0), (x1, y1) = segment
                assert min(abs(x0 - x1), abs(y0 - y1)) < 1e-9


@frames
@pytest.mark.parametrize("ends", [1, 2])
def test_a_frame_grows_with_its_words(mushaf, ends):
    frame = FRAMES[mushaf]
    before = 0.0
    for words in ((1, 1), (20, 10), (20, 40), (20, 200), (60, 200)):
        scale, length = strip.fit(frame, ends, width=30, words=words)
        x, y, w, h = frame.place(length, ends)
        assert scale * w >= words[0] - 1e-9 and scale * h >= words[1] - 1e-9
        assert scale * frame.width >= 30 - 1e-9 and length >= frame.shortest(ends) - 1e-9 and scale * length >= before - 1e-9
        assert x == pytest.approx(-w / 2) and (ends == 1 or y == pytest.approx(length - y - h)), "two ends keep the words in the middle"
        before = scale * length


@frames
def test_the_marks_of_its_print_fit(mushaf):
    """At the width of the plain medallion, no mark needs a wider frame than the print has."""
    frame = FRAMES[mushaf]
    for label, medallion in marks(mushaf):
        width, height = medallion["view_box"]
        ends = 2 if medallion["symmetry"] == "4" else 1
        scale, length = strip.fit(frame, ends, width, height, label["view_box"])
        assert scale == pytest.approx(width / frame.width), f"{label['id']}: too wide"
        assert scale * length < 2.1 * height, f"{label['id']}: much longer than the print's"


def test_shared_drawings_are_the_same_drawing():
    """Two frames were printed twice in other colours. An edit to one has to reach the other."""
    outline = lambda frame: {name: [(layer.order, layer.kind, layer.width, path.write(layer.paths)) for layer in layers]
                             for name, layers in frame.pieces.items()}
    for one, other in (("hafs-adi", "douri"), ("qalon", "warsh")):
        assert outline(FRAMES[one]) == outline(FRAMES[other]), f"{one} and {other}"


@frames
def test_the_catalog_tells_how_to_build_the_frame(mushaf):
    slices, frame = ASSETS[f"margin-frames/{style_id('scan', mushaf)}"]["slices"], FRAMES[mushaf]
    assert set(slices["files"]) == set(frame.pieces)
    assert (slices["cap"], slices["foot"], slices["text"]) == (frame.end, frame.foot, frame.text)
    assert slices["width"] == pytest.approx(frame.width, abs=0.01)
