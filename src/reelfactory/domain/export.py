"""What `reel export` knows about a send: who is logged in, what was sent, what will be sent.

All of it is plain data, so the check before an upload, the record of a send and the channel
port speak the same words.
"""

from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from reelfactory.domain.post import Destination, PostText


class Account(BaseModel):
    """The channel or Page a login belongs to: its id (what the page's settings name) and name."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)


class ExportRecord(BaseModel):
    """One line of `exports.json`: a build that arrived at a place.

    `scheduled_for` is None for a draft. `build` is the video's path inside its folder, for
    example `output/demo-2.mp4`, so a rebuilt video counts as a new build.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    destination: Destination
    build: str = Field(min_length=1)
    sent_at: AwareDatetime
    scheduled_for: AwareDatetime | None = None
    link: str = Field(min_length=1)


class ExportPlan(BaseModel):
    """What the check allows to be sent: the file, its build, the text, the places and the time.

    `moment` is None for a draft. `folder` is the video's folder and `video` the full path of the
    build's file inside it. `thumbnail` is the full path of the picture that stands for the video,
    or None when no asked place takes one.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    folder: Path
    video: Path
    build: str
    post: PostText
    destinations: tuple[Destination, ...] = Field(min_length=1)
    moment: AwareDatetime | None = None
    thumbnail: Path | None = None

    def is_draft(self) -> bool:
        return self.moment is None
