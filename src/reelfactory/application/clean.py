"""`reel clean`: free the disk space of finished videos (README 121).

Only a video's `work/` folder is ever deleted: the drawn frames and mixes, which the next build
makes again. The brief, the pictures, the voice, the clips and the finished videos stay.

A video is cleaned only when its saved job proves it is safe. Any doubt (no job, a broken job,
no finished video, a recent run) means its folder is kept, and the human reads why.
"""

from datetime import datetime, timedelta
from pathlib import Path

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles

# A rebuild that started before midnight may still be drawing after it, and its job still holds
# the report of the build before. The pages let a run wait 6 hours for a busy tool and then go on
# building for up to 2, so 12 hours is surely over.
LONGEST_RUN = timedelta(hours=12)
BYTES_PER_MB = 1_000_000
BYTES_PER_GB = 1_000_000_000


def clean_videos(files: ProjectFiles, job_store: JobStore, now: datetime, delete: bool) -> str:
    """Say what can be freed, one line per video, and free it when `delete` is True.

    `now` is in the human's own time zone, because "today" means their day.
    """
    folders = files.list_video_folders()
    if not folders:
        return "No videos found: there is nothing under videos/."
    lines: list[str] = []
    total = 0
    for folder in folders:
        size = files.work_folder_size(folder)
        reason = _reason_to_keep(folder, size, files, job_store, now)
        if reason is not None:
            lines.append(f"{folder.name}: kept, {reason}")
            continue
        if delete:
            files.delete_work_folder(folder)
        total += size
        lines.append(f"{folder.name}: {_size_text(size)} {'freed' if delete else 'can be freed'}")
    return "\n".join([*lines, "", _last_line(total, delete)])


def _reason_to_keep(
    folder: Path, size: int, files: ProjectFiles, job_store: JobStore, now: datetime
) -> str | None:
    """Why this video's work folder must stay, or None when it is safe to delete."""
    if size == 0:
        return "nothing to free"
    try:
        job = job_store.load(folder)
    except UnknownError:
        return "its job file is broken"
    if job is None or not _is_finished(job, folder, files):
        return "the video is not finished"
    if job.started_at is None:
        return "its job does not say when it ran"
    if job.started_at.astimezone(now.tzinfo).date() >= now.date():
        return "its last run was today"
    if now - job.started_at < LONGEST_RUN:
        return "its last run may still be going"
    return None


def _is_finished(job: Job, folder: Path, files: ProjectFiles) -> bool:
    """True when the last station wrote its report and the finished video is really there."""
    render = job.record_for(None, Station.RENDER)
    report = job.record_for(None, Station.REPORT)
    if render is None or report is None:
        return False
    return files.file_exists(folder / render.result)


def _last_line(total: int, delete: bool) -> str:
    if total == 0:
        return "Nothing to delete."
    if delete:
        return f"Freed {_size_text(total)}."
    return f"{_size_text(total)} can be freed. Nothing was deleted: add --delete to do it."


def _size_text(size: int) -> str:
    """The size as the Finder shows it: 1 GB is 1000 MB."""
    if size >= BYTES_PER_GB:
        return f"{size / BYTES_PER_GB:.1f} GB"
    return f"{size / BYTES_PER_MB:.1f} MB"
