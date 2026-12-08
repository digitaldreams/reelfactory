"""Tests for the lookup places shown to the human (B03)."""

from pathlib import Path

from reelfactory.domain.project_layout import asset_places, asset_places_as_text


def test_b03_the_places_as_text_are_relative_with_a_slash_in_lookup_order() -> None:
    assert asset_places_as_text("demo", "sample") == (
        "videos/demo/",
        "profiles/sample/theme/",
        "shared/",
    )


def test_b03_the_places_as_text_follow_the_lookup_order() -> None:
    places = asset_places(Path(), Path("videos") / "demo", "sample")
    assert asset_places_as_text("demo", "sample") == tuple(f"{place}/" for place in places)
