"""The two versions, `qa/frame/*.py` and `qa/frame/frame.js`, must agree.

Python builds the files in `assets/`. The browser version builds a frame at any size from the
published pieces. A difference between them would show a frame on a web page that nobody has
looked at.
"""
import io
import json
import re
import shutil
import subprocess
from xml.etree import ElementTree

import cairosvg
import numpy as np
import pytest
from PIL import Image

from qa import ROOT
from qa.frame import border, build, pieces, strip, path

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

JOBS = {job["mushaf"]: job for job in build.jobs("page-frame")}
MARGIN = {build.key(job): job for job in build.jobs("margin-frame")}
SIZES = [(300, 200), (200, 300), (1000, 1000), (393, 852), (1024, 1366), (1366, 768), (2560, 1080), (5120, 2880), (320, 900)]
LABELS = [(), ("surah-name",), ("surah-name", "juz-name"), ("page-number",), ("surah-name", "juz-name", "page-number")]

RUN = """
import { readFileSync } from "node:fs";
import { layout, markup } from %s;
const ask = JSON.parse(readFileSync(0, "utf8"));
const out = ask.map(({ call, slices, files, options }) => {
  try { return call === "layout" ? layout(slices, options) : markup(slices, files, options); }
  catch (error) { return { error: error.message }; }
});
process.stdout.write(JSON.stringify(out));
"""


def node(requests):
    script = RUN % json.dumps((ROOT / "qa/frame/frame.js").as_uri())
    done = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps(requests),
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def published(job):
    """The `slices` entry of a frame, and the text of its pieces."""
    directory = build.folder(job)
    slices = json.loads((directory / "meta.json").read_text())["slices"]
    return slices, {name: (directory / file).read_text() for name, file in slices["files"].items()}


def in_js(links):
    return [{"plaque": link[1]} if isinstance(link, tuple) else link for link in links]


@pytest.mark.parametrize("mushaf", JOBS)
def test_layout_is_the_same_at_every_size(mushaf):
    drawing, (slices, _) = build.load(JOBS[mushaf]), published(JOBS[mushaf])
    choices = LABELS if drawing.plaque else LABELS[:1]
    asked = [(size, labels, scale) for size in SIZES for labels in choices for scale in (None, min(size) / 1500)]
    answers = node([{"call": "layout", "slices": slices,
                     "options": {"width": w, "height": h, "labels": labels, **({"scale": scale} if scale else {})}}
                    for (w, h), labels, scale in asked])
    for ((w, h), labels, scale), answer in zip(asked, answers):
        counts = (sum(label != "page-number" for label in labels), "page-number" in labels)
        frame, size, x, y = border.fit(drawing, w, h, scale, counts)
        assert "error" not in answer, answer
        for side in ("top", "side", "bottom"):
            mine, theirs = in_js(getattr(frame, side)), answer[side]
            assert len(mine) == len(theirs)
            for a, b in zip(mine, theirs):
                assert a == b if isinstance(a, str) else a["plaque"] == pytest.approx(b["plaque"], rel=1e-3)
        assert (answer["scale"], answer["x"], answer["y"]) == pytest.approx((size, x, y), rel=1e-3, abs=max(w, h) * 1e-4)
        boxes = build.places(frame)
        assert [slot["role"] for slot in answer["slots"]] == [role for role, *_ in boxes]
        for slot, (_, bx, by, bw, bh) in zip(answer["slots"], boxes):
            assert [slot[k] for k in "xywh"] == pytest.approx([x + size * bx, y + size * by, size * bw, size * bh], abs=max(w, h) * 1e-4)


@pytest.mark.parametrize("mushaf", MARGIN)
def test_a_margin_frame_grows_in_the_same_way(mushaf):
    frame, (slices, _) = build.load_margin_frame(MARGIN[mushaf]), published(MARGIN[mushaf])
    asked = [(ends, width, height, words) for ends in (1, 2) for width in (0, 34.4) for height in (0, 71, 300)
             for words in ((22, 18), (20, 60), (90, 5))]
    answers = node([{"call": "layout", "slices": slices, "options": {"ends": ends, "width": width, "height": height, "words": words}}
                    for ends, width, height, words in asked])
    for (ends, width, height, words), answer in zip(asked, answers):
        assert "error" not in answer, answer
        scale, length = strip.fit(frame, ends, width, height, words)
        assert (answer["scale"], answer["height"]) == pytest.approx((scale, length), rel=1e-4)
        assert answer["box"] == pytest.approx([scale * frame.width, scale * length], rel=1e-4)
        x, y, w, h = frame.place(length, ends)
        slot, = answer["slots"]
        assert slot["role"] == "margin-mark"
        assert [slot[k] for k in "xywh"] == pytest.approx([scale * (x + frame.width / 2), scale * y, scale * w, scale * h], abs=1e-2)


