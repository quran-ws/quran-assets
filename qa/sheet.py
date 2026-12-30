"""Whole leaves that stand outside the text: title pages, covers, end pieces and the design of the pages after an-Nas.

A sheet is made of parts (frame, corners, panels, medallion, written title, table), each one drawing in
slices/<part>.svg, all in one box. A part that is the same in all four quarters holds only its upper left
quarter; the finished files mirror it with `<use>`. A page lists its parts, bottom first. The job field
is `sheet`, not `drawing`: nothing is put together at another size.
"""
import json
from dataclasses import replace
import time

from qa import ROOT, TYPE_DIR, git_rev, load_jobs, style_id
from qa.frame import path, pieces

ASSETS = ("title-page", "cover", "end-piece", "back-matter")
INK = "currentColor"


def jobs(asset=None, mushaf=None):
    return [job for job in load_jobs()["jobs"] if "sheet" in job and asset in (None, job["asset"]) and mushaf in (None, job["mushaf"])]


def folder(job):
    return ROOT / "assets" / TYPE_DIR[job["asset"]] / style_id("scan", job["mushaf"])


def one_shape(layers):
    """In a part of a sheet the paths of one group are one shape, holes included (in a frame's piece a
    further path is painted over the first)."""
    out = []
    for layer in layers:
        if layer.patch:
            out[-1] = replace(out[-1], paths=out[-1].paths + layer.paths)
        else:
            out.append(layer)
    return out


def read_parts(job):
    return {name: one_shape(pieces.read((folder(job) / "slices" / f"{name}.svg").read_text())) for name in job["sheet"]["parts"]}


def dark(colour):
    return colour.startswith("#") and sum(int(colour[i:i + 2], 16) for i in (1, 3, 5)) < 270


def one_colour(layers, variant):
    """`line`: the black lines. `mono`: the lines and the darkest fields."""
    keep = [layer for layer in layers if layer.part == "line" or variant == "mono" and layer.kind == "fill" and dark(layer.color)]
    part = "line" if variant == "line" else "ink"
    return [pieces.Layer(layer.order, part, "fill", INK, layer.paths) for layer in keep]


def matrices(mirror):
    n = pieces.number
    if not mirror:
        return [None]
    x, y = (2 * v for v in mirror)
    return [None, f"matrix(-1 0 0 1 {n(x)} 0)", f"matrix(1 0 0 -1 0 {n(y)})", f"matrix(-1 0 0 -1 {n(x)} {n(y)})"]


def page_svg(job, drawn, number, variant, attributes, provenance):
    geometry = job["sheet"]
    x, y, w, h = geometry["box"]
    scale, n = 100 / h, pieces.number
    places = [place for place in geometry["places"] if place.get("page", 1) == number]
    slots = [(p["role"], (p["box"][0] - x) * scale, (p["box"][1] - y) * scale, p["box"][2] * scale, p["box"][3] * scale) for p in places]
    name = variant if number == 1 else f"{variant}-{number}"
    attributes = {**attributes, "data-variant": name, **({"data-page": str(number)} if len(geometry["pages"]) > 1 else {}),
                  "data-slot": " ".join(n(v, 4) for v in slots[0][1:]), "viewBox": f"0 0 {n(w * scale, 4)} 100"}
    defs, body = [], []
    for part in geometry["pages"][number - 1]:
        if variant != "color" and part in geometry.get("flat", []):
            continue                                  # the flat colour of a binding: not part of the line drawing
        if variant not in geometry.get("only", {}).get(part, variant):
            continue                                  # a part made for one drawing: the line form of shapes that have no black line
        layers = drawn[part] if variant == "color" else one_colour(drawn[part], variant)
        if job.get("one_outline"):                           # a sheet that asks for it; others overlap on purpose at their mirror joints
            path.ONE_OUTLINE = True
            layers = pieces.welded(layers)
            path.ONE_OUTLINE = False
        if not layers:
            continue
        ident = f"g-{attributes['data-asset']}-{attributes['data-style']}-{name}-{part}"
        gradients, groups = pieces.layers_svg(layers, ident, digits=1)
        defs += gradients
        copies = matrices(geometry["parts"][part].get("mirror"))
        if len(copies) == 1:
            body.append("".join(groups))
        else:
            defs.append(f'<g id="{ident}">' + "".join(groups) + "</g>")
            body += [f'<use href="#{ident}"' + (f' transform="{m}"' if m else "") + "/>" for m in copies]
    if variant == "color":                            # every page offers every recolourable class of the asset
        found = "".join(body) + "".join(defs)
        body += [f'<g class="{e["class"]}" data-part="{e["class"]}"' + ("" if e.get("shade") else f' fill="{e["hex"]}"') + "></g>"
                 for e in palette(drawn) if e["class"] not in ("slot", "line") and f'class="{e["class"]}"' not in found]
    _, tx, ty, tw, th = (places[0]["role"], *places[0]["box"])
    area = [([((tx, ty), (tx + tw, ty)), ((tx + tw, ty), (tx + tw, ty + th)), ((tx + tw, ty + th), (tx, ty + th)), ((tx, ty + th), (tx, ty))], True)]
    out = (["<defs>" + "".join(defs) + "</defs>"] if defs else []) + [
        f'<g transform="scale({n(scale, 6)}) translate({n(-x)} {n(-y)})">',
        f'<g class="slot" data-part="slot" fill="none"><path d="{path.write(area)}"/></g>', "".join(body), "</g>"]
    return pieces.root_svg(attributes, provenance, out), slots


