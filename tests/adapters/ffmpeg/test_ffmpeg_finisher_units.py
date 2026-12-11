"""The ffmpeg finisher's parts that need no ffmpeg: parsing, sums, readiness and wiring."""

import shutil
from collections.abc import Callable
from fractions import Fraction

import pytest
from finish_parts import targets_of
from sample_project import SAMPLE_PROFILE, all_fake_settings

from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher
from reelfactory.adapters.ffmpeg.loudness import Loudness, parse_loudnorm_report
from reelfactory.adapters.ffmpeg.probe import PictureFacts
from reelfactory.adapters.ffmpeg.sound import (
    SoundSetting,
    corrected_setting,
    first_setting,
    sound_filter,
)
from reelfactory.adapters.ffmpeg.video_finisher import (
    loudness_misses,
    needs_correction,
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


def loudness_of(lufs: float, peak: float) -> Loudness:
    return Loudness(integrated_lufs=lufs, true_peak_dbtp=peak)


def test_b56_the_first_setting_lifts_the_mix_to_the_target_and_keeps_aac_headroom() -> None:
    setting = first_setting(loudness_of(-20.4, -3.1), targets_of())

    # Target -14 LUFS; the target peak is -1.5, and 0.5 dB stays free for the AAC encoder.
    assert setting.gain_db == pytest.approx(6.4)
    assert setting.ceiling_dbtp == pytest.approx(-2.0)


def test_b56_the_filter_is_a_gain_then_a_limiter_at_the_ceiling() -> None:
    filter_text = sound_filter(SoundSetting(gain_db=6.4, ceiling_dbtp=-3.0))

    assert filter_text.startswith("volume=6.40dB,alimiter=limit=0.7079:")
    assert filter_text.endswith(":level=0")


def test_b56_the_limiter_limit_stays_inside_what_ffmpeg_accepts() -> None:
    assert "limit=1.0000" in sound_filter(SoundSetting(gain_db=0, ceiling_dbtp=2.0))
    assert "limit=0.0625" in sound_filter(SoundSetting(gain_db=0, ceiling_dbtp=-60.0))


def test_b56_the_correction_adds_the_loudness_shortfall_to_the_gain() -> None:
    first = SoundSetting(gain_db=6.4, ceiling_dbtp=-3.0)

    corrected = corrected_setting(first, loudness_of(-15.6, -2.8), targets_of())

    assert corrected.gain_db == pytest.approx(8.0)
    # The peak sits 1.3 dB under its -1.5 target; the ceiling rises by 1.3 dB.
    assert corrected.ceiling_dbtp == pytest.approx(-1.7)


def test_b56_the_correction_never_lifts_the_ceiling_above_the_true_peak_target() -> None:
    first = SoundSetting(gain_db=6.4, ceiling_dbtp=-2.0)

    corrected = corrected_setting(first, loudness_of(-15.6, -8.0), targets_of())

    assert corrected.ceiling_dbtp == pytest.approx(-1.5)


def test_b56_the_correction_lowers_the_ceiling_by_the_true_peak_overshoot() -> None:
    first = SoundSetting(gain_db=6.4, ceiling_dbtp=-2.0)

    corrected = corrected_setting(first, loudness_of(-14.0, -0.6), targets_of())

    assert corrected.gain_db == pytest.approx(6.4)
    assert corrected.ceiling_dbtp == pytest.approx(-2.9)


def test_b56_the_sound_is_corrected_when_loudness_is_off_or_the_peak_is_over_the_aim() -> None:
    targets = targets_of()  # aim -1.5, limit -1.0, loudness -14 +-1

    assert not needs_correction(loudness_of(-14.4, -2.0), targets)
    assert needs_correction(loudness_of(-14.4, -1.2), targets)  # over the aim, not yet a miss
    assert needs_correction(loudness_of(-15.6, -2.0), targets)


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
    loudness = Loudness(-18.3, -0.2)
    picture = PictureFacts(width=1080, height=1920, fps=Fraction(25), seconds=3.0)
    wanted = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=0)

    assert size_misses(90_000_000, targets) == ["the file is 90.0 MB, over the 80 MB limit"]
    assert loudness_misses(loudness, targets) == [
        "the loudness is -18.3 LUFS, -4.3 LU from the target -14 LUFS",
        "the true peak is -0.2 dBTP, over the limit -1 dBTP",
    ]
    assert picture_misses(picture, wanted, 30) == ["the frame rate is 25, it should be 30"]


def test_b56_a_video_that_meets_every_target_has_no_misses() -> None:
    targets = targets_of()
    picture = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=3.0)

    assert size_misses(79_000_000, targets) == []
    assert loudness_misses(Loudness(-14.4, -1.45), targets) == []
    assert loudness_misses(Loudness(-14.4, -1.2), targets) == []  # over the aim, under the limit
    assert picture_misses(picture, picture, 30) == []


def test_b56_a_wrong_picture_size_is_named() -> None:
    picture = PictureFacts(width=540, height=960, fps=Fraction(30), seconds=3.0)
    wanted = PictureFacts(width=1080, height=1920, fps=Fraction(30), seconds=0)

    assert picture_misses(picture, wanted, 30) == [
        "the picture is 540x960, the frames are 1080x1920"
    ]
