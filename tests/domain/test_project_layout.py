"""Tests for the lookup places shown to the human (B03)."""

from pathlib import Path

import pytest

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.project_layout import (
    asset_not_found_message,
    asset_places,
    asset_places_as_text,
    build_number_of,
    check_frame_file,
    check_sheet_file,
    locate_brief,
    look_sheet_file,
    sound_file_name,
    sound_leaves_project,
    video_file,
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


def test_b98_a_build_has_a_numbered_video_and_a_look_sheet_with_the_same_number() -> None:
    assert video_file("demo", 2) == "output/demo-2.mp4"
    assert look_sheet_file("demo", 2) == "output/demo-2-look.png"


def test_b98_the_number_is_read_back_from_a_recorded_video() -> None:
    assert build_number_of("demo", video_file("demo", 12)) == 12


@pytest.mark.parametrize(
    "recorded", ["output/demo.mp4", "output/demo-x.mp4", "output/demo--1.mp4", "output/demo-.mp4"]
)
def test_b98_a_recorded_path_without_a_number_gives_none(recorded: str) -> None:
    assert build_number_of("demo", recorded) is None


def test_b61_the_contact_sheet_takes_the_builds_number() -> None:
    assert check_sheet_file("demo", 2) == "output/demo-2-check.png"


def test_b61_a_checked_frame_is_named_by_its_millisecond_inside_the_work_folder() -> None:
    assert check_frame_file(12.4) == "work/check/at-0012400.png"
    assert check_frame_file(0) == "work/check/at-0000000.png"
    assert check_frame_file(1.0004) == check_frame_file(1.0)
