"""The brief: the full script of one video, as the studio wrote it.

Values may be in any language and are kept exactly as written.
"""

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.route import Place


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


class Stop(TimedItem):
    """A place on the picture that a traveller reaches when the voice says its cue (README 131).

    `text` is the stop's name, shown just below it. `x` and `y` are pixels of the finished frame,
    from its left and its top edge: the traveller stands on that point.
    """

    x: int = Field(ge=0)
    y: int = Field(ge=0)


class EffectKind(StrEnum):
    """What may happen inside a picture (README 132)."""

    LIGHT = "light"  # the picture is dark, then its lamps light it: one place for each lamp
    STEAM = "steam"  # steam rises: one place and a width
    RAIN = "rain"  # rain falls inside an area: its corners, in order
    ARRIVES = "arrives"  # a small picture file lands: one place and a width


class Effect(TimedItem):
    """One effect. `text` is what the brief says before the cue; the other fields are its parts.

    Without `places` it is only planned: nobody can know them before the picture is painted.
    """

    kind: EffectKind
    file: str | None = None
    places: tuple[Place, ...] = ()
    width: int | None = Field(default=None, gt=0)


class Scene(BaseModel):
    """One scene. It has a picture description or an image file, never both and never neither.

    A journey scene also has a `traveller`, a small see-through picture file, and the `stops` it
    travels between.

    A scene that changes in steps also has `changes` (README 134): each says what is different
    from the scene's first picture, and the word where the new picture appears.
    """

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
    traveller: str | None = Field(default=None, min_length=1)
    stops: tuple[Stop, ...] = ()
    effects: tuple[Effect, ...] = ()
    changes: tuple[TimedItem, ...] = ()
    transition: Transition = Transition.CUT

    @model_validator(mode="after")
    def _exactly_one_of_picture_or_image(self) -> Self:
        if (self.picture is None) == (self.image is None):
            raise ValueError("a scene needs exactly one of picture or image")
        return self

    @model_validator(mode="after")
    def _a_traveller_has_two_stops_or_more(self) -> Self:
        if self.traveller is not None and len(self.stops) < 2:
            raise ValueError("a traveller needs at least two stops")
        if self.traveller is None and self.stops:
            raise ValueError("a stop needs a traveller")
        return self

    @property
    def names_on_screen(self) -> tuple[str, ...]:
        """Every label the scene shows: its own labels, then the names of its stops."""
        return tuple(item.text for item in (*self.labels, *self.stops))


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
