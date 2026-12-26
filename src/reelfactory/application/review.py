"""The Review station: scores the finished video's look against a reference video (B70 to B74).

It makes a frame sheet of the new video and one of the reference video, through the video
inspector and the renderer (the same path as the Check station's contact sheet), builds the
prompt from the profile's `prompts/review.md`, and has the art reviewer score the two sheets.
An answer that cannot be read is asked for once more, and every raw answer is kept (B73).

The review only advises (B72): a "not ready" verdict, or no usable answer, is flagged for the
report and the job goes on. A usage limit is a temporary error and is not caught here (B93).
"""

import math
from pathlib import Path

from reelfactory.application.check_moments import Moment
from reelfactory.application.contact_sheet import make_contact_sheet
from reelfactory.application.made_from import (
    adapter_text,
    digest_of_made_from,
    is_up_to_date,
    short_digest,
)
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.domain.art_review import ArtReview, read_art_review
from reelfactory.domain.errors import ProfileWrongError, UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import (
    THEME_FOLDER,
    asset_places_as_text,
    build_number_of,
    profile_folder,
    review_answer_file,
    review_file,
    review_frame_file,
    review_reference_sheet_file,
    review_sheet_file,
)
from reelfactory.domain.timeline import Timeline
from reelfactory.ports.art_reviewer import ArtReviewer
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.renderer import Renderer
from reelfactory.ports.tool import Tool
from reelfactory.ports.video_inspector import VideoInspector

ANSWERS_ASKED = 2  # the first ask and one more when the answer is broken (B73)
ANSWER_SEPARATOR = "\n\n----\n\n"


