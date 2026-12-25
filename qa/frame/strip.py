"""A frame that grows in one direction: around a margin mark, or around a surah name.

    margin frame   cap, bar, foot   upright: x = 0 is its axis, y = 0 the tip of its rod.
                                    The foot closes it, or a second cap, turned over.
    surah header   end, bar         level: y = 0 is its axis, x = 0 its outer edge.
                                    Both ends are the same piece.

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
        if self.level:
            return [("end", still), ("bar", (stretch, 0, 0, 1, self.end, 0)), ("end", (-1, 0, 0, 1, length, 0))]
        last = ("cap", (1, 0, 0, -1, 0, length)) if ends == 2 else ("foot", (1, 0, 0, 1, 0, length - self.foot))
        return [("cap", still), ("bar", (1, 0, 0, stretch, 0, self.end)), last]

    def box(self, length):
        """`(x, y, width, height)` of all the artwork."""
        half = self.width / 2
        return (0.0, -half, length, self.width) if self.level else (-half, 0.0, self.width, length)

    def below(self, ends):
        """How much stays blank below the words."""
        return self.text["top" if ends == 2 else "bottom"]

    def place(self, length, ends):
        """`(x, y, width, height)` of the free place in a margin frame."""
        half, top = self.text["half"], self.text["top"]
        return -half, top, 2 * half, length - top - self.below(ends)


def fit(frame, ends, width=0.0, height=0.0, words=(0.0, 0.0)):
    """`(scale, length)`: the smallest margin frame that is as large as asked, with room for its words.

    `width`, `height` and `words` share a unit of the caller. `scale` is the size of one drawing
    unit in it, and `length` counts drawing units.
    """
    scale = max(width / frame.width, words[0] / (2 * frame.text["half"]))
    return scale, max(frame.shortest(ends), height / scale, frame.text["top"] + words[1] / scale + frame.below(ends))
