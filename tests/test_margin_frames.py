"""Margin frames: the pieces, and the frame around the words of a mark."""
import json

import pytest

from qa import ROOT, style_id
from qa.frame import build, path, strip

CATALOG = json.loads((ROOT / "catalog.json").read_text())
ASSETS = {asset["id"]: asset for asset in CATALOG["assets"]}
JOBS = {build.key(job): job for job in build.jobs("margin-frame")}
FRAMES = {mushaf: build.load_margin_frame(job) for mushaf, job in JOBS.items()}
frames = pytest.mark.parametrize("mushaf", JOBS)


def marks(mushaf):
    """`(words, medallion)`: every mark that goes with a frame, and the plain medallion of its print."""
    sets = CATALOG["label_layouts"][JOBS[mushaf]["label_layout"]]["sets"]
    read = lambda name: json.loads((ROOT / "assets" / name / "labels.json").read_text())["labels"]
    medallions = {label["id"]: label for name in sets["margin-medallions"] for label in read(name)}
    return [(label, medallions[label["medallion"]]) for name in sets["margin-marks"] for label in read(name)]


def test_every_page_frame_has_a_margin_frame():
    """A margin frame may come alone only when its `meta.json` says why (`no_page_frame`)."""
    of = lambda kind: {asset["style"] for asset in CATALOG["assets"] if asset["type"] == kind}
    waits = set()
    for asset in CATALOG["assets"]:
        if asset["type"] == "margin-frames":
            meta = json.loads((ROOT / "assets" / "margin-frames" / asset["style"] / "meta.json").read_text())
            if "no_page_frame" in meta:
                assert len(meta["no_page_frame"].split()) > 3, f"{asset['style']}: give the reason"
                waits.add(asset["style"])
    assert not waits & of("page-frames"), "the page frame is here now: take `no_page_frame` out"
    assert of("margin-frames") - waits == of("page-frames")


@frames
def test_pieces_meet_exactly(mushaf):
    """At both ends of the bar every line of one piece goes on in the other: same place, same width."""
    frame = FRAMES[mushaf]

    def ends(name, at):
        return sorted((layer.width, round(x, 2)) for layer in frame.pieces[name] if layer.kind == "stroke"
                      for segments, closed in layer.paths if not closed
                      for x, y in (segments[0][0], segments[-1][-1]) if abs(y - at) < 0.006)

    if not any(layer.kind == "stroke" for layer in frame.pieces["bar"]):
        return                                          # filled shapes: tests/test_margin_filled.py
    lines = ends("bar", 0.0)
    assert lines and lines == ends("bar", strip.BAR_LENGTH)
    assert lines == ends("cap", frame.end) == ends("foot", 0.0)
    assert lines == sorted((width, -x) for width, x in lines), "a second cap needs both sides alike"


@frames
def test_the_bar_is_straight(mushaf):
    """Only straight lines along the axis may be stretched."""
    for layer in FRAMES[mushaf].pieces["bar"]:
        for segments, _ in layer.paths:
            for segment in segments:                    # a straight line, or a curve flat on the axis
                xs, ys = [p[0] for p in segment], [p[1] for p in segment]
                assert min(max(xs) - min(xs), max(ys) - min(ys)) < 1e-6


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
    if "form" in JOBS[mushaf]:
        pytest.skip("a further form holds its own words, not the marks of the layout")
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
    for one, other in (("qalun-kfgqpc-1441", "warsh-kfgqpc-1440"),):
        assert outline(FRAMES[one]) == outline(FRAMES[other]), f"{one} and {other}"


@frames
def test_the_catalog_tells_how_to_build_the_frame(mushaf):
    slices, frame = ASSETS[f"margin-frames/{style_id('scan', mushaf)}"]["slices"], FRAMES[mushaf]
    assert set(slices["files"]) == set(frame.pieces)
    assert (slices["cap"], slices["foot"], slices["text"]) == (frame.end, frame.foot, frame.text)
    assert slices["width"] == pytest.approx(frame.width, abs=0.01)


@pytest.mark.parametrize("pair, across", [(False, 1), (True, -1)])
def test_the_two_caps_of_a_paired_drawing_are_mirrored(pair, across):
    """One cap alone is drawn as it is; with `pair` two caps are its mirror image, top and bottom."""
    frame = strip.Strip.__new__(strip.Strip)                     # the lengths alone; no artwork to measure
    frame.pieces, frame.end, frame.foot, frame.join, frame.pair, frame.level = {"cap": []}, 100.0, 10.0, 0.0, pair, False
    for placed in (frame.placed(500.0, 2), frame.oval(500.0)):
        assert placed[0] == ("cap", (across, 0, 0, 1, 0, 0))
        assert placed[-1] == ("cap", (across, 0, 0, -1, 0, 500.0))
    assert frame.placed(500.0, 1)[0] == ("cap", (1, 0, 0, 1, 0, 0))
