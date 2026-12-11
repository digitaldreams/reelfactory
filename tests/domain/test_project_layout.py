"""Tests for the lookup places shown to the human (B03)."""

from pathlib import Path

import pytest

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.project_layout import (
    asset_not_found_message,
    asset_places,
    asset_places_as_text,
    locate_brief,
    sound_file_name,
    sound_leaves_project,
)


def test_b03_the_places_as_text_are_relative_with_a_slash_in_lookup_order() -> None:
    assert asset_places_as_text("demo", "sample") == (
        "videos/demo/",
        "profiles/sample/theme/",
        "shared/",
    )


def test_b03_the_places_as_text_follow_the_lookup_order() -> None:
    places = asset_places(Path(), Path("videos") / "demo", "sample")
    assert asset_places_as_text("demo", "sample") == tuple(f"{place}/" for place in places)


def test_a_brief_is_located_by_its_path(tmp_path: Path) -> None:
    place = locate_brief(tmp_path / "videos" / "demo" / "brief.md")

    assert place.root == tmp_path
    assert place.video_folder == tmp_path / "videos" / "demo"
    assert place.brief_path == place.video_folder / "brief.md"


@pytest.mark.parametrize("wrong", ["brief.md", "videos/brief.md", "videos/demo/other.md"])
def test_a_brief_in_any_other_place_is_a_wrong_brief(tmp_path: Path, wrong: str) -> None:
    with pytest.raises(BriefWrongError, match=r"videos/<id>/brief\.md"):
        locate_brief(tmp_path / wrong)


def test_b55_a_sound_name_is_a_wav_file_in_the_sounds_folder() -> None:
    assert sound_file_name("birds") == "sounds/birds.wav"


@pytest.mark.parametrize("name", ["..", "../x", "a/b", "a\\b", "rain..heavy"])
def test_b55_a_sound_name_with_dots_or_separators_leaves_the_project(name: str) -> None:
    assert sound_leaves_project(name)


def test_b55_a_plain_sound_name_stays_in_the_project() -> None:
    assert not sound_leaves_project("birds")


def test_the_not_found_message_names_the_kind_the_scene_and_the_places() -> None:
    message = asset_not_found_message("sound", 2, "sounds/birds.wav", "demo", "sample")

    assert message == (
        "scene 2: sound 'sounds/birds.wav' was not found in any of: "
        "videos/demo/, profiles/sample/theme/, shared/"
    )
