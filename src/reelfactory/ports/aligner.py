"""The aligner port: finds when each word of a spoken line is said."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.media import WordTiming
from reelfactory.ports.tool import Tool


class Aligner(Tool, Protocol):
    """Gives word timings, so on-screen text and cues can follow the voice."""

    def align(self, audio_path: Path, spoken_text: str) -> tuple[WordTiming, ...]:
        """Return one timing per spoken word, in order, in seconds from the start of the audio."""
        ...
