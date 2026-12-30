"""Margin frames drawn as filled shapes (an outlined print) instead of stroked centre lines.

The same three promises as for stroked frames: the bar stretches without changing the width of a line,
its edges are straight and parallel, and cap, bar and foot meet without a step."""
import dataclasses

import pytest

from qa.frame import build, strip

FRAMES = {f"{job['mushaf']}/{job['form']}" if "form" in job else job["mushaf"]: build.load_margin_frame(job)
          for job in build.jobs("margin-frame")}
FILLED = [name for name, frame in FRAMES.items() if not any(layer.kind == "stroke" for layer in frame.pieces["bar"])]
STEP = 0.2                                              # units; less than a twentieth of the thinnest line


def point(segment, t):
    while len(segment) > 1:
        segment = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(segment, segment[1:])]
    return segment[0]


def edges(frame, piece, part, y):
    """Where the outlines of one part cross the line across the piece at `y`."""
    found = []
    for layer in frame.pieces[piece]:
        if layer.part != part or layer.kind == "stroke":
            continue
        for segments, _ in layer.paths:
            points = [point(list(segment), k / 64) for segment in segments for k in range(65)]
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (y0 <= y) != (y1 <= y):
                    found.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
    return sorted(found)


def steps(frame):
    """Every place where a piece does not go on as the bar does. A tint runs under the ink and is left out."""
    faults = []
    for part in sorted({layer.part for layer in frame.pieces["bar"]} - {"tint"}):
        bar = edges(frame, "bar", part, strip.BAR_LENGTH / 2)
        for piece, y in (("cap", frame.end - 0.02), ("foot", 0.02)):
            if piece not in frame.pieces:
                continue
            other = edges(frame, piece, part, y)
            if len(other) != len(bar) or any(abs(a - b) > STEP for a, b in zip(bar, other)):
                faults.append((part, piece, [round(x, 2) for x in bar], [round(x, 2) for x in other]))
        if any(abs(a + b) > STEP for a, b in zip(bar, bar[::-1])):
            faults.append((part, "second cap: the two sides differ", bar))
    return faults


def bent(frame):
    """Segments of the bar that are neither along it nor on one of its two ends."""
    wrong = []
    for layer in frame.pieces["bar"]:
        for segments, _ in layer.paths:
            for segment in segments:
                xs, ys = [p[0] for p in segment], [p[1] for p in segment]
                along = max(xs) - min(xs) < 1e-6
                end = max(ys) - min(ys) < 1e-6 and min(abs(ys[0]), abs(ys[0] - strip.BAR_LENGTH)) < 0.1
                if not (along or end):
                    wrong.append((layer.part, segment))
    return wrong


@pytest.mark.parametrize("name", FILLED)
def test_filled_pieces_meet_without_a_step(name):
    assert not steps(FRAMES[name])


@pytest.mark.parametrize("name", FILLED)
def test_a_filled_bar_is_straight(name):
    assert not bent(FRAMES[name])


@pytest.mark.parametrize("name", FILLED)
def test_stretching_keeps_the_width_of_the_lines(name):
    """At two lengths the bar is scaled along itself only, by different amounts."""
    frame = FRAMES[name]
    for ends in (1, 2):
        along = []
        for length in (frame.shortest(ends) + 100, frame.shortest(ends) + 500):
            for piece, (a, b, c, d, *_) in frame.placed(length, ends):
                if piece == "bar":
                    assert b == 0 and c == 0 and 1 in (abs(a), abs(d))
                    along.append(a if abs(d) == 1 else d)
        assert along[0] != along[-1]


@pytest.mark.parametrize("name", FILLED[:1])
def test_the_checks_see_a_planted_step(name):
    """A bar whose line moves aside by one unit half way down is caught by both checks."""
    frame = FRAMES[name]
    broken = dataclasses.replace if dataclasses.is_dataclass(frame.pieces["bar"][0]) else None
    moved = []
    for layer in frame.pieces["bar"]:
        paths = [([[(x + 1, y) for x, y in segment] for segment in segments], closed) for segments, closed in layer.paths]
        moved.append(broken(layer, paths=paths) if layer.part == "line" else layer)
    planted = strip.Strip.__new__(strip.Strip)
    planted.__dict__.update(frame.__dict__, pieces={**frame.pieces, "bar": moved})
    assert steps(planted)
    slanted = [dataclasses.replace(layer, paths=[([[(x + 0.01 * y, y) for x, y in s] for s in segments], closed)
                                                 for segments, closed in layer.paths]) for layer in frame.pieces["bar"]]
    planted.pieces = {**frame.pieces, "bar": slanted}
    assert bent(planted)


# --- page frames of filled shapes ----------------------------------------------------------------

PAGES = {f"{job['mushaf']}/{job['form']}" if "form" in job else job["mushaf"]: build.load(job) for job in build.jobs("page-frame")}
FILLED_PAGES = [name for name, d in PAGES.items() if "edge" in d.pieces and not any(layer.kind == "stroke" for layer in d.pieces["edge"])]


def cut_edges(drawing, piece, part, x):
    """Where the outlines of one part cross the cut of a page frame at `x`, from the outer line inwards."""
    found = []
    for layer in drawing.pieces[piece]:
        if layer.part != part or layer.kind == "stroke":
            continue
        for segments, _ in layer.paths:
            points = [point(list(segment), k / 64) for segment in segments for k in range(65)]
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (x0 <= x) != (x1 <= x):
                    found.append(y0 + (x - x0) / (x1 - x0) * (y1 - y0))
    return sorted(found)


def page_steps(drawing):
    faults = []
    for part in sorted({layer.part for layer in drawing.pieces["edge"]} - {"tint"}):
        joint = cut_edges(drawing, "joint", part, drawing.cut - 0.02)
        for piece, x in (("edge", drawing.cut + 0.02), ("corner", drawing.axis + drawing.cut - 0.02)):
            other = cut_edges(drawing, piece, part, x)
            if len(other) != len(joint) or any(abs(a - b) > STEP for a, b in zip(joint, other)):
                faults.append((part, piece, [round(y, 2) for y in joint], [round(y, 2) for y in other]))
    return faults


@pytest.mark.parametrize("name", FILLED_PAGES)
def test_filled_page_pieces_meet_without_a_step(name):
    assert not page_steps(PAGES[name])


@pytest.mark.parametrize("name", FILLED_PAGES[:1])
def test_the_page_check_sees_a_planted_step(name):
    drawing = PAGES[name]
    moved = [dataclasses.replace(layer, paths=[([[(x, y + 1) for x, y in s] for s in segments], closed)
                                               for segments, closed in layer.paths]) for layer in drawing.pieces["edge"]]
    assert page_steps(dataclasses.replace(drawing, pieces={**drawing.pieces, "edge": moved}))
