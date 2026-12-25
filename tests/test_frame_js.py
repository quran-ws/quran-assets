"""The two versions of the border, `qa/frame/border.py` and `qa/frame/frame.js`, must agree.

Python builds the files in `assets/`. The browser version builds a border at any size from the
published pieces. A difference between them would show a border on a web page that nobody has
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

from qa import ROOT, style_id
from qa.frame import border, build, pieces

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

JOBS = {job["mushaf"]: job for job in build.jobs()}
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


def frame_of(mushaf):
    directory = build.FRAMES / style_id("scan", mushaf)
    meta = json.loads((directory / "meta.json").read_text())
    return build.load(JOBS[mushaf]), meta["slices"], directory


def in_js(links):
    return [{"plaque": link[1]} if isinstance(link, tuple) else link for link in links]


@pytest.mark.parametrize("mushaf", JOBS)
def test_layout_is_the_same_at_every_size(mushaf):
    drawing, slices, _ = frame_of(mushaf)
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
        boxes = build.slots(frame, size, x, y)
        assert [slot["role"] for slot in answer["slots"]] == [role for role, *_ in boxes]
        for slot, (_, *box) in zip(answer["slots"], boxes):
            assert [slot[k] for k in "xywh"] == pytest.approx(box, abs=max(w, h) * 1e-4)


def pixels(text):
    data = cairosvg.svg2png(bytestring=text.encode(), output_width=350, background_color="white")
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(int)


@pytest.mark.parametrize("variant", ["color", "mono", "line"])
@pytest.mark.parametrize("mushaf", JOBS)
def test_artwork_is_the_same(mushaf, variant):
    drawing, slices, directory = frame_of(mushaf)
    files = {name: (directory / file).read_text() for name, file in slices["files"].items()}
    labels = ("surah-name", "juz-name", "page-number") if drawing.plaque else ()
    theirs, = node([{"call": "markup", "slices": slices, "files": files,
                     "options": {"width": 700, "height": 1000, "labels": labels, "variant": variant}}])
    frame, scale, x, y = border.fit(drawing, 700, 1000, None, (2, 1) if labels else (0, 0))
    layers = frame.layers()
    if variant != "color":
        layers = build.ink_first(build.recolored(layers, JOBS[mushaf]["solid"][variant], "currentColor"))
    defs, groups = pieces.layers_svg(layers, "mine")
    mine = pieces.root_svg({"viewBox": "0 0 700 1000"}, {}, [
        "<defs>" + "".join(defs) + "</defs>", f'<g transform="translate({x} {y}) scale({scale})">', "".join(groups), "</g>"])
    difference = np.abs(pixels(mine) - pixels(theirs)).max(2)
    assert pixels(mine).std() > 10, "nothing was drawn"
    assert (difference > 24).mean() < 1e-4, f"{(difference > 24).sum()} pixels differ"


def test_two_borders_on_one_page_share_no_id():
    drawing, slices, directory = frame_of("douri")
    files = {name: (directory / file).read_text() for name, file in slices["files"].items()}
    ask = {"call": "markup", "slices": slices, "files": files, "options": {"width": 300, "height": 400}}
    first, second = (set(re.findall(r' id="([^"]+)"', text)) for text in node([ask, ask]))
    assert first and not first & second


def test_labels_need_a_border_with_plaques():
    _, slices, _ = frame_of("douri")
    answer, = node([{"call": "layout", "slices": slices, "options": {"width": 300, "height": 400, "labels": ["surah-name"]}}])
    assert "no plaques" in answer["error"]
