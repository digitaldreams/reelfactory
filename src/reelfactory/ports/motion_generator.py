"""The motion generator port: turns a still picture into a short moving clip."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class MotionGenerator(Tool, Protocol):
    """Makes a clip for scenes whose brief asks for motion."""

    def animate(self, picture_path: Path, motion_description: str, output_path: Path) -> None:
        """Write a clip of the picture moving as `motion_description` says to `output_path`."""
        ...
