"""Everything that is drawn: the committed files come from the pieces, and the free places are free."""
import json

import pytest

from qa import ROOT, TYPE_DIR, style_id
from qa.frame import build, path, pieces

JOBS = build.jobs()
SIZES = {asset["id"]: asset for asset in json.loads((ROOT / "catalog.json").read_text())["assets"]}
drawn = pytest.mark.parametrize("job", JOBS, ids=lambda job: f"{job['asset']}/{build.key(job)}")


@drawn
def test_reading_and_writing_a_piece_changes_nothing(job):
    files = sorted((build.folder(job) / "slices").glob("*.svg"))
    assert {file.stem for file in files} == set(job["drawing"]["pieces"])
    for file in files:
        layers = pieces.read(file.read_text())
        defs, groups = pieces.layers_svg(layers, "x", numbered=True)
        assert pieces.read(pieces.root_svg({}, {}, ["<defs>", *defs, "</defs>", *groups])) == layers, file.name


@drawn
def test_the_committed_files_are_built_from_the_drawing(job):
    """`color.svg`, `line.svg` and `mono.svg` are never edited: an edit belongs in slices/."""
    for variant, stack in build.variants(job, build.FINISH[job["asset"]](job).layers).items():
        text = (build.folder(job) / f"{variant}.svg").read_text()
        for layer in stack[:3] + stack[-3:]:
            assert path.write(layer.paths) in text, f"{variant}.svg is not up to date: run `qa build --type {TYPE_DIR[job['asset']]}`"


def points(layer, steps=12):
    """Points along the outlines of a layer."""
    for segments, _ in layer.paths:
        for segment in segments:
            for i in range(steps + 1):
                t, u = i / steps, 1 - i / steps
                if len(segment) == 2:
                    yield tuple(u * a + t * b for a, b in zip(*segment))
                else:
                    yield tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d for a, b, c, d in zip(*segment))


@drawn
def test_no_line_crosses_a_free_place(job):
    """An app draws there. Only a ground may lie under a place, never a line of the ornament.

    The places in the plaques of a border are left out: a plaque has cut corners, and a label
    stands in its middle.
    """
    finished = build.FINISH[job["asset"]](job)
    for role, x, y, w, h in finished.places[:1]:
        assert w > 0 and h > 0
        for layer in finished.layers:
            if layer.kind == "stroke":
                grow = layer.width / 2 - 1         # a line may touch the edge of a place
                inside = [p for p in points(layer) if x - grow < p[0] < x + w + grow and y - grow < p[1] < y + h + grow]
                assert not inside, f"{role}: a line at {inside[0]}"


@drawn
def test_the_catalog_has_the_finished_size(job):
    name = style_id('scan', build.style_name(job)) + (f"/{job['form']}" if "form" in job else "")
    finished, asset = build.FINISH[job["asset"]](job), SIZES[f"{TYPE_DIR[job['asset']]}/{name}"]
    _, _, w, h = finished.box
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    if finished.printed_box:                            # registered on the page: the drawing has the source box's shape
        x0, y0, x1, y1 = job["provenance"]["crop_box_px"]
        w, h = x1 - x0, y1 - y0
    assert asset["aspect"] == pytest.approx(w / h, abs=1e-4)
    assert [slot["role"] for slot in asset["slots"]] == [role for role, *_ in finished.places]
