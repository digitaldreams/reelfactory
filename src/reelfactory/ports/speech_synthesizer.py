"""The speech synthesizer port: speaks a line."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class SpeechSynthesizer(Tool, Protocol):
    """Makes the voice audio of a line. It only receives text without digits."""

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        """Write the audio of `spoken_text` to `output_path`.

        `mood` is free text from the brief (B33). The adapter maps it to the nearest mood its
        voice has, or uses a neutral voice when `mood` is None.

        Returns True when the file was written. Returns False when the tool gave nothing even
        after its own retries (README 32, B94): a weak result the station handles by skipping
        that line and flagging it, never an error.
        """
        ...
