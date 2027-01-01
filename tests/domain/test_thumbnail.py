"""The reel's number from a folder's name, and the settings table that asks for it (B135)."""

import pytest
from pydantic import ValidationError

from reelfactory.domain.profile import ThumbnailNumberSettings
from reelfactory.domain.project_layout import numbered_thumbnail_file
from reelfactory.domain.thumbnail import number_text, reel_number_of


@pytest.mark.parametrize(
    ("name", "number"),
    [
        ("06-third-cup-blessing", 6),
        ("14-dark-roast-caffeine", 14),
        ("100-a-hundred", 100),
        ("1-first", 1),
        ("007-zeros-dropped", 7),
    ],
)
def test_b135_the_number_is_the_digits_before_the_first_hyphen(name: str, number: int) -> None:
    assert reel_number_of(name) == number


@pytest.mark.parametrize(
    "name",
    [
        "coffeehouse",  # no number
        "0-zero",  # a reel is counted from 1
        "00-zeros",
        "২-দ্বিতীয়",  # Bangla digits are not a reel number
        "12",  # digits with no hyphen are a name, not a number
        "12abc-name",
        "-5-name",
        "a-12-name",
        "",
    ],
)
def test_b135_a_name_without_a_proper_number_has_none(name: str) -> None:
    assert reel_number_of(name) is None


def test_b135_the_number_reads_with_a_hash_and_keeps_its_digits() -> None:
    assert number_text(6) == "#6"


def test_b135_the_numbered_picture_lies_in_output_named_after_the_video() -> None:
    assert numbered_thumbnail_file("14-dark-roast") == "output/14-dark-roast-thumbnail.png"


def test_b135_the_settings_table_takes_whole_pixels_and_nothing_else() -> None:
    assert ThumbnailNumberSettings(size=140, from_right=60, from_top=60).size == 140
    with pytest.raises(ValidationError):
        ThumbnailNumberSettings.model_validate({"size": 140, "from_right": 60, "from_top": 60.5})
    with pytest.raises(ValidationError):
        ThumbnailNumberSettings.model_validate(
            {"size": 140, "from_right": 60, "from_top": 60, "colour": "red"}
        )
