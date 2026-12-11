"""Tests for the sound checks: clipping, click, and the voice starting at once (B54, B60).

The samples are made up at a rate of 1000 a second, so sample 1250 is at 1.25 s and each rule's
edge is a number a test can write down. 10 ms is then 10 samples and a 50 ms window is 50.
"""

import math
from array import array
from collections.abc import Callable

import pytest
from finding_pairs import pairs, second_named_in

from reelfactory.application.sound_checks import audio_click, audio_clipping, hook_voice
from reelfactory.application.video_checks import SceneSpan, VideoFinding, VideoSeen
from reelfactory.domain.inspection import SoundSamples, VideoFacts
from reelfactory.domain.profile import CheckSettings

RATE = 1000
ANY = CheckSettings()
TWO_SCENES = (SceneSpan(1, 0, 1, moving_until=0), SceneSpan(2, 1, 4, moving_until=1))


def seen_with(samples: list[float], scenes: tuple[SceneSpan, ...] = TWO_SCENES) -> VideoSeen:
    """A video with only this sound; "d" keeps every number exact (the real sound is "f")."""
    sound = SoundSamples(RATE, array("d", samples))
    return VideoSeen(VideoFacts(len(samples) / RATE), (), 30, scenes, sound=sound)


def quiet(count: int, level: float = 0.0) -> list[float]:
    return [level] * count


# --- clipping ----------------------------------------------------------------------------------


def test_b60_samples_at_full_scale_are_clipping_at_their_time_and_scene() -> None:
    samples = quiet(1500) + [1.0] * 3 + quiet(500)

    findings = audio_clipping(seen_with(samples), ANY)

    assert pairs(findings) == [(2, "audio clipping at 1.50 s (3 samples at full scale)")]


def test_b60_a_peak_at_the_negative_end_clips_too() -> None:
    assert len(audio_clipping(seen_with([*quiet(100), -1.0, *quiet(100)]), ANY)) == 1


def test_b60_a_level_of_exactly_999_thousandths_is_clipping_and_a_hair_less_is_not() -> None:
    assert len(audio_clipping(seen_with([*quiet(10), 0.999, *quiet(10)]), ANY)) == 1
    assert audio_clipping(seen_with([*quiet(10), 0.9989, *quiet(10)]), ANY) == []


def test_b60_a_loud_but_clean_sound_is_not_clipping() -> None:
    assert audio_clipping(seen_with(quiet(2000, 0.9)), ANY) == []


def test_b60_clipping_at_the_very_start_and_the_very_end_is_found() -> None:
    findings = audio_clipping(seen_with([1.0, *quiet(500), 1.0]), ANY)

    assert [text[:26] for _, text in pairs(findings)] == [
        "audio clipping at 0.00 s (",
        "audio clipping at 0.50 s (",
    ]


def test_b60_clipping_again_within_a_quarter_second_is_the_same_fault() -> None:
    """Starts 0.25 s apart are one fault; 0.251 s apart are two."""
    same = [*quiet(1000), 1.0, *quiet(249), 1.0, *quiet(100)]
    two = [*quiet(1000), 1.0, *quiet(250), 1.0, *quiet(100)]

    assert len(audio_clipping(seen_with(same), ANY)) == 1
    assert len(audio_clipping(seen_with(two), ANY)) == 2


def test_b60_a_long_clipped_stretch_is_one_fault_not_one_for_every_sample() -> None:
    findings = audio_clipping(seen_with(quiet(10) + [1.0] * 500), ANY)

    assert pairs(findings) == [(1, "audio clipping at 0.01 s (500 samples at full scale)")]


def test_b60_clipping_is_timed_where_the_stretch_starts_so_it_is_in_the_scene_it_starts_in() -> (
    None
):
    """Samples 998 and 999 are in scene 1; the stretch ends at 1.0 s, where scene 2 begins."""
    findings = audio_clipping(seen_with([*quiet(998), 1.0, 1.0, *quiet(500)]), ANY)

    assert pairs(findings) == [(1, "audio clipping at 1.00 s (2 samples at full scale)")]


# --- click -------------------------------------------------------------------------------------


def step_at(index: int, size: float, count: int = 3000) -> list[float]:
    """Silence that jumps by `size` at sample `index` and stays there: the sound clicks."""
    return quiet(index) + quiet(count - index, size)


