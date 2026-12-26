"""The manager: the only place that decides what happens when a run raises an error.

The table is in architecture section 7. The manager knows no station: it is given one
function that runs the pipeline once. A retry runs it again, and the pipeline skips the
work the saved job shows as finished (README 35). The manager never prints: it returns the
message and the CLI prints it.
"""

import traceback
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from pathlib import Path

from reelfactory.application.local_time import local_time_text, log_time_line
from reelfactory.application.outcome import Ending, RunOutcome
from reelfactory.application.sizes import size_text
from reelfactory.domain.errors import (
    BriefWrongError,
    NotEnoughSpaceError,
    NothingUsableError,
    TemporaryError,
    ToolNotReadyError,
)
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job
from reelfactory.domain.profile import WaitingSettings
from reelfactory.domain.project_layout import ERROR_LOG_FILE
from reelfactory.ports.clock import Clock
from reelfactory.ports.notifier import Notifier
from reelfactory.ports.progress import Progress
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool


def run_setup[Built](setup: Callable[[], Built]) -> Built | RunOutcome:
    """Run the setup (load the profile, build the adapters), or return the outcome to stop with.

    The profile chooses the notifier, so a failing setup has nobody to notify: its outcome is
    only printed. A wrong brief or profile is "brief wrong"; any other error stops the run.
    The caller checks which of the two it got back. `reel check` uses this too, to wrap its
    whole validation.
    """
    try:
        return setup()
    except BriefWrongError as error:  # also catches ProfileWrongError
        return RunOutcome(ExitCode.BRIEF_WRONG, _brief_wrong_message(error))
    except Exception as error:  # one of the two catch-alls, by design: setup has no log folder yet
        trace = "".join(traceback.format_exception(error))
        message = f"The run could not be set up: {type(error).__name__}: {error}\n{trace}"
        return RunOutcome(ExitCode.STOPPED_BY_ERROR, message)


def _brief_wrong_message(error: BriefWrongError) -> str:
    problems = "\n".join(f"- {problem}" for problem in error.problems)
    return f"The brief or the profile is wrong:\n{problems}"


def check_tools_ready(tools: Mapping[str, Tool]) -> RunOutcome:
    """Ask every tool (keyed by its port's name) whether it is ready, and say so (B95).

    Every tool is asked, so the human sees all that are not ready in one go. Nobody is
    notified: the human is at the screen. For `reel doctor` the code 0 means "all ready".
    Another error from a tool is not caught here: the caller wraps this in `run_setup`.
    """
    problems = [
        f"- {name}: {error}\n  How to fix it: {error.fix_hint}"
        for name, error in _not_ready_tools(tools)
    ]
    if problems:
        message = "Not ready, nothing was made:\n" + "\n".join(problems)
        return RunOutcome(ExitCode.STOPPED_BY_ERROR, message)
    ready = "\n".join(f"- {name}: ready" for name in tools)
    return RunOutcome(ExitCode.BUILT_CLEAN, f"Every tool is ready:\n{ready}")


def _not_ready_tools(tools: Mapping[str, Tool]) -> list[tuple[str, ToolNotReadyError]]:
    not_ready: list[tuple[str, ToolNotReadyError]] = []
    for name, tool in tools.items():
        try:
            tool.check_ready()
        except ToolNotReadyError as error:
            not_ready.append((name, error))
    return not_ready


def run_managed(
    run_once: Callable[[], Job],
    waiting: WaitingSettings,
    clock: Clock,
    notifier: Notifier,
    files: ProjectFiles,
    video_folder: Path,
    progress: Progress,
    ending: Ending,
) -> RunOutcome:
    """Run the pipeline, waiting out temporary errors, and turn every ending into an outcome.

    `run_once` runs the pipeline once; calling it again reruns it, skipping finished work.
    If the log of an unknown error cannot be written (a full disk), the first error and its
    traceback go into the message instead, so it is never hidden.
    Before each wait it says why, until when and which retry it is (B110), so a long wait
    does not look like a hang. When the run finishes, `ending` turns the job into the outcome:
    the whole line and a pictures-only run end in different words (B111).
    """
    started_at = clock.now()
    temporary_errors = 0
    while True:
        try:
            job = run_once()
        except TemporaryError as error:
            temporary_errors += 1
            moment = _moment_to_retry(error, waiting, clock)
            reason = _reason_to_give_up(error, temporary_errors, moment, started_at, waiting, clock)
            if reason is not None:
                return _notified(notifier, ExitCode.STOPPED_BY_ERROR, reason)
            progress.say(_waiting_line(error, moment, temporary_errors, waiting, clock))
            clock.wait_until(moment)
        except ToolNotReadyError as error:
            message = f"A tool is not ready: {error}\nHow to fix it: {error.fix_hint}"
            return RunOutcome(ExitCode.STOPPED_BY_ERROR, message)
        except BriefWrongError as error:
            return _notified(notifier, ExitCode.BRIEF_WRONG, _brief_wrong_message(error))
        except NothingUsableError as error:
            message = f"Nothing usable was made, so the run stopped: {error}"
            return _notified(notifier, ExitCode.STOPPED_BY_ERROR, message)
        except NotEnoughSpaceError as error:
            return _notified(notifier, ExitCode.STOPPED_BY_ERROR, _not_enough_space_message(error))
        except Exception as error:  # one of the two catch-alls, by design: the run has a log folder
            return _unknown_error_outcome(error, notifier, files, video_folder, clock)
        else:
            return _finished_outcome(job, ending, notifier)


