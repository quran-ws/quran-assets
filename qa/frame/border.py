"""A border around a page, put together from the pieces of a drawing.

The ornament never changes its shape. A side is a whole number of repeats, both directions
use one scale, and what is left over stays blank around the border. `fit` looks for the
counts and the scale that leave the least.

A drawing has its own units: the outer line of the border is y = 0, its corner is (0, 0), and
x runs along the side. A flower sits at x = `axis`, and again every `repeat` units.

    corner   the corner with both its arms, up to `cut` past the first flower
    joint    the flower between two edges, `cut` to both sides of it
    edge     the stretch between two flowers, from `cut` past one to `cut` before the next

A border that has more than that adds pieces with other names. A link may be any piece that has a
length of its own in `lengths`. Where a print draws the joint beside such a link differently, the
piece `joint-<link>` takes its place: it is drawn with the link on its right and turned over on the
other side. In the same way, where it draws a plaque's end beside a joint otherwise than beside a
corner, that end is the piece `plaque-<link>`, after the link on the other side of the joint. The upright sides are the same
pieces with x and y swapped, so nothing is drawn twice.

A print whose sides are not a repeating tile gives a `run` instead: the units of each half side in
the order of the print, each drawn once, and the piece in the middle of a side. The upright sides
have units and a corner length of their own. `rail` is the straight lines of a whole side, one
piece stretched from corner to corner, and there are no joints.

The browser version, `frame.js`, does the same steps in the same order, and
`tests/test_frame_js.py` holds the two together.
"""
import math
from dataclasses import dataclass, field, replace

from qa.frame import path, pieces

EDGE, SHORT, PLAQUE, BAR = "edge", "edge-short", "plaque", "plaque-bar"
RAIL, MID = "rail", {"top": "mid", "side": "mid-side", "bottom": "mid-bottom"}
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
    turn: int = 0                                       # first mirrored link of a side; 0: the second half
    axis_side: float = 0.0                              # `axis` of the upright sides, 0 when it is the same
    repeat_side: float = 0.0                            # `repeat` of the upright sides, 0 when it is the same
    run: dict = field(default_factory=dict)             # axis_side, top, side, bottom, steps, spare, after, drop, text, even
    lengths: dict = field(default_factory=dict)         # other links: name -> flower to flower

    def __post_init__(self):
        self.reach = {name: reach(layers) for name, layers in self.pieces.items()}
        self.inset = self.reach[RAIL if self.run else EDGE][1]   # inner edge of the innermost rule

    def step(self, link, upright=False):
        if isinstance(link, tuple):
            return link[1]
        if self.run:
            return self.run["steps"][link]
        if link in self.lengths:
            return self.lengths[link]
        if link == EDGE:
            return self.repeat_side or self.repeat if upright else self.repeat
        return self.repeat_short

    def start(self, links, upright=False):
        """From the corner of the outer line to the first link of this side."""
        if self.run:
            return self.run["axis_side"] if MID["side"] in links else self.axis
        return self.axis_side or self.axis if upright else self.axis

    def length(self, links, upright=False):
        """Outer line to outer line of a side made of these links."""
        return 2 * self.start(links, upright) + sum(self.step(link, upright) for link in links)

    def outset(self, links):
        """How far the artwork of a side stands out over the outer line."""
        used = {"corner", *([RAIL] if self.run else ["joint", "joint-side"])} | {link[0] if isinstance(link, tuple) else link for link in links}
        names = {name for name in self.pieces if name in used
                 or any(name.startswith(f"{base}-") and name[len(base) + 1:] in used for base in ("joint", PLAQUE, BAR))}
        return max(self.reach[name][0] for name in names)


def reach(layers):
    """`(out, in)`: how far a piece goes beyond the outer line, and how deep into the page."""
    _, y0, _, y1 = pieces.extent(layers)
    return max(-y0, 0.0), max(y1, 0.0)


# --- an edge made shorter ---------------------------------------------------------------------