def test_b60_a_sudden_step_in_the_sound_is_a_click_at_its_time_and_scene() -> None:
    findings = audio_click(seen_with(step_at(1500, 0.3)), ANY)

    assert pairs(findings) == [
        (2, "audio click at 1.50 s (a jump of 0.30, the jumps around it average 0.000)")
    ]


def test_b60_a_click_is_timed_where_the_sound_lands_on_its_new_value() -> None:
    """The step lands on sample 1000, which is 1.0 s, the first moment of scene 2."""
    findings = audio_click(seen_with(step_at(1000, 0.3)), ANY)

    assert [(scene, text[:19]) for scene, text in pairs(findings)] == [(2, "audio click at 1.00")]


def test_b60_a_clean_tone_has_no_click() -> None:
    tone = [0.3 * math.sin(2 * math.pi * 220 * n / 24000) for n in range(24000)]
    seen = VideoSeen(VideoFacts(1), (), 30, TWO_SCENES, sound=SoundSamples(24000, array("d", tone)))

    assert audio_click(seen, ANY) == []


def test_b60_a_jump_of_exactly_005_is_not_a_click_and_a_hair_more_is() -> None:
    assert audio_click(seen_with(step_at(1500, 0.05)), ANY) == []
    assert len(audio_click(seen_with(step_at(1500, 0.0501)), ANY)) == 1


def ramp_with_jump(size: float, steps: int = 400, at: int = 200) -> list[float]:
    """A smooth ramp (each sample 2**-9 above the last) with one jump of `size` at sample `at`.

    Powers of two keep the sums exact, so the ratio to the jumps around it is exactly known.
    """
    slope = 2**-9
    samples = [0.0]
    for index in range(steps):
        samples.append(samples[-1] + (size if index == at else slope))
    return samples


def test_b60_a_jump_of_exactly_40_times_the_jumps_around_it_is_not_a_click() -> None:
    assert audio_click(seen_with(ramp_with_jump(40 * 2**-9)), ANY) == []


def test_b60_a_jump_of_a_little_over_40_times_the_jumps_around_it_is_a_click() -> None:
    findings = audio_click(seen_with(ramp_with_jump(41 * 2**-9)), ANY)

    assert [scene for scene, _ in pairs(findings)] == [1]


def test_b60_two_jumps_within_10_ms_hide_each_other_but_11_ms_apart_they_do_not() -> None:
    """Each sees the other in its window: 0.3 over 20 neighbours is only 20 times."""
    close = quiet(1000) + quiet(1000, 0.3)
    close[1010:] = quiet(len(close) - 1010, 0.6)
    apart = quiet(1000) + quiet(1000, 0.3)
    apart[1011:] = quiet(len(apart) - 1011, 0.6)

    assert audio_click(seen_with(close), ANY) == []
    assert [text[:19] for _, text in pairs(audio_click(seen_with(apart), ANY))] == [
        "audio click at 1.00"
    ]


def test_b60_a_click_at_the_first_and_last_sample_is_found() -> None:
    first = audio_click(seen_with([0.0, 0.5, 0.5, 0.5]), ANY)
    last = audio_click(seen_with([0.0, 0.0, 0.0, 0.5]), ANY)

    assert [text[:19] for _, text in pairs(first)] == ["audio click at 0.00"]
    assert [text[:19] for _, text in pairs(last)] == ["audio click at 0.00"]


def test_b60_a_sound_of_one_or_no_sample_has_no_click_and_no_error() -> None:
    assert audio_click(seen_with([0.5]), ANY) == []
    assert audio_click(seen_with([0.0, 0.5]), ANY) != []
    assert audio_click(seen_with([]), ANY) == []


def test_b60_clicks_within_a_quarter_second_are_one_fault_but_after_it_are_two() -> None:
    def two_steps(gap: int) -> list[float]:
        return quiet(1000) + quiet(gap, 0.3) + quiet(1000, 0.6)

    assert len(audio_click(seen_with(two_steps(250)), ANY)) == 1
    assert len(audio_click(seen_with(two_steps(251)), ANY)) == 2


# --- voice at once -----------------------------------------------------------------------------

HOOK = CheckSettings(max=0.5)


def voice_from(sample: int, level: float = 0.1, count: int = 3000) -> list[float]:
    return quiet(sample) + quiet(count - sample, level)


def test_b54_a_voice_that_starts_within_half_a_second_is_fine() -> None:
    assert hook_voice(seen_with(voice_from(0)), HOOK) == []
    assert hook_voice(seen_with(voice_from(500)), HOOK) == []


