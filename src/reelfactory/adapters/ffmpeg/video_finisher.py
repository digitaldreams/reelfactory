"""The ffmpeg finisher: makes the platform's video from the frames and the sound.

ffmpeg and ffprobe run as programs, so no video library is an engine dependency (decision 51).
The steps follow README decision 64, each one a small function below:

1. measure the loudness of the mix, a WAV file, and work out the sound setting (decision 68);
2. encode the frames and the sound in one run (H.264 and AAC);
3. measure the encoded file; when the loudness or the true peak is off, make the sound again
   from the mix with a corrected setting, copying the picture. The sound is never compressed
   twice in a row, because every AAC encode starts from the mix;
4. when the file is over the size limit, encode the picture again, once, at a bitrate that fits,
   and copy the sound as it is;
5. measure the result and raise a plain error for everything that misses a target.

The work is done in a hidden folder beside the output, which is removed at the end, so the
output folder holds the finished video and nothing else.

The profile's options (all optional):
- `crf`: the H.264 quality, 0 (best, biggest) to 51; 20 is a sharp picture for a phone screen.
- `audio_bitrate`: the AAC bitrate, written like `256k` (README 70).
- `timeout_seconds`: how long one ffmpeg run may take before it counts as stuck.
"""

import re
import tempfile
from pathlib import Path

from reelfactory.adapters.ffmpeg.loudness import Loudness, measure_loudness
from reelfactory.adapters.ffmpeg.probe import PictureFacts, probe_picture
from reelfactory.adapters.ffmpeg.programs import check_programs_installed, run_ffmpeg
from reelfactory.adapters.ffmpeg.sound import (
    SoundSetting,
    corrected_setting,
    first_setting,
    sound_filter,
)
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.media import FinishTargets
from reelfactory.domain.project_layout import FRAME_FILE_PATTERN, FRAME_FILES_GLOB

SOUND_RATE = 48000  # the rate every platform takes; the mix may come at another

BYTES_PER_MEGABYTE = 1_000_000
# A bitrate is an average: the encoder lands a few percent either side, and the container adds a
# little of its own. Aiming at 95% of the limit keeps the shrunk file under it. The rate control
# buffer is half a second of picture: a longer one lets a short video overshoot by 15% or more.
SIZE_SAFETY = 0.95
# Below this the picture would be a smear, so a limit this tight is reported, not obeyed.
SMALLEST_VIDEO_BITS_PER_SECOND = 100_000

LOUDNESS_TOLERANCE_LU = 1.0  # the same swing the platform check allows around the target

_AUDIO_BITRATE = re.compile(r"^\d+k$")


def video_bits_per_second(max_megabytes: float, seconds: float, audio_bits_per_second: int) -> int:
    """The picture's bitrate that keeps the whole file inside the limit.

    The file is picture plus sound, so the sound's share is taken off first. Raises UnknownError
    when what is left is too little to make a watchable picture: the limit is then the problem.
    """
    if seconds <= 0:
        raise UnknownError("the video has no length, so no bitrate can fit it into the size limit")
    budget_bits = max_megabytes * BYTES_PER_MEGABYTE * 8 * SIZE_SAFETY
    left_for_picture = int(budget_bits / seconds) - audio_bits_per_second
    if left_for_picture < SMALLEST_VIDEO_BITS_PER_SECOND:
        raise UnknownError(
            f"{seconds:.1f} seconds of video cannot fit into {max_megabytes:g} MB "
            f"with a watchable picture: raise `max_megabytes` or make the video shorter"
        )
    return left_for_picture


