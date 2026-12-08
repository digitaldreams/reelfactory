"""The job store port: keeps the job between runs so a rerun can continue."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.job import Job


class JobStore(Protocol):
    """Saves and loads the job of one video. Not a tool: one fixed adapter in the wiring."""

    def save(self, video_folder: Path, job: Job) -> None:
        """Save the job for the video in `video_folder`, replacing the earlier one."""
        ...

    def load(self, video_folder: Path) -> Job | None:
        """Return the saved job, or None when this video has no job yet.

        Raises UnknownError when the job file exists but is broken or cannot be read, so the
        manager keeps the log and notifies instead of starting over.
        """
        ...
