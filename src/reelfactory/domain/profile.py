"""The profile: everything one page decides, so the engine itself decides nothing creative.

A profile is its settings (from `settings.toml`) plus the prompt files and the studio guide.
Settings are strict: an unknown or misspelled setting is an error, like an unknown brief field.
"""

from enum import StrEnum
from typing import Self, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Fixed names inside a profile folder (README decision 30). A missing one is an error.
SETTINGS_FILE = "settings.toml"
PICTURE_STYLE_FILE = "prompts/picture-style.md"
PICTURE_CHECK_FILE = "prompts/picture-check.md"
REVIEW_FILE = "prompts/review.md"
GUIDE_FILE = "guide.md"
TEXT_FILES = (PICTURE_STYLE_FILE, PICTURE_CHECK_FILE, REVIEW_FILE, GUIDE_FILE)
PROFILE_FILES = (SETTINGS_FILE, *TEXT_FILES)

type OptionValue = str | int | float | bool | list[str | int | float | bool]


class ToolPort(StrEnum):
    """The ports whose adapter the profile chooses (README decision 29).

    Project files, job store and clock are fixed in the wiring, so they are not here.
    """

    IMAGE_GENERATOR = "image_generator"
    VISION_MODEL = "vision_model"
    TEXT_NORMALIZER = "text_normalizer"
    SPEECH_SYNTHESIZER = "speech_synthesizer"
    ALIGNER = "aligner"
    MOTION_GENERATOR = "motion_generator"
    RENDERER = "renderer"
    VIDEO_FINISHER = "video_finisher"
    NOTIFIER = "notifier"


def _is_plain_value(value: object) -> bool:
    """True for what `OptionValue` allows; keep the two in step."""
    if isinstance(value, list):
        items = cast("list[object]", value)
        return all(isinstance(item, str | int | float | bool) for item in items)
    return isinstance(value, str | int | float | bool)


class _Setting(BaseModel):
    """Base of every settings table: frozen, and no unknown key is accepted."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class VideoSettings(_Setting):
    """The size of the finished video in pixels."""

    width: int = Field(gt=0, strict=True)
    height: int = Field(gt=0, strict=True)


class FactsSettings(_Setting):
    """Whether this page needs a source for every fact (a fiction page says no)."""

    required: bool = Field(strict=True)


class WaitingSettings(_Setting):
    """How the manager waits and retries after a temporary error (B93)."""

    retries: int = Field(ge=0, strict=True)  # how many temporary errors it waits out
    extra_minutes: float = Field(ge=0, strict=True)  # added to the time a usage limit names
    default_minutes: float = Field(gt=0, strict=True)  # the wait when the error names no time
    give_up_after_hours: float = Field(gt=0, strict=True)  # the longest the run may be waiting


class CheckSettings(_Setting):
    """One named check: switched on or off, with optional limits and, for one check, words."""

    on: bool = Field(default=True, strict=True)
    min: float | None = Field(default=None, strict=True)
    max: float | None = Field(default=None, strict=True)
    words: list[str] = Field(default_factory=list, strict=True)


class AdapterSettings(_Setting):
    """Which adapter fills a tool port, and that adapter's own options."""

    use: str = Field(min_length=1)
    options: dict[str, OptionValue] = Field(default_factory=dict)

    @field_validator("options", mode="before")
    @classmethod
    def _options_are_plain_values(cls, options: object) -> object:
        """Say it in one plain line when an option is a table or anything else not allowed."""
        if not isinstance(options, dict):
            return options  # Pydantic reports that it is not a table
        table = cast("dict[str, object]", options)
        for key, value in table.items():
            if not _is_plain_value(value):
                raise ValueError(f"'{key}' must be text, a number, true/false or a list of them")
        return table


class ProfileSettings(_Setting):
    """Everything in `settings.toml`."""

    language: str = Field(min_length=1)
    video: VideoSettings
    facts: FactsSettings
    waiting: WaitingSettings
    checks: dict[str, CheckSettings] = Field(default_factory=dict)
    adapters: dict[ToolPort, AdapterSettings]

    @model_validator(mode="after")
    def _every_tool_port_has_an_adapter(self) -> Self:
        missing = [port.value for port in ToolPort if port not in self.adapters]
        if missing:
            raise ValueError(f"no adapter chosen for: {', '.join(missing)}")
        return self


class Profile(BaseModel):
    """A loaded profile. The theme folder is always `theme/` inside the profile folder."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    settings: ProfileSettings
    picture_style: str
    picture_check: str
    review: str
    guide: str
