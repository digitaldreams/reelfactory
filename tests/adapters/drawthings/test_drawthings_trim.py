"""B18: a thin blank strip at an edge is cut off and the frame refilled."""

import pytest
from PIL import Image, ImageDraw, ImageStat

from reelfactory.adapters.drawthings.trim import trim_blank_edges

SIZE = (200, 400)
PAPER = (245, 240, 230)
LARGEST = 0.08


def painted(*, top: int = 0, bottom: int = 0, left: int = 0, right: int = 0) -> Image.Image:
    """A dark picture with blank paper strips of the given widths along its edges."""
    width, height = SIZE
    picture = Image.new("RGB", SIZE, PAPER)
    draw = ImageDraw.Draw(picture)
    for x in range(left, width - right):
        draw.line([(x, top), (x, height - bottom - 1)], fill=(40 + x % 90, 60, 90 + x % 100))
    return picture


def is_paint(line: Image.Image) -> bool:
    """True when the line is dark paint, not light paper."""
    return ImageStat.Stat(line.convert("L")).mean[0] < 150


EDGE_LINES = {
    "top": (0, 0, SIZE[0], 1),
    "bottom": (0, SIZE[1] - 1, SIZE[0], SIZE[1]),
    "left": (0, 0, 1, SIZE[1]),
    "right": (SIZE[0] - 1, 0, SIZE[0], SIZE[1]),
}


@pytest.mark.parametrize("side", ["top", "bottom", "left", "right"])
def test_b18_a_blank_strip_on_any_side_is_cut_off_and_the_size_is_kept(side: str) -> None:
    result = trim_blank_edges(painted(**{side: 15}), LARGEST)

    assert result.size == SIZE
    assert is_paint(result.crop(EDGE_LINES[side]))  # paint, not paper, reaches that edge


def test_b18_a_pale_blue_strip_is_a_colour_not_paper_and_is_left_alone() -> None:
    picture = painted()
    picture.paste((215, 230, 250), (0, 0, SIZE[0], 20))

    assert trim_blank_edges(picture, LARGEST).tobytes() == picture.tobytes()


def test_b18_a_strip_on_two_sides_is_cut_off() -> None:
    result = trim_blank_edges(painted(top=10, left=8), LARGEST)

    assert result.size == SIZE
    top_row = result.crop((0, 0, SIZE[0], 1))
    left_column = result.crop((0, 0, 1, SIZE[1]))
    assert is_paint(top_row)
    assert is_paint(left_column)


def test_b18_a_strip_wider_than_the_limit_is_left_alone() -> None:
    picture = painted(top=40)  # 10% of 400

    assert trim_blank_edges(picture, LARGEST).tobytes() == picture.tobytes()


def test_b18_a_picture_with_no_strip_is_untouched() -> None:
    picture = painted()

    assert trim_blank_edges(picture, LARGEST).tobytes() == picture.tobytes()
