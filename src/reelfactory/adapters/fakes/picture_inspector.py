"""A fake picture inspector: every picture is one dark colour, unless a test gives another."""

from pathlib import Path

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import ColourPicture, Dot

PAINTED: Dot = (90, 60, 40)  # a brown no page uses as its paper


class FakePictureInspector:
    """Answers for any picture file that exists, like the real inspector."""

    def __init__(self) -> None:
        self._colours: dict[Path, Dot] = {}
        self._tops: dict[Path, Dot] = {}

    def paint_flat(self, picture_path: Path, dot: Dot) -> None:
        """Report this one colour for the whole picture."""
        self._colours[picture_path] = dot

    def paint_top(self, picture_path: Path, dot: Dot) -> None:
        """Report this colour for the top tenth of the picture, as if one thing in it changed."""
        self._tops[picture_path] = dot

    def small_colours(self, picture_path: Path, width: int, height: int) -> ColourPicture:
        if not picture_path.is_file():
            raise UnknownError(f"the picture {picture_path.name} cannot be read: no such file")
        colour = self._colours.get(picture_path, PAINTED)
        top = self._tops.get(picture_path, colour)
        in_top = height // 10
        return ColourPicture(((top,) * width,) * in_top + ((colour,) * width,) * (height - in_top))
