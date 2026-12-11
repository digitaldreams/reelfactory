"""A fake video inspector: it reports the frames and facts a test gives it, with no video read."""

from array import array
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts

# The default frames are striped, so no band is plain, and their light stripe sweeps to and fro
# between these shades, two a frame. That changes the picture a little every frame, never
# suddenly, and far enough over a few seconds to count as a new view.
LIGHTEST_SHADE, DARKEST_SHADE, SHADE_STEP = 160, 100, 2


class FakeVideoInspector(FakeTool):
    """Answers for any video file that exists, like the real inspector.

    `seconds` is the length. Without `frames` it reports busy frames, one per `fps` per second,
    that swap between two shades: never black and never frozen, so a run of fakes is clean until
    a test plants a fault. With `frames` it reports exactly those. The sound is silence.
    """

    def __init__(
        self,
        seconds: float = 10.0,
        frames: tuple[GreyFrame, ...] | None = None,
        not_ready: str | None = None,
    ) -> None:
        super().__init__(not_ready)
        self.seconds = seconds
        self.frames = frames

    def measure(self, video: Path) -> VideoFacts:
        self._start_work("measure", video)
        self._must_exist(video)
        return VideoFacts(seconds=self.seconds)

    def grey_frames(self, video: Path, fps: int, width: int, height: int) -> tuple[GreyFrame, ...]:
        self._start_work("grey_frames", video, fps, width, height)
        self._must_exist(video)
        if self.frames is not None:
            return self.frames
        return tuple(
            _moving_frame(number, width, height) for number in range(round(self.seconds * fps))
        )

    def sound_samples(self, video: Path, rate: int) -> SoundSamples:
        self._start_work("sound_samples", video, rate)
        self._must_exist(video)
        return SoundSamples(rate, array("f", [0.0]) * round(self.seconds * rate))

    def save_frame(self, video: Path, at_seconds: float, picture_path: Path) -> None:
        self._start_work("save_frame", video, at_seconds, picture_path)
        self._must_exist(video)
        picture_path.parent.mkdir(parents=True, exist_ok=True)
        picture_path.write_bytes(b"frame picture")

    @staticmethod
    def _must_exist(video: Path) -> None:
        if not video.is_file():
            raise UnknownError(f"the video {video.name} cannot be read: no such file")


def _moving_frame(number: int, width: int, height: int) -> GreyFrame:
    """Frame `number`: dark and light stripes, the light one sweeping between two shades."""
    steps = (LIGHTEST_SHADE - DARKEST_SHADE) // SHADE_STEP
    position = number % (2 * steps)
    position = min(position, 2 * steps - position)
    light = DARKEST_SHADE + position * SHADE_STEP
    pixels = (bytes([light, 0]) * (width * height))[: width * height]
    return GreyFrame(width, height, pixels)
