"""How a run ended, as the manager hands it to the CLI.

It is a plain value that decides nothing, so stations, the manager, the wiring and the CLI
can all share it without depending on each other.
"""

from dataclasses import dataclass

from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job


@dataclass(frozen=True)
class RunOutcome:
    """The exit code, what to tell the human, and the job if one was built."""

    exit_code: ExitCode
    message: str
    job: Job | None = None
