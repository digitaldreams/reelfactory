"""Tests for the manager (T1.10): B93 waiting, B94 skeleton part, and one outcome per error kind."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from factory_line import HOOK_PAINTS, RUN_START, SAMPLE, FactoryLine, job_of

from reelfactory.adapters.fakes import FakeAligner, FakeClock, FakeProgress, FakeRenderer
from reelfactory.adapters.fakes.notifier import FakeNotifier
from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.application.manager import check_tools_ready, run_managed, run_setup
from reelfactory.application.outcome import RunOutcome, full_run_ending
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import (
    BriefWrongError,
    NotEnoughSpaceError,
    NothingUsableError,
    ProfileWrongError,
    ReelfactoryError,
    TemporaryError,
    ToolNotReadyError,
    UnknownError,
)
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job
from reelfactory.domain.profile import PROFILE_FILES, WaitingSettings

ROOT = Path("/project")
VIDEO_FOLDER = ROOT / "videos" / "demo"
FINISHED_JOB = job_of("One two three.|A ship")
LIMIT_TIME = datetime(2026, 12, 8, 11, 0, tzinfo=UTC)


def sample_waiting() -> WaitingSettings:
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    return load_profile("sample", texts).settings.waiting


class Attempts:
    """A `run_once` that raises the given errors one by one, then returns the finished job."""

    def __init__(self, *errors: Exception) -> None:
        self._errors = list(errors)
        self.count = 0

    def __call__(self) -> Job:
        self.count += 1
        if self._errors:
            raise self._errors.pop(0)
        return FINISHED_JOB


class Managed:
    """One managed run with fakes, so each test only says what goes wrong."""

    def __init__(self, waiting: WaitingSettings | None = None) -> None:
        self.waiting = sample_waiting() if waiting is None else waiting
        self.clock = FakeClock(RUN_START)
        self.notifier = FakeNotifier()
        self.files = FakeProjectFiles(ROOT)
        self.progress = FakeProgress()

    def run(self, *errors: Exception) -> tuple[RunOutcome, Attempts]:
        attempts = Attempts(*errors)
        outcome = run_managed(
            attempts,
            self.waiting,
            self.clock,
            self.notifier,
            self.files,
            VIDEO_FOLDER,
            self.progress,
            full_run_ending(VIDEO_FOLDER),
        )
        return outcome, attempts


def test_b93_a_limit_reply_naming_a_time_waits_until_it_plus_the_extra_minutes() -> None:
    managed = Managed()
    outcome, attempts = managed.run(TemporaryError("usage limit", retry_at=LIMIT_TIME))
    assert managed.clock.waits == [LIMIT_TIME + timedelta(minutes=2)]
    assert attempts.count == 2
    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert outcome.job == FINISHED_JOB


def test_b93_a_reply_naming_no_time_waits_the_default_minutes_from_now() -> None:
    managed = Managed()
    managed.run(TemporaryError("server busy"))
    assert managed.clock.waits == [RUN_START + timedelta(minutes=30)]


def test_b93_each_wait_counts_from_the_clock_at_that_moment() -> None:
    managed = Managed()
    managed.run(TemporaryError("busy"), TemporaryError("busy"))
    assert managed.clock.waits == [
        RUN_START + timedelta(minutes=30),
        RUN_START + timedelta(minutes=60),
    ]


def test_b93_the_waiting_numbers_come_from_the_profile() -> None:
    waiting = WaitingSettings(retries=2, extra_minutes=10, default_minutes=5, give_up_after_hours=3)
    managed = Managed(waiting)
    managed.run(TemporaryError("limit", retry_at=LIMIT_TIME), TemporaryError("busy"))
    after_limit = LIMIT_TIME + timedelta(minutes=10)
    assert managed.clock.waits == [after_limit, after_limit + timedelta(minutes=5)]


def test_b93_a_wait_past_the_give_up_hours_gives_up_without_waiting() -> None:
    managed = Managed()
    too_late = RUN_START + timedelta(hours=6, minutes=1)
    outcome, attempts = managed.run(TemporaryError("usage limit", retry_at=too_late))
    assert managed.clock.waits == []
    assert attempts.count == 1
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "Gave up" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_b93_more_temporary_errors_than_the_retries_gives_up() -> None:
    managed = Managed()
    errors = [TemporaryError("busy") for _ in range(4)]
    outcome, attempts = managed.run(*errors)
    assert len(managed.clock.waits) == 3
    assert attempts.count == 4
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "Gave up after 3 retries" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_b93_the_retries_may_be_exactly_used_up_and_the_run_still_finishes() -> None:
    managed = Managed()
    outcome, _ = managed.run(*[TemporaryError("busy") for _ in range(3)])
    assert outcome.exit_code is ExitCode.BUILT_CLEAN


def test_a_finished_run_names_the_video_and_report_and_notifies() -> None:
    managed = Managed()
    outcome, _ = managed.run()
    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "report.md" in outcome.message
    assert "'T'" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_a_tool_that_is_not_ready_prints_its_fix_and_does_not_notify() -> None:
    managed = Managed()
    outcome, attempts = managed.run(ToolNotReadyError("Ollama is down", "run: ollama serve"))
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "Ollama is down" in outcome.message
    assert "run: ollama serve" in outcome.message
    assert attempts.count == 1
    assert managed.notifier.messages == []


def test_b95_every_tool_ready_is_listed_as_ready() -> None:
    outcome = check_tools_ready({"renderer": FakeRenderer(), "aligner": FakeAligner()})

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "- renderer: ready" in outcome.message
    assert "- aligner: ready" in outcome.message


def test_b95_every_tool_not_ready_is_named_with_its_fix() -> None:
    outcome = check_tools_ready(
        {
            "renderer": FakeRenderer(not_ready="install ffmpeg"),
            "aligner": FakeAligner(),
            "notifier": FakeNotifier(not_ready="start the notifier"),
        }
    )

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "renderer" in outcome.message
    assert "install ffmpeg" in outcome.message
    assert "notifier" in outcome.message
    assert "start the notifier" in outcome.message
    assert "aligner" not in outcome.message


class BrokenTool(FakeAligner):
    def check_ready(self) -> None:
        raise RuntimeError("odd failure")


def test_b95_another_error_while_asking_is_a_setup_style_stop() -> None:
    outcome = run_setup(lambda: check_tools_ready({"aligner": BrokenTool()}))

    assert isinstance(outcome, RunOutcome)
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "odd failure" in outcome.message
    assert "Traceback" in outcome.message


@pytest.mark.parametrize("error_type", [BriefWrongError, ProfileWrongError])
def test_a_wrong_brief_or_profile_lists_every_problem_and_notifies(
    error_type: type[BriefWrongError],
) -> None:
    managed = Managed()
    outcome, _ = managed.run(error_type(["first problem", "second problem"]))
    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert outcome.message.startswith("The brief or the profile is wrong:")
    assert "first problem" in outcome.message
    assert "second problem" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_b94_skeleton_part_nothing_usable_stops_the_run_prints_and_notifies() -> None:
    """Only the skeleton part of B94: the full proof (one failed option is skipped) needs
    scenes with more than one option, which come in step 3."""
    managed = Managed()
    outcome, attempts = managed.run(NothingUsableError("no picture passed"))
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "no picture passed" in outcome.message
    assert attempts.count == 1
    assert managed.notifier.messages == [outcome.message]


@pytest.mark.parametrize("error", [UnknownError("odd"), RuntimeError("odd")])
def test_an_unknown_error_or_a_bug_keeps_the_log_and_notifies(error: Exception) -> None:
    managed = Managed()
    outcome, _ = managed.run(error)
    log = managed.files.files[VIDEO_FOLDER / "error.log"].decode("utf-8")
    assert "Traceback" in log
    assert "odd" in log
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "error.log" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_b109_too_little_space_says_both_sizes_and_the_way_out_and_is_not_retried() -> None:
    managed = Managed()
    outcome, attempts = managed.run(NotEnoughSpaceError(8_800_000_000, 3_200_000_000, 0))
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "8.8 GB" in outcome.message
    assert "3.2 GB" in outcome.message
    assert "uv run reel clean --delete" in outcome.message
    assert "kept" in outcome.message
    assert "work/ folder (" not in outcome.message  # nothing of its own to count
    assert attempts.count == 1
    assert managed.clock.waits == []
    assert managed.notifier.messages == [outcome.message]
    assert VIDEO_FOLDER / "error.log" not in managed.files.files


def test_b109_a_rebuild_says_the_disk_free_space_and_its_own_old_frames_apart() -> None:
    managed = Managed()
    outcome, _ = managed.run(NotEnoughSpaceError(9_000_000_000, 1_000_000_000, 8_500_000_000))
    assert "the disk has 1.0 GB free" in outcome.message
    assert "9.5 GB" not in outcome.message
    assert (
        "This video's old frames, about 8.5 GB in work/, "
        "are deleted before drawing and are counted already."
    ) in outcome.message


class FullDiskProjectFiles(FakeProjectFiles):
    """Project files whose disk cannot take the error log."""

    def write_text(self, video_folder: Path, path: Path, text: str) -> None:
        raise OSError(28, "No space left on device")


def test_b109_a_log_that_cannot_be_written_keeps_the_first_error_in_the_message() -> None:
    managed = Managed()
    managed.files = FullDiskProjectFiles(ROOT)
    outcome, _ = managed.run(RuntimeError("the first error"))
    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "RuntimeError: the first error" in outcome.message
    assert "Traceback" in outcome.message
    assert "could not be written" in outcome.message
    assert "No space left on device" in outcome.message
    assert managed.notifier.messages == [outcome.message]


def test_every_error_kind_is_one_the_manager_knows() -> None:
    """Guard: a new error kind added to the domain needs a decision here too."""
    kinds = set(ReelfactoryError.__subclasses__())
    assert kinds == {
        TemporaryError,
        ToolNotReadyError,
        BriefWrongError,
        NothingUsableError,
        NotEnoughSpaceError,
        UnknownError,
    }


def test_the_manager_fits_around_the_real_pipeline(factory: FactoryLine) -> None:
    factory.write_brief("One two three.|A ship|Slow zoom", "Four five.|A sea")
    notifier = FakeNotifier()
    outcome = run_managed(
        factory.run,
        sample_waiting(),
        factory.clock,
        notifier,
        factory.files,
        factory.video_folder,
        factory.progress,
        full_run_ending(factory.video_folder),
    )
    assert outcome.exit_code in (ExitCode.BUILT_CLEAN, ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT)
    assert (factory.video_folder / "report.md").exists()
    assert notifier.messages == [outcome.message]


def test_b93_a_limit_in_a_later_station_waits_once_and_the_rerun_skips_finished_work(
    factory: FactoryLine,
) -> None:
    """The fake limit reply comes from the voice; the pictures made before it are not redone."""
    factory.write_brief("One two three.|A ship", "Four five.|A sea")
    factory.synthesizer.fail_next(TemporaryError("usage limit", retry_at=LIMIT_TIME))
    notifier = FakeNotifier()
    outcome = run_managed(
        factory.run,
        sample_waiting(),
        factory.clock,
        notifier,
        factory.files,
        factory.video_folder,
        factory.progress,
        full_run_ending(factory.video_folder),
    )
    assert factory.clock.waits == [LIMIT_TIME + timedelta(minutes=2)]
    assert outcome.exit_code in (ExitCode.BUILT_CLEAN, ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT)
    assert len(factory.painter.calls) == HOOK_PAINTS + 1


def test_setup_returns_what_it_built() -> None:
    assert run_setup(lambda: "built") == "built"


@pytest.mark.parametrize("error_kind", [BriefWrongError, ProfileWrongError])
def test_b83_setup_with_a_wrong_brief_or_profile_is_brief_wrong_with_every_problem(
    error_kind: type[BriefWrongError],
) -> None:
    def setup() -> str:
        raise error_kind(["first problem", "second problem"])

    outcome = run_setup(setup)

    assert isinstance(outcome, RunOutcome)
    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "- first problem\n- second problem" in outcome.message


def test_b83_setup_with_any_other_error_stops_with_a_plain_message() -> None:
    def setup() -> str:
        raise OSError("disk gone")

    outcome = run_setup(setup)

    assert isinstance(outcome, RunOutcome)
    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "OSError: disk gone" in outcome.message
    assert "Traceback" in outcome.message
    assert "in setup" in outcome.message  # the trace names where the error came from


class OrderedProgress:
    """Notes how many waits the clock had made when each line was said."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock
        self.said: list[tuple[str, int]] = []

    def say(self, line: str) -> None:
        self.said.append((line, len(self._clock.waits)))


