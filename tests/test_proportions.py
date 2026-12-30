"""No drawing is wider or narrower than its print.

`proportions.json` holds numbers only. `print` is width over height of the drawing as the print has it:
ours at the time of measuring, corrected by the two axis scales of an affine fit of ours on the copies
in the print. `note` says why a drawing differs from it within the tolerance: the spread of the copies.
"""
import io
import json
import re
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
PROPORTIONS = json.loads((ROOT / "tests" / "proportions.json").read_text())
TOLERANCE = 0.003


def proportion(path):
    """Width over height of the ink, as rsvg draws it."""
    data = path.read_bytes()
    width, height = map(float, re.search(rb'viewBox="([^"]+)"', data[:4000])[1].split()[2:])
    size = ["-w", "4000"] if width > height else ["-h", "3000"]
    png = subprocess.run(["rsvg-convert", *size, "-b", "white", str(path)], capture_output=True, check=True).stdout
    ink = ImageOps.invert(Image.open(io.BytesIO(png)).convert("L")).point(lambda v: 255 if v > 20 else 0)
    x0, y0, x1, y1 = ink.getbbox()
    return (x1 - x0) / (y1 - y0)


def wrong_by(path, entry):
    """How far the file is from what is written for it, as a part of it."""
    return proportion(path) / entry["print"] - 1


@pytest.mark.parametrize("name", sorted(PROPORTIONS))
def test_a_drawing_keeps_the_proportion_of_its_print(name):
    off = wrong_by(ROOT / "assets" / name, PROPORTIONS[name])
    assert abs(off) <= TOLERANCE, f"{name}: {off:+.2%} against its print"


def test_a_stretched_file_is_seen(tmp_path):
    name = "page-frames/hafs-kfgqpc-1441/color.svg"
    text = (ROOT / "assets" / name).read_text()
    x, y, width, height = map(float, re.search(r'viewBox="([^"]+)"', text)[1].split())
    head, body = re.match(r"(<svg[^>]*>)(.*)</svg>\s*$", text, re.S).groups()
    head = re.sub(r'viewBox="[^"]+"', f'viewBox="{x} {y} {width * 1.01} {height}"', head)
    planted = tmp_path / "color.svg"
    planted.write_text(f'{head}<g transform="scale(1.01 1)">{body}</g></svg>\n')
    assert abs(wrong_by(planted, PROPORTIONS[name])) > TOLERANCE
