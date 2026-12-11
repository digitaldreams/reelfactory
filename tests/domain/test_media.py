"""Unit tests for what the stations make: pictures and word timings."""

import pytest
from pydantic import ValidationError

from reelfactory.domain.media import (
    Picture,
    PictureOrigin,
    WordTiming,
)


class TestPicture:
    def test_supplied_picture_has_no_description(self) -> None:
        picture = Picture(scene_number=2, origin=PictureOrigin.SUPPLIED, file_name="ship.jpg")
        assert picture.description is None

    def test_generated_picture_needs_description(self) -> None:
        with pytest.raises(ValidationError):
            Picture(scene_number=1, origin=PictureOrigin.GENERATED, file_name="a.png")
        picture = Picture(
            scene_number=1,
            origin=PictureOrigin.GENERATED,
            file_name="a.png",
            description="A branch",
        )
        assert picture.description == "A branch"

    def test_supplied_picture_with_description_is_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Picture(
                scene_number=1,
                origin=PictureOrigin.SUPPLIED,
                file_name="a.png",
                description="x",
            )

    def test_scene_number_must_be_at_least_one(self) -> None:
        with pytest.raises(ValidationError):
            Picture(scene_number=0, origin=PictureOrigin.SUPPLIED, file_name="a.png")


class TestWordTiming:
    def test_zero_length_word_is_allowed(self) -> None:
        assert WordTiming(word="hi", start=0, end=0).end == 0

    @pytest.mark.parametrize(("start", "end"), [(-0.1, 1), (1, 0.5)])
    def test_bad_times_are_rejected(self, start: float, end: float) -> None:
        with pytest.raises(ValidationError):
            WordTiming(word="hi", start=start, end=end)
