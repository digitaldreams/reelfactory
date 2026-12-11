"""Real ffmpeg runs: the finished video is measured by the test itself, not by the finisher.

B56: under the size limit, loudness -14 LUFS, true peak -1.5 dBTP. Run with `--real`.
"""

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from finish_parts import (
    sample_targets,
    targets_of,
    write_frames,
    write_loud_bursts,
    write_tone,
)

from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher
from reelfactory.domain.errors import UnknownError

pytestmark = pytest.mark.real

WIDTH, HEIGHT, FPS, SECONDS = 1080, 1920, 30, 4
BURST_SECONDS = 6
QUIET = 0.02  # a tone about 23 LU below -14 LUFS, so the second pass has real work to do
LOUDNESS_TOLERANCE_LU = 1.0
TRUE_PEAK_TOLERANCE_DB = 0.1  # the platform check's allowance for the AAC encoder


@dataclass(frozen=True)
class Measured:
    """What the test found in a finished video, with its own ffprobe and ffmpeg calls."""

    megabytes: float
    lufs: float
    true_peak: float
    width: int
    height: int
    frame_rate: str


def measure(video: Path) -> Measured:
    """Measure with ffprobe and ffmpeg's `ebur128` filter, a different path from the finisher's."""
    probe = subprocess.run(
        [
            *("ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "json"),
            *("-show_entries", "stream=width,height,r_frame_rate", str(video)),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    listened = subprocess.run(
        [
            *("ffmpeg", "-hide_banner", "-nostdin", "-i", str(video)),
            *("-af", "ebur128=peak=true", "-f", "null", "-"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = listened.stderr.rsplit("Summary:", 1)[1]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    assert lufs is not None
    assert peak is not None
    return Measured(
        megabytes=video.stat().st_size / 1_000_000,
        lufs=float(lufs.group(1)),
        true_peak=float(peak.group(1)),
        width=stream["width"],
        height=stream["height"],
        frame_rate=stream["r_frame_rate"],
    )


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path]:
    frames = tmp_path / "frames"
    write_frames(frames, FPS * SECONDS, WIDTH, HEIGHT)
    audio = tmp_path / "audio.wav"
    write_tone(audio, SECONDS, QUIET)
    return frames, audio


def test_b56_the_finished_sample_passes_the_platform_check(
    inputs: tuple[Path, Path], tmp_path: Path
) -> None:
    frames, audio = inputs
    output = tmp_path / "output" / "demo.mp4"

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, sample_targets())

    found = measure(output)
    wanted = sample_targets()
    assert found.megabytes <= wanted.max_megabytes, found
    assert abs(found.lufs - wanted.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found
    assert found.true_peak <= wanted.true_peak_dbtp + TRUE_PEAK_TOLERANCE_DB, found
    assert (found.width, found.height) == (WIDTH, HEIGHT)
    assert found.frame_rate == "30/1"
    assert list(output.parent.iterdir()) == [output]  # no work files left behind


def test_b56_loud_bursty_sound_still_ends_under_the_true_peak_target(tmp_path: Path) -> None:
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    write_frames(frames, FPS * BURST_SECONDS, 108, 192)
    write_loud_bursts(audio, BURST_SECONDS)  # the encoder will overshoot its peaks
    output = tmp_path / "output" / "bursts.mp4"

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, sample_targets())

    found = measure(output)
    wanted = sample_targets()
    assert found.true_peak <= wanted.true_peak_dbtp + TRUE_PEAK_TOLERANCE_DB, found
    assert abs(found.lufs - wanted.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found


def test_b56_a_file_over_the_limit_is_shrunk_once_and_ends_under_it(tmp_path: Path) -> None:
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    write_frames(frames, FPS * SECONDS, 270, 480, noisy=True)  # four seconds of grain
    write_tone(audio, SECONDS, QUIET)
    limit = 0.5  # megabytes: the grain at crf 20 is several times bigger, so the shrink must run
    big = tmp_path / "big.mp4"
    FfmpegVideoFinisher().finish(frames, audio, big, FPS, targets_of())
    assert measure(big).megabytes > limit
    output = tmp_path / "output" / "small.mp4"
    targets = targets_of(max_megabytes=limit)

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, targets)

    found = measure(output)
    assert found.megabytes <= limit, found
    assert abs(found.lufs - targets.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found
    assert found.true_peak <= targets.true_peak_dbtp + TRUE_PEAK_TOLERANCE_DB, found


def test_b56_a_limit_no_picture_can_fit_is_a_plain_error(
    inputs: tuple[Path, Path], tmp_path: Path
) -> None:
    frames, audio = inputs
    output = tmp_path / "output" / "tiny.mp4"

    with pytest.raises(UnknownError, match=r"cannot fit into 0\.01 MB"):
        FfmpegVideoFinisher().finish(frames, audio, output, FPS, targets_of(max_megabytes=0.01))

    assert list(output.parent.iterdir()) == []  # no video and no work files
