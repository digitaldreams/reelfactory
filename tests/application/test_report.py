"""Tests for the Report station (B80, B82) and the exit codes (B83)."""

from datetime import timedelta

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.adapters.fakes import FakeClock
from reelfactory.application.report import LAST_LINE, report_text
from reelfactory.domain.art_review import ArtReview, ReviewFix
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.tool import Tool

RUN_TIME = timedelta(minutes=3, seconds=12)
WARNING = ValidationWarning(check="flagged-words", scene_number=2, message="a flagged word")
FLAG = WeakResultFlag(
    scene_number=1, station=Station.PICTURES, what="picture", reasons=("too dark", "blurry")
)


class TimePasses:
    """A test station placed before Report: it moves the fake clock and changes nothing else."""

    def __init__(self, clock: FakeClock, how_long: timedelta) -> None:
        self._clock = clock
        self._how_long = how_long

    @property
    def name(self) -> Station:
        return Station.REPORT

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return ()

    def run(self, job: Job) -> Job:
        self._clock.wait_until(self._clock.now() + self._how_long)
        return job


def read_report(factory: FactoryLine) -> str:
    return (factory.video_folder / "report.md").read_text(encoding="utf-8")


def run_with_time_passing(factory: FactoryLine) -> Job:
    stations = factory.stations()
    stations.insert(-1, TimePasses(factory.clock, RUN_TIME))  # just before Report
    return factory.run(stations)


def test_b80_a_full_run_writes_a_report_with_four_parts_and_the_run_time(
    factory: FactoryLine,
) -> None:
    factory.write_brief("One two three.|A ship|Slow zoom", "Four five.|A sea")

    job = run_with_time_passing(factory)

    report = read_report(factory)
    assert "# Report: T" in report
    for heading in ("## Done", "## Look at", "## Art review", "## For a human"):
        assert heading in report
    assert "- Scenes: 2" in report
    assert "- Run time: 3 min 12 s" in report
    record = job.record_for(None, Station.REPORT)
    assert record is not None
    assert record.result == "report.md"


def test_b98_the_report_names_the_newest_numbered_video(factory: FactoryLine) -> None:
    factory.write_brief("One two three.|A ship")
    factory.run(factory.stations())
    factory.write_brief("Other words here.|A ship")

    factory.run(factory.stations())

    assert "- Video: output/demo-2.mp4" in read_report(factory)


def test_b80_the_run_time_is_measured_from_the_start_of_this_run(factory: FactoryLine) -> None:
    factory.write_brief("One two.|A ship")
    run_with_time_passing(factory)
    factory.clock.wait_until(factory.clock.now() + timedelta(hours=1))  # idle between runs

    run_with_time_passing(factory)

    assert "- Run time: 3 min 12 s" in read_report(factory)


def test_b82_a_clean_run_ends_with_the_post_it_yourself_line(factory: FactoryLine) -> None:
    factory.write_brief("One two.|A ship")

    factory.run()

    assert read_report(factory).splitlines()[-1] == "Watch it, then post it yourself."


def test_b82_a_run_with_things_to_look_at_ends_with_the_same_line() -> None:
    job = job_of("One.|A ship").model_copy(update={"warnings": (WARNING,)})

    text = report_text(job, RUN_TIME)

    assert text.splitlines()[-1] == LAST_LINE == "Watch it, then post it yourself."


def test_the_report_lists_every_warning_and_every_weak_result_flag() -> None:
    job = job_of("One.|A ship", "Two.|A sea").model_copy(update={"warnings": (WARNING,)})
    job = job.with_record(StationRecord(station=Station.PICTURES, result="", flags=(FLAG,)))

    text = report_text(job, RUN_TIME)

    assert "- Warning (flagged-words), scene 2: a flagged word" in text
    assert "- Weak result, scene 1, pictures: picture (too dark; blurry)" in text
    assert "Nothing to look at." not in text


def test_a_job_with_nothing_to_look_at_says_so() -> None:
    text = report_text(job_of("One.|A ship"), RUN_TIME)

    assert "## Look at\nNothing to look at." in text


def test_a_line_with_a_number_shows_written_and_spoken_side_by_side(
    factory: FactoryLine,
) -> None:
    factory.write_brief("It costs 350 dollars.|A ship", "Plain words.|A sea")

    factory.run()

    report = read_report(factory)
    assert '- Scene 1: written "It costs 350 dollars."' in report
    assert '  -> spoken "It costs three hundred fifty dollars."' in report
    assert "Scene 2" not in report.split("## For a human")[1]


