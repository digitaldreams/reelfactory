"""The picture inspector port: reads the colours of a painted picture, for plain code to judge."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.inspection import ColourPicture


class PictureInspector(Protocol):
    """Reads a picture file, so the Pictures station does not know the picture library (README 116).

    It is not a tool: it has no model to load and nothing to be ready for.
    """

    def small_colours(self, picture_path: Path, width: int, height: int) -> ColourPicture:
        """The picture resized to exactly `width` by `height` dots.

        Raises UnknownError when the file is missing or is not a picture.
        """
        ...
