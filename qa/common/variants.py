"""`python -m qa variants` — every item with colours comes as color, grey, mono and line.

grey is made here, from color.svg: the same paths, order and transparency, with each fill,
stroke and gradient stop replaced by the neutral grey of the same CIE L*. Colours that would
come closer than GAP are pushed apart, always the same way; their order never changes, so
the darkest stays the darkest, and white stays white.

mono and line are drawings, not recolourings: the builder of an item makes them. This command
lists what is missing; `qa validate` fails on it unless qa/variant-exceptions.json says why.

An item with one paint is one ink by nature and needs none of this.
"""
import fnmatch
import json
import re
from collections import Counter

from qa import ROOT, PKG

GAP = 8.0           # the least difference in L* between two colours that are to stay apart
SAME = 4.0          # colours closer than this (CIE76) are one colour printed unevenly
NAMES = ("color", "grey", "mono", "line")
PAINT = re.compile(r'\b(fill|stroke|stop-color)="(#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3}))"')
METADATA = re.compile(r"(<metadata>.*?</metadata>)", re.S)
EXCEPTIONS = PKG / "variant-exceptions.json"


def full(colour):
    """'#ABC' and '#AABBCC' -> '#aabbcc'."""
    colour = colour.lower()
    return "#" + "".join(c * 2 for c in colour[1:]) if len(colour) == 4 else colour


