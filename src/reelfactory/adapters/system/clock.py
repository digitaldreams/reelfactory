"""The real clock: the time on this computer, and a real wait."""

import time
from datetime import UTC, datetime


class SystemClock:
    """Not a tool: it has no `check_ready` and no `release`."""

    def now(self) -> datetime:
        return datetime.now(UTC)

    def wait_until(self, moment: datetime) -> None:
        seconds_to_wait = (moment - self.now()).total_seconds()
        if seconds_to_wait > 0:
            time.sleep(seconds_to_wait)
