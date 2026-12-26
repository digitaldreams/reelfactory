"""The job: the one thing stations share. It holds the brief copy and what each station made."""

from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.art_review import ArtReview
from reelfactory.domain.brief import Brief
from reelfactory.domain.media import WordTiming
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.project_layout import clip_folder_name
from reelfactory.domain.spoken import SpokenLine
from reelfactory.domain.validation import ValidationWarning


class Station(StrEnum):
    """The ten stations of the factory line, in running order."""

    INTAKE = "intake"
    VALIDATE = "validate"
    PICTURES = "pictures"
    CHANGES = "changes"
    VOICE = "voice"
    MOTION = "motion"
    RENDER = "render"
    CHECK = "check"
    REVIEW = "review"
    REPORT = "report"


class WeakResultFlag(BaseModel):
    """A result made but not good enough: what was weak and why, for the report.

    `scene_number` is None when the weak result belongs to the whole video.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    scene_number: int | None = Field(default=None, ge=1)
    station: Station
    what: str = Field(min_length=1)
    reasons: tuple[str, ...] = ()


class PictureAnswer(BaseModel):
    """One yes/no question asked about a picture, and whether the answer was the good one.

    `answer` is True for the good answer, also when the good answer is "no" (README 115).
    `answer` is None when the checker gave no answer (README 78): that is not a "no".
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str
    kind: QuestionKind
    answer: bool | None


class PictureDescription(StrEnum):
    """Which description of a scene an option was painted from (README 80, 134)."""

    MAIN = "main"
    BACKUP = "backup"
    CHANGE = "change"  # one of the scene's changes, painted into its first picture


class PictureOption(BaseModel):
    """One option of a scene's picture: its file, its answers and whether it passed (B22).

    `from_description` says which description of the scene it was painted from.
    `painted` is False when the image generator made nothing: the file name is the planned one
    and there are no answers, so the job shows the option was skipped (B19, B94).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    file: str
    from_description: PictureDescription
    painted: bool
    answers: tuple[PictureAnswer, ...] = ()
    passed: bool = False

    @model_validator(mode="after")
    def _a_picture_never_made_cannot_pass(self) -> Self:
        if self.passed and not self.painted:
            raise ValueError("an option that was not painted cannot have passed")
        return self


class StationRecord(BaseModel):
    """What one station made, what it was made from, and its flags.

    `scene_number` is None for a whole-video result (render, check, review, report).
    `result` is a name the asset lookup finds: a generated file relative to the video's folder
    `videos/<id>/` (`pictures/scene-1-1.png`), or a supplied image by the name the brief gives.
    `made_from` maps an input name (a scene field, a profile setting, an adapter option, a file)
    to a text value or fingerprint, so a rerun can compare it with the current inputs.

    `picture_options` is filled by the Pictures station for a generated picture: every option
    painted or skipped, with its answers. The chosen one is `result`.

    `changed_pictures` is filled by the Changes station only: the picture for each of the scene's
    changes, in order. One that could not be made repeats the picture before it. `result` is the
    last of them, and `picture_options` holds every option painted for them (README 134).

    `word_timings` and `spoken_line` are filled by the Voice station only; the job is saved as
    JSON, so they live here. `spoken_line` is the line as the voice received it (numbers in
    words), kept in pieces so a cue on a number can find its spoken words. `spoken_text` is the
    same line as one text.

    `art_review` is filled by the Review station when it could read the reviewer's answer, so the
    report can list the fixes; None means there is no review.

    Frozen only blocks assigning a field: the `made_from` dict itself can still be changed in
    place, so treat it as read-only.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    scene_number: int | None = Field(default=None, ge=1)
    station: Station
    result: str
    made_from: dict[str, str] = Field(default_factory=dict)
    flags: tuple[WeakResultFlag, ...] = ()
    picture_options: tuple[PictureOption, ...] = ()
    changed_pictures: tuple[str, ...] = ()
    word_timings: tuple[WordTiming, ...] = ()
    spoken_line: SpokenLine | None = None
    art_review: ArtReview | None = None

    @property
    def spoken_text(self) -> str | None:
        return None if self.spoken_line is None else self.spoken_line.text


class Job(BaseModel):
    """One run: the brief copy taken at intake, what each station made, and the warnings.

    The warnings belong to this run only: they come from Validate and are not carried over.
    `started_at` is taken from the clock at this run's start (timezone-aware); the value stored
    in a saved job is not reused.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    brief: Brief
    records: tuple[StationRecord, ...] = ()
    warnings: tuple[ValidationWarning, ...] = ()
    started_at: datetime | None = None

    def record_for(self, scene_number: int | None, station: Station) -> StationRecord | None:
        """Find the record of a station for one scene, or for the whole video when None."""
        for record in self.records:
            if record.scene_number == scene_number and record.station is station:
                return record
        return None

    def with_record(self, record: StationRecord) -> Self:
        """Return a job where this record replaces the earlier one for its scene and station."""
        kept = tuple(
            existing
            for existing in self.records
            if (existing.scene_number, existing.station) != (record.scene_number, record.station)
        )
        return self.model_copy(update={"records": (*kept, record)})

    def without_record(self, scene_number: int | None, station: Station) -> Self:
        """Return a job without the record of a station for one scene (it no longer applies)."""
        kept = tuple(
            existing
            for existing in self.records
            if (existing.scene_number, existing.station) != (scene_number, station)
        )
        return self.model_copy(update={"records": kept})

    @property
    def flags(self) -> tuple[WeakResultFlag, ...]:
        """The weak-result flags of the scenes in the brief, and of the whole video.

        Records of a scene no longer in the brief are kept on disk but ignored here (B91), so
        they never reach the report or the exit code.
        """
        return self.flags_from(Station)  # the class `Station` itself stands for every station

    def flags_from(self, stations: Iterable[Station]) -> tuple[WeakResultFlag, ...]:
        """The same flags, only from the records of these stations (B111).

        A run that did not run every station must not count what an older build's other
        stations left in the job.
        """
        wanted = frozenset(stations)
        scene_numbers = {scene.number for scene in self.brief.scenes}
        return tuple(
            flag
            for record in self.records
            if record.station in wanted
            if record.scene_number is None or record.scene_number in scene_numbers
            for flag in record.flags
        )


def made_a_clip(motion: StationRecord) -> bool:
    """True when a Motion record holds a clip folder.

    When the motion tool makes nothing, the record holds the picture itself as its result
    (with a flag).
    """
    return motion.scene_number is not None and motion.result == clip_folder_name(
        motion.scene_number
    )