def test_a_run_with_no_rewritten_line_says_so(factory: FactoryLine) -> None:
    factory.write_brief("Plain words.|A ship")

    factory.run()

    assert "No spoken line was rewritten." in read_report(factory)


def test_a_report_before_the_job_was_started_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="started"):
        factory.report.run(job_of("One.|A ship"))


def test_b91_a_flag_of_a_scene_no_longer_in_the_brief_is_not_in_the_report() -> None:
    gone = WeakResultFlag(scene_number=2, station=Station.PICTURES, what="picture")
    job = job_of("One.|A ship").with_record(
        StationRecord(scene_number=2, station=Station.PICTURES, result="", flags=(gone,))
    )

    text = report_text(job, RUN_TIME)

    assert "Weak result" not in text
    assert "Nothing to look at." in text
    assert exit_code_of(job) is ExitCode.BUILT_CLEAN


def _review_of(*fixes: ReviewFix) -> ArtReview:
    return ArtReview(scores={"craft": 8}, overall=8, fixes=fixes)


def test_b81_a_near_pass_appears_in_the_report() -> None:
    near_pass = WeakResultFlag(
        scene_number=2, station=Station.PICTURES, what="near pass", reasons=("no ship",)
    )
    job = job_of("One.|A ship", "Two.|A sea").with_record(
        StationRecord(scene_number=2, station=Station.PICTURES, result="", flags=(near_pass,))
    )

    assert "- Weak result, scene 2, pictures: near pass (no ship)" in report_text(job, RUN_TIME)


def test_b81_a_check_finding_appears_in_the_report() -> None:
    finding = WeakResultFlag(station=Station.CHECK, what="sound too quiet")
    job = job_of("One.|A ship").with_record(
        StationRecord(station=Station.CHECK, result="", flags=(finding,))
    )

    assert "- Weak result, whole video, check: sound too quiet" in report_text(job, RUN_TIME)


def test_b81_every_review_fix_appears_with_where_problem_lesson_and_fix() -> None:
    fixes = (
        ReviewFix(time="0:03", scene=1, problem="flat light", lesson="add rim", fix="warm lamp"),
        ReviewFix(time="0:09", problem="no motion", fix="slow zoom"),
    )
    verdict = WeakResultFlag(station=Station.REVIEW, what="art review: not ready (overall 5)")
    job = job_of("One.|A ship").with_record(
        StationRecord(
            station=Station.REVIEW, result="r.json", flags=(verdict,), art_review=_review_of(*fixes)
        )
    )

    text = report_text(job, RUN_TIME)

    assert "art review: not ready (overall 5)" in text
    assert "- Fix, 0:03 #1: flat light. Lesson: add rim. Fix: warm lamp" in text
    assert "- Fix, 0:09: no motion. Fix: slow zoom" in text


def test_b81_a_fix_whose_problem_ends_with_a_full_stop_gets_no_second_one() -> None:
    fix = ReviewFix(time="0:03", scene=1, problem="no scroll.", lesson="use one!", fix="add it")
    verdict = WeakResultFlag(station=Station.REVIEW, what="art review: not ready (overall 5)")
    job = job_of("One.|A ship").with_record(
        StationRecord(
            station=Station.REVIEW, result="r.json", flags=(verdict,), art_review=_review_of(fix)
        )
    )

    text = report_text(job, RUN_TIME)

    assert "- Fix, 0:03 #1: no scroll. Lesson: use one! Fix: add it" in text
    assert ".." not in text


def test_b81_a_ready_review_says_ready() -> None:
    job = job_of("One.|A ship").with_record(
        StationRecord(station=Station.REVIEW, result="r.json", art_review=_review_of())
    )

    assert "art review: ready (overall 8)" in report_text(job, RUN_TIME)


def test_b81_an_unreadable_review_says_no_review() -> None:
    job = job_of("One.|A ship").with_record(StationRecord(station=Station.REVIEW, result=""))

    assert "No review:" in report_text(job, RUN_TIME)


def test_b81_a_not_ready_review_flag_is_still_one_short_line_under_look_at() -> None:
    verdict = WeakResultFlag(station=Station.REVIEW, what="art review: not ready (overall 5)")
    job = job_of("One.|A ship").with_record(
        StationRecord(
            station=Station.REVIEW, result="r.json", flags=(verdict,), art_review=_review_of()
        )
    )

    text = report_text(job, RUN_TIME)

    assert "Nothing to look at." not in text
    assert "- art review: not ready (overall 5) (fixes under Art review)" in text
