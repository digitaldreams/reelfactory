"""The ffmpeg video inspector: reads a finished video for the Check station (README 91).

ffmpeg writes what it reads (small frames, sound) to a file in a temporary folder and this
module reads that file back, so the programs run through the same helpers as the finisher.
"""

import math
import tempfile
from array import array
from pathlib import Path

from reelfactory.adapters.ffmpeg.probe import probe_picture
from reelfactory.adapters.ffmpeg.programs import check_programs_installed, run_ffmpeg
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts

TIMEOUT_SECONDS = 600
FLOAT_BYTES = 4  # one 32-bit sample


class FfmpegVideoInspector:
    """Looks at a video with ffmpeg and ffprobe. It has no options: the wiring fixes it."""

    def check_ready(self) -> None:
        """Check ffmpeg and ffprobe are installed. Nothing is started (decision 48)."""
        check_programs_installed()

    def release(self) -> None:
        """Nothing stays loaded between runs, so there is nothing to let go of."""

    def measure(self, video: Path) -> VideoFacts:
        facts = probe_picture(video, TIMEOUT_SECONDS)
        return VideoFacts(seconds=facts.seconds)

    def grey_frames(self, video: Path, fps: int, width: int, height: int) -> tuple[GreyFrame, ...]:
        picture_filter = f"fps={fps},scale={width}:{height}:flags=area"
        raw = self._read_output(
            video, ["-an", "-vf", picture_filter, "-pix_fmt", "gray", "-f", "rawvideo"]
        )
        frame_bytes = width * height
        return tuple(
            GreyFrame(width, height, raw[start : start + frame_bytes])
            for start in range(0, len(raw) - frame_bytes + 1, frame_bytes)
        )

    def sound_samples(self, video: Path, rate: int) -> SoundSamples:
        # Every machine this runs on is little-endian, so ffmpeg's `f32le` is the array's own order.
        raw = self._read_output(video, ["-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le"])
        usable = len(raw) - len(raw) % FLOAT_BYTES
        samples = array("f")
        samples.frombytes(raw[:usable])
        return SoundSamples(rate, samples)

    def save_frame(self, video: Path, at_seconds: float, picture_path: Path) -> None:
        picture_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(
            [
                "-ss",
                _seek_time(at_seconds),
                "-i",
                str(video),
                "-frames:v",
                "1",
                str(picture_path),
            ],
            TIMEOUT_SECONDS,
        )
        if not picture_path.is_file():
            raise UnknownError(f"the video {video.name} has no frame at {at_seconds:.2f} seconds")

    def _read_output(self, video: Path, output_arguments: list[str]) -> bytes:
        """Run ffmpeg over the video, writing to a temporary file, and return that file's bytes."""
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "output.raw"
            run_ffmpeg(["-i", str(video), *output_arguments, str(output)], TIMEOUT_SECONDS)
            return output.read_bytes()


def _seek_time(at_seconds: float) -> str:
    """The `-ss` time for a frame: rounded down to the millisecond, never up.

    ffmpeg shows the first frame at or after the time it is given. A frame at 2.0667 s written
    as 2.067 would pass it and give the next frame, so the time goes down. The most that costs
    is a millisecond, far less than the gap between two frames.
    """
    milliseconds = math.floor(max(at_seconds, 0) * 1000)
    return f"{milliseconds // 1000}.{milliseconds % 1000:03d}"
