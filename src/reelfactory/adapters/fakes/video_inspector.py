"""A fake video inspector: it reports the frames and facts a test gives it, with no video read."""

from array import array
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts

# The two shades the default frames swap between, so no frame looks like the one before it.
BUSY_SHADES = (100, 200)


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
        busy = tuple(GreyFrame.flat(shade, width, height) for shade in BUSY_SHADES)
        return tuple(busy[number % len(busy)] for number in range(round(self.seconds * fps)))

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
