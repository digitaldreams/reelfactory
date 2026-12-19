"""The Pillow picture inspector: gives a painted picture's colours as plain numbers (README 116)."""

from itertools import batched
from pathlib import Path

from reelfactory.adapters.pillow.pictures import load_picture
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import ColourPicture


class PillowPictureInspector:
    """Reads a picture file with Pillow."""

    def small_colours(self, picture_path: Path, width: int, height: int) -> ColourPicture:
        try:
            small = load_picture(picture_path).resize((width, height))
        except OSError as error:  # a missing file, or one Pillow does not know as a picture
            raise UnknownError(
                f"the picture {picture_path.name} cannot be read: {error}"
            ) from error
        dots = batched(small.tobytes(), 3, strict=True)  # red, green, blue, over and over
        return ColourPicture(tuple(batched(dots, width, strict=True)))
