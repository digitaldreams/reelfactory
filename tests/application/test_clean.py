"""`reel clean`: only finished videos from before today lose their work folder (README 121)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from factory_line import job_of

from reelfactory.adapters.fakes import FakeJobStore, FakeProjectFiles
from reelfactory.application.clean import clean_videos
from reelfactory.domain.job import Station, StationRecord

ROOT = Path("/project")
DHAKA = timezone(timedelta(hours=6))
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=DHAKA)
YESTERDAY = NOW - timedelta(days=1)


class Videos:
    """A project in memory, with a helper that adds one built video."""

    def __init__(self) -> None:
        self.files = FakeProjectFiles(ROOT)
        self.store = FakeJobStore()

    def add(
        self,
        video_id: str,
        started_at: datetime | None = YESTERDAY,
        stations: tuple[Station, ...] = (Station.RENDER, Station.REPORT),
        has_video: bool = True,
    ) -> Path:
        folder = ROOT / "videos" / video_id
        self.files.files[folder / "brief.md"] = b"brief"
        self.files.files[folder / "work/frames/frame-000001.png"] = b"x" * 2_500_000
        if has_video:
            self.files.files[folder / "output/v-1.mp4"] = b"video"
        job = job_of("One two three.|A ship").model_copy(update={"started_at": started_at})
        for station in stations:
            result = "output/v-1.mp4" if station is Station.RENDER else "report.md"
            job = job.with_record(StationRecord(station=station, result=result))
        self.store.save(folder, job)
        return folder

    def clean(self, delete: bool = True, now: datetime = NOW) -> str:
        return clean_videos(self.files, self.store, now, delete)


@pytest.fixture
def videos() -> Videos:
    return Videos()


def test_a_finished_video_from_before_today_loses_only_its_work_folder(videos: Videos) -> None:
    folder = videos.add("a")

    text = videos.clean()

    assert text == "a: 2.5 MB freed\n\nFreed 2.5 MB."
    assert set(videos.files.files) == {folder / "brief.md", folder / "output/v-1.mp4"}


def test_without_delete_it_only_says_what_could_go(videos: Videos) -> None:
    videos.add("a")
    before = dict(videos.files.files)

    text = videos.clean(delete=False)

    assert "a: 2.5 MB can be freed" in text
    assert "Nothing was deleted: add --delete to do it." in text
    assert videos.files.files == before


def assert_kept(videos: Videos, why: str, now: datetime = NOW) -> None:
    before = dict(videos.files.files)
    text = videos.clean(now=now)
    assert text == f"a: kept, {why}\n\nNothing to delete."
    assert videos.files.files == before


@pytest.mark.parametrize("stations", [(), (Station.RENDER,), (Station.REPORT,)])
def test_an_unfinished_video_is_kept(videos: Videos, stations: tuple[Station, ...]) -> None:
    videos.add("a", stations=stations)
    assert_kept(videos, "the video is not finished")


def test_a_video_whose_mp4_is_gone_is_kept(videos: Videos) -> None:
    videos.add("a", has_video=False)
    assert_kept(videos, "the video is not finished")


def test_a_video_without_a_job_is_kept(videos: Videos) -> None:
    del videos.store.texts[videos.add("a")]
    assert_kept(videos, "the video is not finished")


def test_a_broken_job_is_kept(videos: Videos) -> None:
    videos.store.texts[videos.add("a")] = "{not json"
    assert_kept(videos, "its job file is broken")


def test_a_job_without_a_start_time_is_kept(videos: Videos) -> None:
    videos.add("a", started_at=None)
    assert_kept(videos, "its job does not say when it ran")


def test_today_is_the_day_of_the_human_not_of_the_saved_utc_time(videos: Videos) -> None:
    """05:40 in Dhaka on the 20th is saved as 23:40 UTC on the 19th: still today."""
    videos.add("a", started_at=datetime.fromisoformat("2026-12-19T23:40:00+00:00"))
    assert_kept(videos, "its last run was today")


def test_a_run_that_started_just_before_midnight_may_still_be_going(videos: Videos) -> None:
    videos.add("a", started_at=datetime(2026, 12, 19, 23, 30, tzinfo=DHAKA))
    just_after_midnight = datetime(2026, 12, 20, 0, 30, tzinfo=DHAKA)
    assert_kept(videos, "its last run may still be going", now=just_after_midnight)


def test_a_video_with_nothing_in_work_is_kept(videos: Videos) -> None:
    videos.files.delete_work_folder(videos.add("a"))
    assert_kept(videos, "nothing to free")


def test_one_broken_video_does_not_stop_the_others_and_gigabytes_are_added_up(
    videos: Videos, monkeypatch: pytest.MonkeyPatch
) -> None:
    videos.store.texts[videos.add("a")] = "{not json"
    videos.add("b")
    videos.add("c")

    def six_gigabytes(video_folder: Path) -> int:
        return 6_000_000_000

    monkeypatch.setattr(videos.files, "work_folder_size", six_gigabytes)

    lines = videos.clean().splitlines()

    assert lines[0] == "a: kept, its job file is broken"
    assert lines[1:3] == ["b: 6.0 GB freed", "c: 6.0 GB freed"]
    assert lines[-1] == "Freed 12.0 GB."


def test_no_videos_says_so(videos: Videos) -> None:
    assert "No videos found" in videos.clean()
