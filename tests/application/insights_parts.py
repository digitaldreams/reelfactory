"""A made-up project with exported reels, for the tests of `reel insights`. No network."""

import json
from datetime import UTC, datetime
from pathlib import Path

from factory_line import job_of
from sample_profile_files import sample_files

from reelfactory.adapters.fakes import (
    FakeClock,
    FakeInsights,
    FakeJobStore,
    FakeProjectFiles,
    FakeVideoInspector,
)
from reelfactory.application.insights import InsightsRun
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoNumbers, VideoReading, VideoState
from reelfactory.domain.job import Station, StationRecord
from reelfactory.domain.post import Destination

BUILD = "output/demo-1.mp4"
NOW = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
YOUTUBE = Destination.YOUTUBE
FACEBOOK = Destination.FACEBOOK
EXPORT_PART = """
[export]
ai_label = true
made_for_kids = false
youtube_channel_id = "UC1"
youtube_category = 27
facebook_page_id = "PG1"
"""
REEL_SECONDS = 20.0


def public(**numbers: float) -> VideoReading:
    """A public reading with the numbers given; the others stay missing."""
    return VideoReading(state=VideoState.PUBLIC, numbers=VideoNumbers.model_validate(numbers))


class Setup:
    """Reel `demo` went to YouTube as `yt1` and to Facebook as `fb1`; two fake places answer."""

    def __init__(self, root: Path, settings_tail: str = EXPORT_PART) -> None:
        self.root = root
        self.files = FakeProjectFiles(root)
        self.store = FakeJobStore()
        self.clock = FakeClock(NOW)
        self.inspector = FakeVideoInspector(seconds=REEL_SECONDS)
        self.places: dict[Destination, FakeInsights] = {
            YOUTUBE: FakeInsights(Account(id="UC1", name="Coffee"), {"yt1": public(views=1)}),
            FACEBOOK: FakeInsights(Account(id="PG1", name="Coffee Page"), {"fb1": public(views=2)}),
        }
        for path, text in sample_files().items():
            if path == "settings.toml":
                text += settings_tail
            self.files.files[root / "profiles" / "sample" / path] = text.encode()
        self.add_reel("demo", [(YOUTUBE, "yt1"), (FACEBOOK, "fb1")])

    def folder(self, reel: str) -> Path:
        return self.root / "videos" / reel

    def add_reel(self, reel: str, sent: list[tuple[Destination, str]]) -> None:
        """A finished reel with a real (tiny) build file, as the inspector needs one on disk."""
        folder = self.folder(reel)
        build = folder / BUILD
        build.parent.mkdir(parents=True, exist_ok=True)
        build.write_bytes(b"video")
        self.files.files[build] = b"video"
        job = job_of("One two three.|A ship").with_record(
            StationRecord(station=Station.RENDER, result=BUILD, made_from={})
        )
        self.store.save(folder, job)
        if sent:
            self.write_exports(reel, sent)

    def write_exports(self, reel: str, sent: list[tuple[Destination, str]]) -> None:
        records = [
            {
                "destination": place.value,
                "build": BUILD,
                "sent_at": "2026-12-29T10:00:00+00:00",
                "scheduled_for": None,
                "video_id": video_id,
                "link": f"https://example.com/{video_id}",
            }
            for place, video_id in sent
        ]
        self.files.files[self.folder(reel) / "exports.json"] = json.dumps(records).encode()

    def kept(self, reel: str = "demo") -> list[dict[str, object]]:
        raw = self.files.files.get(self.folder(reel) / "insights.json")
        return [] if raw is None else json.loads(raw)

    def run(self, video_id: str | None = None) -> RunOutcome:
        runner = InsightsRun(self.files, self.store, self.clock, self.inspector, self.places)
        return runner.run(video_id)
