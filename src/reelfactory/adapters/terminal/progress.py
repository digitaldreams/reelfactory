"""The terminal progress: one line on standard error, with this Mac's own time in front."""

import sys

from reelfactory.ports.clock import Clock


class TerminalProgress:
    """Is given the clock, so a test can set the time. Not a tool: nothing to check or release."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def say(self, line: str) -> None:
        """Write `HH:MM:SS  line` in the time zone of this computer, not UTC."""
        moment = self._clock.now().astimezone()
        print(f"{moment:%H:%M:%S}  {line}", file=sys.stderr)
