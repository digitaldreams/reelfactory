"""The job store on the local disk: the job is one readable JSON file in the video's folder."""

from pathlib import Path

from pydantic import ValidationError

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job
from reelfactory.domain.project_layout import JOB_FILE


class LocalDiskJobStore:
    """Saves the job as `<video folder>/job.json`, indented because a human may open it."""

    def save(self, video_folder: Path, job: Job) -> None:
        video_folder.mkdir(parents=True, exist_ok=True)
        # Write beside the file, then swap: a crash leaves the old job whole, never half a file.
        path = video_folder / JOB_FILE
        temporary = path.with_name(JOB_FILE + ".tmp")
        temporary.write_text(job.model_dump_json(indent=2), encoding="utf-8")
        temporary.replace(path)

    def load(self, video_folder: Path) -> Job | None:
        path = video_folder / JOB_FILE
        if not path.exists():
            return None
        try:
            return Job.model_validate_json(path.read_bytes())
        except (OSError, ValidationError) as problem:
            message = (
                f"the job file {path} is broken or unreadable ({problem}); "
                "delete it to start this video over"
            )
            raise UnknownError(message) from problem