def test_b54_a_voice_starting_after_half_a_second_is_late_at_its_time() -> None:
    findings = hook_voice(seen_with(voice_from(550)), HOOK)

    assert pairs(findings) == [(1, "the voice starts late, at 0.55 s, the most is 0.50 s")]


def test_b54_the_voice_is_timed_by_the_50_ms_window_it_first_is_loud_in() -> None:
    """Sample 549 is in the window that starts at 0.50 s; sample 550 is in the one at 0.55 s."""
    assert hook_voice(seen_with([*quiet(549), 0.5, *quiet(500)]), HOOK) == []
    assert len(hook_voice(seen_with([*quiet(550), 0.5, *quiet(500)]), HOOK)) == 1


def test_b54_loudness_is_the_root_mean_square_over_the_window() -> None:
    """One sample of 0.13 in 50 is 0.0184 (above 35 dB below full scale: 0.0178); 0.12 is not."""
    assert hook_voice(seen_with([0.13, *quiet(2999)]), HOOK) == []
    assert len(hook_voice(seen_with([0.12, *quiet(2999)]), HOOK)) == 1


def test_b54_35_db_below_full_scale_is_the_line_between_voice_and_hiss() -> None:
    assert len(hook_voice(seen_with(quiet(3000, 0.0177)), HOOK)) == 1
    assert hook_voice(seen_with(quiet(3000, 0.0179)), HOOK) == []


def test_b54_a_voice_in_the_last_window_of_the_first_two_seconds_is_late_but_heard() -> None:
    findings = hook_voice(seen_with(voice_from(1950)), HOOK)

    assert pairs(findings) == [(2, "the voice starts late, at 1.95 s, the most is 0.50 s")]


def test_b54_no_voice_in_the_first_two_seconds_is_told_in_those_words() -> None:
    findings = hook_voice(seen_with(voice_from(2000)), HOOK)

    assert pairs(findings) == [(1, "no voice in the first 2 s")]


def test_b54_a_voice_after_2_seconds_is_found_when_the_profile_allows_3() -> None:
    """The search reaches the profile's limit, so a voice at 2.5 s is heard and is in time."""
    assert hook_voice(seen_with(voice_from(2500, count=4000)), CheckSettings(max=3.0)) == []


def test_b54_no_voice_is_told_with_the_search_length_the_profile_made_longer() -> None:
    findings = hook_voice(seen_with(voice_from(3500, count=4000)), CheckSettings(max=3.0))

    assert pairs(findings) == [(1, "no voice in the first 3 s")]


def test_b54_a_video_with_no_sound_has_no_voice() -> None:
    assert pairs(hook_voice(seen_with([]), HOOK)) == [(1, "no voice in the first 2 s")]


def test_b54_a_late_voice_is_judged_by_the_profiles_limit() -> None:
    assert hook_voice(seen_with(voice_from(550)), CheckSettings(max=0.55)) == []
    assert hook_voice(seen_with(voice_from(550)), CheckSettings(max=0.54)) != []


def test_b54_the_voice_check_without_a_limit_says_nothing() -> None:
    assert hook_voice(seen_with(voice_from(1000)), ANY) == []


@pytest.mark.parametrize("check", [audio_clipping, audio_click, hook_voice])
def test_a_sound_check_run_without_the_sound_read_is_an_error(
    check: Callable[[VideoSeen, CheckSettings], list[VideoFinding]],
) -> None:
    seen = VideoSeen(VideoFacts(1), (), 30, TWO_SCENES)

    with pytest.raises(ValueError, match="sound was not read"):
        check(seen, HOOK)


@pytest.mark.parametrize(
    ("check", "samples", "settings"),
    [
        (audio_clipping, [*quiet(1500), 1.0, *quiet(100)], ANY),
        (audio_click, step_at(1500, 0.3), ANY),
        (hook_voice, voice_from(550), HOOK),
    ],
    ids=["audio_clipping", "audio_click", "hook_voice"],
)
def test_b61_the_second_a_finding_carries_is_the_second_its_message_names(
    check: Callable[[VideoSeen, CheckSettings], list[VideoFinding]],
    samples: list[float],
    settings: CheckSettings,
) -> None:
    (finding,) = check(seen_with(samples), settings)

    assert finding.at_seconds == pytest.approx(second_named_in(finding), abs=0.005)
