"""The cache model and the playlist setting of `reel sync` (B146)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from reelfactory.domain.channels import CachedPlace, CachedVideo, ChannelsCache
from reelfactory.domain.insights import VideoNumbers, VideoState
from reelfactory.domain.post import Destination
from reelfactory.domain.profile import ExportSettings

NOW = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)


def a_part(video_id: str) -> CachedPlace:
    video = CachedVideo(
        video_id=video_id,
        text=None,
        link="https://example.com/v",
        published_at=None,
        state=VideoState.PUBLIC,
        numbers=VideoNumbers(views=3),
    )
    return CachedPlace(synced_at=NOW, videos=(video,))


def test_b146_replacing_one_place_keeps_the_other() -> None:
    cache = ChannelsCache().with_place(Destination.FACEBOOK, a_part("fb1"))

    newer = cache.with_place(Destination.YOUTUBE, a_part("yt1"))

    assert set(newer.places) == {Destination.FACEBOOK, Destination.YOUTUBE}
    assert newer.places[Destination.FACEBOOK] == a_part("fb1")


def test_b146_the_cache_survives_a_round_trip_through_json() -> None:
    cache = ChannelsCache().with_place(Destination.YOUTUBE, a_part("yt1"))

    assert ChannelsCache.model_validate_json(cache.model_dump_json()) == cache


def test_b146_a_time_without_a_zone_is_refused() -> None:
    with pytest.raises(ValidationError):
        CachedPlace.model_validate({"synced_at": "2027-01-02T09:00:00", "videos": []})


def test_b144_the_playlist_id_is_empty_by_default_and_strict() -> None:
    base = {"ai_label": True, "made_for_kids": False, "youtube_category": 27}

    assert ExportSettings.model_validate(base).youtube_playlist_id == ""
    with pytest.raises(ValidationError):
        ExportSettings.model_validate({**base, "youtube_playlist_id": 5})
