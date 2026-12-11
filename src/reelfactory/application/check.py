"""The Check station: looks at the finished video and flags what is wrong with it (README 91).

It reads the video the Render station recorded through the video inspector, and runs the video
checks the profile switches on (`video_checks.py`). A fault is a weak-result flag that names its
time and its scene; it never stops the build. The scene times come from the timeline, built
again from the job exactly as Render built it.

Its record depends on the video file itself (its name, which changes with every build, and its
fingerprint), so a video deleted by hand and rebuilt is checked again. It also depends on the
check settings, so changing a limit checks again (README 95).
"""

from pathlib import Path

from reelfactory.application.checks import VIDEO_CHECK_NAMES, run_video_checks, sound_is_checked
from reelfactory.application.made_from import digest_of_made_from, is_up_to_date
from reelfactory.application.sound_checks import SOUND_RATE
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.application.video_checks import (
    SMALL_FRAME_HEIGHT,
    SMALL_FRAME_WIDTH,
    SceneSpan,
    VideoSeen,
)
from reelfactory.domain.brief import Transition
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.profile import Profile
from reelfactory.domain.timeline import Timeline, TimelineEntry
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool
from reelfactory.ports.video_inspector import VideoInspector


class CheckStation:
    """Checks the finished video of the whole brief."""

    def __init__(
        self, inspector: VideoInspector, profile: Profile, video_folder: Path, files: ProjectFiles
    ) -> None:
        self._inspector = inspector
        self._profile = profile
        self._video_folder = video_folder
        self._files = files
        self._timeline_builder = TimelineBuilder(profile, video_folder, files)

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._inspector,)

    def run(self, job: Job) -> Job:
        render_record = job.record_for(None, Station.RENDER)
        if render_record is None:
            raise UnknownError("check ran before the video was rendered")
        video = self._video_folder / render_record.result
        if not self._files.file_exists(video):
            raise UnknownError(
                f"the video {render_record.result} is missing, so it cannot be checked"
            )
        made_from = {
            "depends.render": digest_of_made_from(render_record.made_from),
            "video": render_record.result,
            "file.video": self._files.fingerprint(video),
            **self._check_settings_made_from(),
        }
        if is_up_to_date(job, None, Station.CHECK, made_from):
            return job
        warnings = run_video_checks(self._look_at(video, job), self._profile.settings.checks)
        record = StationRecord(
            scene_number=None,
            station=Station.CHECK,
            result="",
            made_from=made_from,
            flags=tuple(_flag_of(warning) for warning in warnings),
        )
        return job.with_record(record)

    def _look_at(self, video: Path, job: Job) -> VideoSeen:
        """Ask the inspector for the length, the frames and, if a check needs it, the sound."""
        timeline = self._timeline_builder.build(job)
        wants_sound = sound_is_checked(self._profile.settings.checks)
        return VideoSeen(
            facts=self._inspector.measure(video),
            frames=self._inspector.grey_frames(
                video, timeline.fps, SMALL_FRAME_WIDTH, SMALL_FRAME_HEIGHT
            ),
            fps=timeline.fps,
            scenes=_scene_spans(timeline),
            planned_changes=_planned_changes(timeline),
            sound=self._inspector.sound_samples(video, SOUND_RATE) if wants_sound else None,
        )

    def _check_settings_made_from(self) -> dict[str, str]:
        checks = self._profile.settings.checks
        return {
            f"checks.{name}": "absent" if name not in checks else checks[name].model_dump_json()
            for name in VIDEO_CHECK_NAMES
        }


def _scene_spans(timeline: Timeline) -> tuple[SceneSpan, ...]:
    return tuple(
        SceneSpan(entry.scene_number, entry.start, entry.end, _moving_until(entry))
        for entry in timeline.entries
    )


def _planned_changes(timeline: Timeline) -> tuple[float, ...]:
    """The seconds where the picture is meant to change at once (README 92).

    That is each cut, the end card, and each label's start: a label pops in, it does not fade in.
    A label with no cue starts with its scene, so that second is planned as well.
    """
    planned = [entry.start for entry in timeline.entries if entry.comes_in is Transition.CUT]
    if timeline.end_card is not None:
        planned.append(timeline.end_card.start)
    for entry in timeline.entries:
        planned.extend(entry.start + label.start for label in entry.labels)
    return tuple(planned)


def _moving_until(entry: TimelineEntry) -> float:
    """Where the timeline says the picture stops moving (README 92).

    A clip plays for the whole scene. A still picture moves only while the camera zooms.
    """
    if entry.clip_folder is not None:
        return entry.end
    if entry.camera.zoom_from == entry.camera.zoom_to:
        return entry.start
    return entry.start + min(entry.camera.seconds, entry.length)


def _flag_of(warning: ValidationWarning) -> WeakResultFlag:
    return WeakResultFlag(
        scene_number=warning.scene_number,
        station=Station.CHECK,
        what=warning.message,
        reasons=(f"check {warning.check}",),
    )
