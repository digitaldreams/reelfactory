"""The Check station: looks at the finished video and flags what is wrong with it (README 91).

It reads the video the Render station recorded through the video inspector, and runs the video
checks the profile switches on (`video_checks.py`). A fault is a weak-result flag that names its
time and its scene; it never stops the build. The scene times come from the timeline, built
again from the job exactly as Render built it.

It then saves the frames worth a look, has the renderer draw them as a contact sheet (README 93,
B61), and asks the vision model the questions of `prompts/video-check.md` about them: the scene
questions of a frame near the end of each scene, the hook questions of the first frame and the whole
video questions of the contact sheet (README 94, B62, B54). A "no", or no answer, is a flag too.

Its record depends on the video file itself (its name, which changes with every build, and its
fingerprint), so a video deleted by hand and rebuilt is checked again. It also depends on the
check settings and the video-check prompt, so changing either checks again (README 95).
"""

from pathlib import Path

from reelfactory.application.asking import ask_about_picture
from reelfactory.application.check_moments import moments_of, scene_question_seconds
from reelfactory.application.checks import VIDEO_CHECK_NAMES, run_video_checks, sound_is_checked
from reelfactory.application.contact_sheet import make_contact_sheet
from reelfactory.application.made_from import (
    adapter_text,
    digest_of_made_from,
    is_up_to_date,
    short_digest,
)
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
from reelfactory.domain.picture_questions import PictureQuestion, QuestionKind
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import build_number_of, check_frame_file, check_sheet_file
from reelfactory.domain.timeline import Timeline, TimelineEntry
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.renderer import Renderer
from reelfactory.ports.tool import Tool
from reelfactory.ports.video_inspector import VideoInspector
from reelfactory.ports.vision_model import VisionModel


class CheckStation:
    """Checks the finished video of the whole brief."""

    def __init__(
        self,
        inspector: VideoInspector,
        renderer: Renderer,
        vision_model: VisionModel,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._inspector = inspector
        self._renderer = renderer
        self._vision_model = vision_model
        self._profile = profile
        self._video_folder = video_folder
        self._files = files
        self._timeline_builder = TimelineBuilder(profile, video_folder, files)

    @property
    def name(self) -> Station:
        return Station.CHECK

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._inspector, self._renderer, self._vision_model)

    def run(self, job: Job) -> Job:
        render_record = job.record_for(None, Station.RENDER)
        if render_record is None:
            raise UnknownError("check ran before the video was rendered")
        video = self._video_folder / render_record.result
        if not self._files.file_exists(video):
            raise UnknownError(
                f"the video {render_record.result} is missing, so it cannot be checked"
            )
        number = build_number_of(job.brief.id, render_record.result)
        if number is None:
            raise UnknownError(
                f"the video {render_record.result} has no build number to name its sheet"
            )
        made_from = {
            "depends.render": digest_of_made_from(render_record.made_from),
            "video": render_record.result,
            "file.video": self._files.fingerprint(video),
            "prompt.video-check": short_digest(self._profile.video_check.model_dump_json()),
            "adapter.vision_model": adapter_text(self._profile, ToolPort.VISION_MODEL),
            **self._check_settings_made_from(),
        }
        if is_up_to_date(job, None, Station.CHECK, made_from):
            return job
        timeline = self._timeline_builder.build(job)
        warnings = run_video_checks(self._look_at(video, timeline), self._profile.settings.checks)
        sheet = self._make_contact_sheet(video, job.brief.id, number, timeline, warnings)
        flags = (
            *(_flag_of(warning) for warning in warnings),
            *self._vision_flags(video, timeline, sheet),
        )
        record = StationRecord(
            scene_number=None,
            station=Station.CHECK,
            result="",
            made_from=made_from,
            flags=flags,
        )
        return job.with_record(record)

    def _look_at(self, video: Path, timeline: Timeline) -> VideoSeen:
        """Ask the inspector for the length, the frames and, if a check needs it, the sound."""
        wants_sound = sound_is_checked(self._profile.settings.checks)
        return VideoSeen(
            facts=self._inspector.measure(video),
            frames=self._inspector.grey_frames(
                video, timeline.fps, SMALL_FRAME_WIDTH, SMALL_FRAME_HEIGHT
            ),
            fps=timeline.fps,
            scenes=_scene_spans(timeline),
            planned_changes=planned_changes(timeline),
            sound=self._inspector.sound_samples(video, SOUND_RATE) if wants_sound else None,
        )

    def _frame_at(self, video: Path, seconds: float) -> Path:
        """Save the frame at this second, in the work folder, and say where it is.

        A frame is named by its moment, so it is saved again, to the same file, on every check;
        the port has no way to delete, and a file that nothing names does no harm.
        """
        picture = self._video_folder / check_frame_file(seconds)
        self._inspector.save_frame(video, seconds, picture)
        return picture

    def _make_contact_sheet(
        self,
        video: Path,
        brief_id: str,
        number: int,
        timeline: Timeline,
        warnings: tuple[ValidationWarning, ...],
    ) -> Path:
        """B61: one small picture of every scene change and every flagged moment, with its time."""
        return make_contact_sheet(
            self._renderer,
            timeline,
            moments_of(timeline, warnings),
            lambda seconds: self._frame_at(video, seconds),
            self._video_folder / check_sheet_file(brief_id, number),
        )

    def _vision_flags(
        self, video: Path, timeline: Timeline, sheet: Path
    ) -> tuple[WeakResultFlag, ...]:
        """B62, B54: scene questions of each scene's late frame, hook questions, the sheet.

        Every frame is saved before the first question, so a frame that cannot be saved stops the
        check before the slow vision model has done any work.
        """
        prompt = self._profile.video_check
        fade_out_seconds = self._profile.settings.timing.text_fade_out_seconds
        late_frames = [
            (
                entry.scene_number,
                self._frame_at(
                    video, scene_question_seconds(entry, fade_out_seconds, timeline.fps)
                ),
            )
            for entry in timeline.entries
        ]
        first_frame = self._frame_at(video, 0.0)
        flags: list[WeakResultFlag] = []
        for scene_number, picture in late_frames:
            flags += self._ask(picture, prompt.scene_questions, scene_number, "the scene's end")
        flags += self._ask(first_frame, prompt.hook_questions, None, "the first frame")
        flags += self._ask(sheet, prompt.whole_video_questions, None, "the contact sheet")
        return tuple(flags)

    def _ask(
        self,
        picture: Path,
        questions: tuple[PictureQuestion, ...],
        scene_number: int | None,
        where: str,
    ) -> list[WeakResultFlag]:
        """A bad answer, or no answer, is a flag for each question (README 94)."""
        results = ask_about_picture(
            self._vision_model,
            picture,
            questions,
            self._profile.video_check.judging_prompt,
            "",
            QuestionKind.CHECK,
        )
        return [
            _vision_flag(scene_number, where, question.shown, result)
            for question, result in zip(questions, results, strict=True)
            if result is not True
        ]

    def _check_settings_made_from(self) -> dict[str, str]:
        checks = self._profile.settings.checks
        return {
            f"checks.{name}": "absent" if name not in checks else checks[name].model_dump_json()
            for name in VIDEO_CHECK_NAMES
        }


