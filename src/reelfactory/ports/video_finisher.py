"""The video finisher port: joins frames and audio into the final video file."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.media import FinishTargets
from reelfactory.ports.tool import Tool


class VideoFinisher(Tool, Protocol):
    """Makes the video file, so the render station does not know the video format tool."""

    def finish(
        self,
        frames_folder: Path,
        audio_path: Path,
        output_path: Path,
        fps: int,
        targets: FinishTargets,
    ) -> None:
        """Write the final video made from the frames and the audio to `output_path`.

        The frames are named by the project layout, the mix is a WAV file (decision 66), and the
        frames play at `fps`. The video must reach the platform's `targets`; when it cannot,
        the finisher raises an error naming what is off, so a video that misses them is never
        handed over silently (README decision 64).
        """
        ...
