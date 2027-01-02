"""A made-up project for the tests of `reel sync`: reels, post texts and two fake places."""

import json
from pathlib import Path
from typing import Any

from insights_parts import EXPORT_PART as INSIGHTS_EXPORT_PART
from insights_parts import FACEBOOK, YOUTUBE, Setup, public

from reelfactory.application.outcome import RunOutcome
from reelfactory.application.sync import SyncRun
from reelfactory.domain.insights import ListedVideo

EXPORT_PART = INSIGHTS_EXPORT_PART + 'youtube_playlist_id = "PL1"\n'
NO_PLAYLIST_PART = INSIGHTS_EXPORT_PART
POST = """[facebook]
text = "{facebook}"

[youtube]
title = "{title}"
description = "A description"
tags = ["one", "two"]
"""
__all__ = ["EXPORT_PART", "FACEBOOK", "NO_PLAYLIST_PART", "YOUTUBE", "SyncSetup", "public"]


class SyncSetup(Setup):
    """Reel `demo` was sent to both places; more reels and listed videos are added by tests."""

    def __init__(self, root: Path, settings_tail: str = EXPORT_PART) -> None:
        super().__init__(root, settings_tail)

    def post(self, reel: str, title: str, facebook: str = "Some text") -> None:
        text = POST.format(title=title, facebook=facebook)
        self.files.files[self.folder(reel) / "post.toml"] = text.encode()

    def list_youtube(self, *videos: tuple[str, str]) -> None:
        """The playlist holds these (id, title); each is public unless a test says otherwise."""
        self.places[YOUTUBE].listed["PL1"] = [_listed(i, title) for i, title in videos]
        for video_id, _ in videos:
            self.places[YOUTUBE].readings.setdefault(video_id, public(views=5))

    def list_facebook(self, *videos: tuple[str, str]) -> None:
        self.places[FACEBOOK].listed["PG1"] = [_listed(i, text) for i, text in videos]
        for video_id, _ in videos:
            self.places[FACEBOOK].readings.setdefault(video_id, public(views=6))

    def exports(self, reel: str) -> list[Any]:
        raw = self.files.files.get(self.folder(reel) / "exports.json")
        return [] if raw is None else json.loads(raw)

    def entries(self, reel: str) -> list[Any]:
        """What `insights.json` holds for the reel, loosely typed so a test can dig into it."""
        return list(self.kept(reel))

    def cache(self) -> dict[str, Any]:
        """The places' parts of `videos/channels.json`."""
        raw = self.files.files[self.root / "videos" / "channels.json"]
        return json.loads(raw)["places"]

    def sync(self) -> RunOutcome:
        return SyncRun(self.files, self.store, self.clock, self.places).run()


def _listed(video_id: str, text: str) -> ListedVideo:
    return ListedVideo(video_id=video_id, text=text, link=f"https://example.com/{video_id}")
