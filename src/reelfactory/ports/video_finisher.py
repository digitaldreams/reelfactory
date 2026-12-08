"""The video finisher port: joins frames and audio into the final video file."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class VideoFinisher(Tool, Protocol):
    """Makes the video file, so the render station does not know the video format tool."""

    def finish(self, frames_folder: Path, audio_path: Path, output_path: Path) -> None:
        """Write the final video made from the frames and the audio to `output_path`."""
        ...
