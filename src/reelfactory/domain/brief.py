"""The brief: the full script of one video, as the studio wrote it.

Values may be in any language and are kept exactly as written.
"""

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Fact(BaseModel):
    """One factual claim. Whether a source is required is a profile rule checked in validation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim: str = Field(min_length=1)
    source: str = ""
    sure: str = ""


class Transition(StrEnum):
    """How a scene joins the one before it. A hard cut unless the brief asks for a dissolve."""

    CUT = "cut"
    DISSOLVE = "dissolve"


class TimedItem(BaseModel):
    """A label or a sound effect, with an optional cue saying when it starts.

    The cue is a word the voice says (kept as written in the brief) or seconds into the scene.
    With no cue the item starts with the scene. Whether the cue word is in the scene's line is
    checked when the brief is read, because only the whole scene can say that.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str = Field(min_length=1)
    cue_word: str | None = Field(default=None, min_length=1)
    cue_seconds: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _at_most_one_cue(self) -> Self:
        if self.cue_word is not None and self.cue_seconds is not None:
            raise ValueError("a cue is either a word or seconds, not both")
        return self


class Scene(BaseModel):
    """One scene. It has a picture description or an image file, never both and never neither."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1)
    line: str = Field(min_length=1)
    mood: str | None = Field(default=None, min_length=1)
    picture: str | None = Field(default=None, min_length=1)
    image: str | None = Field(default=None, min_length=1)
    backup: str | None = Field(default=None, min_length=1)
    must_show: tuple[str, ...] = ()
    camera: str | None = Field(default=None, min_length=1)
    motion: str | None = Field(default=None, min_length=1)
    labels: tuple[TimedItem, ...] = ()
    sounds: tuple[TimedItem, ...] = ()
    transition: Transition = Transition.CUT

    @model_validator(mode="after")
    def _exactly_one_of_picture_or_image(self) -> Self:
        if (self.picture is None) == (self.image is None):
            raise ValueError("a scene needs exactly one of picture or image")
        return self


class Brief(BaseModel):
    """The whole brief: front matter, scenes in order, and facts.

    The file calls the first field `schema`; Pydantic already has a `schema` method, so the
    field is `schema_version`. It is written by its alias and read by either name, so a saved
    job loads back.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        serialize_by_alias=True,
        validate_by_name=True,
        validate_by_alias=True,
    )

    schema_version: int = Field(alias="schema", ge=1)
    id: str = Field(min_length=1)
    profile: str = Field(min_length=1)
    title: str = Field(min_length=1)
    style: str | None = Field(default=None, min_length=1)  # left out: the page's own style
    scenes: tuple[Scene, ...] = Field(min_length=1)
    facts: tuple[Fact, ...] = ()

    @model_validator(mode="after")
    def _scene_numbers_are_unique(self) -> Self:
        numbers = [scene.number for scene in self.scenes]
        if len(set(numbers)) != len(numbers):
            raise ValueError("scene numbers must be unique")
        return self
