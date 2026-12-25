"""The picture changer port: one thing in a picture changes, the rest stays (README 134)."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class PictureChanger(Tool, Protocol):
    """Makes the next held picture of a scene that changes in steps."""

    def change(self, picture_path: Path, request: str, output_path: Path) -> bool:
        """Write the picture at `picture_path` with the change `request` asks for.

        The new picture has the size of the old one, and everything the change does not touch is
        exactly the same, so a cut from one to the other shows only the change. The old picture
        is not touched. Asking again may give another try at the same change.

        Returns False when the tool gave nothing even after its own retries (README 32): the
        station flags it. A change that cannot be seen is not False: the station looks for that.
        """
        ...
