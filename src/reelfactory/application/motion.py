"""The Motion station: a clip for every scene whose brief asks for motion.

Scenes without a motion field get no record and no tool call. The clip is made from the
scene's picture, so a new picture makes a new clip (`depends.pictures`).
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, digest_of_made_from, is_up_to_date
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import CLIPS_FOLDER
from reelfactory.ports.motion_generator import MotionGenerator
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool


class MotionStation:
    """Makes one clip from the picture of each scene that asks for motion."""

    def __init__(
        self,
        motion_generator: MotionGenerator,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._motion_generator = motion_generator
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._motion_generator,)

    def run(self, job: Job) -> Job:
        for scene in job.brief.scenes:
            if scene.motion is not None:
                job = self._clip_for(job, scene, scene.motion)
        return job

    def _clip_for(self, job: Job, scene: Scene, motion: str) -> Job:
        picture_record = job.record_for(scene.number, Station.PICTURES)
        if picture_record is None:
            raise UnknownError(f"scene {scene.number}: motion ran before the picture was made")
        made_from = {
            "scene.motion": motion,
            "adapter.motion_generator": adapter_text(self._profile, ToolPort.MOTION_GENERATOR),
            "depends.pictures": digest_of_made_from(picture_record.made_from),
        }
        if is_up_to_date(job, scene.number, Station.MOTION, made_from):
            return job
        picture_path = self._files.find_asset(
            picture_record.result, self._video_folder, self._profile.name
        )
        if picture_path is None:
            raise UnknownError(
                f"scene {scene.number}: the picture '{picture_record.result}' is gone"
            )
        result = f"{CLIPS_FOLDER}/scene-{scene.number}.mp4"
        self._motion_generator.animate(picture_path, motion, self._video_folder / result)
        return job.with_record(
            StationRecord(
                scene_number=scene.number,
                station=Station.MOTION,
                result=result,
                made_from=made_from,
            )
        )