class ReviewStation:
    """Reviews the finished video of the whole brief."""

    def __init__(
        self,
        inspector: VideoInspector,
        renderer: Renderer,
        art_reviewer: ArtReviewer,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._inspector = inspector
        self._renderer = renderer
        self._art_reviewer = art_reviewer
        self._profile = profile
        self._video_folder = video_folder
        self._files = files
        self._timeline_builder = TimelineBuilder(profile, video_folder, files)

    @property
    def name(self) -> Station:
        return Station.REVIEW

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._inspector, self._renderer, self._art_reviewer)

    def run(self, job: Job) -> Job:
        render_record = job.record_for(None, Station.RENDER)
        if render_record is None:
            raise UnknownError("review ran before the video was rendered")
        video = self._video_folder / render_record.result
        if not self._files.file_exists(video):
            raise UnknownError(
                f"the video {render_record.result} is missing, so it cannot be reviewed"
            )
        number = build_number_of(job.brief.id, render_record.result)
        if number is None:
            raise UnknownError(
                f"the video {render_record.result} has no build number to name its sheet"
            )
        reference = self._find_reference()
        made_from = {
            "depends.render": digest_of_made_from(render_record.made_from),
            "file.reference": self._files.fingerprint(reference),
            "prompt.review": short_digest(self._profile.review),
            "settings.review": short_digest(self._profile.settings.review.model_dump_json()),
            "adapter.art_reviewer": adapter_text(self._profile, ToolPort.ART_REVIEWER),
        }
        if is_up_to_date(job, None, Station.REVIEW, made_from):
            return job
        timeline = self._timeline_builder.build(job)
        sheet = self._frame_sheet(
            video, timeline, review_sheet_file(job.brief.id, number), of_reference=False
        )
        reference_sheet = self._frame_sheet(
            reference, timeline, review_reference_sheet_file(), of_reference=True
        )
        answers, review = self._ask(sheet, reference_sheet, self._prompt_for(job, timeline))
        self._files.write_text(
            self._video_folder,
            self._video_folder / review_answer_file(job.brief.id, number),
            ANSWER_SEPARATOR.join(answers),
        )
        result = ""
        if review is not None:
            result = review_file(job.brief.id, number)
            self._files.write_text(
                self._video_folder, self._video_folder / result, review.model_dump_json(indent=2)
            )
        record = StationRecord(
            scene_number=None,
            station=Station.REVIEW,
            result=result,
            made_from=made_from,
            flags=self._flags_of(review),
            art_review=review,
        )
        return job.with_record(record)

    def _find_reference(self) -> Path:
        """B74: the reference video is the profile's own asset; a missing one names its path."""
        name = self._profile.settings.review.reference
        found = self._files.find_asset(name, self._video_folder, self._profile.name)
        if found is not None:
            return found
        expected = profile_folder(self._profile.name) / THEME_FOLDER / name
        places = ", ".join(asset_places_as_text(self._video_folder.name, self._profile.name))
        raise ProfileWrongError(
            [
                f"profile '{self._profile.name}': the review reference video '{name}' was not "
                f"found in any of: {places}. Put the approved video at {expected.as_posix()}"
            ]
        )

    def _frame_sheet(
        self, video: Path, timeline: Timeline, sheet_file: str, *, of_reference: bool
    ) -> Path:
        """B70: one frame every `sheet_seconds` of the video, each with its time under it."""
        seconds = self._inspector.measure(video).seconds
        moments = _frame_moments(seconds, self._profile.settings.review.sheet_seconds)

        def save_frame_at(at_seconds: float) -> Path:
            picture = self._video_folder / review_frame_file(at_seconds, of_reference)
            self._inspector.save_frame(video, at_seconds, picture)
            return picture

        return make_contact_sheet(
            self._renderer, timeline, moments, save_frame_at, self._video_folder / sheet_file
        )

    def _prompt_for(self, job: Job, timeline: Timeline) -> str:
        """Fill the profile's prompt: its `{parts}`, `{scenes}` and `{sheet_seconds}` places."""
        review = self._profile.settings.review
        parts = "\n".join(f"- {name}: {meaning}" for name, meaning in review.parts.items())
        lines = {scene.number: scene.line for scene in job.brief.scenes}
        scenes = "\n".join(
            f"#{entry.scene_number}  {entry.start:.1f}-{entry.end:.1f} s: "
            f"{lines[entry.scene_number]}"
            for entry in timeline.entries
        )
        return (
            self._profile.review.replace("{parts}", parts)
            .replace("{scenes}", scenes)
            .replace("{sheet_seconds}", f"{review.sheet_seconds:g}")
        )

    def _ask(
        self, sheet: Path, reference_sheet: Path, prompt: str
    ) -> tuple[list[str], ArtReview | None]:
        """B73: ask; a broken or missing answer is asked for once more. Every answer is kept."""
        part_names = self._profile.settings.review.parts
        kept: list[str] = []
        for _ in range(ANSWERS_ASKED):
            answer = self._art_reviewer.review(sheet, reference_sheet, prompt)
            if answer is not None:
                kept.append(answer)
                review = read_art_review(answer, part_names)
                if review is not None:
                    return kept, review
        return kept, None

    def _flags_of(self, review: ArtReview | None) -> tuple[WeakResultFlag, ...]:
        """B72: a review that is not ready is flagged for the report only; nothing is rebuilt."""
        if review is None:
            return ()  # no readable answer: the record has no result, and the answers are kept
        if review.is_ready(self._profile.settings.review):
            return ()
        part, score = review.lowest_part(self._profile.settings.review)
        return (
            WeakResultFlag(
                station=Station.REVIEW,
                what=f"art review: not ready (overall {review.overall:g}, {part} {score:g})",
                reasons=tuple(f"{fix.where()}: {fix.problem} -> {fix.fix}" for fix in review.fixes),
            ),
        )


def _frame_moments(seconds: float, step: float) -> list[Moment]:
    """A moment every `step` seconds from 0 while the video plays, its time as the caption."""
    count = max(1, math.ceil(seconds / step))
    return [Moment(index * step, f"{index * step:.1f} s") for index in range(count)]
