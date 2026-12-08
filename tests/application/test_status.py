"""`reel status` text: which stations are done and what was flagged, per video."""

from pathlib import Path

from factory_line import job_of

from reelfactory.adapters.fakes import FakeJobStore, FakeProjectFiles
from reelfactory.application.status import describe_videos, stations_done
from reelfactory.domain.job import Station, StationRecord, WeakResultFlag

ROOT = Path("/project")


def fill(files: FakeProjectFiles, *video_ids: str) -> None:
    for video_id in video_ids:
        files.files[ROOT / "videos" / video_id / "brief.md"] = b"x"


def test_a_whole_video_record_or_a_record_for_every_scene_means_done() -> None:
    job = job_of("One two three.|A ship", "Four five.|A sea")  # no scene asks for motion
    job = job.with_record(StationRecord(scene_number=1, station=Station.PICTURES, result="a"))
    job = job.with_record(StationRecord(scene_number=1, station=Station.VOICE, result="v"))
    job = job.with_record(StationRecord(scene_number=2, station=Station.VOICE, result="v"))
    job = job.with_record(StationRecord(scene_number=None, station=Station.RENDER, result="r"))

    assert stations_done(job) == [Station.VOICE, Station.MOTION, Station.RENDER]


def test_motion_is_done_when_every_scene_that_asks_for_motion_has_a_clip() -> None:
    job = job_of("One two three.|A ship|mist drifts", "Four five.|A sea")
    job = job.with_record(StationRecord(scene_number=1, station=Station.MOTION, result="c"))

    assert Station.MOTION in stations_done(job)


def test_motion_is_not_done_while_a_scene_that_asks_for_motion_has_no_clip() -> None:
    job = job_of("One two three.|A ship|mist drifts", "Four five.|A sea|waves roll")
    job = job.with_record(StationRecord(scene_number=1, station=Station.MOTION, result="c"))

    assert Station.MOTION not in stations_done(job)


def test_motion_counts_as_done_when_no_scene_asks_for_motion() -> None:
    job = job_of("One two three.|A ship", "Four five.|A sea")

    assert Station.MOTION in stations_done(job)


def test_no_videos_says_so() -> None:
    text = describe_videos(FakeProjectFiles(ROOT), FakeJobStore())

    assert "No videos found" in text


def test_a_video_without_a_job_is_not_started_and_a_broken_job_does_not_stop_the_list() -> None:
    files = FakeProjectFiles(ROOT)
    fill(files, "a", "b", "c")
    store = FakeJobStore()
    flag = WeakResultFlag(scene_number=2, station=Station.PICTURES, what="weak picture")
    job = job_of("One two three.|A ship|mist drifts", "Four five.|A sea").with_record(
        StationRecord(scene_number=2, station=Station.PICTURES, result="p", flags=(flag,))
    )
    store.save(ROOT / "videos" / "c", job)
    store.texts[ROOT / "videos" / "b"] = "{not json"

    text = describe_videos(files, store)

    a, b, c = text.split("\n\n")
    assert a == "a\n  not started"
    assert b.startswith("b\n  broken: the job file of")
    assert "done: nothing yet" in c
    assert "flags: 1" in c
    assert "scene 2, pictures: weak picture" in c
