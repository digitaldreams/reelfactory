"""`reel detail` without the browser: collect the reel, draw its page, write `detail.html` (B143).

Nothing is written unless the value was collected and the page drawn, so a failure leaves the
reel's folder as it was. The wiring opens the page; this only says where it is.
"""

from dataclasses import dataclass
from pathlib import Path

from reelfactory.application.export import find_video_folder, no_video_folder_message, words_of
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_detail import collect_reel_detail
from reelfactory.domain.errors import BriefWrongError, ReelfactoryError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.project_layout import DETAIL_FILE
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.reel_page import ReelPageDrawer


@dataclass(frozen=True)
class DetailWritten:
    """How the run ended, and the page it wrote (None when it wrote none)."""

    outcome: RunOutcome
    page: Path | None = None


def write_reel_detail(
    video_id: str,
    files: ProjectFiles,
    job_store: JobStore,
    clock: Clock,
    drawer: ReelPageDrawer,
) -> DetailWritten:
    """Write `videos/<id>/detail.html`: exit 0, 2 for no such reel, 3 for any other error."""
    try:
        folder = find_video_folder(files, video_id)
        if folder is None:
            raise BriefWrongError([no_video_folder_message(video_id)])
        text = drawer.draw(collect_reel_detail(video_id, files, job_store, clock))
    except BriefWrongError as error:
        return DetailWritten(RunOutcome(ExitCode.BRIEF_WRONG, "\n".join(error.problems)))
    except ReelfactoryError as error:
        return DetailWritten(_stopped(words_of(error)))
    except OSError as error:
        return DetailWritten(_stopped(f"a file of the reel could not be read: {error}"))
    page = folder / DETAIL_FILE
    try:
        files.write_text(folder, page, text)
    except ReelfactoryError as error:
        return DetailWritten(_stopped(words_of(error)))
    except OSError as error:
        return DetailWritten(_stopped(f"{DETAIL_FILE} could not be written: {error}"))
    return DetailWritten(RunOutcome(ExitCode.BUILT_CLEAN, f"Wrote {page}"), page)


def _stopped(words: str) -> RunOutcome:
    return RunOutcome(ExitCode.STOPPED_BY_ERROR, f"The page of the reel was not written: {words}")
