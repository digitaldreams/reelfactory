"""The ffmpeg finisher's parts that need no ffmpeg: parsing, sums, readiness and wiring."""

import shutil
from collections.abc import Callable
from fractions import Fraction

import pytest
from finish_parts import targets_of
from sample_project import SAMPLE_PROFILE, all_fake_settings

from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher
from reelfactory.adapters.ffmpeg.loudness import Loudness, correction_filter, parse_loudnorm_report
from reelfactory.adapters.ffmpeg.probe import PictureFacts
from reelfactory.adapters.ffmpeg.video_finisher import (
    loudness_misses,
    picture_misses,
    size_misses,
    video_bits_per_second,
)
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import ProfileWrongError, ToolNotReadyError, UnknownError
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE, Profile
from reelfactory.wiring.adapters import build_tools

# What ffmpeg writes around loudnorm's JSON block, kept as it really looks.
LOUDNORM_OUTPUT = """\
size=N/A time=00:00:03.00 bitrate=N/A speed= 280x
[Parsed_loudnorm_0 @ 0x600000a04000]
{
\t"input_i" : "-37.11",
\t"input_tp" : "-34.04",
\t"input_lra" : "0.00",
\t"input_thresh" : "-47.11",
\t"output_i" : "-26.07",
\t"output_tp" : "-23.00",
\t"output_lra" : "0.00",
\t"output_thresh" : "-36.07",
\t"normalization_type" : "dynamic",
\t"target_offset" : "12.07"
}
"""


def test_b56_the_loudnorm_report_is_read_from_the_noise_around_it() -> None:
    loudness = parse_loudnorm_report(LOUDNORM_OUTPUT)

    assert loudness.integrated_lufs == -37.11
    assert loudness.true_peak_dbtp == -34.04
    assert loudness.range_lu == 0.0
    assert loudness.threshold_lufs == -47.11
    assert loudness.offset_lu == 12.07


def test_b56_the_second_pass_uses_the_measurement_in_linear_mode() -> None:
    filter_text = correction_filter(parse_loudnorm_report(LOUDNORM_OUTPUT), targets_of())

    # The target peak is -1.5; the filter aims 1.5 dB lower for the AAC encoder (decision 66).
    assert filter_text.startswith("loudnorm=I=-14.0:TP=-3.0:")
    assert "measured_I=-37.11" in filter_text
    assert "measured_thresh=-47.11" in filter_text
    assert "offset=12.07" in filter_text
    assert filter_text.endswith("linear=true")


def test_a_silent_sound_has_no_loudness_to_measure() -> None:
    silent = LOUDNORM_OUTPUT.replace('"-37.11"', '"-inf"')

    with pytest.raises(UnknownError, match="no loudness to measure"):
        parse_loudnorm_report(silent)


@pytest.mark.parametrize("output", ["", "ffmpeg finished", '{ "input_i" : "loud" }'])
def test_output_without_a_readable_report_is_an_unknown_error(output: str) -> None:
    with pytest.raises(UnknownError, match="loudness report"):
        parse_loudnorm_report(output)


def test_b56_the_shrink_bitrate_fits_the_limit_with_a_margin_and_after_the_sound() -> None:
    # 10 MB over 100 s is 800 kbit/s; 95% of it is 760 kbit/s; the 128 kbit/s sound comes off.
    assert video_bits_per_second(10, 100, 128_000) == 632_000


def test_a_limit_too_small_for_a_picture_is_a_plain_error() -> None:
    with pytest.raises(UnknownError, match="cannot fit into 1 MB"):
        video_bits_per_second(1, 600, 128_000)


def test_the_finisher_is_not_ready_without_ffmpeg_and_says_how_to_fix_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "which", lambda program: None)

    with pytest.raises(ToolNotReadyError, match="ffmpeg is not installed") as raised:
        FfmpegVideoFinisher().check_ready()

    assert "brew install ffmpeg" in raised.value.fix_hint


def test_the_finisher_is_not_ready_without_ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        shutil, "which", lambda program: None if program == "ffprobe" else "/bin/" + program
    )

    with pytest.raises(ToolNotReadyError, match="ffprobe is not installed"):
        FfmpegVideoFinisher().check_ready()


def test_releasing_the_finisher_does_nothing() -> None:
    finisher = FfmpegVideoFinisher()
    # There is nothing to assert: the test checks that releasing, even twice, does not raise.
    finisher.release()
    finisher.release()


@pytest.mark.parametrize(
    "build",
    [
        lambda: FfmpegVideoFinisher(crf=52),
        lambda: FfmpegVideoFinisher(audio_bitrate="loud"),
        lambda: FfmpegVideoFinisher(timeout_seconds=0),
    ],
    ids=["crf", "audio_bitrate", "timeout_seconds"],
)
def test_a_wrong_option_value_is_refused(build: Callable[[], FfmpegVideoFinisher]) -> None:
    with pytest.raises(ValueError, match="option"):
        build()


def settings_with(finisher_lines: str) -> str:
    return all_fake_settings().replace(
        '[adapters.video_finisher]\nuse = "fake"', "[adapters.video_finisher]\n" + finisher_lines
    )


def profile_with(settings: str) -> Profile:
    texts = {path: (SAMPLE_PROFILE / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    return load_profile("sample", {**texts, SETTINGS_FILE: settings})


def test_the_wiring_picks_the_ffmpeg_finisher_with_its_options() -> None:
    settings = settings_with('use = "ffmpeg"\n[adapters.video_finisher.options]\ncrf = 18\n')

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.video_finisher, FfmpegVideoFinisher)


def test_an_unknown_ffmpeg_option_is_a_profile_error() -> None:
    settings = settings_with('use = "ffmpeg"\n[adapters.video_finisher.options]\npreset = "slow"\n')

    with pytest.raises(ProfileWrongError, match="no option 'preset'"):
        build_tools(profile_with(settings))


def test_a_bad_ffmpeg_option_value_is_a_profile_error() -> None:
    settings = settings_with('use = "ffmpeg"\n[adapters.video_finisher.options]\ncrf = 99\n')

    with pytest.raises(ProfileWrongError, match="crf"):
        build_tools(profile_with(settings))


def test_b56_a_missed_target_is_named_with_how_far_off_it_is() -> None:
    targets = targets_of()
    loudness = Loudness(-18.3, -0.2, 5.0, -30.0, 0.0)
    picture = PictureFacts(width=1080, height=1920, fps=Fraction(25), seconds=3.0)
    wanted = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=0)

    assert size_misses(90_000_000, targets) == ["the file is 90.0 MB, over the 80 MB limit"]
    assert loudness_misses(loudness, targets) == [
        "the loudness is -18.3 LUFS, -4.3 LU from the target -14 LUFS",
        "the true peak is -0.2 dBTP, over the limit -1.5 dBTP",
    ]
    assert picture_misses(picture, wanted, 30) == ["the frame rate is 25, it should be 30"]


def test_b56_a_video_that_meets_every_target_has_no_misses() -> None:
    targets = targets_of()
    picture = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=3.0)

    assert size_misses(79_000_000, targets) == []
    assert loudness_misses(Loudness(-14.4, -1.45, 5.0, -30.0, 0.0), targets) == []
    assert picture_misses(picture, picture, 30) == []


def test_b56_a_wrong_picture_size_is_named() -> None:
    picture = PictureFacts(width=540, height=960, fps=Fraction(30), seconds=3.0)
    wanted = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=0)

    assert picture_misses(picture, wanted, 30) == [
        "the picture is 540x960, the frames are 1080x1920"
    ]
