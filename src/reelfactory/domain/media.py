"""What the stations make: pictures and word timings. The timeline is in `timeline.py`."""

from enum import StrEnum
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


class FinishTargets(BaseModel):
    """What the platform asks of the finished video (README decision 63, B56).

    Written once here: the profile's `[finish]` table is this, and the finisher port receives it.
    The targets belong to the platform, not to the tool that reaches them.

    - `loudness_lufs`: the integrated loudness to reach, in LUFS; from -70 to -5, the span in
      which a video's sound can be told apart from silence and from full scale
    - `true_peak_dbtp`: the loudest the sound may peak, in dBTP; from -9 to 0, because above 0
      the sound clips and below -9 there is no room left to be heard
    - `true_peak_limit_dbtp`: the most the platform accepts, in dBTP, in the same range; never below
      the aim. The finisher aims at `true_peak_dbtp` and stops the run only above this (decision 69)
    - `max_megabytes`: the largest file allowed, in millions of bytes
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    loudness_lufs: float = Field(ge=-70, le=-5, strict=True)
    true_peak_dbtp: float = Field(ge=-9, le=0, strict=True)
    true_peak_limit_dbtp: float = Field(ge=-9, le=0, strict=True)
    max_megabytes: float = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def _limit_not_below_aim(self) -> Self:
        if self.true_peak_limit_dbtp < self.true_peak_dbtp:
            raise ValueError("the true peak limit cannot be below the true peak aim")
        return self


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


class Pause(BaseModel):
    """A quiet stretch in a voice take, in seconds from its start."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start: float = Field(ge=0)
    end: float

    @model_validator(mode="after")
    def _end_not_before_start(self) -> Self:
        if self.end < self.start:
            raise ValueError("a pause cannot end before it starts")
        return self

    @property
    def seconds(self) -> float:
        return self.end - self.start


class TakeSound(BaseModel):
    """What was heard in a voice take: how long it is, and its pauses in order (README 123)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_seconds: float = Field(gt=0)
    pauses: tuple[Pause, ...]
