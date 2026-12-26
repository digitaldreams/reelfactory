"""The Motion station: a clip for every scene whose brief asks for motion.

Scenes without a motion field get no record and no tool call (an old record, from before the
Motion line was removed, is dropped). The shot is filmed from words alone (README 124): the
scene's Motion line, its picture description and the style's look. So painting the picture
again does not film the shot again; changing its words does.

A clip is a folder of numbered frames, `clips/scene-N/` (README 87). When the tool makes
nothing, the scene stays its still picture: the record then holds the picture itself as its
result, with a flag for the report (README 86), and the run goes on. A flagged scene is tried
again on the next run, because no clip was kept.
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, is_up_to_date
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag, made_a_clip
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import clip_folder_name
from reelfactory.ports.motion_generator import MotionGenerator
from reelfactory.ports.tool import Tool


class MotionStation:
    """Films one clip for each scene that asks for motion."""

    def __init__(
        self,
        motion_generator: MotionGenerator,
        profile: Profile,
        video_folder: Path,
    ) -> None:
        self._motion_generator = motion_generator
        self._profile = profile
        self._video_folder = video_folder

    @property
    def name(self) -> Station:
        return Station.MOTION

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
        if scene.picture is None:
            raise UnknownError(f"scene {scene.number}: a shot is filmed from a Picture description")
        made_from = {
            "scene.motion": motion,
            "scene.picture": scene.picture,
            "adapter.motion_generator": adapter_text(self._profile, ToolPort.MOTION_GENERATOR),
        }
        look = self._profile.motion_look
        if look:
            made_from["style.motion"] = look
        if is_up_to_date(job, scene.number, Station.MOTION, made_from) and not _made_no_clip(
            job, scene
        ):
            return job
        folder = clip_folder_name(scene.number)
        description = _as_sentences(motion, scene.picture, look)
        made = self._motion_generator.film(description, self._video_folder / folder)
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


def _as_sentences(*parts: str) -> str:
    """The parts as one text, each ending in a full stop, so one does not run into the next."""
    return " ".join(f"{part.strip().rstrip('.')}." for part in parts if part.strip())


def _made_no_clip(job: Job, scene: Scene) -> bool:
    """A scene whose last try made no clip is tried again, because nothing was kept."""
    motion = job.record_for(scene.number, Station.MOTION)
    return motion is not None and not made_a_clip(motion)
