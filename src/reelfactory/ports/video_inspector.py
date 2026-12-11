"""The video inspector port: looks at a finished video so the Check station can judge it."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts
from reelfactory.ports.tool import Tool


class VideoInspector(Tool, Protocol):
    """Reads a video file, so the Check station does not know the video tool (README 91).

    Every method raises UnknownError when the video file is missing or cannot be read.
    """

    def measure(self, video: Path) -> VideoFacts:
        """How long the video plays."""
        ...

    def grey_frames(self, video: Path, fps: int, width: int, height: int) -> tuple[GreyFrame, ...]:
        """The video as small grey frames, `fps` of them per second, each `width` by `height`.

        Frame `n` shows the video at `n / fps` seconds.
        """
        ...

    def sound_samples(self, video: Path, rate: int) -> SoundSamples:
        """The video's sound mixed to one channel, `rate` samples per second."""
        ...

    def save_frame(self, video: Path, at_seconds: float, picture_path: Path) -> None:
        """Write the frame shown at `at_seconds` to `picture_path` as a picture file."""
        ...
