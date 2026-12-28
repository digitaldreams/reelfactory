"""A fake channel: a set account, remembers what was sent, gives a made-up link."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reelfactory.domain.errors import ReelfactoryError, ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.post import PostText


@dataclass(frozen=True)
class SentVideo:
    """One call of `send`, kept so a test can look at it."""

    video: Path
    post: PostText
    at: datetime | None


class FakeChannel:
    """Not a tool. `account=None` means nobody is logged in; `send_fails_with` makes a send fail."""

    def __init__(self, account: Account | None = None) -> None:
        self.account = account
        self.sent: list[SentVideo] = []
        self.send_fails_with: ReelfactoryError | None = None
        self.thumbnails: list[tuple[str, Path]] = []
        self.thumbnail_fails_with: ReelfactoryError | None = None

    def who_is_logged_in(self) -> Account:
        if self.account is None:
            raise ToolNotReadyError(
                "nobody is logged in to the fake channel", "run `reel connect` first"
            )
        return self.account

    def send(self, video: Path, post: PostText, at: datetime | None) -> str:
        if at is not None and at.tzinfo is None:
            raise ValueError("the time to publish must be timezone-aware")
        if self.send_fails_with is not None:
            raise self.send_fails_with
        self.sent.append(SentVideo(video, post, at))
        return f"https://fake.example/video/{len(self.sent)}"

    def set_thumbnail(self, link: str, picture: Path) -> None:
        if self.thumbnail_fails_with is not None:
            raise self.thumbnail_fails_with
        self.thumbnails.append((link, picture))