def _linear(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def lab(colour):
    r, g, b = (_linear(int(colour[i:i + 2], 16)) for i in (1, 3, 5))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def grey_of(lightness):
    """The neutral sRGB colour of a CIE L*."""
    y = ((lightness + 16) / 116) ** 3 if lightness > 8 else lightness * 27 / 24389
    v = 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055
    return "#" + "%02x" % max(0, min(255, round(v * 255))) * 3


def spread(lightness):
    """Ascending L* values, moved as little as needed to stand GAP apart. The first stays."""
    n = len(lightness)
    if n < 2:
        return list(lightness)
    top = 100.0 if lightness[-1] >= 99 else max(lightness[-1], 96.0)
    gap = min(GAP, (top - lightness[0]) / (n - 1))
    out = list(lightness)
    for i in range(1, n):
        out[i] = max(out[i], out[i - 1] + gap)
    out[-1] = 100.0 if lightness[-1] >= 99 else min(out[-1], top)     # white is left white
    for i in range(n - 2, 0, -1):
        out[i] = min(out[i], out[i + 1] - gap)
    return out


def table(flat, stops):
    """{colour: grey} for one item. `flat` counts its fills and strokes, `stops` its gradients."""
    source = flat or stops
    groups = []                                         # [the most used colour, all colours]
    for colour, _ in sorted(source.items(), key=lambda kv: (-kv[1], kv[0])):
        for group in groups:
            if sum((a - b) ** 2 for a, b in zip(lab(colour), lab(group[0]))) < SAME ** 2:
                group[1].append(colour)
                break
        else:
            groups.append([colour, [colour]])
    groups.sort(key=lambda g: (lab(g[0])[0], g[0]))
    was = [lab(g[0])[0] for g in groups]
    now = spread(was)
    out = {colour: grey_of(new) for group, new in zip(groups, now) for colour in group[1]}
    # A gradient stop between two flat colours takes the lightness between their greys, so a
    # shade stays smooth and keeps its place among the flat parts.
    knots = {}
    for a, b in zip(was, now):
        knots.setdefault(a, []).append(b)
    knots = sorted((a, sum(b) / len(b)) for a, b in knots.items())
    if knots and knots[0][0] > 0:
        knots.insert(0, (0.0, 0.0))
    if knots and knots[-1][0] < 100:
        knots.append((100.0, 100.0))
    for colour in stops:
        if colour not in out:
            x = lab(colour)[0]
            x = min(max(x, 0.0), 100.0)
            (x0, y0), (x1, y1) = next(p for p in zip(knots, knots[1:]) if x <= p[1][0] + 1e-9)
            out[colour] = grey_of(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return dict(sorted(out.items()))


def paints(text):
    """(fills and strokes, gradient stops) of a drawing, counted."""
    flat, stops = Counter(), Counter()
    for attribute, colour in PAINT.findall(METADATA.sub("", text)):
        (stops if attribute == "stop-color" else flat)[full(colour)] += 1
    return flat, stops


TINT_SHOWN = re.compile(r'(<g class="tint" data-part="tint"(?![^>]*display=)[^>]*)>')


def grey_svg(text, colours, name):
    """color.svg as grey.svg: paints replaced, the variant and the ids renamed."""
    old = name.replace("grey", "color")
    parts = METADATA.split(text)
    for i in range(0, len(parts), 2):                   # metadata is a record, not a drawing
        part = PAINT.sub(lambda m: f'{m[1]}="{colours[full(m[2])]}"', parts[i])
        part = part.replace(f'data-variant="{old}"', f'data-variant="{name}"')
        part = TINT_SHOWN.sub(r'\1 display="none">', part)     # a printed tint is for the colour drawing only
        for ident in re.findall(r'\bid="([^"]+)"', parts[i]):
            new = ident.replace("-color", "-grey") if "-color" in ident else f"{ident}-grey"
            part = re.sub(rf'(id="|url\(#|href="#){re.escape(ident)}(?=["\)])', rf"\g<1>{new}", part)
        parts[i] = part
    return "".join(parts)


def items(root=ROOT):
    """Every folder of assets/ that holds a drawing in colour, whatever its type: a further form of an asset too."""
    return sorted({p.parent for pattern in ("*/*/color*.svg", "*/*/*/color*.svg") for p in (root / "assets").glob(pattern)})


def read(directory):
    """(colour files, {colour: grey}, has colours) of one item."""
    files = sorted(p for p in directory.glob("color*.svg") if re.fullmatch(r"color(-\d+)?", p.stem))
    flat, stops = Counter(), Counter()
    for path in files + sorted(directory.glob("slices/*.svg")):
        a, b = paints(path.read_text())
        flat += a
        stops += b
    return files, table(flat, stops), len(set(flat) | set(stops)) > 1


def exception_for(ident, variant):
    """The written reason why an item may lack a variant, or None."""
    rules = json.loads(EXCEPTIONS.read_text())["exceptions"] if EXCEPTIONS.exists() else []
    for rule in rules:
        if fnmatch.fnmatch(ident, rule["match"]) and variant in rule["variants"]:
            return rule["reason"]
    return None


def missing(directory, files, root=ROOT):
    """[(file stem, reason or None)] for the variants an item with colours does not have."""
    ident = str(directory.relative_to(root / "assets"))
    out = []
    for colour in files:
        page = colour.stem[len("color"):]               # "" or "-2"
        for name in NAMES:
            if not (directory / f"{name}{page}.svg").exists():
                out.append((name + page, exception_for(ident, name)))
    return out


def problems_of(root=ROOT):
    """What `qa validate` refuses: a variant that is missing without a reason, or a stale grey."""
    problems = []
    for directory in items(root):
        ident = str(directory.relative_to(root / "assets"))
        files, colours, coloured = read(directory)
        if not coloured:
            continue
        problems += [f"{ident}: no {name}.svg and no exception for it" for name, why in missing(directory, files, root) if not why]
        for colour in files:
            name = colour.stem.replace("color", "grey")
            grey = directory / f"{name}.svg"
            if grey.exists() and grey.read_text() != grey_svg(colour.read_text(), colours, name):
                problems.append(f"{ident}: {name}.svg does not follow {colour.name}: run `python -m qa variants`")
        meta = directory / "meta.json"
        if (directory / "slices").is_dir() and meta.exists() and json.loads(meta.read_text()).get("grey") != colours:
            problems.append(f"{ident}: the grey table of its pieces is out of date: run `python -m qa variants`")
    return problems


def make(root=ROOT):
    """Writes every grey that is due. Returns (written, one-ink items, [(item, variant, reason)])."""
    written, one_ink, lacking = 0, [], []
    for directory in items(root):
        ident = str(directory.relative_to(root / "assets"))
        files, colours, coloured = read(directory)
        if not coloured:
            one_ink.append(ident)
            continue
        for colour in files:
            name = colour.stem.replace("color", "grey")
            text = grey_svg(colour.read_text(), colours, name)
            grey = directory / f"{name}.svg"
            if not grey.exists() or grey.read_text() != text:
                grey.write_text(text)
                written += 1
        meta = directory / "meta.json"
        if (directory / "slices").is_dir() and meta.exists():      # frame.js greys the pieces with it
            old = meta.read_text()
            data = json.loads(old)
            if data.get("grey") != colours:
                data["grey"] = colours
                indent = len(old.split("\n")[1]) - len(old.split("\n")[1].lstrip(" "))
                meta.write_text(json.dumps(data, indent=indent, ensure_ascii=False) + "\n")
        lacking += [(ident, name, why) for name, why in missing(directory, files, root)]
    return written, one_ink, lacking


def main():
    from qa.common.catalog import write_catalog
    written, one_ink, lacking = make()
    open_ = [x for x in lacking if not x[2]]
    print(f"variants: {len(items())} items with color.svg, {written} grey files written, {len(one_ink)} of one ink")
    for ident, name, why in lacking:
        print(f"  {'excepted' if why else 'MISSING '} {ident}: {name}" + (f" -- {why}" if why else ""))
    print(f"catalog: {write_catalog()} assets -> catalog.json")
    return 1 if open_ else 0
