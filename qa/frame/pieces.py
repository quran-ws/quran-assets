"""A drawing: a handful of pieces, each a stack of layers.

`border.py` puts the pieces of a page border together, `strip.py` those of a margin frame or of
the band around a surah name. An ayah marker is one piece.

Every layer has a number, its place in the painting order. It is the same in all pieces of a
drawing, so equal layers of all pieces become one shape (`joined`), and no cut can show.
"""
import json
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, replace

from qa.frame import path

NS = "{http://www.w3.org/2000/svg}"
BAR_LENGTH = 10     # a stretch of straight lines that takes up a length is drawn this long, and stretched


@dataclass(frozen=True)
class Gradient:
    """A shade: colours with a strength, along a line or out from a centre.

    `matrix` puts the unit line (0, 0) to (1, 0), or the unit circle, into place.
    """
    kind: str                                           # linear | radial
    matrix: tuple
    stops: tuple                                        # (offset, colour, strength)

    def under(self, matrix):
        return replace(self, matrix=path.times(matrix, self.matrix))


@dataclass
class Layer:
    order: int                                          # place in the painting order, bottom first
    part: str                                           # c1, c2, … | s1, s2, … | line
    kind: str                                           # fill | shade | stroke
    color: str
    paths: list = field(default_factory=list)           # subpaths, see qa.frame.path
    width: float = 0.0
    gradient: Gradient = None
    patch: bool = False                                 # a further path of the same layer: painted over it, never one winding with it
    rule: str = ""                                      # "evenodd", when the path says so


def joined(drawing, placed):
    """One stack for `[(piece, matrix)]`: equal layers of all pieces are one shape."""
    shapes, shades = {}, []
    for name, matrix in placed:
        for layer in drawing[name]:
            subpaths = path.mapped(layer.paths, matrix, layer.kind != "stroke")
            if path.ONE_OUTLINE and layer.kind != "stroke" and subpaths and sum(path.signed_area(one) for one, _ in subpaths) < 0:
                # a unit drawn or stored mirrored runs the other way round: all pieces are to run alike
                subpaths = [(path.turned_round(one), closed) for one, closed in subpaths]
            if layer.kind == "shade":
                shades.append(Layer(layer.order, layer.part, "shade", layer.color, subpaths, gradient=layer.gradient.under(matrix)))
                continue
            key = (layer.order, layer.part, layer.kind, layer.width, layer.patch, layer.rule)
            shape = shapes.setdefault(key, Layer(layer.order, layer.part, layer.kind, layer.color, [], layer.width, patch=layer.patch, rule=layer.rule))
            shape.paths += subpaths
    for shape in shapes.values():
        if shape.kind == "stroke":
            shape.paths = path.strung(shape.paths)
    return sorted([*shapes.values(), *shades], key=lambda layer: (layer.order, layer.part))


def welded(layers):
    """A finished stack with one outline wherever units of one paint meet (see `path.welded`).

    Shades that are next to each other with the very same gradient are one paint too. Only for a job with
    `one_outline`: the files of the other jobs stay as they are until their drawings are released again.
    """
    if not path.ONE_OUTLINE:
        return layers
    out = []
    for layer in layers:
        if layer.kind == "stroke":
            out.append(layer)
            continue
        last = out[-1] if out else None
        if layer.kind == "shade" and last and last.kind == "shade" and (last.order, last.part, last.gradient, last.rule) == (layer.order, layer.part, layer.gradient, layer.rule):
            shapes, joints = path.welded(last.paths + layer.paths, evenodd=layer.rule == "evenodd")
            if joints:
                out[-1] = replace(last, paths=shapes)
                continue
        shapes, joints = path.welded(layer.paths, evenodd=layer.rule == "evenodd")
        out.append(replace(layer, paths=shapes) if joints else layer)
    return out


def extent(layers):
    """`(x0, y0, x1, y1)` of the artwork: half a pen's width around every line, and the tips of its corners."""
    boxes = [path.bounds(layer.paths, layer.width / 2) for layer in layers]
    tips = [(x, y, x, y) for layer in layers if layer.kind == "stroke" for x, y in _mitres(layer)]
    x0, y0, x1, y1 = zip(*boxes, *tips)
    return min(x0), min(y0), max(x1), max(y1)


