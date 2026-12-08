"""The image generator port: paints one picture from a description."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class ImageGenerator(Tool, Protocol):
    """Makes pictures, so the pictures station never knows which tool paints them.

    The picture size is an option of the adapter, taken from the profile (B10); the station
    passes no numbers.
    """

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        """Paint one picture of `description` in the profile's `style_prompt` into `output_path`.

        Returns True when the file was written. Returns False when the tool gave nothing even
        after its own retries (README 32, B19): a weak result the station handles by skipping
        that option and flagging it, never an error.
        """
        ...
