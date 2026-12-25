"""The catalog and the SVG contract are the public interface: check the shipped files."""
import json

import pytest
from jsonschema import Draft202012Validator

from qa import ROOT, TYPE_DIR, load_jobs, split_style, style_id
from qa.common import validate

CATALOG = json.loads((ROOT / "catalog.json").read_text())
SCHEMA = json.loads((ROOT / "tests/catalog.schema.json").read_text())


def test_schema_itself_is_valid():
    Draft202012Validator.check_schema(SCHEMA)


def test_catalog_matches_the_schema():
    errors = [f"{list(e.path)}: {e.message}" for e in Draft202012Validator(SCHEMA).iter_errors(CATALOG)]
    assert errors == []


def test_label_sets_follow_the_contract():
    problems = []
    assert CATALOG["label_sets"]
    for label_set in CATALOG["label_sets"]:
        validate.check_label_set(label_set, problems)
        validate.check_license(label_set, problems)
    assert problems == []


def test_every_surah_that_has_a_running_head_is_there():
    """Surah 1 fills an opening page, which has no running head in any of the prints."""
    for label_set in CATALOG["label_sets"]:
        labels = json.loads((ROOT / label_set["index"]).read_text())["labels"]
        numbers = {of: [label.get("number") for label in labels if label["of"] == of] for of in label_set["kinds"]}
        if label_set["type"] == "running-heads":
            assert numbers["surah"] == list(range(2, 115))
            assert numbers.get("juz") == list(range(1, 31)) or numbers.get("hizb") == list(range(1, 61))
        if label_set["type"] == "page-numbers":
            assert numbers == {"digit": list(range(10))}


def test_every_print_names_label_sets_that_exist():
    known = {label_set["id"] for label_set in CATALOG["label_sets"]}
    for layout in CATALOG["label_layouts"].values():
        for named in layout["sets"].values():
            assert named and set(named) <= known


def test_every_frame_names_the_labels_that_go_with_it():
    for asset in CATALOG["assets"]:
        if asset["type"] in ("page-frames", "margin-frames"):
            assert asset["label_layout"] in CATALOG["label_layouts"], asset["id"]
        else:
            assert "label_layout" not in asset, asset["id"]


def test_every_job_produced_an_entry():
    jobs = load_jobs()["jobs"]
    expected = {f"{TYPE_DIR[j['asset']]}/{style_id('scan', j['mushaf'])}" for j in jobs}
    assert expected <= {a["id"] for a in CATALOG["assets"]}


def test_every_style_follows_the_naming_standard():
    """`<lineage>-<name>`, and the prefix agrees with the catalog's own lineage field."""
    for asset in CATALOG["assets"]:
        lineage, name = split_style(asset["style"])
        assert lineage == asset["lineage"], asset["id"]
        assert name, asset["id"]


def test_shipped_svgs_follow_the_contract():
    problems = []
    for asset in CATALOG["assets"]:
        validate.check_svg(asset, problems)
    assert problems == []


def test_licenses_are_traceable():
    problems = []
    for asset in CATALOG["assets"]:
        validate.check_license(asset, problems)
    assert problems == []


@pytest.mark.parametrize("asset", CATALOG["assets"], ids=lambda a: a["id"])
def test_slot_lies_inside_the_viewbox(asset):
    _, _, width, height = (float(v) for v in asset["viewBox"].split())
    for slot in asset["slots"]:
        assert 0 <= slot["x"] and 0 <= slot["y"]
        assert slot["x"] + slot["w"] <= width + 0.01
        assert slot["y"] + slot["h"] <= height + 0.01


@pytest.mark.parametrize("lineage", ["scan", "font", "vector"])
def test_confirmed_licenses_may_be_redistributed_only_with_evidence(lineage):
    """Evidence is keyed per style for a scan asset or a label set and per source family for a
    font one, so the check has to bite on each."""
    everything = CATALOG["assets"] + CATALOG["label_sets"]
    asset = json.loads(json.dumps(next(a for a in everything if a["lineage"] == lineage)))
    asset["license"] = {"id": "CC-BY-4.0", "status": "confirmed"}
    asset["style"] = "a-style-with-no-evidence-file"
    asset["sources"] = [dict(s, family="A Family With No Evidence File") for s in asset["sources"]]
    problems = []
    validate.check_license(asset, problems)
    assert len(problems) == 1 and "sources/licenses" in problems[0]


def test_a_font_asset_needs_evidence_for_every_source_family():
    """One unverified family in a multi-source outline cannot hide behind a verified sibling."""
    asset = json.loads(json.dumps(next(a for a in CATALOG["assets"] if a["lineage"] == "font")))
    asset["license"] = {"id": "OFL-1.1", "status": "confirmed"}
    asset["sources"] = asset["sources"] + [dict(asset["sources"][0], family="Not A Real Family")]
    problems = []
    validate.check_license(asset, problems)
    assert len(problems) == 1 and "notarealfamily.txt" in problems[0]