def _mitres(layer):
    """The tips of sharp corners, which stand out more than half a line's width."""
    unit = lambda p, q: ((q[0] - p[0]) / (math.dist(p, q) or 1), (q[1] - p[1]) / (math.dist(p, q) or 1))
    for segments, closed in layer.paths:
        pairs = list(zip(segments, segments[1:])) + ([(segments[-1], segments[0])] if closed else [])
        for before, after in pairs:
            a = unit(next((p for p in before[-2::-1] if math.dist(p, before[-1]) > 1e-6), before[-1]), before[-1])
            b = unit(after[0], next((p for p in after[1:] if math.dist(p, after[0]) > 1e-6), after[0]))
            half = ((1 + a[0] * b[0] + a[1] * b[1]) / 2) ** 0.5      # sine of half the angle at the tip
            if 1 / 8 < half < 0.95:
                out = (a[0] - b[0], a[1] - b[1])
                size = math.hypot(*out)
                yield tuple(v + o / size * layer.width / 2 / half for v, o in zip(before[-1], out))


# --- writing -------------------------------------------------------------------------------

PEN = ' stroke="%s" fill="none" stroke-linecap="round" stroke-linejoin="miter" stroke-miterlimit="8"'


def number(value, digits=2):
    return path._number(value, digits)


def gradient_svg(gradient, name, part):
    a, b, c, d, e, f = gradient.matrix
    if gradient.kind == "linear":
        place = f'x1="{number(e)}" y1="{number(f)}" x2="{number(e + a)}" y2="{number(f + b)}"'
    elif abs(a - d) < 1e-3 and abs(b + c) < 1e-3 or abs(a + d) < 1e-3 and abs(b - c) < 1e-3:
        place = f'cx="{number(e)}" cy="{number(f)}" r="{number((a * a + b * b) ** 0.5)}"'
    else:
        place = 'cx="0" cy="0" r="1" gradientTransform="matrix(' + " ".join(number(v, 3) for v in gradient.matrix) + ')"'
    stops = "".join(f'<stop class="{part}-stop" offset="{number(offset, 3)}" stop-color="{color}"'
                    + (f' stop-opacity="{number(strength, 3)}"' if strength < 0.9995 else "") + "/>"
                    for offset, color, strength in gradient.stops)
    tag = f"{gradient.kind}Gradient"
    return f'<{tag} id="{name}" gradientUnits="userSpaceOnUse" {place}>{stops}</{tag}>'


def layers_svg(layers, prefix, numbered=False, digits=2, show_tint=False):
    """`(defs, groups)` for a stack of layers, one recolourable group per part.

    `numbered` gives every layer a group with its place in the painting order (the slices).
    Otherwise pen lines that follow each other share one `line` group, one child per width.
    """
    defs, out, group = [], [], None

    def open_group(part, attributes, key):
        nonlocal group
        if group != key or numbered and key[0] != "shade":
            close_group()
            out.append(f'<g class="{part}" data-part="{part}"' + (f' data-layer="{key[1]}"' if numbered else "") + attributes + ">")
            group = key

    def close_group():
        nonlocal group
        if group:
            out.append("</g>")
        group = None

    for layer in layers:
        data = path.write(layer.paths, digits)
        if layer.kind == "shade":
            name = f"{prefix}-{len(defs) + 1}"
            defs.append(gradient_svg(layer.gradient, name, layer.part))
            open_group(layer.part, "", ("shade", layer.order, layer.part))
            out.append(f'<path fill="url(#{name})" d="{data}"/>')
        elif layer.kind == "fill":
            hidden = ' display="none"' if layer.part == "tint" and not show_tint else ""     # a tint the book prints behind writing: off unless the job says `tint_on`
            key = ("fill", layer.order, layer.part)
            if not (layer.patch and group == key):
                open_group(layer.part, f' fill="{layer.color}"{hidden}', key)
            rule = f' fill-rule="{layer.rule}"' if layer.rule else ""
            out.append(f'<path{rule} d="{data}"/>')
        elif numbered:
            open_group("line", f'{PEN % layer.color} stroke-width="{number(layer.width)}"', ("line", layer.order))
            out.append(f'<path d="{data}"/>')
        else:
            open_group("line", PEN % layer.color, ("line", layer.color))
            out.append(f'<g stroke-width="{number(layer.width)}"><path d="{data}"/></g>')
    close_group()
    return defs, out


def root_svg(attributes, metadata, body):
    head = " ".join(f'{k}="{v}"' for k, v in attributes.items())
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" {head}>']
    if metadata is not None:
        text = json.dumps(metadata, ensure_ascii=False)
        out.append("<metadata>" + text.replace("&", "&amp;").replace("<", "&lt;") + "</metadata>")
    return "\n".join(out + body + ["</svg>", ""])


# --- reading -------------------------------------------------------------------------------

def _floats(text):
    return [float(v) for v in re.findall(r"-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", text or "")]


