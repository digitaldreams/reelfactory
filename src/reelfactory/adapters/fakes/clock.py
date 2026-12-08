"""A fake clock: waiting moves the time at once, so a test never really waits (B93)."""

from datetime import datetime


class FakeClock:
    """Not a tool: it has no `check_ready` and no `release`."""

    def __init__(self, start: datetime) -> None:
        if start.tzinfo is None:
            raise ValueError("the clock's start must be timezone-aware")
        self._now = start
        self.waits: list[datetime] = []

    def now(self) -> datetime:
        return self._now

    def wait_until(self, moment: datetime) -> None:
        self.waits.append(moment)
        self._now = max(self._now, moment)
