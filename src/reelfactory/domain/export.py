"""What `reel export` knows about a send: who is logged in, what was sent, what will be sent.

All of it is plain data, so the check before an upload, the record of a send and the channel
port speak the same words.
"""

from pathlib import Path
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.post import Destination, PostText
from reelfactory.domain.thumbnail import NumberedThumbnail


class Account(BaseModel):
    """The channel or Page a login belongs to: its id (what the page's settings name) and name."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)


class Arrival(BaseModel):
    """Where a sent video arrived: the place's own id for it, and the link to look at it.

    The id is what later asks the place about the video (B129); the link is for people.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str = Field(min_length=1)
    link: str = Field(min_length=1)


class ExportRecord(BaseModel):
    """One line of `exports.json`: a video at a place, sent by us or found there (B122, B145).

    A sent record has `build` (the video's path inside its folder, for example
    `output/demo-2.mp4`, so a rebuilt video counts as a new build) and `sent_at`. A found
    record has only `found_at`, the moment a sync saw the video on the channel: nobody knows
    which build it is. A record is one kind or the other, never both. `scheduled_for` is None
    for a draft and for a found record. `video_id` is the place's own id for the video (B129).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    destination: Destination
    build: str | None = Field(default=None, min_length=1)
    sent_at: AwareDatetime | None = None
    found_at: AwareDatetime | None = None
    scheduled_for: AwareDatetime | None = None
    video_id: str = Field(min_length=1)
    link: str = Field(min_length=1)

    @model_validator(mode="after")
    def _is_sent_or_found(self) -> Self:
        is_sent = self.build is not None and self.sent_at is not None
        is_found = self.found_at is not None
        if is_found and (self.build is not None or self.sent_at is not None):
            raise ValueError("a record is either sent (build, sent_at) or found (found_at)")
        if is_found and self.scheduled_for is not None:
            raise ValueError("a found record has no scheduled_for")
        if not is_found and not is_sent:
            raise ValueError("a record needs build and sent_at, or found_at")
        return self

    @property
    def was_found(self) -> bool:
        """True when a sync found the video on the channel instead of us sending it."""
        return self.found_at is not None


class ExportPlan(BaseModel):
    """What the check allows to be sent: the file, its build, the text, the places and the time.

    `moment` is None for a draft. `folder` is the video's folder and `video` the full path of the
    build's file inside it. `thumbnail` is the full path of the picture that stands for the video,
    or None when no asked place takes one. When `numbered` is set, `thumbnail` is the file it
    will write, which does not exist until the picture is made, after every check has passed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    folder: Path
    video: Path
    build: str
    post: PostText
    destinations: tuple[Destination, ...] = Field(min_length=1)
    moment: AwareDatetime | None = None
    thumbnail: Path | None = None
    numbered: NumberedThumbnail | None = None

    def is_draft(self) -> bool:
        return self.moment is None
