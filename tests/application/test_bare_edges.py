"""README 116: bare paper at the edges of a painting is found by its colour."""

import pytest

from reelfactory.application.bare_edges import HEIGHT, WIDTH, has_bare_edge
from reelfactory.domain.inspection import ColourPicture, Dot

PAPER, PAINT = (245, 234, 214), (120, 80, 50)
PALE_SKY = (234, 227, 205)  # close to paper, as in the hill pictures


def painting(dots: dict[str, Dot], part: float = 1.0) -> ColourPicture:
    """Paint all over, with the named sides in another colour along `part` of their length."""

    def dot(x: int, y: int) -> Dot:
        sides = {"top": y < 10, "bottom": y >= HEIGHT - 10, "left": x < 8, "right": x >= WIDTH - 8}
        along = {"top": x / WIDTH, "bottom": x / WIDTH, "left": y / HEIGHT, "right": y / HEIGHT}
        for side, colour in dots.items():
            if sides[side] and along[side] < part:
                return colour
        return PAINT

    return ColourPicture(tuple(tuple(dot(x, y) for x in range(WIDTH)) for y in range(HEIGHT)))


def test_a_painting_that_fills_the_picture_has_no_bare_edge() -> None:
    assert not has_bare_edge(painting({}), "#F5EAD6")


@pytest.mark.parametrize("side", ["top", "bottom", "left", "right"])
def test_paper_along_any_side_is_a_bare_edge(side: str) -> None:
    assert has_bare_edge(painting({side: PAPER}), "#F5EAD6")


def test_a_pale_sky_is_not_paper() -> None:
    assert not has_bare_edge(painting({"top": PALE_SKY}), "#F5EAD6")


def test_half_a_bottom_is_enough_but_half_a_side_is_not() -> None:
    assert has_bare_edge(painting({"bottom": PAPER}, part=0.5), "#F5EAD6")
    assert not has_bare_edge(painting({"left": PAPER}, part=0.5), "#F5EAD6")


def test_another_paper_colour_is_the_profiles_choice() -> None:
    assert not has_bare_edge(painting({"bottom": PAPER}), "#FFFFFF")