def palette(drawn):
    out = {"slot": {"class": "slot", "hex": "none", "paths": 1}}
    for layers in drawn.values():
        for layer in layers:
            entry = out.setdefault(layer.part, {"class": layer.part, "hex": layer.color, "paths": 0, **({"shade": True} if layer.kind == "shade" else {})})
            entry["paths"] += 1
    order = lambda c: ({"slot": 0, "c": 1, "s": 2, "line": 3}["line" if c == "line" else "slot" if c == "slot" else c[0]], int(c[1:]) if c[1:].isdigit() else 0)
    return [out[c] for c in sorted(out, key=order)]


def write(job):
    asset, mushaf, directory = job["asset"], job["mushaf"], folder(job)
    geometry = job["sheet"]
    old = json.loads((directory / "meta.json").read_text()) if (directory / "meta.json").exists() else {}
    provenance = {**job["provenance"], "pipeline": "quran-assets " + git_rev()}
    common = {"data-style": style_id("scan", mushaf), "data-lineage": "scan", "data-mushaf": mushaf, "data-asset": asset,
              "data-source-file": provenance["file"], "data-source-page": str(provenance["pdf_page"]),
              "data-source-box": " ".join(map(str, provenance["crop_box_px"]))}
    if provenance.get("url"):
        common["data-source-url"] = provenance["url"]
    common["data-symmetry"] = "1"
    drawn = read_parts(job)
    every = []
    for number in range(1, len(geometry["pages"]) + 1):
        for variant in ("color", "line", "mono"):
            text, slots = page_svg(job, drawn, number, variant, common, provenance)
            name = variant if number == 1 else f"{variant}-{number}"
            (directory / f"{name}.svg").write_text(text)
        every.append(slots)
    _, _, w, h = geometry["box"]
    r = lambda v: round(v, 4)
    meta = {
        "mushaf": mushaf, "asset": asset, "page": provenance["pdf_page"], "source": provenance["file"],
        "riwayah": provenance["riwayah"], "generated": old.get("generated", time.strftime("%Y-%m-%d %H:%M")),
        "provenance": provenance, "more_sources": job.get("more_sources", []), "symmetry": {"folds": 1}, "stroke_widths_px": [],
        "viewBox": f"0 0 {pieces.number(w * 100 / h, 4)} 100", "slot": " ".join(pieces.number(v, 4) for v in every[0][0][1:]),
        "slots": [{"role": role, **dict(zip("xywh", map(r, box))), **({"page": number} if len(every) > 1 else {})}
                  for number, found in enumerate(every, 1) for role, *box in found],
        "palette": palette(drawn), "mono_paths": 1,
        "parts": {name: {"file": f"slices/{name}.svg", "mirrored": bool(part.get("mirror"))} for name, part in geometry["parts"].items()},
        "pages": geometry["pages"],
        **({"left_out": job["left_out"], "left_out_note": job.get("_note", "")} if job.get("left_out") else {}),
        **({"license_key": job["license_key"]} if "license_key" in job else {}),
    }
    (directory / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta


def build(mushaf=None, asset=None):
    todo = jobs(asset, mushaf)
    for job in todo:
        started = time.time()
        write(job)
        print(f"[{job['mushaf']} / {job['asset']}] {time.time() - started:.1f}s")
    return todo
