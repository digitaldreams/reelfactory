"""Unit tests for the job, its station records and weak-result flags."""

import pytest
from pydantic import ValidationError

from reelfactory.domain.brief import Brief, Scene
from reelfactory.domain.job import (
    Job,
    PictureDescription,
    PictureOption,
    Station,
    StationRecord,
    WeakResultFlag,
)


def make_job() -> Job:
    scene = Scene(number=1, line="Hello", picture="A branch")
    brief = Brief(schema=1, id="x", profile="p", title="T", scenes=(scene,))
    return Job(brief=brief)


def make_flag() -> WeakResultFlag:
    return WeakResultFlag(
        scene_number=1,
        station=Station.PICTURES,
        what="picture missed its check",
        reasons=("Is there a branch?",),
    )


def test_new_job_holds_the_brief_copy_and_no_records() -> None:
    job = make_job()
    assert job.records == ()
    assert job.record_for(1, Station.PICTURES) is None


def test_record_is_stored_and_found() -> None:
    record = StationRecord(
        scene_number=1,
        station=Station.PICTURES,
        result="pictures/1.png",
        made_from={"scene.picture": "A branch", "adapter": "fake"},
        flags=(make_flag(),),
    )
    job = make_job().with_record(record)
    assert job.record_for(1, Station.PICTURES) == record
    assert job.record_for(1, Station.VOICE) is None
    assert job.flags == (make_flag(),)


def test_whole_video_record_has_no_scene_number() -> None:
    flag = WeakResultFlag(station=Station.RENDER, what="too long", reasons=("over limit",))
    record = StationRecord(
        station=Station.RENDER,
        result="final.mp4",
        made_from={"pictures/1.png": "abc"},
        flags=(flag,),
    )
    job = make_job().with_record(record)
    assert record.scene_number is None
    assert job.record_for(None, Station.RENDER) == record
    assert job.record_for(1, Station.RENDER) is None
    assert job.flags == (flag,)


def test_new_record_replaces_the_old_one_and_the_job_is_unchanged() -> None:
    first = StationRecord(scene_number=1, station=Station.VOICE, result="a.wav")
    second = StationRecord(scene_number=1, station=Station.VOICE, result="b.wav")
    original = make_job().with_record(first)
    updated = original.with_record(second)
    assert updated.records == (second,)
    assert original.records == (first,)


def test_job_saved_as_json_loads_back_equal() -> None:
    record = StationRecord(
        scene_number=1,
        station=Station.PICTURES,
        result="pictures/1.png",
        made_from={"scene.picture": "A branch"},
        flags=(make_flag(),),
    )
    job = make_job().with_record(record)
    assert Job.model_validate_json(job.model_dump_json()) == job


def test_unknown_field_in_a_saved_job_is_rejected() -> None:
    with pytest.raises(ValidationError, match="stale"):
        StationRecord.model_validate({"station": "voice", "result": "a.wav", "stale": 1})


def test_scene_number_must_be_at_least_one_when_given() -> None:
    with pytest.raises(ValidationError):
        StationRecord(scene_number=0, station=Station.VOICE, result="a.wav")
    with pytest.raises(ValidationError):
        WeakResultFlag(scene_number=0, station=Station.VOICE, what="x")


def test_there_are_ten_stations() -> None:
    assert len(Station) == 10


def test_b91_flags_of_a_scene_no_longer_in_the_brief_are_ignored() -> None:
    gone = WeakResultFlag(scene_number=2, station=Station.PICTURES, what="picture")
    whole = WeakResultFlag(station=Station.RENDER, what="video")
    records = (
        StationRecord(scene_number=1, station=Station.PICTURES, result="a", flags=(make_flag(),)),
        StationRecord(scene_number=2, station=Station.PICTURES, result="b", flags=(gone,)),
        StationRecord(station=Station.RENDER, result="c", flags=(whole,)),
    )
    job = make_job()
    for record in records:
        job = job.with_record(record)

    assert job.flags == (make_flag(), whole)


def test_an_option_that_was_not_painted_cannot_have_passed() -> None:
    with pytest.raises(ValidationError, match="not painted"):
        PictureOption(
            file="pictures/scene-1-1.png",
            from_description=PictureDescription.MAIN,
            painted=False,
            passed=True,
        )
