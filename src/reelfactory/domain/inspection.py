"""What the video inspector reports about a finished video: plain values, no tool inside.

The Check station judges these in plain Python, so its rules are tested with made-up values
and need no video library (README decision 91).
"""

from array import array
from dataclasses import dataclass
from operator import sub
from pathlib import Path


@dataclass(frozen=True)
class VideoFacts:
    """How long the video plays, in seconds."""

    seconds: float


@dataclass(frozen=True)
class GreyFrame:
    """One small picture of the video in shades of grey, 0 (black) to 255 (white).

    `pixels` holds `width * height` bytes, row after row. It is small on purpose: the checks
    look for black and for change, not for detail.
    """

    width: int
    height: int
    pixels: bytes

    def __post_init__(self) -> None:
        if len(self.pixels) != self.width * self.height:
            raise ValueError("a grey frame needs exactly width times height pixels")

    @classmethod
    def flat(cls, level: int, width: int, height: int) -> GreyFrame:
        """A frame of one shade, for a fake inspector and for tests."""
        return cls(width, height, bytes([level]) * (width * height))

    def mean_level(self) -> float:
        """The average shade: near 0 for a black frame."""
        return sum(self.pixels) / len(self.pixels)

    def mean_difference(self, other: GreyFrame) -> float:
        """The average change in shade, per pixel, from this frame to `other` (same size)."""
        if len(other.pixels) != len(self.pixels):
            raise ValueError("frames of different sizes cannot be compared")
        # The loop runs in C (map and sum), not in Python: a minute of frames is millions of pixels.
        return sum(map(abs, map(sub, self.pixels, other.pixels, strict=True))) / len(self.pixels)


@dataclass(frozen=True)
class SoundSamples:
    """The video's sound as one channel of numbers from -1 to 1, `rate` of them per second."""

    rate: int
    samples: array[float]


@dataclass(frozen=True)
class ContactTile:
    """One small picture of the contact sheet and the caption written under it (README 93)."""

    picture_path: Path
    caption: str


type Dot = tuple[int, int, int]


@dataclass(frozen=True)
class ColourPicture:
    """One small picture in colour: its rows from the top, each a row of red, green, blue dots.

    It is small on purpose: the edge check looks for bare paper, not for detail (README 116).
    """

    rows: tuple[tuple[Dot, ...], ...]

    def __post_init__(self) -> None:
        if not self.rows or not self.rows[0] or len({len(row) for row in self.rows}) != 1:
            raise ValueError("a colour picture needs rows of dots, all of one length")

    @classmethod
    def flat(cls, dot: Dot, width: int, height: int) -> ColourPicture:
        """A picture of one colour, for a fake inspector and for tests."""
        return cls(((dot,) * width,) * height)
