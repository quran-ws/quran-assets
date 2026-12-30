"""A frame that grows in one direction: around a margin mark, or around a surah name.

    margin frame   cap, bar, foot   upright: x = 0 is its axis, y = 0 the tip of its rod.
                                    The foot closes it, or a second cap, turned over.
                   pair             optional flag: a frame with two caps has both of them mirrored
                                    left to right, as a print with two hands of one woven cap has it.
                   cap2             optional: the cap of a frame with two caps, where the print
                                    draws it differently from the one above a foot. It holds the
                                    ornament only: the side lines start under it, at `join`.
                   ring             optional: an oval between two caps, in place of the bar. It
                                    has its printed length and is never stretched.
                   oval             optional: a whole oval in one piece, where the print's oval
                                    shares no cap with its other forms. It is drawn as it is.
    surah header   end, bar         level: y = 0 is its axis, x = 0 its outer edge.
                                    Both ends are the same piece, turned over, unless
                                    the print draws the other one differently: `end2`, which
                                    is stored turned over too.

Only the bar is ever stretched. It is a run of straight lines, so no ornament changes its shape.

A margin frame grows with the words in it. The browser version in `frame.js` uses the same rule
(`fit`), and `tests/test_frame_js.py` holds the two together.
"""
from dataclasses import dataclass, field

from qa.frame import pieces
from qa.frame.pieces import BAR_LENGTH


@dataclass
class Strip:
    """The pieces of one drawing and the lengths needed to put them together."""
    pieces: dict                                        # name -> [Layer]
    end: float                                          # length of the cap or of the end: the bar goes on from here
    foot: float = 0.0                                   # length of the foot
    join: float = 0.0                                   # where the side lines leave a `cap2`
    pair: bool = False                                  # two caps are the mirror image of the single one
    text: dict = field(default_factory=dict)            # the free place of a margin frame: half (its half width),
                                                        # top (blank from the tip on), bottom (blank above the foot's edge)

    def __post_init__(self):
        self.level = "end" in self.pieces
        boxes = [pieces.extent(layers) for layers in self.pieces.values()]
        near, far = (1, 3) if self.level else (0, 2)
        self.width = 2 * max(max(-box[near], box[far]) for box in boxes)     # across the axis

    def shortest(self, ends):
        """Both ends without a bar between them."""
        return 2 * self.end if ends == 2 else self.end + self.foot

    def placed(self, length, ends=2):
        """`[(piece, matrix)]` of a frame of this length."""
        stretch = (length - self.shortest(ends)) / BAR_LENGTH
        still = (1, 0, 0, 1, 0, 0)
        hand = -1 if self.pair and ends == 2 else 1
        above, below = (hand, 0, 0, 1, 0, 0), (hand, 0, 0, -1, 0, length)     # the two caps
        if self.level:
            other = "end2" if "end2" in self.pieces else "end"
            return [("end", still), ("bar", (stretch, 0, 0, 1, self.end, 0)), (other, (-1, 0, 0, 1, length, 0))]
        cap = "cap2" if ends == 2 and "cap2" in self.pieces else "cap"
        if cap == "cap2":                    # the side lines start under the ornament: cap2 has none of its own
            stretch, start = (length - 2 * self.join) / BAR_LENGTH, self.join
            return [(cap, above), ("bar", (1, 0, 0, stretch, 0, start)), (cap, below)]
        last = (cap, below) if ends == 2 else ("foot", (1, 0, 0, 1, 0, length - self.foot))
        return [(cap, above), ("bar", (1, 0, 0, stretch, 0, self.end)), last]

    def oval(self, length):
        """`[(piece, matrix)]` of the frame with an oval between two caps; `length` is its printed one."""
        if "oval" in self.pieces:
            return [("oval", (1, 0, 0, 1, 0, 0))]
        cap = "cap2" if "cap2" in self.pieces else "cap"
        hand = -1 if self.pair else 1
        return [(cap, (hand, 0, 0, 1, 0, 0)), ("ring", (1, 0, 0, 1, 0, self.end)), (cap, (hand, 0, 0, -1, 0, length))]

    def box(self, length):
        """`(x, y, width, height)` of all the artwork."""
        half = self.width / 2
        return (0.0, -half, length, self.width) if self.level else (-half, 0.0, self.width, length)

    def above(self, ends):
        """How much stays blank above the words. A second cap that reaches less far down than the
        head of the box needs less."""
        return self.text.get("end", self.text["top"]) if ends == 2 else self.text["top"]

    def below(self, ends):
        """How much stays blank below the words."""
        return self.above(ends) if ends == 2 else self.text["bottom"]

    def place(self, length, ends):
        """`(x, y, width, height)` of the free place in a margin frame."""
        half, top = self.text["half"], self.above(ends)
        return -half, top, 2 * half, length - top - self.below(ends)


def fit(frame, ends, width=0.0, height=0.0, words=(0.0, 0.0)):
    """`(scale, length)`: the smallest margin frame that is as large as asked, with room for its words.

    `width`, `height` and `words` share a unit of the caller. `scale` is the size of one drawing
    unit in it, and `length` counts drawing units.
    """
    scale = max(width / frame.width, words[0] / (2 * frame.text["half"]))
    return scale, max(frame.shortest(ends), height / scale, frame.above(ends) + words[1] / scale + frame.below(ends))
