"""The clock port: what time it is, and waiting until a time.

A fake clock lets a test check the manager's waiting (B93) without really waiting.
"""

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Tells the time and waits. Not a tool: one fixed adapter in the wiring."""

    def now(self) -> datetime:
        """Return the current time, timezone-aware."""
        ...

    def wait_until(self, moment: datetime) -> None:
        """Return when `moment` (timezone-aware) has come; return at once if it is already past."""
        ...
