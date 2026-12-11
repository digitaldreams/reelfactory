"""Real ffmpeg runs: the finished video is measured by the test itself, not by the finisher.

B56: under the size limit, loudness -14 LUFS, true peak under the limit. Run with `--real`.
"""

from dataclasses import replace
from pathlib import Path

import pytest
from finish_parts import (
    measure,
    sample_targets,
    targets_of,
    write_frames,
    write_loud_bursts,
    write_peaky_voice,
    write_smooth_bursts,
    write_tone,
)

from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher, sound, video_finisher
from reelfactory.adapters.ffmpeg.loudness import Loudness
from reelfactory.adapters.ffmpeg.sound import SoundSetting
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.media import FinishTargets

pytestmark = pytest.mark.real

WIDTH, HEIGHT, FPS, SECONDS = 1080, 1920, 30, 4
BURST_SECONDS = 6
QUIET = 0.02  # a tone about 23 LU below -14 LUFS, so the second pass has real work to do
LOUDNESS_TOLERANCE_LU = 1.0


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
    assert found.true_peak <= wanted.true_peak_limit_dbtp, found
    assert (found.width, found.height) == (WIDTH, HEIGHT)
    assert found.frame_rate == "30/1"
    assert list(output.parent.iterdir()) == [output]  # no work files left behind


def test_b56_loud_bursty_sound_still_ends_under_the_true_peak_limit(tmp_path: Path) -> None:
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    write_frames(frames, FPS * BURST_SECONDS, 108, 192)
    write_loud_bursts(audio, BURST_SECONDS)  # the encoder will overshoot its peaks
    output = tmp_path / "output" / "bursts.mp4"

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, sample_targets())

    found = measure(output)
    wanted = sample_targets()
    assert found.true_peak <= wanted.true_peak_limit_dbtp, found
    assert abs(found.lufs - wanted.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found


def test_b56_a_true_peak_over_the_aim_after_the_first_encode_is_corrected(tmp_path: Path) -> None:
    """Decision 68. The limiter holds sample peaks, so these sharp clicks end 1.9 dB over its
    ceiling in true peak. The one correction lowers the ceiling by that overshoot."""
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    write_frames(frames, FPS * BURST_SECONDS, 108, 192)
    write_peaky_voice(audio, BURST_SECONDS)
    output = tmp_path / "output" / "peaky.mp4"

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, sample_targets())

    found = measure(output)
    wanted = sample_targets()
    assert abs(found.lufs - wanted.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found
    assert found.true_peak <= wanted.true_peak_limit_dbtp, found


def test_b56_a_first_take_that_is_too_quiet_is_lifted_into_the_unused_peak_room(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Decision 68. Phonon's voice can miss the loudness first time with its peak under the aim.
    Here the first gain is made 3 dB short, on a smooth sound, so the ceiling must rise.
    This proves the ceiling rises when there is unused peak room; the loudness itself
    comes back through the gain."""
    real_first_setting = sound.first_setting
    ceilings: list[float] = []
    real_corrected_setting = sound.corrected_setting

    def three_db_short(mix: Loudness, targets: FinishTargets) -> SoundSetting:
        setting = real_first_setting(mix, targets)
        return replace(setting, gain_db=setting.gain_db - 3.0)

    def remember_ceilings(
        setting: SoundSetting, encoded: Loudness, targets: FinishTargets
    ) -> SoundSetting:
        corrected = real_corrected_setting(setting, encoded, targets)
        ceilings.extend([setting.ceiling_dbtp, corrected.ceiling_dbtp])
        return corrected

    monkeypatch.setattr(video_finisher, "first_setting", three_db_short)
    monkeypatch.setattr(video_finisher, "corrected_setting", remember_ceilings)
    frames, audio = tmp_path / "frames", tmp_path / "audio.wav"
    write_frames(frames, FPS * BURST_SECONDS, 108, 192)
    write_smooth_bursts(audio, BURST_SECONDS)
    output = tmp_path / "output" / "quiet-first.mp4"

    FfmpegVideoFinisher().finish(frames, audio, output, FPS, sample_targets())

    first_ceiling, corrected_ceiling = ceilings
    assert corrected_ceiling > first_ceiling, ceilings
    found = measure(output)
    wanted = sample_targets()
    assert abs(found.lufs - wanted.loudness_lufs) <= LOUDNESS_TOLERANCE_LU, found
    assert found.true_peak <= wanted.true_peak_limit_dbtp, found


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
    assert found.true_peak <= targets.true_peak_limit_dbtp, found


def test_b56_a_limit_no_picture_can_fit_is_a_plain_error(
    inputs: tuple[Path, Path], tmp_path: Path
) -> None:
    frames, audio = inputs
    output = tmp_path / "output" / "tiny.mp4"

    with pytest.raises(UnknownError, match=r"cannot fit into 0\.01 MB"):
        FfmpegVideoFinisher().finish(frames, audio, output, FPS, targets_of(max_megabytes=0.01))

    assert list(output.parent.iterdir()) == []  # no video and no work files
