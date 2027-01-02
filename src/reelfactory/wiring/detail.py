"""The wiring of `reel detail`: builds the parts, writes the page and opens it (B143).

It only reads the reel's files and writes `detail.html`. It asks no tool and needs no login.
"""

import webbrowser
from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.jinja import JinjaReelPageDrawer
from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.system import SystemClock
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_detail_write import write_reel_detail


def open_in_browser(address: str) -> bool:
    """Ask the default browser to show the address; False when this Mac cannot."""
    try:
        return webbrowser.open(address)
    except webbrowser.Error:
        return False


def show_reel_detail(
    project_folder: Path,
    video_id: str,
    open_browser: Callable[[str], bool] = open_in_browser,
) -> RunOutcome:
    """`reel detail`: write the reel's page and open it. A browser that fails is not an error."""
    root = project_folder.resolve()
    written = write_reel_detail(
        video_id,
        LocalDiskProjectFiles(root),
        LocalDiskJobStore(),
        SystemClock(),
        JinjaReelPageDrawer(),
    )
    if written.page is None:
        return written.outcome
    if open_browser(written.page.as_uri()):
        return written.outcome
    message = f"{written.outcome.message}\nThe browser did not open: open this file by hand."
    return RunOutcome(written.outcome.exit_code, message)
