"""The motion generator port: films a short clip of a shot described in words."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class MotionGenerator(Tool, Protocol):
    """Makes a clip for scenes whose brief asks for motion."""

    def film(self, shot_description: str, output_folder: Path) -> bool:
        """Write the clip of the shot `shot_description` tells about; say if it was made.

        The description holds everything: what moves, what is in the picture, and the look.

        A clip is a folder of numbered JPG frames (`0000.jpg`, `0001.jpg`, ...) at the video's
        size and frame rate, written into `output_folder`. It is played forward, again and
        again, for as long as the scene lasts, so its last frame must lead into its first. The
        tool knows the size and the rate from its own options.

        The folder holds only the new clip: the adapter removes the old frames first, so a
        shorter remake leaves none of the earlier clip behind.

        Returns False when it made nothing (a weak result, README 32): the scene then stays its
        still picture. A broken or busy tool raises an error instead.
        """
        ...
