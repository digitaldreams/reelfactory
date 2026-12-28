"""The Render station: puts the scenes on a timeline, renders it and finishes the video.

The preview sheet comes before the full render, so a bad look is seen early; the look sheet
comes after it, made from the drawn frames (README decision 59). The station never draws.

Only the scenes in the current brief are used (B91): the job may still hold records of a scene
the studio removed, and they are ignored. A scene lasts until its last spoken word ends.
The timeline is built by `application/timeline.py`; clips join it in T4.1. The timing checks
(B07) run on the timeline on every run, even when nothing is drawn again (README 55, 61).
"""

from pathlib import Path

from reelfactory.application.checks import run_timing_checks
from reelfactory.application.made_from import (
    adapter_text,
    digest_of_made_from,
    is_up_to_date,
    voice_key,
)
from reelfactory.application.timeline import (
    TimelineBuilder,
    changes_record,
    clip_of,
    move_name,
    scene_records,
)
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import NotEnoughSpaceError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import (
    AUDIO_FILE,
    FRAMES_FOLDER,
    PREVIEW_FILE,
    WORK_FOLDER,
    build_number_of,
    look_sheet_file,
    sound_file_name,
    video_file,
)
from reelfactory.domain.timeline import Timeline, frames_size_bytes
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
        self._timeline_builder = TimelineBuilder(profile, video_folder, files)

    @property
    def name(self) -> Station:
        return Station.RENDER

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._renderer, self._video_finisher)

    def run(self, job: Job) -> Job:
        """Build the timeline and check its timing on every run; draw only when something changed.

        The warnings are added to the ones Validate set at the start of this run (README 61).
        """
        timeline = self._timeline_builder.build(job)
        timing_warnings = run_timing_checks(timeline, job.brief, self._profile.settings.checks)
        job = job.model_copy(update={"warnings": job.warnings + timing_warnings})
        made_from = self._made_from(job)
        if is_up_to_date(job, None, Station.RENDER, made_from) and self._recorded_video_exists(job):
            return job
        self._check_the_disk_has_room(timeline)
        return self._render(job, timeline, made_from)

    def _check_the_disk_has_room(self, timeline: Timeline) -> None:
        """Stop before drawing anything when the frames could fill the disk (README 139).

        This video's own `work/` folder is deleted before the new frames are drawn, so all of it
        counts as room. Pictures and voice are already saved in the job, so a rerun is quick.
        """
        needed = frames_size_bytes(timeline)
        disk_free = self._files.free_space()
        own_work = self._files.work_folder_size(self._video_folder)
        if needed > disk_free + own_work:
            raise NotEnoughSpaceError(needed, disk_free, own_work)

    def _render(self, job: Job, timeline: Timeline, made_from: dict[str, str]) -> Job:
        """Preview, render, finish, make the look sheet and record it."""
        frames_folder = self._video_folder / WORK_FOLDER / FRAMES_FOLDER
        audio_path = self._video_folder / WORK_FOLDER / AUDIO_FILE
        settings = self._profile.settings
        number = self._next_build_number(job)
        result = video_file(job.brief.id, number)
        self._renderer.make_preview_sheet(timeline, self._video_folder / PREVIEW_FILE)
        self._renderer.render(timeline, frames_folder, audio_path)
        self._video_finisher.finish(
            frames_folder,
            audio_path,
            self._video_folder / result,
            settings.video.fps,
            settings.finish,
        )
        look_sheet = self._video_folder / look_sheet_file(job.brief.id, number)
        self._renderer.make_look_sheet(timeline, frames_folder, look_sheet)
        record = StationRecord(
            scene_number=None, station=Station.RENDER, result=result, made_from=made_from
        )
        return job.with_record(record)

    def _recorded_video_exists(self, job: Job) -> bool:
        """False when the human deleted the recorded video: then it is built again (README 65)."""
        record = job.record_for(None, Station.RENDER)
        return record is not None and self._files.file_exists(self._video_folder / record.result)

    def _next_build_number(self, job: Job) -> int:
        """One after the last recorded build, stepping up past any number whose file exists.

        Counting from the record, not from the folder, means deleting old files by hand
        never makes a number come back (README 65).
        """
        record = job.record_for(None, Station.RENDER)
        last = None if record is None else build_number_of(job.brief.id, record.result)
        number = 1 if last is None else last + 1
        while self._files.file_exists(self._video_folder / video_file(job.brief.id, number)):
            number += 1
        return number

    def _made_from(self, job: Job) -> dict[str, str]:
        settings = self._profile.settings
        video = settings.video
        made_from = {
            "adapter.renderer": adapter_text(self._profile, ToolPort.RENDERER),
            "adapter.video_finisher": adapter_text(self._profile, ToolPort.VIDEO_FINISHER),
            "video.size": f"{video.width}x{video.height}@{video.fps}",
            "timing": settings.timing.model_dump_json(),
            "text": settings.text.model_dump_json(),
            "sheets": settings.sheets.model_dump_json(),
            "finish": settings.finish.model_dump_json(),
            f"file.{settings.text.font}": self._fingerprint_of(settings.text.font),
            "sound.effects_level": str(settings.sound.effects_level),
            "end_card": self._end_card_text(),
            "brief.title": job.brief.title,
            "brief.scene_order": ",".join(str(scene.number) for scene in job.brief.scenes),
        }
        for scene in job.brief.scenes:
            made_from.update(self._scene_made_from(job, scene))
        return made_from

    def _scene_made_from(self, job: Job, scene: Scene) -> dict[str, str]:
        """What one scene adds: its picture and voice, and what the timeline took from the brief."""
        picture, voice = scene_records(job, scene)
        camera = self._profile.settings.camera
        clip = clip_of(job, scene)
        name = move_name(scene, camera, has_clip=clip is not None)
        move = camera.moves.get(name)
        number = scene.number
        made_from = {
            f"depends.pictures.{number}": digest_of_made_from(picture.made_from),
            voice_key(number): digest_of_made_from(voice.made_from),
            f"scene.{number}.camera": name,
            f"scene.{number}.camera_move": "unknown" if move is None else move.model_dump_json(),
            f"scene.{number}.transition": scene.transition.value,
            f"scene.{number}.labels": ", ".join(item.model_dump_json() for item in scene.labels),
            f"scene.{number}.sounds": ", ".join(item.model_dump_json() for item in scene.sounds),
        }
        if clip is not None:
            made_from[f"depends.motion.{number}"] = digest_of_made_from(clip.made_from)
        if scene.changes:
            made_from[f"scene.{number}.changes"] = ", ".join(
                change.model_dump_json() for change in scene.changes
            )
            made_from[f"depends.changes.{number}"] = digest_of_made_from(
                changes_record(job, scene).made_from
            )
        if scene.traveller is not None:
            look = self._profile.settings.journey
            made_from[f"scene.{number}.stops"] = ", ".join(
                stop.model_dump_json() for stop in scene.stops
            )
            made_from["journey"] = "none" if look is None else look.model_dump_json()
            made_from[f"file.{scene.traveller}"] = self._fingerprint_of(scene.traveller)
        if scene.effects:
            look = self._profile.settings.effects
            made_from[f"scene.{number}.effects"] = ", ".join(
                effect.model_dump_json() for effect in scene.effects
            )
            made_from["effects"] = "none" if look is None else look.model_dump_json()
        for effect in scene.effects:
            if effect.file is not None:
                made_from[f"file.{effect.file}"] = self._fingerprint_of(effect.file)
        if scene.sounds:
            made_from["sound.fade_out"] = str(self._profile.settings.sound.fade_out_seconds)
        for sound in scene.sounds:
            file_name = sound_file_name(sound.text)
            made_from[f"file.{file_name}"] = self._fingerprint_of(file_name)
        return made_from

    def _end_card_text(self) -> str:
        end_card = self._profile.settings.end_card
        if end_card is None:
            return "none"
        return f"{end_card.file} {end_card.seconds}s {self._fingerprint_of(end_card.file)}"

    def _fingerprint_of(self, name: str) -> str:
        """The asset's fingerprint, or "missing": Validate reports a missing file."""
        path = self._files.find_asset(name, self._video_folder, self._profile.name)
        return "missing" if path is None else self._files.fingerprint(path)