@pytest.mark.usefixtures("dhaka_time")
def test_b110_a_wait_says_why_until_when_and_which_retry_before_it_starts() -> None:
    managed = Managed()
    ordered = OrderedProgress(managed.clock)
    attempts = Attempts(TemporaryError("usage limit", retry_at=LIMIT_TIME))

    outcome = run_managed(
        attempts,
        managed.waiting,
        managed.clock,
        managed.notifier,
        managed.files,
        VIDEO_FOLDER,
        ordered,
        full_run_ending(VIDEO_FOLDER),
    )

    retries = managed.waiting.retries
    # 11:02 UTC is 17:02 in Dhaka, the same day as the start (15:00 there): no date
    assert ordered.said == [(f"waiting until 17:02 (retry 1 of {retries}): usage limit", 0)]
    assert managed.clock.waits == [LIMIT_TIME + timedelta(minutes=2)]  # waited after it spoke
    assert attempts.count == 2  # and then the run went on
    assert outcome.exit_code is ExitCode.BUILT_CLEAN


def test_b110_each_wait_is_said_with_its_own_retry_number() -> None:
    managed = Managed()
    managed.run(TemporaryError("busy"), TemporaryError("still busy"))
    retries = managed.waiting.retries
    lines = managed.progress.lines
    assert [line.split(": ", 1)[1] for line in lines] == ["busy", "still busy"]
    assert f"(retry 1 of {retries})" in lines[0]
    assert f"(retry 2 of {retries})" in lines[1]


