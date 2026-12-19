"""Contract tests for the picture inspector port: the fake and Pillow."""

from pathlib import Path

import pytest
from PIL import Image

from reelfactory.adapters.fakes import FakePictureInspector
from reelfactory.adapters.pillow import PillowPictureInspector
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import ColourPicture
from reelfactory.ports.picture_inspector import PictureInspector

BROWN = (90, 60, 40)


@pytest.fixture(params=[FakePictureInspector, PillowPictureInspector], ids=["fake", "pillow"])
def inspector(request: pytest.FixtureRequest) -> PictureInspector:
    return request.param()


def test_116_the_colours_come_at_the_asked_size(
    inspector: PictureInspector, tmp_path: Path
) -> None:
    path = tmp_path / "brown.png"
    Image.new("RGB", (30, 60), BROWN).save(path)

    assert inspector.small_colours(path, 10, 20) == ColourPicture.flat(BROWN, 10, 20)


def test_116_a_missing_picture_is_an_unknown_error(
    inspector: PictureInspector, tmp_path: Path
) -> None:
    with pytest.raises(UnknownError, match=r"gone\.png"):
        inspector.small_colours(tmp_path / "gone.png", 10, 20)


def test_116_pillow_keeps_rows_from_the_top_and_dots_from_the_left(tmp_path: Path) -> None:
    path = tmp_path / "corners.png"
    picture = Image.new("RGB", (2, 2), BROWN)
    picture.putpixel((1, 0), (255, 0, 0))
    picture.save(path)

    colours = PillowPictureInspector().small_colours(path, 2, 2)

    assert colours.rows == ((BROWN, (255, 0, 0)), (BROWN, BROWN))


def test_116_a_file_that_is_no_picture_is_an_unknown_error(tmp_path: Path) -> None:
    path = tmp_path / "words.png"
    path.write_text("not a picture")
    with pytest.raises(UnknownError, match=r"words\.png"):
        PillowPictureInspector().small_colours(path, 2, 2)


def test_116_a_colour_picture_has_rows_of_one_length() -> None:
    with pytest.raises(ValueError, match="one length"):
        ColourPicture(((BROWN,), (BROWN, BROWN)))
