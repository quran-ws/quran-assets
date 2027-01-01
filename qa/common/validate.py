"""`python -m qa validate` — the checks CI runs before anything ships.

Three groups, all of them cheap and offline:
  * catalog.json against tests/catalog.schema.json, and every path in it exists;
  * the SVG contract from docs/CONVENTIONS.md, checked on the delivered files;
  * licensing: no asset may claim `confirmed` without evidence in sources/licenses/.
Geometry and rendering quality are not checked here — that is `qa quality`.
"""
import json
import re
import xml.etree.ElementTree as ET

from jsonschema import Draft202012Validator

from qa import ROOT
from qa.common.variants import problems_of as variant_problems
from qa.labels import TYPES as LABEL_TYPES

NS = "{http://www.w3.org/2000/svg}"
SCHEMA = ROOT / "tests/catalog.schema.json"
COLOUR_GROUPS = {"slot", "line", "ink"}


def _same_box(a, b, tolerance=0.01):
    """SVGO rounds coordinates, so compare the numbers, not the strings."""
    if not a or not b:
        return False
    first, second = [float(v) for v in a.split()], [float(v) for v in b.split()]
    return len(first) == len(second) == 4 and all(abs(x - y) <= tolerance for x, y in zip(first, second))


def _classes(svg_root):
    return [g.get("class") for g in svg_root.iter(NS + "g") if g.get("class")]


def check_catalog(catalog, problems):
    validator = Draft202012Validator(json.loads(SCHEMA.read_text()))
    for error in sorted(validator.iter_errors(catalog), key=lambda e: list(e.path)):
        problems.append(f"catalog{list(error.path)}: {error.message}")
    if catalog.get("count") != len(catalog.get("assets", [])):
        problems.append("catalog: count does not match the number of entries")
    ids = [a["id"] for a in catalog.get("assets", []) + catalog.get("label_sets", [])]
    if len(set(ids)) != len(ids):
        problems.append("catalog: duplicate asset ids")


def check_svg(asset, problems):
    """The SVG contract: one recolourable group per palette entry, declared slot, no fixed size."""
    for variant, relative in asset["variants"].items():
        path = ROOT / relative
        if not path.exists():
            problems.append(f"{asset['id']}: missing {relative}")
            continue
        root = ET.parse(path).getroot()
        if not _same_box(root.get("viewBox"), asset["viewBox"]):
            problems.append(f"{asset['id']}/{variant}: viewBox differs from the catalog")
        if root.get("width") or root.get("height"):
            problems.append(f"{asset['id']}/{variant}: width/height must be left to CSS")
        if asset["units"] == "normalized-100" and not root.get("viewBox", "").endswith(" 100"):
            problems.append(f"{asset['id']}/{variant}: normalized-100 assets must have viewBox height 100")
        for attribute in ("data-style", "data-lineage", "data-asset", "data-variant"):
            if not root.get(attribute):
                problems.append(f"{asset['id']}/{variant}: root is missing {attribute}")
        if root.get("data-style") != asset["style"]:
            problems.append(f"{asset['id']}/{variant}: data-style is {root.get('data-style')!r}, not the style id")
        # A font-derived asset has no mushaf, so data-mushaf is scan-only rather than universal.
        if asset["lineage"] == "scan" and not root.get("data-mushaf"):
            problems.append(f"{asset['id']}/{variant}: a scan asset must carry data-mushaf")
        if asset["lineage"] != "scan" and root.get("data-mushaf"):
            problems.append(f"{asset['id']}/{variant}: data-mushaf on a {asset['lineage']}-derived asset")
        if asset["slots"] and not root.get("data-slot"):
            problems.append(f"{asset['id']}/{variant}: root is missing data-slot")
        classes = _classes(root)
        for group in root.iter(NS + "g"):
            cls = group.get("class")
            if cls and group.get("data-part") != cls:
                problems.append(f"{asset['id']}/{variant}: <g class=\"{cls}\"> is missing a matching data-part")
        # A slot *group* is a scan thing. A traced cartouche leaves its middle empty, so a
        # transparent group there is real geometry the app can fill. A font marker's interior
        # is painted solid by its base fill, so a rect behind the artwork is invisible and one
        # in front would cover it -- measured, not assumed: 0 of 5 probed designs showed any of
        # it. Those ship the number box as data-slot and catalog slots[] only.
        if asset["lineage"] == "scan" and "slot" not in classes and asset["slots"]:
            problems.append(f"{asset['id']}/{variant}: no slot group")
        if variant.split("-")[0] in ("color", "grey"):
            expected = {p["name"] for p in asset["palette"]}
            found = {c for c in classes if c in expected or re.fullmatch(r"[cs][0-9]+", c)}
            paged = any(slot.get("page", 1) > 1 for slot in asset["slots"])     # the palette is all pages' together
            if found != expected and not (paged and found <= expected):
                problems.append(f"{asset['id']}/{variant}: groups {sorted(found)} do not match palette {sorted(expected)}")
        if variant.split("-")[0] == "mono" and "ink" not in classes:
            problems.append(f"{asset['id']}/mono: no ink group")
        if variant.split("-")[0] == "line" and "line" not in classes:
            problems.append(f"{asset['id']}/line: no line group")


