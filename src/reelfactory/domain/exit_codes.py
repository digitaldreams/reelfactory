"""The `reel` exit codes (B83), defined once so the manager, the CLI and tests agree."""

from collections.abc import Iterable
from enum import IntEnum

from reelfactory.domain.job import Job, Station


class ExitCode(IntEnum):
    """How a run ended, as the shell sees it."""

    BUILT_CLEAN = 0  # the video is built and nothing needs a look
    BUILT_WITH_THINGS_TO_LOOK_AT = 1  # the video is built; the report lists warnings or flags
    BRIEF_WRONG = 2  # the brief cannot be used; nothing was built
    STOPPED_BY_ERROR = 3  # a tool or the run failed; the video is not built


# The class `Station` itself is iterable: its default stands for every station.
def exit_code_of(job: Job, stations: Iterable[Station] = Station) -> ExitCode:
    """The exit code of a built video: clean, or built with things to look at (B83).

    Only the flags of these stations count (all of them by default). A run that stopped after
    some stations passes those, so an older build's flags do not change its code (B111).
    The other two codes belong to runs that did not finish, so no job exists for them.
    """
    if job.warnings or job.flags_from(stations):
        return ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    return ExitCode.BUILT_CLEAN
