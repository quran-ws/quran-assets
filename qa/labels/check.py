"""`python -m qa labels DIR`: are the label files still the publisher's own outlines?

DIR holds the Illustrator page files, one flat folder or one folder per print, and the `mushafs`
folder of quran-ws/quran-svg for the sets that were taken from its pages. A page that is
not there is skipped and counted. Nothing is written.

An Illustrator file holds a PDF page. Every painted outline is read from its content stream as
it is: no flattening, no curve fitting. `origin` in the index is the place of a label's view box
on that page, so each outline of a file has to be on the page, moved by `origin`.
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from qa import ROOT
from qa.labels import TYPES, svgpage

POINTS = {"M": 1, "L": 1, "C": 3, "Z": 0}
TEXT_LAYER = "Quran Text"       # the page text itself; only the written sets are taken from it
NEAR = 0.0015                   # points; the page files and the label files keep three decimals
PAINT = {"f", "F", "f*", "B", "B*", "b", "b*"}
END = PAINT | {"S", "s", "n"}


def times(first, second):
    a, b, c, d, e, f = first
    g, h, i, j, k, l = second
    return a * g + b * i, a * h + b * j, c * g + d * i, c * h + d * j, e * g + f * i + k, e * h + f * j + l


def painted(file, skip=TEXT_LAYER):
    """Every filled outline of a page, `{commands: [points]}`, in sheet points with y down.

    The layer `skip` is not read. The written sets are part of the text block, so for them it is None."""
    import pikepdf                                      # only this check needs it: pip install pikepdf
    with pikepdf.open(file) as pdf:
        page = pdf.pages[0]
        left, _, _, top = (float(v) for v in page.MediaBox)
        out = defaultdict(list)

        def run(stream, resources, matrix, layers):
            properties = resources.get("/Properties") or {}
            stack, layers, commands, points, at = [], list(layers), "", [], (0.0, 0.0)

            def put(command, *pairs):
                nonlocal commands, at
                commands += command
                for x, y in pairs:
                    a, b, c, d, e, f = matrix
                    points.append((x * a + y * c + e - left, top - (x * b + y * d + f)))
                    at = (x, y)

            for instruction in pikepdf.parse_content_stream(stream):
                name, given = str(instruction.operator), instruction.operands
                if name in ("m", "l", "c", "v", "y", "re"):
                    v = [float(x) for x in given]
                    if name == "re":
                        x, y, w, h = v
                        put("M", (x, y)), put("L", (x + w, y)), put("L", (x + w, y + h)), put("L", (x, y + h))
                        commands += "Z"
                    elif name == "v":
                        put("C", at, (v[0], v[1]), (v[2], v[3]))
                    elif name == "y":
                        put("C", (v[0], v[1]), (v[2], v[3]), (v[2], v[3]))
                    else:
                        put({"m": "M", "l": "L", "c": "C"}[name], *zip(v[::2], v[1::2]))
                elif name == "h":
                    commands += "Z"
                elif name in END:
                    if name in PAINT and commands:
                        for part, own in subpaths(commands, points):
                            out[part].append(own)
                    commands, points = "", []
                elif name == "cm":
                    matrix = times([float(x) for x in given], matrix)
                elif name == "q":
                    stack.append(matrix)
                elif name == "Q" and stack:
                    matrix = stack.pop()
                elif name == "BDC":
                    known = properties.get(str(given[1])) if isinstance(given[1], pikepdf.Name) else None
                    layers.append(str(known.get("/Name", "")) if known is not None else "")
                elif name == "BMC":
                    layers.append("")
                elif name == "EMC" and layers:
                    layers.pop()
                elif name == "Do":
                    inner = resources.XObject[given[0]]
                    if inner.get("/Subtype") == "/Form" and (skip is None or skip not in layers):
                        own = [float(v) for v in inner.get("/Matrix", [1, 0, 0, 1, 0, 0])]
                        run(inner, inner.get("/Resources", resources), times(own, matrix), layers)

        run(page, page.Resources, (1, 0, 0, 1, 0, 0), [])
    return out


def subpaths(commands, points):
    out, at = [], 0
    for part in re.findall(r"M[^M]*", commands):
        count = sum(POINTS[c] for c in part)
        out.append((part.rstrip("Z"), points[at:at + count]))
        at += count
    return out


def drawn(svg):
    """The outlines of a label file, in its own units."""
    out = []
    for data in re.findall(r'<path [^>]*\bd="([^"]+)"', svg):
        found = re.findall(r"([MLCZ])([^MLCZ]*)", data)
        if re.search(r"[^MLCZ0-9. \\-]", data):
            raise ValueError(f"path data not handled in {data[:60]!r}")
        numbers = [float(v) for _, text in found for v in text.split()]
        out += subpaths("".join(c for c, _ in found), list(zip(numbers[::2], numbers[1::2])))
    return out


def same(label, file, page):
    """True when every outline of the file stands on the page where the index says."""
    x, y = label["source"]["origin"]
    outlines = drawn(file.read_text())
    return bool(outlines) and all(
        any(all(abs(px - x - qx) < NEAR and abs(py - y - qy) < NEAR for (px, py), (qx, qy) in zip(points, other))
            for points in page[commands])
        for commands, other in outlines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="qa labels", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pages", type=Path, help="folder with the Illustrator page files")
    args = parser.parse_args(argv)
    at_hand = {file.name: file for file in args.pages.rglob("*.ai")}
    # a page of quran-svg is named by its mushaf too: `warsh/kfgqpc/svg/050.svg`
    at_hand.update({"/".join(file.parts[-4:]): file for file in args.pages.rglob("*/kfgqpc/svg/*.svg")})
    by_page, skipped, wrong, right = defaultdict(list), 0, [], 0
    for kind in TYPES:
        for index in sorted((ROOT / "assets" / kind).glob("*/labels.json")):
            for label in json.loads(index.read_text())["labels"]:
                by_page[label["source"]["file"]].append((label, index.parent / label["file"]))
    for name, labels in sorted(by_page.items()):
        if name not in at_hand:
            skipped += len(labels)
            continue
        if hashlib.sha256(at_hand[name].read_bytes()).hexdigest() != labels[0][0]["source"]["sha256"]:
            wrong += [f"{name}: not the page file the labels were taken from"]
            continue
        kinds = {file.parts[-3] for _, file in labels}
        skip = None if kinds & {"surah-names", "ayah-numbers", "basmalas", "text-signs"} else TEXT_LAYER
        page = svgpage.painted(at_hand[name]) if name.endswith(".svg") else painted(at_hand[name], skip)
        for label, file in labels:
            if same(label, file, page):
                right += 1
            else:
                wrong.append(f"{file.relative_to(ROOT)}: differs from {name}")
    for problem in wrong:
        print("FAIL:", problem)
    print(f"{right} labels are the outlines of their page file, {len(wrong)} problems, {skipped} skipped (no page file)")
    return int(bool(wrong))


if __name__ == "__main__":
    raise SystemExit(main())
