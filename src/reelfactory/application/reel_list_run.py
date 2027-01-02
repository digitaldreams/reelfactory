"""`reel list`: read what the reels and the last sync know, and show it. No internet (B147)."""

from reelfactory.application.export import words_of
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_list import read_reel_lists
from reelfactory.application.reel_list_text import format_reel_lists
from reelfactory.domain.errors import ReelfactoryError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles


class ReelListRun:
    """Reads the lists of every page and says them in words. It only reads."""

    def __init__(self, files: ProjectFiles, job_store: JobStore, clock: Clock) -> None:
        self._files = files
        self._job_store = job_store
        self._clock = clock

    def run(self) -> RunOutcome:
        """The list; a job store that cannot be read stops it with exit 3 and the words."""
        try:
            lists = read_reel_lists(self._files, self._job_store, self._clock)
        except ReelfactoryError as error:
            return RunOutcome(ExitCode.STOPPED_BY_ERROR, f"List stopped: {words_of(error)}")
        return RunOutcome(ExitCode.BUILT_CLEAN, format_reel_lists(lists))


def combined_outcome(sync: RunOutcome, listing: RunOutcome) -> RunOutcome:
    """`reel list --sync`: the sync's words, then the list; the sync's code wins when not 0."""
    code = sync.exit_code if sync.exit_code is not ExitCode.BUILT_CLEAN else listing.exit_code
    return RunOutcome(code, f"{sync.message}\n\n{listing.message}")
