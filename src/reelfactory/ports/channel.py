"""The channel port: one place a finished reel can be put, such as YouTube or Facebook.

It names the job, not the tool. Which account may be used and how a video is marked (category,
AI label, made for kids) is given to the adapter when the wiring builds it, so a call only says
what changes from video to video. It is not a `Tool`: a login that is missing is reported
by `who_is_logged_in`, which `reel export` asks before it sends anything.
"""

from datetime import datetime
from pathlib import Path
from typing import Protocol

from reelfactory.domain.export import Account, Arrival
from reelfactory.domain.post import PostText


class Channel(Protocol):
    """Tells who is logged in, sends one video as a draft or at a time, and gives it a picture."""

    def who_is_logged_in(self) -> Account:
        """Return the channel or Page the saved login belongs to.

        Raises ToolNotReadyError, with a fix hint naming `reel connect`, when there is no login
        or it has ended.
        """
        ...

    def send(self, video: Path, post: PostText, at: datetime | None) -> Arrival:
        """Upload `video` with its text, and return the video's id and the link to it.

        `at` is None for a draft, else a timezone-aware moment to publish. The adapter uses only
        its own part of `post`. There is no way to publish at once.
        """
        ...

    def set_thumbnail(self, video_id: str, picture: Path) -> None:
        """Make `picture` the thumbnail of the video that `send` gave `video_id` for.

        A call of its own, because a platform may take the picture only after it has processed
        the video: the caller writes down that the video arrived before it waits here. A place
        that takes no thumbnail from us does nothing.
        """
        ...