def _scene_spans(timeline: Timeline) -> tuple[SceneSpan, ...]:
    return tuple(
        SceneSpan(entry.scene_number, entry.start, entry.end, moving_until(entry))
        for entry in timeline.entries
    )


def planned_changes(timeline: Timeline) -> tuple[float, ...]:
    """The seconds where the picture is meant to change at once (README 92).

    That is each cut, also to the next picture of a scene that changes in steps (134), the end
    card, and each label's start: a label pops in, it does not fade in.
    A label with no cue starts with its scene, so that second is planned as well.
    """
    planned = [entry.start for entry in timeline.entries if entry.comes_in is Transition.CUT]
    if timeline.end_card is not None:
        planned.append(timeline.end_card.start)
    for entry in timeline.entries:
        planned.extend(entry.start + label.start for label in entry.labels)
        planned.extend(entry.start + change.start for change in entry.changes)
    return tuple(planned)


def moving_until(entry: TimelineEntry) -> float:
    """Where the timeline says the picture stops moving (README 92).

    A clip plays for the whole scene, and so do steam, rain and a lamp's glow. A still picture
    moves only while the camera zooms or slides, or until its traveller reaches the last stop.
    """
    if entry.clip_folder is not None or (entry.effects and entry.effects.never_rests):
        return entry.end
    if entry.journey is not None:
        return entry.start + min(entry.journey.stops[-1].arrives, entry.length)
    if entry.camera.is_still:
        return entry.start
    return entry.start + min(entry.camera.seconds, entry.length)


def _vision_flag(
    scene_number: int | None, where: str, question: str, answer: bool | None
) -> WeakResultFlag:
    """A "no" says what was missed; no answer is not a "no", and says the checker could not (78)."""
    if answer is None:
        return WeakResultFlag(
            scene_number=scene_number,
            station=Station.CHECK,
            what=f"vision check: no answer for {where}",
            reasons=(f"could not answer: {question}",),
        )
    return WeakResultFlag(
        scene_number=scene_number,
        station=Station.CHECK,
        what=f"vision check: no for {where}",
        reasons=(f"missed: {question}",),
    )


def _flag_of(warning: ValidationWarning) -> WeakResultFlag:
    return WeakResultFlag(
        scene_number=warning.scene_number,
        station=Station.CHECK,
        what=warning.message,
        reasons=(f"check {warning.check}",),
    )