def test_a_margin_frame_without_words_is_as_long_as_in_the_print():
    slices, _ = published(MARGIN["duri-kfgqpc-1443"])
    plain, two, neither = node([{"call": "layout", "slices": slices, "options": options} for options in ({"width": 50}, {"width": 50, "ends": 2}, {})])
    assert (plain["ends"], plain["height"]) == (1, slices["printed"]["length"])
    assert two["height"] == 2 * slices["cap"]
    assert "needs a width or words" in neither["error"]


def pixels(text):
    data = cairosvg.svg2png(bytestring=text.encode(), output_width=350, background_color="white")
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(int)


def same_picture(layers, box, place, theirs):
    """The stack of the Python version, moved and scaled, against the markup of the browser version."""
    (x, y, scale), (width, height) = place, box
    defs, groups = pieces.layers_svg(layers, "mine")
    mine = pixels(pieces.root_svg({"viewBox": f"0 0 {width:.4f} {height:.4f}"}, {}, [
        "<defs>" + "".join(defs) + "</defs>", f'<g transform="translate({x} {y}) scale({scale})">', "".join(groups), "</g>"]))
    theirs = pixels(theirs)
    assert mine.std() > 10, "nothing was drawn"
    assert mine.shape == theirs.shape
    difference = np.abs(mine - theirs).max(2)
    assert (difference > 24).mean() < 1e-4, f"{(difference > 24).sum()} pixels differ"


@pytest.mark.parametrize("variant", ["color", "mono", "line"])
@pytest.mark.parametrize("mushaf", JOBS)
def test_artwork_is_the_same(mushaf, variant, monkeypatch):
    monkeypatch.setattr(path, "POINTED", JOBS[mushaf].get("pointed", False))
    drawing, (slices, files) = build.load(JOBS[mushaf]), published(JOBS[mushaf])
    labels = ("surah-name", "juz-name", "page-number") if drawing.plaque else ()
    theirs, = node([{"call": "markup", "slices": slices, "files": files,
                     "options": {"width": 700, "height": 1000, "labels": labels, "variant": variant}}])
    frame, scale, x, y = border.fit(drawing, 700, 1000, None, (2, 1) if labels else (0, 0))
    same_picture(build.variants(JOBS[mushaf], frame.layers())[variant], (700, 1000), (x, y, scale), theirs)


@pytest.mark.parametrize("variant", ["color", "mono", "line"])
@pytest.mark.parametrize("ends", [1, 2])
@pytest.mark.parametrize("mushaf", MARGIN)
def test_the_artwork_of_a_margin_frame_is_the_same(mushaf, ends, variant, monkeypatch):
    monkeypatch.setattr(path, "POINTED", MARGIN[mushaf].get("pointed", False))
    frame, (slices, files) = build.load_margin_frame(MARGIN[mushaf]), published(MARGIN[mushaf])
    size = {"width": 34.4, "height": 90, "words": (22, 30)}
    theirs, = node([{"call": "markup", "slices": slices, "files": files, "options": {**size, "ends": ends, "variant": variant}}])
    scale, length = strip.fit(frame, ends, **size)
    layers = build.variants(MARGIN[mushaf], pieces.joined(frame.pieces, frame.placed(length, ends)))[variant]
    same_picture(layers, (scale * frame.width, scale * length), (scale * frame.width / 2, 0, scale), theirs)


GREYED = [job for job in [*JOBS.values(), *MARGIN.values()] if "grey" in json.loads((build.folder(job) / "meta.json").read_text())]


@pytest.mark.parametrize("job", GREYED, ids=lambda job: f"{job['asset']}-{job['mushaf']}")
def test_the_grey_frame_is_the_colour_frame_in_greys(job):
    slices, files = published(job)
    grey = json.loads((build.folder(job) / "meta.json").read_text())["grey"]
    size = {"width": 34.4, "height": 90, "words": (22, 30), "ends": 1} if job["asset"] == "margin-frame" else {"width": 700, "height": 1000}
    color, greyed = node([{"call": "markup", "slices": {**slices, "grey": grey}, "files": files,
                           "options": {**size, "variant": variant, "id": "a"}} for variant in ("color", "grey")])
    paint = re.compile(r'(fill|stroke|stop-color)="#([0-9a-fA-F]{6})"')
    assert paint.findall(greyed) and all(h[:2] == h[2:4] == h[4:] for _, h in paint.findall(greyed))
    bare = lambda svg: paint.sub("", svg).replace('data-variant="grey"', 'data-variant="color"')
    assert bare(greyed) == bare(color)


