"""A fake video inspector: it reports the frames and facts a test gives it, with no video read."""

import math
from array import array
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts

# The default frames are striped, so no band is plain: one pixel in four is light and the rest
# black. The light shade sweeps to and fro between these shades, one a frame: a small, steady
# change, so the picture moves a little all the time, and the same amount in the first half
# second as in the next (the hook's pop-in rule compares the two). The sweep turns round only
# after 140 frames, well past the first second, and far enough over a few seconds to count as
# a new view.
LIGHTEST_SHADE, DARKEST_SHADE, SHADE_STEP = 200, 60, 1

# The default sound: a tone well above the voice threshold and well below full scale.
TONE_HERTZ, TONE_LEVEL = 220, 0.3


class FakeVideoInspector(FakeTool):
    """Answers for any video file that exists, like the real inspector.

    `seconds` is the length. Without `frames` it reports busy frames, one per `fps` per second,
    that swap between two shades: never black and never frozen, so a run of fakes is clean until
    a test plants a fault. With `frames` it reports exactly those. The sound is a steady, quiet
    tone from the first moment (a voice at once, no click, no clipping) unless a test gives `sound`.
    """

    def __init__(
        self,
        seconds: float = 10.0,
        frames: tuple[GreyFrame, ...] | None = None,
        sound: SoundSamples | None = None,
        not_ready: str | None = None,
    ) -> None:
        super().__init__(not_ready)
        self.seconds = seconds
        self.frames = frames
        self.sound = sound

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
        if self.sound is not None:
            return self.sound
        return _steady_tone(rate, self.seconds)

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
    pixels = (bytes([light, 0, 0, 0]) * (width * height))[: width * height]
    return GreyFrame(width, height, pixels)


def _steady_tone(rate: int, seconds: float) -> SoundSamples:
    count = round(seconds * rate)
    return SoundSamples(
        rate,
        array(
            "f", (TONE_LEVEL * math.sin(2 * math.pi * TONE_HERTZ * n / rate) for n in range(count))
        ),
    )
