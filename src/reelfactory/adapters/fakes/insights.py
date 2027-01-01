"""A fake insights place: a set account, set readings, remembers what it was asked."""

from collections.abc import Mapping, Sequence

from reelfactory.domain.errors import ReelfactoryError, ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoReading, VideoState


class FakeInsights:
    """Not a tool. `account=None` means nobody is logged in; `read_fails_with` makes a read fail.

    A video not in `readings` is answered as deleted, as a place does for an id it does not know.
    """

    def __init__(
        self, account: Account | None = None, readings: dict[str, VideoReading] | None = None
    ) -> None:
        self.account = account
        self.readings: dict[str, VideoReading] = {} if readings is None else readings
        self.read_fails_with: ReelfactoryError | None = None
        self.asked: list[tuple[str, ...]] = []

    def who_is_logged_in(self) -> Account:
        if self.account is None:
            raise ToolNotReadyError(
                "nobody is logged in to the fake place", "run `reel connect` first"
            )
        return self.account

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        self.asked.append(tuple(video_ids))
        if self.read_fails_with is not None:
            raise self.read_fails_with
        gone = VideoReading(state=VideoState.DELETED)
        return {video_id: self.readings.get(video_id, gone) for video_id in video_ids}