def check_slices(asset, problems):
    """Every piece of a frame is there and says what it is."""
    for name, relative in (asset.get("slices") or {}).get("files", {}).items():
        path = ROOT / relative
        if not path.exists():
            problems.append(f"{asset['id']}: missing {relative}")
            continue
        root = ET.parse(path).getroot()
        if (root.get("data-slice"), root.get("data-style")) != (name, asset["style"]):
            problems.append(f"{asset['id']}: {relative} is marked as another piece")
        for group in root.findall(NS + "g"):
            if group.get("class") != group.get("data-part") or not (group.get("data-layer") or "").isdigit():
                problems.append(f"{asset['id']}: a group of {relative} has no part or no layer")


def check_parts(asset, problems):
    """Every part of a sheet is there, and every page is made of parts that it has."""
    parts = asset.get("parts") or {}
    for name, part in parts.items():
        path = ROOT / part["file"]
        if not path.exists():
            problems.append(f"{asset['id']}: missing {part['file']}")
            continue
        for group in ET.parse(path).getroot().findall(NS + "g"):
            if group.get("class") != group.get("data-part") or not (group.get("data-layer") or "").isdigit():
                problems.append(f"{asset['id']}: a group of {part['file']} has no part or no layer")
    for page in asset.get("pages", []):
        if not set(page) <= set(parts):
            problems.append(f"{asset['id']}: a page names a part that is not there: {page}")


def check_label_set(label_set, problems):
    """One set of labels: the index and the files say the same, and the ink takes any colour."""
    directory = (ROOT / label_set["index"]).parent
    index = json.loads((ROOT / label_set["index"]).read_text())
    if label_set["type"] not in LABEL_TYPES or label_set["style"] != index["style"]:
        problems.append(f"{label_set['id']}: the index belongs to another set")
    named = [label["file"] for label in index["labels"]]
    present = sorted(p.name for p in directory.glob("*.svg"))
    if sorted(named) != present:
        problems.append(f"{label_set['id']}: index and folder differ: {sorted(set(named) ^ set(present))[:5]}")
    for label in index["labels"]:
        path = directory / label["file"]
        if not path.exists():
            continue
        root = ET.parse(path).getroot()
        where = f"{label_set['id']}/{label['file']}"
        if not _same_box(root.get("viewBox"), "0 0 {} {}".format(*label["view_box"])):
            problems.append(f"{where}: viewBox differs from the index")
        if _classes(root) != ["ink"] or root.find(NS + "g").get("fill") != "currentColor":
            problems.append(f"{where}: a label is one ink group in currentColor")
        if (root.get("data-style"), root.get("data-lineage")) != (label_set["style"], label_set["lineage"]):
            problems.append(f"{where}: root does not name its set")


