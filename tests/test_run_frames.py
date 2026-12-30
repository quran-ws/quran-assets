"""Borders without a repeating tile (`run`), on a made-up drawing: plain blocks as units.

The rules of `run` live in shared code, so they are tested here and not only through the frames that use
them. See docs/CONVENTIONS.md.
"""
import shutil

import pytest

from qa.frame import border, pieces
from tests.test_frame_js import node

STEPS = {"u1": 40.0, "u2": 120.0, "s1": 50.0, "s2": 45.0, "knot": 20.0, "mid": 80.0, "mid-side": 90.0, "mid-bottom": 80.0}


def block(width, depth=30.0, out=0.0):
    points = [(0.0, -out), (width, -out), (width, depth), (0.0, depth)]
    return [pieces.Layer(1, "c1", "fill", "#000000", [([(p, q) for p, q in zip(points, points[1:] + points[:1])], True)])]


def drawing(**more):
    """`u2` is as long as three `u1`, so that a bottom of its own comes out as long as the top."""
    run = {"axis_side": 70.0, "top": ["u1", "u2"], "side": ["s1", "s2"], "steps": STEPS,
           "spare": {"top": "u2", "side": "s2"}, "drop": {"top": ["u1"], "side": ["s1"]}, **more}
    blocks = {name: block(step, out=4.0 if name == "u2" and more.get("text") else 0.0) for name, step in STEPS.items()}
    half = lambda which: [*run[which], {"top": "mid", "side": "mid-side", "bottom": "mid-bottom"}[which], *run[which][::-1]]
    printed = {"top": half("top"), "side": half("side"), "bottom": half("bottom" if "bottom" in run else "top")}
    return border.Drawing(pieces={"corner": block(70.0), "rail": block(10.0), **blocks}, axis=70.0, repeat=60.0,
                          cut=0.001, run=run, printed=printed)


def published(d):
    """What the browser version reads."""
    return {"files": {}, "outset": round(d.outset([]), 2), "inset": round(d.inset, 2), "solid": {"line": [1], "mono": [1]},
            "axis": d.axis, "repeat": d.repeat, "cut": d.cut, "printed": d.printed,
            "run": {**d.run, "over": {name: d.reach[name][0] for name in STEPS if d.reach[name][0]}}}


def rows(d, which, longest=900.0):
    return [links for _, links in border.variants(d, which, longest)]


def test_a_side_keeps_the_units_drops_them_and_repeats_the_spare_one():
    found = rows(drawing(), "top")
    assert ["mid"] == found[0][1:-1] or ["u2", "mid", "u2"] in found      # `u1` can be left out
    assert ["u1", "u2", "mid", "u2", "u1"] in found
    assert ["u1", "u2", "u2", "mid", "u2", "u2", "u1"] in found
    assert not any("knot" in links for links in found)


def test_one_entry_of_drop_leaves_out_one_unit():
    d = drawing(side=["s1", "s2", "s2"], drop={"top": [], "side": ["s2"]})
    assert ["s1", "s2", "mid-side", "s2", "s1"] in rows(d, "side")


def test_a_single_knot_lets_a_side_grow_by_one():
    plain, more = rows(drawing(), "top"), rows(drawing(even={"top": "knot"}), "top")
    assert all(links in more for links in plain)
    assert ["u1", "u2", "knot", "u2", "u2", "u1"] in more
    assert rows(drawing(even={"top": "knot"}), "side") == rows(drawing(), "side")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("more", [{}, {"even": {"top": "knot"}}, {"top": ["u2"], "bottom": ["u1", "u1", "u1"], "spare": {"top": "u2", "side": "s2", "bottom": "u1"},
                                   "drop": {"top": [], "side": [], "bottom": []},
                                   "text": {"u2": [5.0, 0.0, 55.0, 20.0], "mid-bottom": [5.0, 0.0, 75.0, 20.0]}}],
                         ids=["plain", "knot", "bottom-and-words"])
def test_python_and_the_browser_lay_a_run_out_alike(more):
    d = drawing(**more)
    sizes = [(300, 200), (200, 300), (1000, 1000), (393, 852), (1366, 768)]
    words = "text" in more
    answers = node([{"call": "layout", "slices": published(d), "options": {"width": w, "height": h}} for w, h in sizes])
    for (w, h), answer in zip(sizes, answers):
        frame, scale, _, _ = border.fit(d, w, h)
        assert (answer["top"], answer["side"], answer["bottom"]) == (frame.top, frame.side, frame.bottom), f"{w}x{h}"
        assert answer["scale"] == pytest.approx(scale, rel=1e-6)
    if words:
        width, height = border.printed(d).box[2:]
        answer, = node([{"call": "layout", "slices": published(d), "options": {"width": width, "height": height, "scale": 1,
                         "labels": ["surah-name", "juz-name", "page-number"]}}])
        assert [slot["role"] for slot in answer["slots"][1:]] == ["surah-name", "juz-name", "page-number"]
        assert len(border.printed(d).plaques()) == 3
