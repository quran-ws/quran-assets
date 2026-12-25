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

import cairosvg
import numpy as np
import pytest
from PIL import Image

from qa import ROOT
from qa.frame import border, build, pieces, strip

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

JOBS = {job["mushaf"]: job for job in build.jobs("page-frame")}
MARGIN = {job["mushaf"]: job for job in build.jobs("margin-frame")}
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
    slices, _ = published(MARGIN["hafs-adi"])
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
def test_artwork_is_the_same(mushaf, variant):
    drawing, (slices, files) = build.load(JOBS[mushaf]), published(JOBS[mushaf])
    labels = ("surah-name", "juz-name", "page-number") if drawing.plaque else ()
    theirs, = node([{"call": "markup", "slices": slices, "files": files,
                     "options": {"width": 700, "height": 1000, "labels": labels, "variant": variant}}])
    frame, scale, x, y = border.fit(drawing, 700, 1000, None, (2, 1) if labels else (0, 0))
    same_picture(build.variants(JOBS[mushaf], frame.layers())[variant], (700, 1000), (x, y, scale), theirs)


@pytest.mark.parametrize("variant", ["color", "mono", "line"])
@pytest.mark.parametrize("ends", [1, 2])
@pytest.mark.parametrize("mushaf", MARGIN)
def test_the_artwork_of_a_margin_frame_is_the_same(mushaf, ends, variant):
    frame, (slices, files) = build.load_margin_frame(MARGIN[mushaf]), published(MARGIN[mushaf])
    size = {"width": 34.4, "height": 90, "words": (22, 30)}
    theirs, = node([{"call": "markup", "slices": slices, "files": files, "options": {**size, "ends": ends, "variant": variant}}])
    scale, length = strip.fit(frame, ends, **size)
    layers = build.variants(MARGIN[mushaf], pieces.joined(frame.pieces, frame.placed(length, ends)))[variant]
    same_picture(layers, (scale * frame.width, scale * length), (scale * frame.width / 2, 0, scale), theirs)


def test_two_frames_on_one_page_share_no_id():
    slices, files = published(JOBS["douri"])
    ask = {"call": "markup", "slices": slices, "files": files, "options": {"width": 300, "height": 400}}
    first, second = (set(re.findall(r' id="([^"]+)"', text)) for text in node([ask, ask]))
    assert first and not first & second


def test_labels_need_a_border_with_plaques():
    slices, _ = published(JOBS["douri"])
    answer, = node([{"call": "layout", "slices": slices, "options": {"width": 300, "height": 400, "labels": ["surah-name"]}}])
    assert "no plaques" in answer["error"]