def _moment_to_retry(error: TemporaryError, waiting: WaitingSettings, clock: Clock) -> datetime:
    """The time the error names plus the extra minutes, or the default wait from now."""
    if error.retry_at is not None:
        return error.retry_at + timedelta(minutes=waiting.extra_minutes)
    return clock.now() + timedelta(minutes=waiting.default_minutes)


def _waiting_line(
    error: TemporaryError,
    moment: datetime,
    temporary_errors: int,
    waiting: WaitingSettings,
    clock: Clock,
) -> str:
    """What the human reads before a wait: the error's own words, until when, which retry."""
    until = local_time_text(moment, clock.now())
    return f"waiting until {until} (retry {temporary_errors} of {waiting.retries}): {error}"


def _reason_to_give_up(
    error: TemporaryError,
    temporary_errors: int,
    moment: datetime,
    started_at: datetime,
    waiting: WaitingSettings,
    clock: Clock,
) -> str | None:
    """Why waiting is no longer sensible, or None when the manager should wait and retry."""
    if temporary_errors > waiting.retries:
        return f"Gave up after {waiting.retries} retries. Last error: {error}"
    if moment > started_at + timedelta(hours=waiting.give_up_after_hours):
        return (
            f"Gave up: waiting until {local_time_text(moment, clock.now())} would pass "
            f"{waiting.give_up_after_hours:g} hours after the start. Error: {error}"
        )
    return None


def _finished_outcome(job: Job, ending: Ending, notifier: Notifier) -> RunOutcome:
    ended = ending(job)
    notifier.notify(ended.message)
    return RunOutcome(ended.exit_code, ended.message, job)


def _not_enough_space_message(error: NotEnoughSpaceError) -> str:
    """Say the disk's free space as the Finder does; the video's own old files are a note."""
    lines = [
        "Not enough free disk space, nothing was drawn: "
        f"the frames can need {size_text(error.needed_bytes)}, "
        f"the disk has {size_text(error.disk_free_bytes)} free."
    ]
    if error.own_work_bytes > 0:
        lines.append(
            f"This video's old frames, about {size_text(error.own_work_bytes)} in work/, "
            "are deleted before drawing and are counted already."
        )
    lines.append("The pictures and the voice are kept, so a rerun is quick once there is room.")
    lines.append(
        "`uv run reel clean --delete` frees the work/ folders of finished videos "
        "whose last run was before today."
    )
    return "\n".join(lines)


def _unknown_error_outcome(
    error: Exception,
    notifier: Notifier,
    files: ProjectFiles,
    video_folder: Path,
    clock: Clock,
) -> RunOutcome:
    """Keep the error and its traceback in the video's folder, then stop.

    The log starts with the time, this Mac's own (B110). When the log cannot be written, the
    time and the traceback have no other place: they go into the message.
    """
    log_path = video_folder / ERROR_LOG_FILE
    trace = log_time_line(clock.now()) + "\n" + "".join(traceback.format_exception(error))
    try:
        files.write_text(video_folder, log_path, trace)
    except OSError as log_problem:
        message = (
            f"The run stopped with an unexpected error: {type(error).__name__}: {error}\n"
            f"The log could not be written to {log_path} ({log_problem}), "
            f"so the error is here:\n{trace}"
        )
    else:
        message = f"The run stopped with an unexpected error: {error}\nThe log is in {log_path}"
    return _notified(notifier, ExitCode.STOPPED_BY_ERROR, message)


def _notified(notifier: Notifier, exit_code: ExitCode, message: str) -> RunOutcome:
    notifier.notify(message)
    return RunOutcome(exit_code, message)
