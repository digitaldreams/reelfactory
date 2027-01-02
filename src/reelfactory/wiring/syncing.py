"""The wiring of `reel sync` and `reel list`: builds the run and says how it ended.

The sync reuses the readers `reel insights` has: a place that has no login or secret fails alone,
with exit 3. `reel list` asks no place unless it is given `--sync`. Both only read the channels
and write the project's own files.
"""

from collections.abc import Collection
from pathlib import Path

from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.system import SystemClock
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_list_run import ReelListRun, combined_outcome
from reelfactory.application.sync import SyncRun, stopped_outcome
from reelfactory.domain.errors import ReelfactoryError
from reelfactory.domain.post import Destination
from reelfactory.wiring.insights import INSIGHTS_BUILDERS


def sync_channels(project_folder: Path) -> RunOutcome:
    """`reel sync`: read YouTube and Facebook, match their videos to our reels, save the result."""
    return _sync(project_folder.resolve(), list(Destination))


def sync_places(project_folder: Path, places: Collection[Destination]) -> RunOutcome:
    """The same sync, but only the given places are read (`reel export next` asks its own)."""
    return _sync(project_folder.resolve(), places)


def show_reel_list(project_folder: Path, sync: bool) -> RunOutcome:
    """`reel list`: show every reel from what was saved; with `sync`, read the places first.

    The list is shown even when the sync failed: its exit code then comes first.
    """
    root = project_folder.resolve()
    if not sync:
        return _list(root)
    synced = _sync(root, list(Destination))
    # The list is read after the sync, so it shows what the sync just saved.
    return combined_outcome(synced, _list(root))


def _list(root: Path) -> RunOutcome:
    return ReelListRun(LocalDiskProjectFiles(root), LocalDiskJobStore(), SystemClock()).run()


def _sync(root: Path, asked: Collection[Destination]) -> RunOutcome:
    places = {place: INSIGHTS_BUILDERS[place](root) for place in asked}
    run = SyncRun(LocalDiskProjectFiles(root), LocalDiskJobStore(), SystemClock(), places)
    try:
        return run.run()
    except ReelfactoryError as error:
        return stopped_outcome(error)