def evidence_for(asset):
    """Where a 'confirmed' claim has to be backed up, and whether it is.

    Per style for a scan asset or a label set -- written permission is per mushaf. Per source family for a
    font one: one OFL text covers every weight and every design taken from that family, and
    40 copies of the same licence would be 40 chances to let them drift apart. Every source
    must be covered, so one unverified family in a multi-source outline cannot hide behind
    a verified sibling.
    """
    directory = ROOT / "sources/licenses"
    if asset["lineage"] in ("scan", "vector"):
        return [f"{asset['style']}.txt"], (directory / f"{asset['style']}.txt").exists()
    wanted = [f"{re.sub(r'[^a-z0-9]+', '', s['family'].lower())}.txt" for s in asset["sources"] if s.get("family")]
    wanted = sorted(set(wanted))
    return wanted, bool(wanted) and all((directory / name).exists() for name in wanted)


def check_license(asset, problems):
    licence = asset["license"]
    wanted, satisfied = evidence_for(asset)
    if licence["status"] == "confirmed" and not satisfied:
        missing = ", ".join(n for n in wanted if not (ROOT / "sources/licenses" / n).exists()) or "no source family named"
        problems.append(f"{asset['id']}: license claims 'confirmed' but sources/licenses/{{{missing}}} is missing")
    if not asset["sources"]:
        problems.append(f"{asset['id']}: no source recorded, so the license cannot be traced")


# every key of meta.json, of its `slices` and of the objects in them: each is described in docs/CONVENTIONS.md
META = set("""mushaf riwayah asset style variant form lineage source provenance more_sources page pages page_px boxes pick slot_px
    slot_fill viewBox slot slots slot_circle palette mono_classes mono_paths source_parts stroke_widths_px symmetry ground
    differences notes note redraw parts slices grey label_layout no_page_frame license_key generated font left_out left_out_note opening
    label_layout_own ring_scale""".split())
SLICES = set("""files scale solid holes printed outset inset axis axis_side repeat repeat_short repeat_side lengths cut run plaque
    stretch width cap foot join pair text points pointed one_outline printed_page turned left_page""".split())
INNER = {"run": set("top side bottom steps axis_side spare after drop even text over".split()),
         "plaque": set("end least name number text outset".split()),
         "printed": set("top side bottom ends length sajdah two".split()),
         "turned": set("top right bottom left".split())}


def check_keys(problems):
    for path in sorted([*(ROOT / "assets").glob("*/*/meta.json"), *(ROOT / "assets").glob("*/*/*/meta.json")]):
        meta = json.loads(path.read_text())
        slices = meta.get("slices") or {}
        unknown = [*(set(meta) - META), *(f"slices.{k}" for k in set(slices) - SLICES),
                   *(f"slices.{name}.{k}" for name, keys in INNER.items() if isinstance(slices.get(name), dict)
                     for k in set(slices[name]) - keys)]
        if unknown:
            problems.append(f"{path.parent.relative_to(ROOT / 'assets')}: meta.json keys that docs/CONVENTIONS.md does not describe: {sorted(unknown)}")


def check_seams(problems):
    """In every frame and heading put together from slices, the lines of one piece go on in the next
    (qa/frame/joins.py; about five seconds for all of them)."""
    from qa.frame import joins
    for name, job, measure in joins.measurable():
        meetings, seen, wrong = measure(job)
        if meetings and not seen:
            wrong = [*wrong, "no line found at any seam"]
        problems += [f"{name}: {line}" for line in wrong]


def main():
    catalog = json.loads((ROOT / "catalog.json").read_text())
    problems = []
    check_catalog(catalog, problems)
    check_keys(problems)
    check_seams(problems)
    for asset in catalog.get("assets", []):
        if (ROOT / asset.get("source_crop", "")).exists() is False:
            problems.append(f"{asset['id']}: missing {asset.get('source_crop')}")
        check_svg(asset, problems)
        check_slices(asset, problems)
        check_parts(asset, problems)
        check_license(asset, problems)
    problems += variant_problems()
    for label_set in catalog.get("label_sets", []):
        check_label_set(label_set, problems)
        check_license(label_set, problems)
    for problem in problems:
        print("FAIL:", problem)
    print(f"{len(catalog.get('assets', []))} assets and {len(catalog.get('label_sets', []))} label sets checked, {len(problems)} problems")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
