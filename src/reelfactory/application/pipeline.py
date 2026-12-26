"""The pipeline: runs the stations one after the other and keeps the job on disk.

The order of things (architecture section 6):
1. Take the brief text the caller read once into a new job (Intake, B92). Every station reads
   that copy, so editing `brief.md` during the run changes only the next run. A retry after a
   temporary error is the same run: the caller passes the same text again.
2. Load the job saved by an earlier run. Its records are kept, so each station can skip what is
   still up to date and redo only what changed (B90). Records of a scene that is no longer in
   the brief stay in the job, but no station reads them (B91).
3. Note when this run started, for the report's run time.
4. Run each station in order. Say when it starts and when it is done (B110); a station that
   raised gets no "done" line, the manager says why. When it is done, even when it raised,
   release the tools it used (B97). After it finishes, save the job.

The pipeline catches no error: the manager decides on them.
"""

from pathlib import Path

from reelfactory.application.intake import run_intake
from reelfactory.application.station import StationRunner
from reelfactory.domain.job import Job
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.progress import Progress


def run_pipeline(
    brief_text: str,
    video_folder: Path,
    job_store: JobStore,
    stations: list[StationRunner],
    clock: Clock,
    progress: Progress,
) -> Job:
    """Run every station in order and return the final job."""
    job = _start_job(brief_text, video_folder, job_store, clock)
    for station in stations:
        progress.say(f"{station.name}: started")
        job = _run_one(station, job)
        progress.say(f"{station.name}: done")
        job_store.save(video_folder, job)
    return job


def _start_job(brief_text: str, video_folder: Path, job_store: JobStore, clock: Clock) -> Job:
    """The job of this run: its brief copy and start time, with the saved job's records."""
    job = run_intake(brief_text)
    job = job.model_copy(update={"started_at": clock.now()})
    saved_job = job_store.load(video_folder)
    if saved_job is None:
        return job
    return job.model_copy(update={"records": saved_job.records})


def _run_one(station: StationRunner, job: Job) -> Job:
    """Run the station, then release its tools whether it worked or raised."""
    try:
        return station.run(job)
    finally:
        for tool in station.tools_used:
            tool.release()
