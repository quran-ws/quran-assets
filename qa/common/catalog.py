"""catalog.json — one machine-readable entry per asset, generated from the meta.json files.

Consumers (apps, the demo, `qa dist`) read this; nothing here is maintained by hand.
Schema: tests/catalog.schema.json, validated by `python -m qa validate`.
"""
import json
import time
from collections import Counter
from pathlib import Path

from qa import ROOT, PKG, split_style

SLOT_ROLE = {"surah-headers": "surah-name", "page-frames": "text-area", "margin-frames": "margin-mark", "ayah-markers": "ayah-number", "opening-frames": "text-area",
             "title-pages": "text-area", "covers": "text-area", "end-pieces": "text-area", "back-matter": "text-area"}
LICENSES = {k: v for k, v in json.loads((PKG / "licenses.json").read_text()).items() if not k.startswith("_")}


def aspect(view_box):
    """width / height of the viewBox, so an app can reserve the box before loading the SVG."""
    _, _, w, h = (float(v) for v in view_box.split())
    return round(w / h, 6)


def slices(geometry, directory):
    """The pieces of a frame. Their numbers are in drawing units; `scale` turns one into a unit
    of the finished file."""
    return {**geometry, "files": {name: f"{directory}/{relative}" for name, relative in geometry["files"].items()}}


def slots(m, typ):
    """Where an app draws: the box from `meta.json`, or several for a page frame."""
    boxes = m.get("slots") or ([dict(zip("xywh", map(float, m["slot"].split())), role=SLOT_ROLE[typ])] if m.get("slot") else [])
    # `r`: the largest circle that fits the marker's interior, for an app that would rather
    # place a round badge than a box. Font markers only.
    circle = {"r": float(m["slot_circle"]["r"])} if m.get("slot_circle") else {}
    return [{"role": b["role"], **({"page": b["page"]} if "page" in b else {}), "x": b["x"], "y": b["y"], "w": b["w"], "h": b["h"],
             "cx": b["x"] + b["w"] / 2, "cy": b["y"] + b["h"] / 2, **circle} for b in boxes]


def sources(m, lineage):
    """One entry per thing the asset was made from: a mushaf scan, or each source font.

    A font marker can have several -- one deduplicated outline shared by several weights of
    a family, or by several families -- and each carries its own licence, which is what lets
    `license_key` decide per asset rather than per lineage.
    """
    provenance = m.get("provenance") or {}
    if lineage == "font":
        return [{k: v for k, v in s.items() if v is not None} for s in provenance.get("sources", [])]
    scans = [provenance, *m.get("more_sources", ())]
    return [{"kind": "mushaf-scan", **{k: v for k, v in scan.items() if k != "pipeline"}} for scan in scans]


def label_sets():
    """One entry per set of labels: many small files that share a type, a print and a licence."""
    out = []
    for index in sorted((ROOT / "assets").glob("*/*/labels.json")):
        m = json.loads(index.read_text())
        typ, style = index.parent.parent.name, index.parent.name
        out.append({"id": f"{typ}/{style}", "type": typ, "style": style, "lineage": m.get("lineage", "vector"), "units": "points",
                    "riwayah": m["riwayah"], "index": str(index.relative_to(ROOT)), "count": len(m["labels"]),
                    "kinds": dict(Counter(label["of"] for label in m["labels"])), "sources": m["sources"],
                    "license": dict(LICENSES[m.get("license_key", "vector")])})
    return out


def write_catalog():
    """assets/catalog.json: every generated asset with its provenance, for apps and audits."""
    items = []
    for meta in sorted([*(ROOT / "assets").glob("*/*/meta.json"), *(ROOT / "assets").glob("*/*/*/meta.json")]):
        m = json.load(open(meta)); d = "assets/" + str(meta.parent.relative_to(ROOT / "assets"))
        typ, style, *form = meta.parent.relative_to(ROOT / "assets").parts    # a further form of an asset stands in its folder
        lineage, _ = split_style(style)
        crop_name = "source.svg" if lineage == "font" else None
        crop = crop_name or ("source.jpg" if (meta.parent / "source.jpg").exists() else "source.png")
        items.append({"id": "/".join([typ, style, *form]), "type": typ, "style": style, **({"form": form[0]} if form else {}), "lineage": lineage, "units": "normalized-100",
                      "riwayah": m.get("riwayah"), "viewBox": m.get("viewBox"), "aspect": aspect(m.get("viewBox")),
                      "variants": {k: f"{d}/{k}.svg" for k in ("color", "grey", "mono", "line", "color-2", "grey-2", "mono-2", "line-2", "color-3", "mono-3", "line-3") if (meta.parent / f"{k}.svg").exists()},
                      **({"source_crop": f"{d}/{crop}"} if (meta.parent / crop).exists() else {}),   # a print we may not show has none
                      "palette": [{"name": p["class"], "hex": p["hex"], **{k: True for k in ("stroke", "shade") if p.get(k)}} for p in m.get("palette", [])],
                      **({"opening": m["opening"]} if m.get("opening") else {}),
                      "stroke_widths_px": m.get("stroke_widths_px"),
                      "slots": slots(m, typ),
                      "symmetry": m.get("symmetry", {}).get("folds"),
                      **({"font": m["font"]} if m.get("font") else {}),
                      **({"slices": {**slices(m["slices"], d), **({"grey": m["grey"]} if m.get("grey") else {})}} if m.get("slices") else {}),
                      **({"parts": {k: {**v, "file": f"{d}/{v['file']}"} for k, v in m["parts"].items()}, "pages": m["pages"]} if m.get("parts") else {}),
                      **({"label_layout": m["label_layout"]} if m.get("label_layout") else {}),
                      "sources": sources(m, lineage),
                      "license": dict(LICENSES[m.get("license_key", lineage)]),
                      "pipeline_commit": (m.get("provenance") or {}).get("pipeline"),
                      **{k: m[k] for k in ("label_layout_own", "ring_scale") if m.get(k)}})
    layouts = PKG / "label-layouts.json"
    json.dump({"generated": time.strftime("%Y-%m-%d"), "schema": "quran-assets/catalog@1", "count": len(items), "assets": items,
               "label_sets": label_sets(), "label_layouts": json.loads(layouts.read_text())["layouts"] if layouts.exists() else {}},
              open(ROOT / "catalog.json", "w"), indent=2, ensure_ascii=False)
    return len(items)



if __name__ == "__main__":
    print(f"catalog: {write_catalog()} assets -> catalog.json")
