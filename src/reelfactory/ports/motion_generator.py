"""The motion generator port: turns a still picture into a short moving clip."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class MotionGenerator(Tool, Protocol):
    """Makes a clip for scenes whose brief asks for motion."""

    def animate(self, picture_path: Path, motion_description: str, output_folder: Path) -> bool:
        """Write the clip of the picture moving as `motion_description` says; say if it was made.

        A clip is a folder of numbered JPG frames (`0000.jpg`, `0001.jpg`, ...) at the video's
        size, written into `output_folder`. Frame 0 is the still picture itself, so the scene
        opens on the painting. The tool knows the size from its own options.

        The folder holds only the new clip: the adapter removes the old frames first, so a
        shorter remake leaves none of the earlier clip behind.

        Returns False when it made nothing (a weak result, README 32): the scene then stays its
        still picture. A broken or busy tool raises an error instead.
        """
        ...
