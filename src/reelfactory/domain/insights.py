"""What `reel insights` knows about a sent video: its state, its numbers and what is kept.

A place that does not give a number leaves it `None`, never 0, because 0 would say that
nobody watched (B130).
"""

from datetime import date
from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from reelfactory.domain.post import Destination


class VideoState(StrEnum):
    """Where a sent video stands on its place."""

    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLIC = "public"
    DELETED = "deleted"


class VideoNumbers(BaseModel):
    """The numbers of one video at one place; each is None when the place does not give it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    views: int | None = Field(default=None, ge=0)
    average_watch_seconds: float | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    new_followers: int | None = Field(default=None, ge=0)


class VideoReading(BaseModel):
    """What a place answered for one video: its state, its numbers and when it went public.

    `published_at` is None for a video that is not public, or when the place does not say.
    It is not kept in `insights.json`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    state: VideoState
    numbers: VideoNumbers = VideoNumbers()
    published_at: AwareDatetime | None = None


class ListedVideo(BaseModel):
    """One video in a place's list (a playlist, a Page's reels): enough to match it to a reel.

    `text` is the YouTube title or the Facebook description; it is an empty string when the
    place gives none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str = Field(min_length=1)
    text: str
    link: str = Field(min_length=1)


class InsightEntry(BaseModel):
    """One entry of `insights.json`: one place, one video, one day (B131).

    `day` is this Mac's date and `read_at` the moment it was read, timezone-aware.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    place: Destination
    video_id: str = Field(min_length=1)
    day: date
    read_at: AwareDatetime
    state: VideoState
    numbers: VideoNumbers
