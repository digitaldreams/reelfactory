"""How a run ended, as the manager hands it to the CLI.

It is a plain value that decides nothing, so stations, the manager, the wiring and the CLI
can all share it without depending on each other.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job
from reelfactory.domain.project_layout import REPORT_FILE


@dataclass(frozen=True)
class RunOutcome:
    """The exit code, what to tell the human, and the job if one was built."""

    exit_code: ExitCode
    message: str
    job: Job | None = None


# How a finished run ends: from the finished job to the code and the words. The manager is given
# one, so it need not know whether the whole line ran or only the pictures (B111).
Ending = Callable[[Job], RunOutcome]


def full_run_ending(video_folder: Path) -> Ending:
    """The ending of the whole line: the video is built, read the report before posting."""

    def ending(job: Job) -> RunOutcome:
        message = f"Done: '{job.brief.title}'. Read {video_folder / REPORT_FILE} before posting."
        return RunOutcome(exit_code_of(job), message)

    return ending
