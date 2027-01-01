"""The frames for page numbers: the committed files come from the ayah markers, and the number's place is free."""
import io
import json
import re
import subprocess

import numpy as np
import pytest
from PIL import Image

from qa import page_number

JOBS = page_number.jobs()
every = pytest.mark.parametrize("job", JOBS, ids=lambda job: f"{job['asset']}/{job['mushaf']}")


def drawn(path, mirrored=False):
    """The pixels of a file 200 high, or those of its mirror image: turned as a drawing, so that the pixels fall alike."""
    text = path.read_text()
    if mirrored:
        width = re.search(r'viewBox="0 0 ([\d.]+) 100"', text)[1]
        text = text.replace("</metadata>", f'</metadata><g transform="matrix(-1 0 0 1 {width} 0)">').replace("</svg>", "</g></svg>")
    png = subprocess.run(["rsvg-convert", "-h", "200"], input=text.encode(), capture_output=True, check=True).stdout
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGBA")).astype(int)


def meta(job):
    return json.loads((page_number.folder(job) / "meta.json").read_text())


@every
def test_the_committed_files_are_built_from_the_marker(job):
    texts, _, _ = page_number.files(job, meta(job)["provenance"])
    for name, text in texts.items():
        assert (page_number.folder(job) / f"{name}.svg").read_text() == text, f"{name}: run `python -m qa build --type {page_number.TYPE_DIR[job['asset']]}`"


@every
def test_nothing_is_drawn_in_the_place_of_the_number(job):
    for slot in meta(job)["slots"]:
        page = "" if slot.get("page", 1) == 1 else f"-{slot['page']}"
        for variant in ("color", "line", "mono"):
            image = drawn(page_number.folder(job) / f"{variant}{page}.svg")
            x, y, w, h = (round(2 * slot[k]) for k in "xywh")
            place = image[y:y + h, x:x + w].reshape(-1, 4)
            assert (abs(place - place[0]) <= 2).all(), f"{variant}{page}"
            assert x + w / 2 == pytest.approx(image.shape[1] / 2, abs=1.5) and y + h / 2 == pytest.approx(image.shape[0] / 2, abs=1.5)


@every
def test_the_two_ends_say_which_page_it_is_or_nothing(job):
    right = drawn(page_number.folder(job) / "color.svg")
    differs = lambda a, b: (abs(a - b).max(2) > 60).mean()
    itself = differs(right, drawn(page_number.folder(job) / "color.svg", True))
    if job["asset"] == page_number.SIDED:
        assert differs(right, drawn(page_number.folder(job) / "color-2.svg", True)) < 0.002         # one is the mirror image of the other
        assert itself > 0.01
    else:
        assert itself < 0.002


def test_all_frames_have_one_length():
    for job in JOBS:
        alpha = drawn(page_number.folder(job) / "color.svg")[..., 3] > 127
        rows, columns = np.flatnonzero(alpha.any(1)), np.flatnonzero(alpha.any(0))
        assert np.ptp(columns) / np.ptp(rows) == pytest.approx(page_number.LENGTH, abs=0.035), job["mushaf"]
