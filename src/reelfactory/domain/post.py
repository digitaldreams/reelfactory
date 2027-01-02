"""The post text of one video: what goes with the reel when it is put on a platform.

All text is kept exactly as written, in any language. A part is None when its platform was not
asked for, so a Facebook-only export never depends on the YouTube part (B119).
"""

from enum import StrEnum
from typing import assert_never

from pydantic import BaseModel, ConfigDict, Field


class Destination(StrEnum):
    """A platform a reel is exported to."""

    FACEBOOK = "facebook"
    YOUTUBE = "youtube"

    @property
    def display_name(self) -> str:
        """The place's name as people write it, for a sentence on a page."""
        match self:
            case Destination.YOUTUBE:
                return "YouTube"
            case Destination.FACEBOOK:
                return "Facebook"
            case _:
                assert_never(self)


class YoutubeText(BaseModel):
    """The text YouTube needs: a title, a description and the tags."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    tags: tuple[str, ...] = Field(min_length=1)


class PostText(BaseModel):
    """Every part of a `post.toml` that the asked-for destinations need.

    `first_comment` is None when there is nothing to paste; `reminders` is empty when the
    "Before posting" list is absent or empty.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    facebook: str | None = None
    youtube: YoutubeText | None = None
    first_comment: str | None = None
    reminders: tuple[str, ...] = ()