def test_two_frames_on_one_page_share_no_id():
    slices, files = published(JOBS["duri-kfgqpc-1443"])
    ask = {"call": "markup", "slices": slices, "files": files, "options": {"width": 300, "height": 400}}
    first, second = (set(re.findall(r' id="([^"]+)"', text)) for text in node([ask, ask]))
    assert first and not first & second


def test_labels_need_a_border_with_plaques():
    slices, _ = published(JOBS["duri-kfgqpc-1443"])
    answer, = node([{"call": "layout", "slices": slices, "options": {"width": 300, "height": 400, "labels": ["surah-name"]}}])
    assert "no plaques" in answer["error"]


RUNS = [mushaf for mushaf, job in JOBS.items() if "run" in job["drawing"]]


@pytest.mark.parametrize("mushaf", RUNS)
def test_a_run_keeps_the_units_of_the_print_at_its_own_size(mushaf):
    drawing, (slices, _) = build.load(JOBS[mushaf]), published(JOBS[mushaf])
    printed = border.printed(drawing)
    frame, *_ = border.fit(drawing, printed.width, printed.height, 1.0)
    assert (frame.top, frame.side, frame.bottom) == (printed.top, printed.side, printed.bottom)
    assert set(slices["run"]["top"] + slices["run"]["side"]) <= set(printed.top + printed.side)
    answer, = node([{"call": "layout", "slices": slices, "options": {"width": printed.width, "height": printed.height, "scale": 1}}])
    assert (answer["top"], answer["side"], answer["bottom"]) == (printed.top, printed.side, printed.bottom)


@pytest.mark.parametrize("mushaf", RUNS)
def test_a_run_grows_by_its_spare_unit(mushaf):
    drawing = build.load(JOBS[mushaf])
    printed = border.printed(drawing)
    frame, *_ = border.fit(drawing, printed.width * 1.5, printed.height * 1.5, 1.0)
    for which, links, of in (("top", frame.top, printed.top), ("side", frame.side, printed.side)):
        spare = drawing.run["spare"][which]
        even = drawing.run.get("even", {}).get(which)
        gone = {spare, even} | ({border.MID[which]} if even in links else set())
        assert [u for u in links if u not in gone] == [u for u in of if u not in gone]
        assert links.count(spare) > of.count(spare)


@pytest.mark.parametrize("mushaf", [m for m in RUNS if "bottom" in JOBS[m]["drawing"]["run"]])
def test_a_run_with_its_own_bottom_places_its_labels_alike(mushaf):
    drawing, (slices, _) = build.load(JOBS[mushaf]), published(JOBS[mushaf])
    printed = border.printed(drawing)
    assert printed.bottom != printed.top
    frame, *_ = border.fit(drawing, printed.width, printed.height, 1.0)
    labels = ["surah-name", "juz-name", "page-number"]
    answer, = node([{"call": "layout", "slices": slices, "options": {"width": printed.width, "height": printed.height, "scale": 1, "labels": labels}}])
    assert [slot["role"] for slot in answer["slots"][1:]] == labels
    assert answer["bottom"] == frame.bottom


def joints_left(svg):
    """Edges that two outlines of one paint share: where a browser shows a light line."""
    root, found = ElementTree.fromstring(svg), 0
    for group in root.iter("{http://www.w3.org/2000/svg}g"):
        if group.get("stroke") or group.get("fill") == "none":
            continue
        flat = [p for p in group if p.tag.endswith("path") and not str(p.get("fill")).startswith("url(")]
        found += path.welded([s for p in flat for s in path.read(p.get("d"))])[1]
    return found


@pytest.mark.parametrize("job", [job for job in [*JOBS.values(), *MARGIN.values()] if job["mushaf"] == "hafs-kfgqpc-1441" and job.get("one_outline")],
                         ids=lambda job: f"{job['asset']}-{build.key(job)}")
def test_a_frame_composed_in_the_browser_has_one_outline_at_every_joint(job):
    slices, files = published(job)
    sizes = ([{"width": 34.4, "height": 90, "words": (22, 30), "ends": 1}, {"width": 34.4, "height": 217, "ends": 2}]
             if job["asset"] == "margin-frame" else [{"width": 393, "height": 852}, {"width": 1366, "height": 768}])
    for variant in ("color", "mono", "line"):
        for size in sizes:
            joined, apart = node([{"call": "markup", "slices": {**slices, "one_outline": one}, "files": files,
                                   "options": {**size, "variant": variant, "id": "a"}} for one in (True, False)])
            assert joints_left(joined) == 0
            if job["asset"] == "page-frame":        # the planted case: without the joining the same finder reports them
                assert joints_left(apart) > 0
