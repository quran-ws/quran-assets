"""The reader of path data: a command it does not know would be drawn as stray lines, so it must say so."""
import pytest

from qa.frame import path


def test_two_half_arcs_make_an_ellipse():
    subpaths = path.read("M10 0a8.5 4.2 0 1 0 17 0a8.5 4.2 0 1 0 -17 0z")
    assert len(subpaths) == 1 and subpaths[0][1]
    x0, y0, x1, y1 = path.bounds(subpaths)
    assert (x0, x1) == pytest.approx((10, 27), abs=0.01) and (y0, y1) == pytest.approx((-4.2, 4.2), abs=0.01)


def test_an_unknown_command_is_refused():
    with pytest.raises(ValueError):
        path.read("M0 0B1 1 2 0")


@pytest.mark.parametrize("body", ['<g transform="scale(2)"/>', '<clipPath id="a"/>', '<circle r="1"/>',
                                  '<g class="a" data-part="a" data-layer="1" fill="#000"><path clip-path="url(#a)" d="M0 0h1v1z"/></g>'])
def test_the_piece_reader_refuses_what_it_does_not_draw(body):
    from qa.frame import pieces
    with pytest.raises(ValueError):
        pieces.read(f'<svg xmlns="http://www.w3.org/2000/svg">{body}</svg>')


def test_two_paths_of_one_layer_stay_two():
    from qa.frame import pieces
    layers = pieces.read('<svg xmlns="http://www.w3.org/2000/svg"><g class="a" data-part="a" data-layer="1" fill="#000">'
                         '<path d="M0 0h2v2h-2z"/><path d="M0 0v1h1v-1z"/></g></svg>')
    assert [layer.patch for layer in layers] == [False, True]
    assert "".join(pieces.layers_svg(layers, "x")[1]).count("<path") == 2


def test_every_command_in_both_cases():
    absolute = path.read("M0 0 H10 V10 L0 10 Z M20 0 C20 5 25 5 25 0 S30 -5 30 0 Q35 5 40 0 T50 0 A5 5 0 0 1 60 0")
    relative = path.read("m0,0h10v10l-10 0zm20 0c0 5 5 5 5 0s5-5 5 0q5 5 10 0t10 0a5 5 0 0110 0")
    assert [closed for _, closed in relative] == [True, False]
    for (a, _), (b, _) in zip(absolute, relative, strict=True):
        for one, other in zip(a, b, strict=True):
            for p, q in zip(one, other, strict=True):
                assert p == pytest.approx(q)
    assert absolute[0][0][-1] == ((0, 10), (0, 0))


def test_pairs_after_a_move_are_lines():
    assert path.read("M0 0 1 0 1 1")[0][0] == [((0, 0), (1, 0)), ((1, 0), (1, 1))]
    assert path.read("m1 1 1 0")[0][0] == [((1, 1), (2, 1))]


@pytest.mark.parametrize("data", ["L1 1", "M0 0 X1 1", "M0 0 L1", "M0 0 L", "M0 0z 1 1", "M0 0 a5 5 0 2 0 1 1", "M0 0 l1 1;"])
def test_what_is_not_path_data_is_refused(data):
    with pytest.raises(ValueError):
        path.read(data)
