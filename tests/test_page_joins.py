"""Frames and headings put together from slices: where two pieces meet, every line goes on (qa/frame/joins.py);
and inside a piece no line is broken, no colour touches white where the print has a line."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(os.environ.get("FRAMES_ROOT") or Path(__file__).resolve().parents[1])
sys.path.insert(0, str(ROOT))
from qa import style_id
from qa.frame import build, path  # noqa: E402
from qa.frame.joins import LIMIT, faults, measurable, strip_faults  # noqa: E402

JOBS = {job["mushaf"] + (f"/{job['form']}" if job.get("form") else ""): job for job in build.jobs("page-frame") if "run" not in job["drawing"]}
STRIPS = {name: job for name, job, measure in measurable() if measure is strip_faults}


@pytest.mark.parametrize("mushaf", JOBS)
def test_the_lines_go_on_across_every_cut(mushaf):
    meetings, seen, wrong = faults(JOBS[mushaf])
    assert meetings and seen, "nothing was measured"
    assert not wrong, f"{len(wrong)} faults at {meetings} joins:\n" + "\n".join(wrong)


@pytest.mark.parametrize("name", STRIPS)
def test_the_lines_go_on_from_the_ends_into_the_bar(name):
    seams, seen, wrong = strip_faults(STRIPS[name])
    assert seams and seen, "nothing was measured"
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("planted", [{"shift": 1.0}, {"drop": True}], ids=["step", "missing line"])
@pytest.mark.parametrize("mushaf", JOBS)
def test_a_planted_fault_is_found_at_every_join(mushaf, planted):
    meetings, _, wrong = faults(JOBS[mushaf], **planted)
    found = {line.split(":")[0] for line in wrong}
    assert meetings and len(found) == meetings, f"a planted fault is missed at {meetings - len(found)} of {meetings} joins"


@pytest.mark.parametrize("planted", [{"shift": 1.0}, {"drop": True}], ids=["step", "missing line"])
@pytest.mark.parametrize("name", STRIPS)
def test_a_planted_fault_is_found_at_every_seam_of_a_strip(name, planted):
    seams, _, wrong = strip_faults(STRIPS[name], **planted)
    found = {line.split(":")[0] for line in wrong}
    assert seams and len(found) == seams, f"a planted fault is missed at {seams - len(found)} of {seams} seams"


def line_ends(svg):
    """`[(end, direction out of the line there, which subpath)]` of the open pen strokes of a piece."""
    out, k = [], 0
    for group in re.findall(r'<g [^>]*stroke="#[^>]*>.*?</g>', svg, re.S):
        for d in re.findall(r' d="([^"]*)"', group):
            for segments, closed in path.read(d):
                k += 1
                if closed or not segments:
                    continue
                for seg, turn in ((segments[0], 1), (segments[-1], -1)):
                    points = [np.array(p, dtype=float) for p in seg][::turn]
                    away = next((points[0] - p for p in points[1:] if np.linalg.norm(points[0] - p) > 1e-3), None)
                    if away is not None:
                        out.append((points[0], away / np.linalg.norm(away), k))
    return out


def broken(svg, shift=0.0):
    """Places inside a piece where a line stops and takes up again beside itself: a step no cut shows.

    Two stroke ends that run at each other, less than 1.5 units apart and more than LIMIT off to the side.
    `shift` moves the second end aside, to show that such a step is found."""
    ends = line_ends(svg)
    pairs = []
    for i, (p, t, k) in enumerate(ends):
        for j in range(i + 1, len(ends)):
            q, u, m = ends[j]
            if k != m and np.linalg.norm(q - p) <= 1.5 and float(t @ u) <= -0.9:
                pairs.append((i, j, abs(float((q - p)[0] * t[1] - (q - p)[1] * t[0])) + shift))
    # an end that another takes up in line is not broken, whatever else runs beside it
    carried = {n for i, j, aside in pairs if aside <= LIMIT for n in (i, j)}
    return [(round(float(ends[i][0][0]), 1), round(float(ends[i][0][1]), 1), round(aside, 2))
            for i, j, aside in pairs if aside > LIMIT and i not in carried and j not in carried]


@pytest.mark.parametrize("mushaf", JOBS)
def test_no_line_is_broken_inside_a_piece(mushaf):
    folder = ROOT / "assets/page-frames" / style_id("scan", mushaf.split("/")[0]) / "/".join(mushaf.split("/")[1:]) / "slices"
    wrong = [f"{piece.stem}: at {x}, {y} the line steps {aside}"
             for piece in sorted(folder.glob("*.svg")) for x, y, aside in broken(piece.read_text())]
    assert not wrong, "\n".join(wrong)


def test_a_broken_line_is_found():
    piece = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10"><g data-part="line" stroke="#000000" '
             'fill="none"><path d="M 0 5 L 10 5"/><path d="M %s %s L 20 %s"/></g></svg>')
    assert broken(piece % (9.8, 5.8, 5.8))
    assert not broken(piece % (10, 5, 5))


# -- fills against their outlines (o1441) ---------------------------------------------------------
INKED = ("duri-kfgqpc-1443", "shubah-kfgqpc-1442", "hafs-kfgqpc-1441", "susi-kfgqpc-1437")   # frames drawn with ink between white and colour


def bare(svg, height=6000):
    """Spots where white touches a flat colour with no line between: a fill that crosses, or stops short of, its outline."""
    import subprocess
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    png = subprocess.run(["rsvg-convert", "-b", "white", "-h", str(height)], input=svg.encode(), capture_output=True, check=True).stdout
    picture = cv2.imdecode(np.frombuffer(png, np.uint8), 1).astype(np.int16)
    near = cv2.dilate((picture.min(2) >= 252).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    hit = np.zeros(near.shape, bool)
    for colour in set(re.findall(r'<g [^>]*\bfill="#([0-9a-fA-F]{6})"', svg)):
        bgr = np.array([int(colour[i:i + 2], 16) for i in (4, 2, 0)])
        if bgr.min() > 245 or bgr.max() < 90:                       # white itself, and the ink
            continue
        hit |= near & (np.abs(picture - bgr).max(2) <= 4)
    count, _, stats, middle = cv2.connectedComponentsWithStats(hit.astype(np.uint8), connectivity=8)
    return [(int(middle[i][0]), int(middle[i][1]), int(stats[i, 4])) for i in range(1, count) if stats[i, 4] >= 12]


def composed(mushaf):
    file = ROOT / "assets" / "page-frames" / style_id("scan", mushaf) / "color.svg"
    if not file.exists():
        pytest.skip("no such frame here")
    return file.read_text()


@pytest.mark.parametrize("mushaf", INKED)
def test_no_colour_touches_white_without_a_line(mushaf):
    assert not bare(composed(mushaf))[:8]


def test_a_fill_across_its_line_is_found():
    svg = composed("duri-kfgqpc-1443")
    assert bare(re.sub(r'(<g class="c4"[^>]*)>', r'\1 transform="translate(1.2 0)">', svg))


# -- white beside colour as the print has it (compared with the prints on 29 December 2026) ----------
# By layer and flat colour, and where: anything else beside white is a fault, as is one of these elsewhere.
# `where` takes the distance of a spot from the nearest edge of the picture, in pixels at a height of 6000.
PRINTED_SO = {
    "hafs-kfgqpc-1405": {
        ("c2", "#cce2bf"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
        ("c3", "#5b9e65"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
        ("c4", "#93773c"): (lambda d: d <= 200, "units printed without outline, on bare paper between the two rules"),
    },
    "hafs-kfgqpc-1443-premium": {
        ("c6", "#d6675a"): (lambda d: True, "the red drop of each bud and petal lies in the white with no line"),
    },
    "hafs-kfgqpc-1414": {
        ("c4", "#b09068"): (lambda d: d <= 135, "gold finials outside the outer rule, on bare paper"),
        ("c3", "#2fbcc0"): (lambda d: d <= 135, "the knots of the finials"),
        ("c1", "#fbd3c2"): (lambda d: d <= 135, "the dot inside a knot"),
    },
}


def bare_by_layer(svg, height=6000):
    """`[(part, colour, x, y, pixels)]` where a flat colour, the topmost paint there, touches white."""
    cv2 = pytest.importorskip("cv2")

    def draw(text):
        png = subprocess.run(["rsvg-convert", "-b", "white", "-h", str(height)], input=text.encode(), capture_output=True, check=True).stdout
        return cv2.imdecode(np.frombuffer(png, np.uint8), 1).astype(np.int16)

    picture = draw(svg)
    near = cv2.dilate((picture.min(2) >= 252).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    # the same drawing with every layer in a colour of its own says which layer is on top at each pixel
    layers = []

    def numbered(match):
        head, body = match[1], match[2]
        layers.append((re.search(r'data-part="([^"]*)"', head)[1], (re.search(r'\bfill="(#[0-9a-fA-F]{6})"', head) or [None, None])[1]))
        ink = f"#{len(layers):02x}0000"
        paint = lambda t: re.sub(r'\b(fill|stroke)="(?!none)[^"]*"', rf'\1="{ink}"', t)
        return paint(head) + paint(body) + "</g>"

    ids = re.sub(r'(<g [^>]*data-part="(?!slot)[^"]*"[^>]*>)((?:(?!<g [^>]*data-part=).)*)</g>', numbered, svg, flags=re.S)
    top = draw(ids.replace("<svg ", '<svg shape-rendering="crispEdges" ', 1))[:, :, 2]
    high, wide = near.shape
    out = []
    for number, (part, colour) in enumerate(layers, 1):
        if colour is None:
            continue
        bgr = np.array([int(colour[i:i + 2], 16) for i in (5, 3, 1)])
        if bgr.min() > 245 or bgr.max() < 90:                       # white itself, and the ink
            continue
        hit = near & (top == number) & (np.abs(picture - bgr).max(2) <= 4)
        count, _, stats, middle = cv2.connectedComponentsWithStats(hit.astype(np.uint8), connectivity=8)
        out += [(part, colour.lower(), int(x), int(y), int(stats[i, 4]))
                for i, (x, y) in enumerate(middle) if i and i < count and stats[i, 4] >= 12]
    return out, wide, high


def chips(mushaf, svg):
    """The spots that the print does not explain."""
    found, wide, high = bare_by_layer(svg)
    allowed = PRINTED_SO[mushaf]
    return [(part, colour, x, y, n) for part, colour, x, y, n in found
            if (part, colour) not in allowed or not allowed[part, colour][0](min(x, y, wide - x, high - y))]


# Faults of frames as main publishes them, corrected in the release of their own mushaf and not in that of
# another: (sha256 of the slice files in name order, how many chips, their colour). A changed drawing, one
# chip more or less, or another colour is tested like any other.
KNOWN_CHIPS = {
    # mumtaza-1414 on main: the paper field c4 shows at the joins of the pieces along the whole border
    "hafs-kfgqpc-1414": ("1f0954c2d94bcfec433e4a10ef8de702b4362e6962702de2e3828e46bc4f8093", 247, ("c4", "#a98a62")),
}


def as_known(mushaf, found):
    if mushaf not in KNOWN_CHIPS:
        return False
    files = sorted((ROOT / "assets/page-frames" / style_id("scan", mushaf) / "slices").glob("*.svg"))
    digest = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
    return (digest, len(found), {spot[:2] for spot in found}) == (KNOWN_CHIPS[mushaf][0], KNOWN_CHIPS[mushaf][1], {KNOWN_CHIPS[mushaf][2]})

@pytest.mark.parametrize("mushaf", PRINTED_SO)
def test_white_touches_colour_only_as_printed(mushaf):
    found = chips(mushaf, composed(mushaf))
    assert as_known(mushaf, found) or not found[:8]


@pytest.mark.parametrize("mushaf", PRINTED_SO)
def test_a_chip_where_the_print_has_none_is_found(mushaf):
    # planted: a small square of one of the allowed colours in the middle of the page, away from its place
    part, colour = next(iter(PRINTED_SO[mushaf])) if mushaf != "hafs-kfgqpc-1443-premium" else ("c4", "#76b695")
    svg = composed(mushaf)
    width = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg)[1])
    square = f'<g class="{part}" data-part="{part}" fill="{colour}"><path d="M{width / 2} 50h1v1h-1z"/></g></svg>'
    assert [spot for spot in chips(mushaf, svg.rstrip().removesuffix("</svg>") + square) if spot[0] == part and abs(spot[3] - 3030) < 60]
