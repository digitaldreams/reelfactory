"""The manager: the only place that decides what happens when a run raises an error.

The table is in architecture section 7. The manager knows no station: it is given one
function that runs the pipeline once. A retry runs it again, and the pipeline skips the
work the saved job shows as finished (README 35). The manager never prints: it returns the
message and the CLI prints it.
"""

import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from reelfactory.domain.errors import (
    BriefWrongError,
    NothingUsableError,
    TemporaryError,
    ToolNotReadyError,
)
from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job
from reelfactory.domain.profile import WaitingSettings
from reelfactory.domain.project_layout import ERROR_LOG_FILE, REPORT_FILE
from reelfactory.ports.clock import Clock
from reelfactory.ports.notifier import Notifier
from reelfactory.ports.project_files import ProjectFiles


@dataclass(frozen=True)
class RunOutcome:
    """How a managed run ended: the exit code, what to tell the human, and the job if built."""

    exit_code: ExitCode
    message: str
    job: Job | None = None


def run_managed(
    run_once: Callable[[], Job],
    waiting: WaitingSettings,
    clock: Clock,
    notifier: Notifier,
    files: ProjectFiles,
    video_folder: Path,
) -> RunOutcome:
    """Run the pipeline, waiting out temporary errors, and turn every ending into an outcome.

    `run_once` runs the pipeline once; calling it again reruns it, skipping finished work.
    If keeping the log of an unknown error itself fails, that new error escapes unhandled
    (acceptable for the skeleton).
    """
    started_at = clock.now()
    temporary_errors = 0
    while True:
        try:
            job = run_once()
        except TemporaryError as error:
            temporary_errors += 1
            moment = _moment_to_retry(error, waiting, clock)
            reason = _reason_to_give_up(error, temporary_errors, moment, started_at, waiting)
            if reason is not None:
                return _notified(notifier, ExitCode.STOPPED_BY_ERROR, reason)
            clock.wait_until(moment)
        except ToolNotReadyError as error:
            message = f"A tool is not ready: {error}\nHow to fix it: {error.fix_hint}"
            return RunOutcome(ExitCode.STOPPED_BY_ERROR, message)
        except BriefWrongError as error:
            problems = "\n".join(f"- {problem}" for problem in error.problems)
            message = f"The brief or the profile is wrong:\n{problems}"
            return _notified(notifier, ExitCode.BRIEF_WRONG, message)
        except NothingUsableError as error:
            message = f"Nothing usable was made, so the run stopped: {error}"
            return _notified(notifier, ExitCode.STOPPED_BY_ERROR, message)
        except Exception as error:  # the one catch-all, by design
            return _unknown_error_outcome(error, notifier, files, video_folder)
        else:
            return _finished_outcome(job, notifier, video_folder)


def _moment_to_retry(error: TemporaryError, waiting: WaitingSettings, clock: Clock) -> datetime:
    """The time the error names plus the extra minutes, or the default wait from now."""
    if error.retry_at is not None:
        return error.retry_at + timedelta(minutes=waiting.extra_minutes)
    return clock.now() + timedelta(minutes=waiting.default_minutes)


def _reason_to_give_up(
    error: TemporaryError,
    temporary_errors: int,
    moment: datetime,
    started_at: datetime,
    waiting: WaitingSettings,
) -> str | None:
    """Why waiting is no longer sensible, or None when the manager should wait and retry."""
    if temporary_errors > waiting.retries:
        return f"Gave up after {waiting.retries} retries. Last error: {error}"
    if moment > started_at + timedelta(hours=waiting.give_up_after_hours):
        return (
            f"Gave up: waiting until {moment:%Y-%m-%d %H:%M} would pass "
            f"{waiting.give_up_after_hours:g} hours after the start. Error: {error}"
        )
    return None


def _finished_outcome(job: Job, notifier: Notifier, video_folder: Path) -> RunOutcome:
    message = f"Done: '{job.brief.title}'. Read {video_folder / REPORT_FILE} before posting."
    notifier.notify(message)
    return RunOutcome(exit_code_of(job), message, job)


def _unknown_error_outcome(
    error: Exception, notifier: Notifier, files: ProjectFiles, video_folder: Path
) -> RunOutcome:
    """Keep the error and its traceback in the video's folder, then stop."""
    log_path = video_folder / ERROR_LOG_FILE
    trace = "".join(traceback.format_exception(error))
    files.write_text(video_folder, log_path, trace)
    message = f"The run stopped with an unexpected error: {error}\nThe log is in {log_path}"
    return _notified(notifier, ExitCode.STOPPED_BY_ERROR, message)


def _notified(notifier: Notifier, exit_code: ExitCode, message: str) -> RunOutcome:
    notifier.notify(message)
    return RunOutcome(exit_code, message)
