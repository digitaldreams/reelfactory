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
