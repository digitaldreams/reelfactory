"""The timeline: everything the renderer needs, worked out so the renderer decides nothing.

Every time is in seconds. A scene's labels and sounds start from the start of their scene.
All numbers come from the profile and the brief (README decision 50). There is no music
anywhere: a video has a voice and short sound effects only (B55).
"""

from itertools import pairwise
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.brief import Transition
from reelfactory.domain.media import WordTiming


class _TimelinePart(BaseModel):
    """Base of every timeline model: frozen, and no unknown field."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class CameraMove(_TimelinePart):
    """A slow zoom from one size to another over some seconds; after that the picture holds."""

    zoom_from: float = Field(gt=0, strict=True)
    zoom_to: float = Field(gt=0, strict=True)
    seconds: float = Field(gt=0, strict=True)


class Label(_TimelinePart):
    """A text on the screen: the second it appears, and how long it fades out at the end.

    A label shows until the end of its scene, and fades out over its last `fade_out_seconds`.
    """

    text: str = Field(min_length=1)
    start: float = Field(ge=0)
    fade_out_seconds: float = Field(ge=0)


class Sound(_TimelinePart):
    """A sound effect file, with the second it starts and its level (0 to 1)."""

    file_path: Path
    start: float = Field(ge=0)
    level: float = Field(ge=0, le=1)


class TimelineEntry(_TimelinePart):
    """One scene placed on the timeline, with the files the renderer needs and its word timings.

    Both locations are full paths: an entry is built for one render and never stored, while the
    job stores paths relative to the video folder. A cut has no dissolve length.

    A dissolve starts at this entry's start and blends from the previous entry's last frame over
    `dissolve_seconds`; entries never overlap, so the voice stays where `start` puts it.
    """

    scene_number: int = Field(ge=1)
    start: float = Field(ge=0)
    length: float = Field(gt=0)
    picture_path: Path
    voice_path: Path
    camera: CameraMove
    word_timings: tuple[WordTiming, ...] = ()
    comes_in: Transition = Transition.CUT
    dissolve_seconds: float = Field(default=0, ge=0)
    labels: tuple[Label, ...] = ()
    sounds: tuple[Sound, ...] = ()

    @property
    def end(self) -> float:
        return self.start + self.length

    @model_validator(mode="after")
    def _only_a_dissolve_has_a_length(self) -> Self:
        if (self.comes_in is Transition.DISSOLVE) != (self.dissolve_seconds > 0):
            raise ValueError("a dissolve has a length above zero, and a cut has none")
        return self


class Title(_TimelinePart):
    """The video's title, shown at the start for some seconds."""

    text: str = Field(min_length=1)
    seconds: float = Field(gt=0)


class EndCard(_TimelinePart):
    """The closing picture, shown after the last scene."""

    picture_path: Path
    start: float = Field(ge=0)
    seconds: float = Field(gt=0)


class Timeline(_TimelinePart):
    """The whole video: its size and rate, the title, the scenes in order and the end card.

    Entries may touch but never overlap.
    """

    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0)
    title: Title
    entries: tuple[TimelineEntry, ...] = Field(min_length=1)
    end_card: EndCard | None = None

    @model_validator(mode="after")
    def _entries_in_order_without_overlap(self) -> Self:
        for earlier, later in pairwise(self.entries):
            if later.start < earlier.end:
                raise ValueError("timeline entries must be in order and not overlap")
        return self
