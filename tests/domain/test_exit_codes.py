"""Unit tests for the exit codes (B83)."""

from reelfactory.domain.brief import Brief, Scene
from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.validation import ValidationWarning


def make_job() -> Job:
    scene = Scene(number=1, line="Hello", picture="A branch")
    brief = Brief(schema=1, id="x", profile="p", title="T", scenes=(scene,))
    return Job(brief=brief)


def test_b83_the_four_exit_codes_are_defined_once_and_differ() -> None:
    codes = [code.value for code in ExitCode]

    assert len(codes) == len(set(codes)) == 4
    assert ExitCode.BUILT_CLEAN == 0


def test_b83_a_clean_job_is_built_clean() -> None:
    assert exit_code_of(make_job()) is ExitCode.BUILT_CLEAN


def test_b83_a_job_with_a_warning_or_a_flag_is_built_with_things_to_look_at() -> None:
    warning = ValidationWarning(check="flagged-words", scene_number=1, message="a flagged word")
    flag = WeakResultFlag(scene_number=1, station=Station.PICTURES, what="picture")
    with_warning = make_job().model_copy(update={"warnings": (warning,)})
    with_flag = make_job().with_record(
        StationRecord(scene_number=1, station=Station.PICTURES, result="", flags=(flag,))
    )

    assert exit_code_of(with_warning) is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert exit_code_of(with_flag) is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
