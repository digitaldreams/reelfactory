"""Tests for the lookup places shown to the human (B03)."""

from pathlib import Path

import pytest

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.project_layout import asset_places, asset_places_as_text, locate_brief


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
