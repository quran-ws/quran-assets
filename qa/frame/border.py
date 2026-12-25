"""A border around a page, put together from the pieces of a drawing.

The ornament never changes its shape. A side is a whole number of repeats, both directions
use one scale, and what is left over stays blank around the border. `fit` looks for the
counts and the scale that leave the least.

The browser version, `frame.js`, does the same steps in the same order, and
`tests/test_frame_js.py` holds the two together.
"""
import math
from dataclasses import dataclass, field

from qa.frame import path, pieces

EDGE, SHORT, PLAQUE, BAR = "edge", "edge-short", "plaque", "plaque-bar"
BAR_LENGTH = 10     # the straight middle of a plaque is drawn this long, and stretched to fit
SPARE = 0.01        # a blank strip of 1 % of the short side costs as much as …
SCALE = 0.06        # … a scale 6 % off the wanted one, or …
LONGER = 0.2        # … a plaque 20 % longer than the printed one, or …
SHORTER = 0.1       # … one 10 % shorter: a name has to fit in


@dataclass
class Drawing:
    """The pieces of one border and the lengths needed to put them together."""
    pieces: dict                                        # name -> [Layer]
    axis: float                                         # corner to first flower
    repeat: float                                       # flower to flower
    cut: float                                          # reach of a joint to both sides
    repeat_short: float = 0.0                           # the same for `edge-short`, 0 when there is none
    plaque: dict = field(default_factory=dict)          # end, least, printed lengths (name, number), text box
    printed: dict = field(default_factory=dict)         # links of the printed page: top, side, bottom

    def __post_init__(self):
        self.reach = {name: reach(layers) for name, layers in self.pieces.items()}
        self.inset = self.reach[EDGE][1]                # inner edge of the innermost rule

    def step(self, link):
        if isinstance(link, tuple):
            return link[1]
        return self.repeat if link == EDGE else self.repeat_short

    def length(self, links):
        """Outer line to outer line of a side made of these links."""
        return 2 * self.axis + sum(self.step(link) for link in links)

    def outset(self, links):
        """How far the artwork of a side stands out over the outer line."""
        names = {"corner", "joint"} | {link[0] if isinstance(link, tuple) else link for link in links}
        return max(self.reach[name][0] for name in names)


def reach(layers):
    """`(out, in)`: how far a piece goes beyond the outer line, and how deep into the page."""
    low, high = 0.0, 0.0
    for layer in layers:
        _, y0, _, y1 = path.bounds(layer.paths, layer.width / 2)
        low, high = min(low, y0), max(high, y1)
        if layer.kind == "stroke":
            low = min([low] + [y for _, y in _mitres(layer)])
    return -low, high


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


# --- one side --------------------------------------------------------------------------------

def chain(drawing, links):
    """`[(piece, start, mirrored, stretch)]` between the two corners of a side.

    The second half of a side is the mirror image of the first, so vines that cross over and
    under do it the same way on both sides. Only the bar in the middle of a plaque is ever
    stretched: it is a run of straight lines.
    """
    out, at, count = [], drawing.axis, len(links)
    for i, link in enumerate(links):
        step, mirrored = drawing.step(link), 2 * i + 1 > count
        if isinstance(link, tuple):
            end = drawing.plaque["end"]
            out += [(PLAQUE, at, False, 1.0), (PLAQUE, at + step, True, 1.0),
                    (BAR, at + end, False, (step - 2 * end) / BAR_LENGTH)]
        else:
            out.append((link, at + step if mirrored else at, mirrored, 1.0))
        at += step
        if i < count - 1:
            out.append(("joint", at, 2 * (i + 1) > count, 1.0))
    return out


