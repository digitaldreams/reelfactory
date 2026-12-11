"""What the Validate station reports besides errors: warnings, which never stop a run."""

from pydantic import BaseModel, ConfigDict, Field


class ValidationWarning(BaseModel):
    """One warning from a named check. `scene_number` is None when it is about the whole video.

    `at_seconds` is the second of the video it names, when it names one (a video check does).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    check: str = Field(min_length=1)
    scene_number: int | None = Field(default=None, ge=1)
    message: str = Field(min_length=1)
    at_seconds: float | None = Field(default=None, ge=0)
