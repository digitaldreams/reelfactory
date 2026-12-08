"""The Render station: puts the scenes on a timeline, renders it and finishes the video.

Only the scenes in the current brief are used (B91): the job may still hold records of a scene
the studio removed, and they are ignored. A scene lasts until its last spoken word ends.
In this step the timeline holds each scene's picture and voice; clips join it in T4.1.
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, digest_of_made_from, is_up_to_date
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.media import Timeline, TimelineEntry
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import (
    AUDIO_FILE,
    FRAMES_FOLDER,
    OUTPUT_FOLDER,
    WORK_FOLDER,
)
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.renderer import Renderer
from reelfactory.ports.tool import Tool
from reelfactory.ports.video_finisher import VideoFinisher


class RenderStation:
    """Makes the finished video of the whole brief."""

    def __init__(
        self,
        renderer: Renderer,
        video_finisher: VideoFinisher,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._renderer = renderer
        self._video_finisher = video_finisher
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._renderer, self._video_finisher)

    def run(self, job: Job) -> Job:
        made_from = self._made_from(job)
        if is_up_to_date(job, None, Station.RENDER, made_from):
            return job
        timeline = self._timeline(job)
        frames_folder = self._video_folder / WORK_FOLDER / FRAMES_FOLDER
        audio_path = self._video_folder / WORK_FOLDER / AUDIO_FILE
        result = f"{OUTPUT_FOLDER}/{job.brief.id}.mp4"
        self._renderer.render(timeline, frames_folder, audio_path)
        self._video_finisher.finish(frames_folder, audio_path, self._video_folder / result)
        record = StationRecord(
            scene_number=None, station=Station.RENDER, result=result, made_from=made_from
        )
        return job.with_record(record)

    def _made_from(self, job: Job) -> dict[str, str]:
        video = self._profile.settings.video
        made_from = {
            "adapter.renderer": adapter_text(self._profile, ToolPort.RENDERER),
            "adapter.video_finisher": adapter_text(self._profile, ToolPort.VIDEO_FINISHER),
            "video.size": f"{video.width}x{video.height}",
            "brief.scene_order": ",".join(str(scene.number) for scene in job.brief.scenes),
        }
        for scene in job.brief.scenes:
            picture, voice = self._records_of(job, scene)
            made_from[f"depends.pictures.{scene.number}"] = digest_of_made_from(picture.made_from)
            made_from[f"depends.voice.{scene.number}"] = digest_of_made_from(voice.made_from)
        return made_from

    def _timeline(self, job: Job) -> Timeline:
        entries: list[TimelineEntry] = []
        start = 0.0
        for scene in job.brief.scenes:
            picture, voice = self._records_of(job, scene)
            length = voice.word_timings[-1].end
            entries.append(
                TimelineEntry(
                    scene_number=scene.number,
                    start=start,
                    length=length,
                    picture_path=self._found(scene, picture.result),
                    voice_path=self._found(scene, voice.result),
                    word_timings=voice.word_timings,
                )
            )
            start += length
        return Timeline(entries=tuple(entries))

    def _records_of(self, job: Job, scene: Scene) -> tuple[StationRecord, StationRecord]:
        """The scene's picture and voice records. Missing ones are a bug in the run order."""
        picture = job.record_for(scene.number, Station.PICTURES)
        voice = job.record_for(scene.number, Station.VOICE)
        if picture is None or voice is None or not voice.word_timings:
            raise UnknownError(f"scene {scene.number}: render ran before its picture and voice")
        return picture, voice

    def _found(self, scene: Scene, name: str) -> Path:
        path = self._files.find_asset(name, self._video_folder, self._profile.name)
        if path is None:
            raise UnknownError(f"scene {scene.number}: '{name}' is gone")
        return path
