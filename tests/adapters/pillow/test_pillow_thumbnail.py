"""The Pillow thumbnail maker: the pill sits at the top right and the rest is the picture (B135)."""

from pathlib import Path

import pytest
from PIL import Image, ImageChops
from timeline_parts import style_of

from reelfactory.adapters.pillow import PillowThumbnailMaker
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.thumbnail import NumberedThumbnail

FRAME = (270, 480)
PAPER = (200, 150, 100)
PILL = (0x2B, 0x2B, 0x2B)


def request_for(
    folder: Path, text: str = "#14", from_right: int = 15, from_top: int = 15
) -> NumberedThumbnail:
    return NumberedThumbnail(
        source=folder / "scene.png",
        output=folder / "output" / "14-demo-thumbnail.png",
        text=text,
        style=style_of().model_copy(update={"label_size": 30, "label_padding": 8}),
        frame_width=FRAME[0],
        frame_height=FRAME[1],
        from_right=from_right,
        from_top=from_top,
    )


def made(request: NumberedThumbnail, source_size: tuple[int, int] = FRAME) -> Image.Image:
    Image.new("RGB", source_size, PAPER).save(request.source)
    PillowThumbnailMaker().make(request)
    with Image.open(request.output) as opened:
        return opened.convert("RGB")


def changed_box(picture: Image.Image) -> tuple[int, int, int, int]:
    """The box of everything that is not the plain paper."""
    difference = ImageChops.difference(picture, Image.new("RGB", picture.size, PAPER))
    box = difference.getbbox()
    assert box is not None
    return box


def test_b135_the_thumbnail_has_the_frames_size(tmp_path: Path) -> None:
    assert made(request_for(tmp_path)).size == FRAME


def test_b135_the_pill_is_inside_the_frame_at_the_top_right_with_the_asked_space(
    tmp_path: Path,
) -> None:
    picture = made(request_for(tmp_path, from_right=15, from_top=20))

    left, top, right, bottom = changed_box(picture)

    assert right == FRAME[0] - 15
    assert top == 20
    assert left > FRAME[0] // 2
    assert bottom < FRAME[1] // 4
    assert picture.getpixel((left + 3, top + 12)) == PILL


def test_b135_all_but_the_pill_is_the_picture_unchanged(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    picture = made(request)
    left, top, right, bottom = changed_box(picture)

    outside = picture.copy()
    outside.paste(PAPER, (left, top, right, bottom))

    assert outside.tobytes() == Image.new("RGB", FRAME, PAPER).tobytes()


def test_b135_a_picture_of_another_size_is_cut_to_fill_the_frame(tmp_path: Path) -> None:
    for source_size in [(135, 240), (540, 600), (1000, 480)]:
        picture = made(request_for(tmp_path), source_size)
        assert picture.size == FRAME
        assert picture.getpixel((5, FRAME[1] - 5)) == PAPER


def test_b135_a_longer_number_makes_a_wider_pill_that_still_ends_at_the_same_place(
    tmp_path: Path,
) -> None:
    short = changed_box(made(request_for(tmp_path, "#7")))
    long = changed_box(made(request_for(tmp_path, "#100")))

    assert long[2] == short[2]
    assert long[0] < short[0]


def test_b135_a_number_that_does_not_fit_is_an_unknown_error_and_writes_nothing(
    tmp_path: Path,
) -> None:
    request = request_for(tmp_path, from_right=FRAME[0])
    Image.new("RGB", FRAME, PAPER).save(request.source)

    with pytest.raises(UnknownError, match="does not fit"):
        PillowThumbnailMaker().make(request)

    assert not request.output.exists()


def test_b135_a_file_that_is_no_picture_is_an_unknown_error(tmp_path: Path) -> None:
    request = request_for(tmp_path)
    request.source.write_text("not a picture")

    with pytest.raises(UnknownError, match=r"14-demo-thumbnail\.png"):
        PillowThumbnailMaker().make(request)
