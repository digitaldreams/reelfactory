"""The reel's number on the thumbnail (README 154): which number a folder has, and what to draw.

A reel's number is the digits at the start of its folder's name, so `06-third-cup-blessing` is
reel `#6`. A name without one gets no number, and that is no fault.
"""

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from reelfactory.domain.timeline import TextStyle

# Plain digits only: Bangla digits at the start of a name are not a reel number.
_NUMBER_AT_START = re.compile(r"([0-9]+)-")


def reel_number_of(folder_name: str) -> int | None:
    """The number a video folder starts with, zeros dropped, or None when it has none.

    `0-...` is no number either: a reel is counted from 1.
    """
    found = _NUMBER_AT_START.match(folder_name)
    if found is None:
        return None
    number = int(found.group(1))
    return number if number > 0 else None


def number_text(number: int) -> str:
    """How a number reads on the picture: digits stay digits, like any text on screen."""
    return f"#{number}"


class NumberedThumbnail(BaseModel):
    """Everything needed to make the numbered thumbnail: draw `text` on `source`, write `output`.

    `style` is the page's label look, with the text size already the thumbnail number's.
    `from_right` and `from_top` are the space between the pill and the frame's edges, in pixels
    of the finished frame, which is `frame_width` by `frame_height`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: Path
    output: Path
    text: str = Field(min_length=1)
    style: TextStyle
    frame_width: int = Field(gt=0)
    frame_height: int = Field(gt=0)
    from_right: int = Field(ge=0)
    from_top: int = Field(ge=0)
