"""A made-up reel for the detail page's tests: files in memory and a job a test builds up."""

import json
from datetime import UTC, datetime
from pathlib import Path

from factory_line import brief_text_of
from sample_profile_files import sample_files

from reelfactory.adapters.fakes import FakeClock, FakeJobStore, FakeProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.made_from import digest_of_made_from, voice_key
from reelfactory.application.reel_detail import collect_reel_detail
from reelfactory.application.voice_take import TAKE_KEY
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import ReelDetail, StepKind, StepName

ROOT = Path("/project")
FOLDER = ROOT / "videos" / "demo"
BUILD = "output/demo-1.mp4"
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
SCENES = ("One two three.|A ship", "Four five.|A sea")
MAKE = "uv run reel make videos/demo/brief.md"
EXPORT_PART = """
[export]
ai_label = true
made_for_kids = false
youtube_channel_id = "UC1"
youtube_category = 27
facebook_page_id = "PG1"
"""
VOICE_TAKE_PART = """
[voice_take]
file = "input/voice.mp3"
quiet_level = 0.012
shortest_break_seconds = 0.6
length_tolerance = 0.3
kept_quiet_seconds = 0.15
"""


def record(number: int | None, station: Station, result: str = "r") -> StationRecord:
    return StationRecord(scene_number=number, station=station, result=result)


def flagged(station: Station) -> StationRecord:
    flag = WeakResultFlag(scene_number=None, station=station, what="weak")
    return StationRecord(scene_number=None, station=station, result="r", flags=(flag,))


class Reel:
    """A made-up project with reel `demo` at a chosen stage, which a test then changes."""

    def __init__(self, settings_tail: str = "") -> None:
        self.files = FakeProjectFiles(ROOT)
        self.store = FakeJobStore()
        for path, text in sample_files().items():
            if path == "settings.toml":
                text += settings_tail
            self.files.files[ROOT / "profiles" / "sample" / path] = text.encode()
        self.brief_text = brief_text_of(*SCENES)
        self.files.files[FOLDER / "brief.md"] = self.brief_text.encode()
        self.job = Job(brief=read_brief(self.brief_text))

    def save(self) -> None:
        self.store.save(FOLDER, self.job)

    def add(self, *records: StationRecord) -> None:
        for one in records:
            self.job = self.job.with_record(one)

    def make_until(self, last: str, take: bool = True) -> None:
        """Records of every station up to `last`: pictures, voice, video, review, report."""
        stages = ["pictures", "voice", "video", "review", "report"]
        for stage in stages[: stages.index(last) + 1]:
            if stage == "pictures":
                self.add(*(record(n, Station.PICTURES) for n in (1, 2)))
            elif stage == "voice":
                self.add(*(self.voice(n, take) for n in (1, 2)))
            elif stage == "video":
                self.add(self.render(BUILD), record(None, Station.CHECK))
            elif stage == "review":
                self.add(record(None, Station.REVIEW))
            else:
                self.add(record(None, Station.REPORT))

    def render(self, result: str) -> StationRecord:
        """A Render record made from the voice records the job holds now."""
        made_from = {
            voice_key(scene.number): digest_of_made_from(voice.made_from)
            for scene in self.job.brief.scenes
            if (voice := self.job.record_for(scene.number, Station.VOICE)) is not None
        }
        return StationRecord(
            scene_number=None, station=Station.RENDER, result=result, made_from=made_from
        )

    @staticmethod
    def voice(number: int, take: bool) -> StationRecord:
        made_from = {TAKE_KEY: "fingerprint"} if take else {}
        return StationRecord(
            scene_number=number, station=Station.VOICE, result="v", made_from=made_from
        )

    def write(self, name: str, text: str) -> None:
        self.files.files[FOLDER / name] = text.encode()

    def sent_to(self, *places: Destination, build: str = BUILD) -> None:
        records = [
            {
                "destination": place.value,
                "build": build,
                "sent_at": "2026-12-27T10:00:00+00:00",
                "scheduled_for": None,
                "video_id": "x",
                "link": "https://example.com/x",
            }
            for place in places
        ]
        self.write("exports.json", json.dumps(records))

    def detail(self) -> ReelDetail:
        self.save()
        return collect_reel_detail("demo", self.files, self.store, FakeClock(NOW))


def kinds(detail: ReelDetail) -> dict[StepName, StepKind]:
    return {state.step: state.kind for state in detail.steps}


def finished_reel(settings_tail: str = EXPORT_PART + VOICE_TAKE_PART, take: bool = True) -> Reel:
    reel = Reel(settings_tail)
    reel.make_until("report", take)
    return reel