def runs(drawing, longest):
    """`[(length, links)]` of every plain side up to a length, the shorter edges in even places."""
    out = []
    shorts = range(4) if drawing.repeat_short else (0,)
    for short in shorts:
        count = 0
        while drawing.length([EDGE] * count + [SHORT] * short) <= longest or count + short < 2:
            if count + short and not (count % 2 and short % 2):
                links = ([EDGE] * (count // 2) + [SHORT] * short + [EDGE] * (count // 2) if count % 2 == 0
                         else [SHORT] * (short // 2) + [EDGE] * count + [SHORT] * (short // 2))
                out.append((drawing.length(links), links))
            count += 1
    return sorted(out, key=lambda run: (run[0], len(run[1])))


def with_plaques(drawing, length, count, wanted):
    """`(price, links)`: a side of an exact length with one plaque in its middle, or two at its ends."""
    best = math.inf, None
    room = length - 2 * drawing.axis
    for _, links in [(0.0, [])] + runs(drawing, length):
        filled = sum(drawing.step(link) for link in links)
        size = (room - filled) / 2 if count == 2 else room - 2 * filled
        if size < drawing.plaque["least"] or (count == 2 and not links):
            continue
        price = (math.log(size / wanted) / (LONGER if size > wanted else SHORTER)) ** 2
        if price < best[0]:
            plaque = (PLAQUE, size)
            best = price, [plaque, *links, plaque] if count == 2 else [*links, plaque, *links[::-1]]
    return best


# --- the whole border ------------------------------------------------------------------------

@dataclass
class Border:
    """The links of the four sides, the size between the outer lines, and the artwork beyond them."""
    drawing: Drawing
    top: list
    side: list
    bottom: list

    def __post_init__(self):
        d = self.drawing
        self.width, self.height = d.length(self.top), d.length(self.side)
        self.over, self.under, self.beside = d.outset(self.top), d.outset(self.bottom), d.outset(self.side)

    @property
    def box(self):
        """`(x, y, width, height)` of all the artwork."""
        return -self.beside, -self.over, self.width + 2 * self.beside, self.height + self.over + self.under

    @property
    def text_area(self):
        inset = self.drawing.inset
        return inset, inset, self.width - 2 * inset, self.height - 2 * inset

    def plaques(self):
        """`[(side, x, y, width, height)]` of the free space in every plaque, from left to right."""
        out = []
        for side, links in (("top", self.top), ("bottom", self.bottom)):
            at = self.drawing.axis
            for link in links:
                if isinstance(link, tuple):
                    ends, y0, y1 = self.drawing.plaque["text"]
                    y = y0 if side == "top" else self.height - y1
                    out.append((side, at + ends, y, link[1] - 2 * ends, y1 - y0))
                at += self.drawing.step(link)
        return out

    def placed(self):
        """`[(piece, matrix)]`: every piece of the border and where it goes."""
        w, h = self.width, self.height
        out = [("corner", m) for m in ((1, 0, 0, 1, 0, 0), (-1, 0, 0, 1, w, 0), (1, 0, 0, -1, 0, h), (-1, 0, 0, -1, w, h))]
        sides = ((self.top, (1, 0, 0, 1, 0, 0)), (self.bottom, (1, 0, 0, -1, 0, h)),
                 (self.side, (0, 1, 1, 0, 0, 0)), (self.side, (0, 1, -1, 0, w, 0)))
        for links, side in sides:
            for name, start, mirrored, stretch in chain(self.drawing, links):
                out.append((name, path.times(side, (-stretch if mirrored else stretch, 0, 0, 1, start, 0))))
        return out

    def layers(self):
        """The whole border as one stack: equal layers of all pieces are one shape."""
        shapes, shades = {}, []
        for name, matrix in self.placed():
            for layer in self.drawing.pieces[name]:
                subpaths = path.mapped(layer.paths, matrix, layer.kind != "stroke")
                if layer.kind == "shade":
                    shades.append(pieces.Layer(layer.order, layer.part, "shade", layer.color, subpaths,
                                               gradient=layer.gradient.under(matrix)))
                    continue
                key = (layer.order, layer.part, layer.kind, layer.width)
                shape = shapes.setdefault(key, pieces.Layer(layer.order, layer.part, layer.kind, layer.color, [], layer.width))
                shape.paths += subpaths
        for shape in shapes.values():
            if shape.kind == "stroke":
                shape.paths = path.strung(shape.paths)
        return sorted([*shapes.values(), *shades], key=lambda layer: (layer.order, layer.part))


def printed(drawing):
    """The border with the counts of the printed page."""
    return Border(drawing, drawing.printed["top"], drawing.printed["side"], drawing.printed["bottom"])


def fit(drawing, width, height, scale=None, plaques=(0, 0)):
    """`(border, scale, x, y)`: the border that fills a box best, and where its outer corner goes.

    `scale` is the wanted size of one drawing unit; without it the band takes as much of the
    box as it takes of the printed page. `plaques` is how many stand at the top, for names,
    and at the bottom, for the page number.
    """
    short = min(width, height)
    wanted = scale or short / printed(drawing).box[2]
    top, bottom = plaques
    # With a plaque at the top and one at the bottom the width is free, so it fits exactly.
    plain = [None] if top and bottom else [links for _, links in runs(drawing, 1.4 * width / wanted)]
    best = (math.inf, None, 0.0)
    for _, side in runs(drawing, 1.4 * height / wanted):
        beside = 2 * drawing.outset(side)
        for links in plain:
            row = links or [EDGE]
            tall = (drawing.length(side) + drawing.outset([(PLAQUE, 0)] if top else row)
                    + drawing.outset([(PLAQUE, 0)] if bottom else row))
            size = height / tall if links is None else min(height / tall, width / (drawing.length(links) + beside))
            across = width / size - beside if links is None else drawing.length(links)
            spare = max(width - size * (across + beside), height - size * tall) / short
            price = (spare / SPARE) ** 2 + (math.log(size / wanted) / SCALE) ** 2
            rows = []
            for count, holds in ((top, "name"), (bottom, "number")):
                extra, found = with_plaques(drawing, across, count, drawing.plaque[holds]) if count else (0.0, links)
                price += extra
                rows.append(found)
            if price < best[0]:
                best = price, Border(drawing, rows[0], side, rows[1]), size
    _, border, size = best
    if border is None:
        raise ValueError(f"no border fits {width} x {height}")
    x, y, w, h = border.box
    return border, size, (width - size * w) / 2 - size * x, (height - size * h) / 2 - size * y