def narrowed(layers, stretches, by):
    """`edge` made shorter by `by`, taken out of the given stretches of it.

    A print whose number plaque is wider than the edges leave room for draws those edges
    shorter. The points inside a stretch move up gently, the ones after it by the same amount:
    flowers and curls keep their forms, no line is cut and every line keeps its width.
    """
    part = by / len(stretches)

    def move(point):
        x, y = point
        steps = [min(max((x - a) / (b - a), 0.0), 1.0) for a, b in stretches]
        return x - part * sum(t * t * (3 - 2 * t) for t in steps), y

    def halves(segment, t):
        rows = [list(segment)]
        while len(rows[-1]) > 1:
            rows.append([(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(rows[-1], rows[-1][1:])])
        return tuple(row[0] for row in rows), tuple(row[-1] for row in rows[::-1])

    def cut(segment):
        low, high = min(x for x, _ in segment), max(x for x, _ in segment)
        count = math.ceil((high - low) / 3) if any(low < b and high > a for a, b in stretches) else 1
        for left in range(count, 1, -1):
            piece, segment = halves(segment, 1 / left)
            yield tuple(map(move, piece))
        yield tuple(map(move, segment))

    def shaded(gradient):
        a, b, c, d, e, f = gradient.matrix
        (x, _), (to, _) = move((e, f)), move((e + a, f + b))
        return replace(gradient, matrix=(to - x if gradient.kind == "linear" else a, b, c, d, x, f))

    return [replace(layer, paths=[([new for segment in segments for new in cut(segment)], closed) for segments, closed in layer.paths],
                    gradient=shaded(layer.gradient) if layer.gradient else None) for layer in layers]


# --- one side --------------------------------------------------------------------------------

def chain(drawing, links, upright=False):
    """`[(piece, start, mirrored, stretch)]` between the two corners of a side.

    The second half of a side is the mirror image of the first, so vines that cross over and
    under do it the same way on both sides. Only the bar in the middle of a plaque is ever
    stretched: it is a run of straight lines.
    """
    out, at, count = [], drawing.start(links, upright), len(links)
    if drawing.run:
        for i, link in enumerate(links):
            step, mirrored = drawing.step(link), 2 * i + 1 > count
            out.append((link, at + step if mirrored else at, mirrored, 1.0))
            at += step
        return out + [(RAIL, drawing.start(links), False, (at - drawing.start(links)) / pieces.BAR_LENGTH)]
    for i, link in enumerate(links):
        step, mirrored = drawing.step(link, upright), i >= drawing.turn if drawing.turn else 2 * i + 1 > count
        if isinstance(link, tuple):
            end = drawing.plaque["end"]
            ends = []
            for other in (i - 1, i + 1):                                        # the link beyond each joint, if any
                name = links[other] if 0 <= other < count else None
                variant = f"plaque-{name}"
                ends.append(variant if isinstance(name, str) and variant in drawing.pieces else PLAQUE)
            out += [(ends[0], at, False, 1.0), (ends[1], at + step, True, 1.0),
                    (next((bar for other in ends if (bar := BAR + other[len(PLAQUE):]) in drawing.pieces), BAR), at + end, False, (step - 2 * end) / pieces.BAR_LENGTH)]
        else:
            name = "edge-side" if upright and link == EDGE and "edge-side" in drawing.pieces else link
            out.append((name, at + step if mirrored else at, mirrored, 1.0))
        at += step
        if i < count - 1:
            before, after = (name if isinstance(name, str) else PLAQUE for name in (link, links[i + 1]))
            if f"joint-{after}" in drawing.pieces:
                out.append((f"joint-{after}", at, False, 1.0))
            elif f"joint-{before}" in drawing.pieces:
                out.append((f"joint-{before}", at, True, 1.0))
            else:
                out.append(("joint-side" if upright and "joint-side" in drawing.pieces else "joint", at, 2 * (i + 1) > count, 1.0))
    return out


def runs(drawing, longest, upright=False):
    """`[(length, links)]` of every plain side up to a length, the shorter edges in even places."""
    out = []
    shorts = range(4) if drawing.repeat_short else (0,)
    for short in shorts:
        count = 0
        while drawing.length([EDGE] * count + [SHORT] * short, upright) <= longest or count + short < 2:
            if count + short and not (count % 2 and short % 2):
                links = ([EDGE] * (count // 2) + [SHORT] * short + [EDGE] * (count // 2) if count % 2 == 0
                         else [SHORT] * (short // 2) + [EDGE] * count + [SHORT] * (short // 2))
                out.append((drawing.length(links, upright), links))
            count += 1
    return sorted(out, key=lambda run: (run[0], len(run[1])))


def variants(drawing, which, longest):
    """`[(length, links)]` of the sides of a drawing with a `run`: the print's units, some of them
    left out in the order of `drop`, or the spare unit repeated. A spare that is a piece of its own
    goes in after the unit that `after` names. `even` names a single knot that goes before the spare
    one, so that a side also grows by one knot."""
    if not drawing.run:
        return runs(drawing, longest, which == "side")
    if which == "bottom" and "bottom" not in drawing.run:
        which = "top"
    units, mid, spare = drawing.run[which], MID[which], drawing.run["spare"][which]
    drop, halves = drawing.run["drop"][which], [list(units)]
    for unit in drop:                                   # one entry drops one unit, the outermost of that name
        half = list(halves[-1])
        del half[len(half) - 1 - half[::-1].index(unit)]
        halves.append(half)
    after = drawing.run.get("after", {}).get(which)
    at, more = units.index(after) + 1 if after else units.index(spare), 1
    while True:
        half = units[:at] + [spare] * more + units[at:]
        halves.append(half)
        if drawing.length([*half, mid, *half[::-1]]) > longest:
            break
        more += 1
    out = [[*half, mid, *half[::-1]] for half in halves]
    even = drawing.run.get("even", {}).get(which)
    if even:
        out += [[*half, even, spare, *half[::-1]] for half in halves]
    return sorted(((drawing.length(links), links) for links in out), key=lambda run: (run[0], len(run[1])))


def below(drawing, top):
    """The bottom side that goes with a top side: the same, unless the `run` has units of its own for it."""
    if "bottom" not in drawing.run:
        return top
    length = drawing.length(top)
    return next(links for other, links in variants(drawing, "bottom", length + 1) if abs(other - length) < 0.5)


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
        self.width, self.height = d.length(self.top), d.length(self.side, True)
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
        """`[(side, x, y, width, height)]` of the free space in every plaque, from left to right.

        A `run` has no plaques: `run.text` names the pieces that have room for writing and gives the
        box in the piece's own units."""
        out = []
        for side, links in (("top", self.top), ("bottom", self.bottom)):
            for name, start, mirrored, _ in chain(self.drawing, links) if self.drawing.run.get("text") else ():
                if name in self.drawing.run["text"]:
                    x0, y0, x1, y1 = self.drawing.run["text"][name]
                    x = start - x1 if mirrored else start + x0
                    out.append((side, x, y0 if side == "top" else self.height - y1, x1 - x0, y1 - y0))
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
            for name, start, mirrored, stretch in chain(self.drawing, links, side[0] == 0):
                out.append((name, path.times(side, (-stretch if mirrored else stretch, 0, 0, 1, start, 0))))
        return out

    def layers(self):
        return pieces.joined(self.drawing.pieces, self.placed())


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
    plain = [None] if top and bottom else [links for _, links in variants(drawing, "top", 1.4 * width / wanted)]
    best = (math.inf, None, 0.0)
    for _, side in variants(drawing, "side", 1.4 * height / wanted):
        beside = 2 * drawing.outset(side)
        for links in plain:
            row = links or ([] if drawing.run else [EDGE])
            tall = (drawing.length(side, True) + drawing.outset([(PLAQUE, 0)] if top else row)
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
                if drawing.run and links is not None and not bottom:
                    rows[1] = below(drawing, links)
                best = price, Border(drawing, rows[0], side, rows[1]), size
    _, border, size = best
    if border is None:
        raise ValueError(f"no border fits {width} x {height}")
    x, y, w, h = border.box
    return border, size, (width - size * w) / 2 - size * x, (height - size * h) / 2 - size * y
