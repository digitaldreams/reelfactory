"""A fake picture inspector: every picture is one dark colour, unless a test gives another."""

from pathlib import Path

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import ColourPicture, Dot

PAINTED: Dot = (90, 60, 40)  # a brown no page uses as its paper


class FakePictureInspector:
    """Answers for any picture file that exists, like the real inspector."""

    def __init__(self) -> None:
        self._colours: dict[Path, Dot] = {}

    def paint_flat(self, picture_path: Path, dot: Dot) -> None:
        """Report this one colour for the whole picture."""
        self._colours[picture_path] = dot

    def small_colours(self, picture_path: Path, width: int, height: int) -> ColourPicture:
        if not picture_path.is_file():
            raise UnknownError(f"the picture {picture_path.name} cannot be read: no such file")
        return ColourPicture.flat(self._colours.get(picture_path, PAINTED), width, height)
