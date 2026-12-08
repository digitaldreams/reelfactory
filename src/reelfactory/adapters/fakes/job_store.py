"""A fake job store: keeps each job as JSON text in memory, the way a file would."""

from pathlib import Path

from pydantic import ValidationError

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job


class FakeJobStore:
    """Not a tool. Saving as JSON text means a job that cannot survive JSON fails here too."""

    def __init__(self) -> None:
        self.texts: dict[Path, str] = {}

    def save(self, video_folder: Path, job: Job) -> None:
        self.texts[video_folder] = job.model_dump_json()

    def load(self, video_folder: Path) -> Job | None:
        if video_folder not in self.texts:
            return None
        try:
            return Job.model_validate_json(self.texts[video_folder])
        except ValidationError as problem:
            raise UnknownError(f"the job file of {video_folder} is broken: {problem}") from problem