@pytest.mark.usefixtures("dhaka_time")
def test_b110_giving_up_says_nothing_and_names_this_macs_time() -> None:
    managed = Managed()
    too_late = RUN_START + timedelta(hours=6, minutes=1)
    outcome, _ = managed.run(TemporaryError("usage limit", retry_at=too_late))
    assert managed.progress.lines == []
    assert "Gave up: waiting until 21:03 would pass" in outcome.message  # 15:03 UTC


@pytest.mark.usefixtures("dhaka_time")
def test_b110_the_error_log_starts_with_this_macs_time() -> None:
    managed = Managed()
    managed.run(RuntimeError("odd"))
    log = managed.files.files[VIDEO_FOLDER / "error.log"].decode("utf-8")
    first_line = log.splitlines()[0]
    assert first_line == "Time: 2026-12-08 15:00:00 +0600"


@pytest.mark.usefixtures("dhaka_time")
def test_b110_a_log_that_cannot_be_written_still_gives_the_time_in_the_message() -> None:
    managed = Managed()
    managed.files = FullDiskProjectFiles(ROOT)
    outcome, _ = managed.run(RuntimeError("odd"))
    assert "Time: 2026-12-08 15:00:00 +0600" in outcome.message


@pytest.mark.usefixtures("dhaka_time")
def test_b110_a_wait_past_midnight_shows_the_date() -> None:
    managed = Managed()
    managed.clock = FakeClock(datetime(2026, 12, 8, 17, 50, tzinfo=UTC))  # 23:50 in Dhaka
    retry_at = datetime(2026, 12, 8, 18, 18, tzinfo=UTC)  # plus the extra 2 minutes: 00:20 there
    managed.run(TemporaryError("usage limit", retry_at=retry_at))
    (line,) = managed.progress.lines
    assert line.startswith("waiting until 2026-12-09 00:20 (retry 1 of")
