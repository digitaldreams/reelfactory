"""`reel status`: where each video's saved job is, as plain text for the human.

It only reads: the video folders from the project files and each job from the job store.
"""

from pathlib import Path

from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, WeakResultFlag
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles


def describe_videos(files: ProjectFiles, job_store: JobStore) -> str:
    """One block of text per video folder, in name order, or a line saying there are none.

    A broken job file is shown as broken with the job store's message; it does not stop
    the listing of the other videos.
    """
    folders = files.list_video_folders()
    if not folders:
        return "No videos found: there is nothing under videos/."
    return "\n\n".join(_describe_video(folder, job_store) for folder in folders)


def stations_done(job: Job) -> list[Station]:
    """The stations that finished, in running order.

    Read from the job's brief copy and its saved records, as saved: a rerun may redo results
    that are out of date. A station is done when it has a whole-video record, or when every
    scene that asks for its work has a record of it. Every scene asks for every station,
    except Motion and Changes: only scenes with those fields ask for them.
    Intake and Validate leave no record, so they are never listed.
    """
    return [station for station in Station if _is_done(job, station)]


def _is_done(job: Job, station: Station) -> bool:
    if job.record_for(None, station) is not None:
        return True
    scenes_asking = [scene for scene in job.brief.scenes if asks_for(scene, station)]
    if station is Station.CHANGES and not scenes_asking:
        return False  # few reels have a changing scene, so naming it in the others is only noise
    return all(job.record_for(scene.number, station) is not None for scene in scenes_asking)


def asks_for(scene: Scene, station: Station) -> bool:
    """True when the scene needs this station's work; the detail page shares this rule."""
    if station is Station.MOTION:
        return scene.motion is not None
    if station is Station.CHANGES:
        return bool(scene.changes)
    return True


def _describe_video(folder: Path, job_store: JobStore) -> str:
    try:
        job = job_store.load(folder)
    except UnknownError as error:
        return f"{folder.name}\n  broken: {error}"
    if job is None:
        return f"{folder.name}\n  not started"
    done = ", ".join(station.value for station in stations_done(job)) or "nothing yet"
    lines = [folder.name, f"  done: {done}", f"  warnings: {len(job.warnings)}"]
    lines.append(f"  flags: {len(job.flags)}")
    lines.extend(f"    - {_flag_line(flag)}" for flag in job.flags)
    return "\n".join(lines)


def _flag_line(flag: WeakResultFlag) -> str:
    where = "whole video" if flag.scene_number is None else f"scene {flag.scene_number}"
    return f"{where}, {flag.station}: {flag.what}"
