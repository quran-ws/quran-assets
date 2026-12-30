"""Title pages, covers, end pieces and back matter: every page is made of its parts, as the job says."""
import json
import xml.etree.ElementTree as ET

import pytest

from qa import sheet

NS = "{http://www.w3.org/2000/svg}"
JOBS = sheet.jobs()


def ident(job):
    return f"{job['asset']}/{job['mushaf']}"


@pytest.mark.parametrize("job", JOBS, ids=ident)
def test_every_part_is_there_and_used(job):
    geometry = job["sheet"]
    present = {p.stem for p in (sheet.folder(job) / "slices").glob("*.svg")}
    assert present == set(geometry["parts"])
    assert set(geometry["parts"]) == {name for page in geometry["pages"] for name in page} | ({"tint"} & set(geometry["parts"]))


@pytest.mark.parametrize("job", JOBS, ids=ident)
def test_built_pages_match_the_parts(job):
    """A file that was edited by hand, or a part that changed without a build, is found here."""
    meta = json.loads((sheet.folder(job) / "meta.json").read_text())
    drawn = sheet.read_parts(job)
    for number, parts in enumerate(job["sheet"]["pages"], 1):
        for variant in ("color", "line", "mono"):
            name = variant if number == 1 else f"{variant}-{number}"
            text = (sheet.folder(job) / f"{name}.svg").read_text()
            root = ET.fromstring(text)
            common = {k: v for k, v in root.attrib.items() if k.startswith("data-") and k not in ("data-variant", "data-page", "data-slot")}
            assert text == sheet.page_svg(job, drawn, number, variant, common, {**job["provenance"], "pipeline": json.loads(root.find(NS + "metadata").text)["pipeline"]})[0]
            assert not list(root.iter(NS + "text")) and not list(root.iter(NS + "image"))
    assert meta["pages"] == job["sheet"]["pages"]


@pytest.mark.parametrize("job", JOBS, ids=ident)
def test_places_of_the_left_out_text_are_inside_the_page(job):
    x, y, w, h = job["sheet"]["box"]
    for place in job["sheet"]["places"]:
        px, py, pw, ph = place["box"]
        assert x <= px and y <= py and px + pw <= x + w and py + ph <= y + h
        assert 1 <= place["page"] <= len(job["sheet"]["pages"])


@pytest.mark.parametrize("job", JOBS, ids=ident)
def test_a_mirrored_part_holds_one_quarter(job):
    for name, part in job["sheet"]["parts"].items():
        if part["mirror"]:
            root = ET.parse(sheet.folder(job) / "slices" / f"{name}.svg").getroot()
            x, y, w, h = map(float, root.get("viewBox").split())
            assert x + w <= part["mirror"][0] + 1.6 and y + h <= part["mirror"][1] + 1.6, name     # 1.5 px past the axis, so that no seam shows
