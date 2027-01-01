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
    """Surah 1 fills an opening page, which has no running head in any of the prints. A print with a few heads
    of its own lists that set before the one it shares: together they have every surah."""
    every = {"surah": set(range(2, 115)), "juz": set(range(1, 31)), "hizb": set(range(1, 61))}
    heads, partial = {}, set()
    for label_set in CATALOG["label_sets"]:
        if label_set["type"] == "running-heads":
            labels = json.loads((ROOT / label_set["index"]).read_text())["labels"]
            heads[label_set["id"]] = {(label["of"], label["number"]) for label in labels if label["of"] in every}
    for layout in CATALOG["label_layouts"].values():
        *own, shared = layout["sets"]["running-heads"]
        partial.update(own)
        have = set().union(heads[shared], *(heads[name] for name in own))
        assert {n for of, n in have if of == "surah"} == every["surah"]
        assert every["juz"] <= {n for of, n in have if of == "juz"} or every["hizb"] <= {n for of, n in have if of == "hizb"}
    for label_set in CATALOG["label_sets"]:
        if label_set["id"] in partial:
            continue
        labels = json.loads((ROOT / label_set["index"]).read_text())["labels"]
        numbers = {of: [label.get("number") for label in labels if label["of"] == of] for of in label_set["kinds"]}
        if label_set["type"] == "running-heads":
            assert numbers["surah"] == list(range(2, 115))
            assert numbers.get("juz") == list(range(1, 31)) or numbers.get("hizb") == list(range(1, 61))
        if label_set["type"] == "page-numbers":
            assert numbers == {"digit": list(range(10))}


# Names that are wrong in label sets as main publishes them. Each set is corrected in the release of its own
# mushaf, not in that of another. An entry is one label with its wrong name: any other wrong name fails.
KNOWN_HEAD_NAMES = {
    # qalun-kfgqpc-1443: the index these heads were named from had the hamzas wrong
    ("running-heads/qalun-kfgqpc-1443", 14, "سورة ابراهيم"), ("running-heads/qalun-kfgqpc-1443", 76, "سورة الانسان"),
    ("running-heads/qalun-kfgqpc-1443", 82, "سورة الإنفطار"), ("running-heads/qalun-kfgqpc-1443", 84, "سورة الإنشقاق"),
    # warsh-kfgqpc-1442: the same index
    ("running-heads/warsh-kfgqpc-1442", 14, "سورة ابراهيم"), ("running-heads/warsh-kfgqpc-1442", 82, "سورة الإنفطار"),
    ("running-heads/warsh-kfgqpc-1442", 84, "سورة الإنشقاق"),
}


def test_running_heads_spell_the_names_as_the_print_does():
    """The hamzas that the index data once had wrong. Warsh reads surah 76 by naql and draws none."""
    want = {14: "إبراهيم", 76: "الإنسان", 82: "الانفطار", 84: "الانشقاق"}
    wrong = []
    for label_set in CATALOG["label_sets"]:
        if label_set["type"] != "running-heads":
            continue
        index = ROOT / label_set["index"]
        for label in json.loads(index.read_text())["labels"]:
            number = label.get("number")
            if label["of"] != "surah" or number not in want:
                continue
            warsh = label_set["style"] == "warsh-kfgqpc-1442" and number == 76
            text = "سورة " + ("الانسان" if warsh else want[number])
            if label["text"] != text and (label_set["id"], number, label["text"]) not in KNOWN_HEAD_NAMES:
                wrong.append((label_set["id"], number, label["text"]))
            svg = (index.parent / label["file"]).read_text()
            assert f'"{label["text"]}"' in svg, f"{label_set['id']}/{label['file']}: the metadata differs from the index"
    assert not wrong


def test_written_sets_are_complete_and_sane():
    """The names, numbers and signs of the text block: nothing missing, no two names alike."""
    for label_set in CATALOG["label_sets"]:
        kind = label_set["type"]
        if kind not in ("surah-names", "ayah-numbers", "basmalas", "text-signs"):
            continue
        labels = json.loads((ROOT / label_set["index"]).read_text())["labels"]
        numbers = {of: [label.get("number") for label in labels if label["of"] == of] for of in label_set["kinds"]}
        if kind == "surah-names":
            assert numbers == {"surah": list(range(1, 115))}, label_set["id"]
        if kind == "ayah-numbers":
            assert numbers["digit"] == list(range(10)), label_set["id"]
            assert numbers["number"] == list(range(1, len(numbers["number"]) + 1)) and len(numbers["number"]) >= 285, label_set["id"]
        if kind == "basmalas":
            # al-Fatihah's basmalah is its first ayah, and at-Tawbah has none. A print that sets the one on the
            # opening page of al-Baqarah by itself (shorter, no long stroke after the ba) has that drawing too.
            own = [2] if any(label["id"] == "basmala_opening_page" for label in labels) else []
            assert sorted(n for label in labels for n in label["before_surahs"]) == own + [n for n in range(3, 115) if n != 9]
        if kind == "text-signs":
            assert {"hizb_star", "sajdah_sign"} <= set(numbers), label_set["id"]
        drawn = {}
        for label in labels:
            width, height = label["view_box"]
            # the 1405 writing stretches the stroke after the ba of its basmalah to about 204 points
            limit = 210 if kind == "basmalas" else 170
            assert 0.5 < width < limit and 0.4 < height < 30, f"{label_set['id']}/{label['id']}: {width} x {height}"
            svg = (ROOT / label_set["index"]).parent / label["file"]
            ink = svg.read_text().split('<g class="ink"')[1]
            # a figure and the one-figure number are the same outline; nothing else may repeat
            key = (label["of"], ink)
            assert key not in drawn, f"{label_set['id']}: {label['id']} is drawn like {drawn.get(key)}"
            drawn[key] = label["id"]


def test_every_print_names_label_sets_that_exist():
    known = {label_set["id"] for label_set in CATALOG["label_sets"]}
    for layout in CATALOG["label_layouts"].values():
        for named in layout["sets"].values():
            assert named and set(named) <= known


def test_every_frame_names_the_labels_that_go_with_it():
    base = {(a["type"], a["style"]): a.get("label_layout") for a in CATALOG["assets"] if "form" not in a}
    for asset in CATALOG["assets"]:
        if asset["type"] not in ("page-frames", "margin-frames"):
            assert "label_layout" not in asset, asset["id"]
        elif "form" not in asset:
            assert asset["label_layout"] in CATALOG["label_layouts"], asset["id"]
        else:       # a further form holds its own words, or takes the labels of the frame it is a form of
            assert asset.get("label_layout") in (None, base[asset["type"], asset["style"]]), asset["id"]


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