class FfmpegVideoFinisher:
    """Finishes the video with ffmpeg, then proves the result meets the platform's targets."""

    def __init__(
        self,
        crf: int = 20,
        audio_bitrate: str = "256k",
        timeout_seconds: float = 900,
    ) -> None:
        if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
            raise ValueError("option 'crf' must be a whole number from 0 to 51")
        if not isinstance(audio_bitrate, str) or not _AUDIO_BITRATE.match(audio_bitrate):
            raise ValueError("option 'audio_bitrate' must be text like \"256k\"")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int | float):
            raise ValueError("option 'timeout_seconds' must be a number")
        if timeout_seconds <= 0:
            raise ValueError("option 'timeout_seconds' must be more than 0")
        self._crf = crf
        self._audio_bitrate = audio_bitrate
        self._timeout_seconds = timeout_seconds

    def check_ready(self) -> None:
        """Check ffmpeg and ffprobe are installed. Nothing is started (decision 48)."""
        check_programs_installed()

    def release(self) -> None:
        """Nothing stays loaded between runs, so there is nothing to let go of."""

    def finish(
        self,
        frames_folder: Path,
        audio_path: Path,
        output_path: Path,
        fps: int,
        targets: FinishTargets,
    ) -> None:
        """Write the finished video to `output_path`, or raise an error naming what is off."""
        first_frame = self._first_frame(frames_folder)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output_path.parent, prefix=".finishing-") as folder:
            work = Path(folder)
            video = self._encode_with_sound_check(frames_folder, audio_path, work, fps, targets)
            if video.stat().st_size > targets.max_megabytes * BYTES_PER_MEGABYTE:
                video = self._shrink(frames_folder, video, work / "small.mp4", fps, targets)
            misses = self._misses(video, first_frame, fps, targets)
            if misses:
                raise UnknownError(
                    "the finished video misses the platform's targets: " + "; ".join(misses)
                )
            video.replace(output_path)

    def _first_frame(self, frames_folder: Path) -> Path:
        frames = sorted(frames_folder.glob(FRAME_FILES_GLOB))
        if not frames:
            raise UnknownError(f"there are no frames in {frames_folder}")
        return frames[0]

    def _encode_with_sound_check(
        self, frames_folder: Path, mix: Path, work: Path, fps: int, targets: FinishTargets
    ) -> Path:
        """Steps 1 to 3: encode once, look at the sound, and make it again once if it is off."""
        setting = first_setting(measure_loudness(mix, targets, self._timeout_seconds), targets)
        video = self._encode(frames_folder, mix, work / "encoded.mp4", fps, setting)
        encoded = measure_loudness(video, targets, self._timeout_seconds)
        if not needs_correction(encoded, targets):
            return video
        setting = corrected_setting(setting, encoded, targets)
        return self._remake_sound(video, mix, work / "resounded.mp4", setting)

    def _encode(
        self, frames_folder: Path, mix: Path, output: Path, fps: int, setting: SoundSetting
    ) -> Path:
        """H.264 picture from the frames, AAC sound from the mix, in one run.

        `-shortest` ends the video with the shorter of the two; the renderer makes them
        equal, so this only trims the odd extra frame from rounding.
        """
        run_ffmpeg(
            [
                *self._frames_input(frames_folder, fps),
                "-i",
                str(mix),
                *self._picture_options(),
                "-af",
                sound_filter(setting),
                *self._sound_options(),
                "-shortest",
                "-movflags",
                "+faststart",
                str(output),
            ],
            self._timeout_seconds,
        )
        return output

    def _remake_sound(self, video: Path, mix: Path, output: Path, setting: SoundSetting) -> Path:
        """Step 3's correction: new AAC sound from the mix, the picture copied untouched."""
        run_ffmpeg(
            [
                "-i",
                str(video),
                "-i",
                str(mix),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-af",
                sound_filter(setting),
                *self._sound_options(),
                "-shortest",
                "-movflags",
                "+faststart",
                str(output),
            ],
            self._timeout_seconds,
        )
        return output

    def _shrink(
        self, frames_folder: Path, video: Path, output: Path, fps: int, targets: FinishTargets
    ) -> Path:
        """Step 4: encode the picture again from the frames at a bitrate that fits the limit.

        The sound is copied from the first video, so its loudness stays as set. Starting
        from the frames, not from the first video, avoids a second round of picture damage.
        """
        picture_bits = video_bits_per_second(
            targets.max_megabytes,
            probe_picture(video, self._timeout_seconds).seconds,
            _bits_per_second(self._audio_bitrate),
        )
        run_ffmpeg(
            [
                *self._frames_input(frames_folder, fps),
                "-i",
                str(video),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-b:v",
                str(picture_bits),
                "-maxrate",
                str(picture_bits),
                "-bufsize",
                str(picture_bits // 2),
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-shortest",
                "-movflags",
                "+faststart",
                str(output),
            ],
            self._timeout_seconds,
        )
        return output

    def _misses(
        self, video: Path, first_frame: Path, fps: int, targets: FinishTargets
    ) -> list[str]:
        """Step 5: what is off in the finished video, each as a plain sentence. Empty when fine."""
        picture = probe_picture(video, self._timeout_seconds)
        wanted_size = probe_picture(first_frame, self._timeout_seconds)
        loudness = measure_loudness(video, targets, self._timeout_seconds)
        size = video.stat().st_size
        return (
            size_misses(size, targets)
            + loudness_misses(loudness, targets)
            + picture_misses(picture, wanted_size, fps)
        )

    def _frames_input(self, frames_folder: Path, fps: int) -> list[str]:
        return ["-framerate", str(fps), "-i", str(frames_folder / FRAME_FILE_PATTERN)]

    def _picture_options(self) -> list[str]:
        return ["-c:v", "libx264", "-crf", str(self._crf), "-pix_fmt", "yuv420p"]

    def _sound_options(self) -> list[str]:
        return ["-c:a", "aac", "-b:a", self._audio_bitrate, "-ar", str(SOUND_RATE)]


def size_misses(size: int, targets: FinishTargets) -> list[str]:
    if size <= targets.max_megabytes * BYTES_PER_MEGABYTE:
        return []
    megabytes = size / BYTES_PER_MEGABYTE
    return [f"the file is {megabytes:.1f} MB, over the {targets.max_megabytes:g} MB limit"]


def loudness_misses(loudness: Loudness, targets: FinishTargets) -> list[str]:
    misses: list[str] = []
    off_by = loudness.integrated_lufs - targets.loudness_lufs
    if abs(off_by) > LOUDNESS_TOLERANCE_LU:
        misses.append(
            f"the loudness is {loudness.integrated_lufs:.1f} LUFS, {off_by:+.1f} LU from "
            f"the target {targets.loudness_lufs:g} LUFS"
        )
    if loudness.true_peak_dbtp > targets.true_peak_limit_dbtp:
        misses.append(
            f"the true peak is {loudness.true_peak_dbtp:.1f} dBTP, over the limit "
            f"{targets.true_peak_limit_dbtp:g} dBTP"
        )
    return misses


def needs_correction(loudness: Loudness, targets: FinishTargets) -> bool:
    """Whether the encoded sound is made again: the loudness is off, or the peak is over the aim.

    The peak is judged against the aim, not the limit, so it is pulled back toward the aim
    before the stop line is ever close.
    """
    loudness_off = abs(loudness.integrated_lufs - targets.loudness_lufs) > LOUDNESS_TOLERANCE_LU
    return loudness_off or loudness.true_peak_dbtp > targets.true_peak_dbtp


def picture_misses(picture: PictureFacts, wanted: PictureFacts, fps: int) -> list[str]:
    misses: list[str] = []
    if (picture.width, picture.height) != (wanted.width, wanted.height):
        misses.append(
            f"the picture is {picture.width}x{picture.height}, "
            f"the frames are {wanted.width}x{wanted.height}"
        )
    if picture.fps != fps:
        misses.append(f"the frame rate is {float(picture.fps):g}, it should be {fps}")
    return misses


def _bits_per_second(bitrate: str) -> int:
    """`256k` as 256000. The option is checked to be digits and `k`, so this cannot fail."""
    return int(bitrate.removesuffix("k")) * 1000
