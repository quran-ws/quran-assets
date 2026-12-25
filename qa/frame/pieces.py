"""The drawing of a page frame: a handful of pieces, each a stack of layers.

A drawing has its own units: the outer line of the border is y = 0, its corner is (0, 0), and
x runs along the side. A flower sits at x = `axis`, and again every `repeat` units.

    corner   the corner with both its arms, up to `cut` past the first flower
    joint    the flower between two edges, `cut` to both sides of it
    edge     the stretch between two flowers, from `cut` past one to `cut` before the next

A border that has more than that adds pieces with other names (`border.Drawing`). The upright
sides are the same pieces with x and y swapped, so nothing is drawn twice.

Every layer has a number, its place in the painting order. It is the same in all pieces, so a
border joins equal layers of all its pieces into one shape, and no cut can show.
"""
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, replace

from qa.frame import path

NS = "{http://www.w3.org/2000/svg}"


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


def layers_svg(layers, prefix, numbered=False, digits=2):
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
            open_group(layer.part, f' fill="{layer.color}"', ("fill", layer.order))
            out.append(f'<path d="{data}"/>')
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


def _gradient(element):
    if element.tag == NS + "linearGradient":
        x1, y1, x2, y2 = (float(element.get(k, 0)) for k in ("x1", "y1", "x2", "y2"))
        matrix = (x2 - x1, y2 - y1, y1 - y2, x2 - x1, x1, y1)
        kind = "linear"
    else:
        cx, cy, r = (float(element.get(k, 0)) for k in ("cx", "cy", "r"))
        matrix, kind = (r, 0.0, 0.0, r, cx, cy), "radial"
    if element.get("gradientTransform"):
        matrix = path.times(tuple(_floats(element.get("gradientTransform"))), matrix)
    stops = tuple((float(s.get("offset")), s.get("stop-color"), float(s.get("stop-opacity", 1))) for s in element.iter(NS + "stop"))
    return Gradient(kind, matrix, stops)


def read(text):
    """The layers of one piece, bottom first."""
    root = ET.fromstring(text)
    gradients = {e.get("id"): _gradient(e) for kind in ("linearGradient", "radialGradient") for e in root.iter(NS + kind)}
    out = []
    for group in root.findall(NS + "g"):
        part, order = group.get("data-part"), int(group.get("data-layer"))
        if group.get("stroke"):
            subpaths = [s for p in group.iter(NS + "path") for s in path.read(p.get("d"))]
            out.append(Layer(order, part, "stroke", group.get("stroke"), subpaths, float(group.get("stroke-width"))))
        elif group.get("fill"):
            subpaths = [s for p in group.iter(NS + "path") for s in path.read(p.get("d"))]
            out.append(Layer(order, part, "fill", group.get("fill"), subpaths))
        else:
            for p in group.iter(NS + "path"):
                gradient = gradients[re.match(r"url\(#(.+)\)", p.get("fill"))[1]]
                strongest = max(gradient.stops, key=lambda s: s[2])[1]
                out.append(Layer(order, part, "shade", strongest, path.read(p.get("d")), gradient=gradient))
    return out
