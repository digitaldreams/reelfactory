"""The Motion station: a clip for every scene whose brief asks for motion.

Scenes without a motion field get no record and no tool call (an old record, from before the
Motion line was removed, is dropped). The clip is made from the
scene's picture, so a new picture makes a new clip (`depends.pictures`).

A clip is a folder of numbered frames, `clips/scene-N/` (README 87). When the tool makes
nothing, the scene stays its still picture: the record then holds the picture itself as its
result, with a flag for the report (README 86), and the run goes on. A flagged scene is tried
again on the next run, because no clip was kept.
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, digest_of_made_from, is_up_to_date
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag, made_a_clip
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import clip_folder_name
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
            if scene.motion is None:
                job = job.without_record(scene.number, Station.MOTION)
            else:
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
        look = self._profile.motion_look
        if look:
            made_from["style.motion"] = look
        if is_up_to_date(job, scene.number, Station.MOTION, made_from) and not _made_no_clip(
            job, scene
        ):
            return job
        picture_path = self._files.find_asset(
            picture_record.result, self._video_folder, self._profile.name
        )
        if picture_path is None:
            raise UnknownError(
                f"scene {scene.number}: the picture '{picture_record.result}' is gone"
            )
        folder = clip_folder_name(scene.number)
        description = f"{motion} {look}".strip()
        made = self._motion_generator.animate(
            picture_path, description, self._video_folder / folder
        )
        if made:
            return job.with_record(self._record(scene, folder, made_from))
        flag = WeakResultFlag(
            scene_number=scene.number,
            station=Station.MOTION,
            what="the motion tool made no clip; the scene stays a still picture",
        )
        return job.with_record(self._record(scene, picture_record.result, made_from, (flag,)))

    @staticmethod
    def _record(
        scene: Scene,
        result: str,
        made_from: dict[str, str],
        flags: tuple[WeakResultFlag, ...] = (),
    ) -> StationRecord:
        return StationRecord(
            scene_number=scene.number,
            station=Station.MOTION,
            result=result,
            made_from=made_from,
            flags=flags,
        )


def _made_no_clip(job: Job, scene: Scene) -> bool:
    """A scene whose last try made no clip is tried again, because nothing was kept."""
    motion = job.record_for(scene.number, Station.MOTION)
    picture = job.record_for(scene.number, Station.PICTURES)
    return motion is not None and picture is not None and not made_a_clip(motion, picture)
