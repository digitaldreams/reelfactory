"""What the stations make: pictures, voice lines, word timings and the timeline."""

from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PictureOrigin(StrEnum):
    """Whether a picture was supplied as a file or generated from a description."""

    SUPPLIED = "supplied"
    GENERATED = "generated"


class Picture(BaseModel):
    """The chosen picture of a scene. Only a generated one has a description it came from."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scene_number: int = Field(ge=1)
    origin: PictureOrigin
    file_name: str = Field(min_length=1)
    description: str | None = None

    @model_validator(mode="after")
    def _description_only_when_generated(self) -> Self:
        if (self.origin is PictureOrigin.GENERATED) != (self.description is not None):
            raise ValueError("only a generated picture has a description")
        return self


class VoiceLine(BaseModel):
    """A line as written and as spoken (numbers as words). Mood is free text from the brief."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    written_text: str = Field(min_length=1)
    spoken_text: str = Field(min_length=1)
    mood: str | None = None


class WordTiming(BaseModel):
    """When one spoken word starts and ends, in seconds from the start of its audio."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    word: str = Field(min_length=1)
    start: float = Field(ge=0)
    end: float

    @model_validator(mode="after")
    def _end_not_before_start(self) -> Self:
        if self.end < self.start:
            raise ValueError("a word cannot end before it starts")
        return self


class TimelineEntry(BaseModel):
    """One scene placed on the timeline, with the files the renderer needs and its word timings.

    Both locations are full paths: an entry is built for one render and never stored, while the
    job stores paths relative to the video folder.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    scene_number: int = Field(ge=1)
    start: float = Field(ge=0)
    length: float = Field(gt=0)
    picture_path: Path
    voice_path: Path
    word_timings: tuple[WordTiming, ...] = ()

    @property
    def end(self) -> float:
        return self.start + self.length


class Timeline(BaseModel):
    """The scenes in order; entries may touch but never overlap."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entries: tuple[TimelineEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _entries_in_order_without_overlap(self) -> Self:
        for earlier, later in pairwise(self.entries):
            if later.start < earlier.end:
                raise ValueError("timeline entries must be in order and not overlap")
        return self
