"""The take cutter port: hears the pauses in one long voice take and cuts pieces out of it."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.media import TakeSound
from reelfactory.ports.tool import Tool


class TakeCutter(Tool, Protocol):
    """Works on one supplied sound file, the take (README 123). It decides nothing about lines.

    The take is given when the adapter is built, so `check_ready` can say that it is missing
    before any other work is done.
    """

    def listen(self, quiet_level: float, shortest_pause_seconds: float) -> TakeSound:
        """How long the take is, and its pauses in order.

        A pause is a stretch quieter than `quiet_level` (0 to 1, full scale) for at least
        `shortest_pause_seconds`. Quiet at the very start or end counts too.
        Raises UnknownError when the file cannot be read as sound.
        """
        ...

    def cut(self, start: float, end: float, output_path: Path) -> None:
        """Write the take from `start` to `end` (seconds) as a 16-bit mono WAV file."""
        ...
