"""grey is made from color.svg by rule, and no item with colours misses a variant unannounced."""
import json
import re

from qa import ROOT
from qa.common import variants

CATALOG = json.loads((ROOT / "catalog.json").read_text())


def test_the_greys_keep_lightness_order_and_stand_apart():
    colours = {"#ffffff": 9, "#fff8e7": 5, "#d6ad43": 4, "#48a39b": 3, "#0b7771": 2, "#083a3a": 1}
    table = variants.table(colours, {})
    light = lambda c: variants.lab(c)[0]
    assert all(len({c[1:3], c[3:5], c[5:7]}) == 1 for c in table.values())
    ordered = sorted(colours, key=light)
    greys = [light(table[c]) for c in ordered]
    assert all(b - a >= variants.GAP - 0.5 for a, b in zip(greys, greys[1:])), greys
    assert abs(greys[0] - light(ordered[0])) < 0.5 and table["#ffffff"] == "#ffffff"


def test_nothing_is_missing_and_no_grey_is_stale():
    assert variants.problems_of() == []


def test_the_catalog_lists_the_greys_and_only_paints_differ():
    paint = lambda s: re.sub(r'(fill|stroke|stop-color)="#[0-9a-fA-F]+"', r'\1=""', s.split("</metadata>")[-1])
    shown = lambda s: re.sub(r'(<g class="tint"[^>]*?) display="none">', r'\1>', s)     # a printed tint: hidden in grey
    seen = 0
    for asset in CATALOG["assets"]:
        for name, path in asset["variants"].items():
            if not name.startswith("grey"):
                continue
            seen += 1
            grey = (ROOT / path).read_text()
            color = (ROOT / asset["variants"][name.replace("grey", "color")]).read_text()
            page = name[len("grey"):]
            renamed = paint(grey).replace("-grey", "-color").replace(f'data-variant="grey{page}"', f'data-variant="color{page}"')
            assert shown(renamed) == shown(paint(color)), path
            assert not variants.TINT_SHOWN.search(grey), path
            flat, stops = variants.paints(grey)
            assert all(c[1:3] == c[3:5] == c[5:7] for c in flat + stops), path
    assert seen


def test_a_missing_variant_is_found(tmp_path):
    folder = tmp_path / "assets/covers/mushaf-x"
    folder.mkdir(parents=True)
    (folder / "color.svg").write_text('<svg data-variant="color"><path fill="#aa0000"/><path fill="#00aa00"/></svg>')
    assert variants.make(tmp_path)[0] == 1
    found = variants.problems_of(tmp_path)
    assert len(found) == 2 and "mono" in found[0] and "line" in found[1], found
    (folder / "grey.svg").unlink()
    assert any("grey" in p for p in variants.problems_of(tmp_path))
