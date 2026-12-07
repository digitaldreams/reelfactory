"""The brief: the full script of one video, as the studio wrote it.

Values may be in any language and are kept exactly as written.
"""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Fact(BaseModel):
    """One factual claim. Whether a source is required is a profile rule checked in validation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim: str = Field(min_length=1)
    source: str = ""
    sure: str = ""


class Scene(BaseModel):
    """One scene. It has a picture description or an image file, never both and never neither."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1)
    line: str = Field(min_length=1)
    mood: str | None = None
    picture: str | None = None
    image: str | None = None
    backup: str | None = None
    must_show: tuple[str, ...] = ()
    camera: str | None = None
    motion: str | None = None
    text: str | None = None
    sound: str | None = None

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
    scenes: tuple[Scene, ...] = Field(min_length=1)
    facts: tuple[Fact, ...] = ()

    @model_validator(mode="after")
    def _scene_numbers_are_unique(self) -> Self:
        numbers = [scene.number for scene in self.scenes]
        if len(set(numbers)) != len(numbers):
            raise ValueError("scene numbers must be unique")
        return self