def _transform(text):
    """A transform list as one matrix."""
    out = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text):
        v = _floats(args)
        if name == "translate":
            step = (1.0, 0.0, 0.0, 1.0, v[0], v[1] if len(v) > 1 else 0.0)
        elif name == "scale":
            step = (v[0], 0.0, 0.0, v[1] if len(v) > 1 else v[0], 0.0, 0.0)
        elif name == "rotate" and len(v) == 1:
            turn = math.radians(v[0])
            step = (math.cos(turn), math.sin(turn), -math.sin(turn), math.cos(turn), 0.0, 0.0)
        elif name == "matrix":
            step = tuple(v)
        else:
            raise ValueError(f"transform not handled: {name}({args})")
        out = path.times(out, step)
    return out


def _gradient(element, box=None):
    units = element.get("gradientUnits")
    if units != "userSpaceOnUse" and (units or element.tag != NS + "radialGradient" or set(element.keys()) - {"id"}):
        raise ValueError(f"shade not handled: {element.attrib}")
    if element.tag == NS + "linearGradient":
        x1, y1, x2, y2 = (float(element.get(k, 0)) for k in ("x1", "y1", "x2", "y2"))
        matrix = (x2 - x1, y2 - y1, y1 - y2, x2 - x1, x1, y1)
        kind = "linear"
    else:
        cx, cy, r = (float(element.get(k, 0)) for k in ("cx", "cy", "r"))
        matrix, kind = (r, 0.0, 0.0, r, cx, cy), "radial"
        if not units:                                   # the default: the circle inside the box of the shape it fills
            x0, y0, x1, y1 = box
            matrix = ((x1 - x0) / 2, 0.0, 0.0, (y1 - y0) / 2, (x0 + x1) / 2, (y0 + y1) / 2)
    if element.get("gradientTransform"):
        matrix = path.times(_transform(element.get("gradientTransform")), matrix)
    stops = tuple((float(s.get("offset")), s.get("stop-color"), float(s.get("stop-opacity", 1))) for s in element.iter(NS + "stop"))
    return Gradient(kind, matrix, stops)


HANDLED = {                                             # everything `read` draws; anything else must stop it
    "svg": None, "metadata": None, "defs": set(),
    "linearGradient": {"id", "gradientUnits", "gradientTransform", "x1", "y1", "x2", "y2"},
    "radialGradient": {"id", "gradientUnits", "gradientTransform", "cx", "cy", "r"},
    "stop": {"class", "offset", "stop-color", "stop-opacity"},
    "g": {"class", "data-part", "data-layer", "fill", "display", "stroke", "stroke-width", "stroke-linejoin",
          "stroke-linecap", "stroke-miterlimit"},
    "path": {"d", "fill", "fill-rule"},                 # evenodd is kept
}


def read(text):
    """The layers of one piece, bottom first."""
    root = ET.fromstring(text)
    for element in root.iter():
        name = element.tag.removeprefix(NS)
        if name not in HANDLED:
            raise ValueError(f"element not handled: {name}")
        if HANDLED[name] is not None and set(element.keys()) - HANDLED[name]:
            raise ValueError(f"attribute not handled on {name}: {sorted(set(element.keys()) - HANDLED[name])}")
    gradients = {e.get("id"): e for kind in ("linearGradient", "radialGradient") for e in root.iter(NS + kind)}
    out = []
    for group in root.findall(NS + "g"):
        part, order = group.get("data-part"), int(group.get("data-layer"))
        if group.get("stroke"):
            subpaths = [s for p in group.iter(NS + "path") for s in path.read(p.get("d"))]
            out.append(Layer(order, part, "stroke", group.get("stroke"), subpaths, float(group.get("stroke-width"))))
        elif group.get("fill"):
            for number_, p in enumerate(group.iter(NS + "path")):
                if p.get("fill") not in (None, group.get("fill")):
                    raise ValueError(f"a path with its own colour in a group of one colour: {p.get('fill')}")
                out.append(Layer(order, part, "fill", group.get("fill"), path.read(p.get("d")),
                                 patch=number_ > 0, rule=p.get("fill-rule") or ""))
        else:
            for p in group.iter(NS + "path"):
                subpaths = path.read(p.get("d"))
                gradient = _gradient(gradients[re.match(r"url\(#(.+)\)", p.get("fill"))[1]], path.bounds(subpaths))
                strongest = max(gradient.stops, key=lambda s: s[2])[1]
                out.append(Layer(order, part, "shade", strongest, subpaths, gradient=gradient))
    return out

