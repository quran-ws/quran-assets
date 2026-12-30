"""A margin number composed from the set stands as in the print.

The zero of three numbers stands lower than in the others: `digit_offsets` of a number slot says so.
`PRINT` holds numbers measured on the publisher's pages: from the lowest ink of the first digit
down to the middle of the zero, in points.
"""
import io
import json
import re
import subprocess

import pytest
from PIL import Image, ImageOps

from qa import ROOT

DIGITS = ROOT / "assets/page-numbers/hafs-kfgqpc-1441"
MARKS = ROOT / "assets/margin-marks/hafs-kfgqpc-1441/labels.json"
TOLERANCE = 0.2

# page, mark, slot, number: printed distance in points
PRINT = {
    (292, "hizb", "hizb", 30): -1.55,
    (295, "rubu_al_hizb", "hizb", 30): -1.42,
    (297, "nisf_al_hizb", "hizb", 30): -1.42,
    (299, "thalathat_arba_al_hizb", "hizb", 30): -1.42,
    (382, "juz", "juz", 20): -1.50,
    (582, "juz", "juz", 30): -1.29,
    (192, "hizb", "hizb", 20): -2.55,
    (92, "hizb", "hizb", 10): -2.34,
    (182, "juz", "juz", 10): -2.18,
    (392, "hizb", "hizb", 40): -2.45,
    (491, "hizb", "hizb", 50): -1.68,
}


def ink(digit):
    """The ink box of a digit, top and bottom, down from its baseline, in points at scale 1."""
    label = next(x for x in json.loads((DIGITS / "labels.json").read_text())["labels"] if x["number"] == digit)
    data = (DIGITS / label["file"]).read_bytes()
    height = float(re.search(rb'viewBox="([^"]+)"', data)[1].split()[3])
    png = subprocess.run(["rsvg-convert", "-h", "2000", "-b", "white", str(DIGITS / label["file"])],
                         capture_output=True, check=True).stdout
    _, top, _, bottom = ImageOps.invert(Image.open(io.BytesIO(png)).convert("L")).point(lambda v: 255 if v > 127 else 0).getbbox()
    return top * height / 2000 - label["baseline"], bottom * height / 2000 - label["baseline"]


def composed(mark, slot, number, offsets=True):
    """The same distance for the number as a user of the set composes it."""
    label = next(x for x in json.loads(MARKS.read_text())["labels"] if x["id"] == mark)
    place = next(s for s in label["number_slots"] if s["number"] == slot)
    moved = place.get("digit_offsets", {}).get(str(number)) if offsets else None
    first, second = moved or (0, 0)
    bottom = ink(number // 10)[1] * place["scale"] + first
    top, low = ink(number % 10)
    return (top + low) / 2 * place["scale"] + second - bottom


@pytest.mark.parametrize("case", PRINT, ids=lambda c: f"p{c[0]}-{c[2]}-{c[3]}")
def test_the_number_stands_as_printed(case):
    _, mark, slot, number = case
    assert composed(mark, slot, number) == pytest.approx(PRINT[case], abs=TOLERANCE)


def test_without_the_offsets_the_three_numbers_would_fail():
    wrong = {(c[2], c[3]) for c in PRINT if abs(composed(c[1], c[2], c[3], offsets=False) - PRINT[c]) > TOLERANCE}
    assert wrong == {("hizb", 30), ("juz", 20), ("juz", 30)}
