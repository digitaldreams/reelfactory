"""Tests for the video checks that look for faults in the picture: jump, odd frame, empty frame,
held view (B60, B42, README 92).

Frames here are made up, so each fault sits at a time the test knows. The Check station tests
that need the timeline (where the cuts are) are in `test_check.py`.
"""

import pytest
from finding_pairs import pairs, second_named_in

from reelfactory.application.video_checks import (
    SceneSpan,
    VideoCheck,
    VideoSeen,
    empty_frame,
    held_view,
    hook_full_frame,
    hook_motion,
    hook_pop_in,
    jump,
    odd_frame,
)
from reelfactory.domain.inspection import GreyFrame, VideoFacts
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.timeline import ping_pong

FPS = 30
ANY = CheckSettings()


def frame_of(level: int) -> GreyFrame:
    return GreyFrame.flat(level, 4, 4)


def seen_of(levels: list[int], planned_changes: tuple[float, ...] = ()) -> VideoSeen:
    """One scene as long as the frames, one flat frame for each shade."""
    seconds = len(levels) / FPS
    scene = SceneSpan(1, 0, seconds, moving_until=seconds)
    frames = tuple(frame_of(level) for level in levels)
    return VideoSeen(VideoFacts(seconds), frames, FPS, (scene,), planned_changes)


def levels_of(changes: list[int]) -> list[int]:
    """Flat shades whose change from each frame to the next are exactly `changes`.

    A step goes up unless that would pass 255, then down, so any list of steps stays in range.
    """
    levels = [128]
    for change in changes:
        level = levels[-1]
        levels.append(level + change if level + change <= 255 else level - change)
    return levels


def changes_with(size: int, at: dict[int, int], count: int = 40) -> list[int]:
    """`count` changes of nothing, except `at` (change index -> size), and `size` at index 15."""
    return [{15: size, **at}.get(index, 0) for index in range(count)]


def half_moved(amount: int) -> tuple[GreyFrame, GreyFrame]:
    """Two 4 by 4 frames where half the pixels differ by `amount`: a mean change of amount / 2."""
    before = GreyFrame.flat(100, 4, 4)
    after = GreyFrame(4, 4, bytes([100 + amount]) * 8 + bytes([100]) * 8)
    return before, after


def seen_of_frames(frames: list[GreyFrame]) -> VideoSeen:
    seconds = len(frames) / FPS
    scene = SceneSpan(1, 0, seconds, moving_until=seconds)
    return VideoSeen(VideoFacts(seconds), tuple(frames), FPS, (scene,))


# --- jump --------------------------------------------------------------------------------------


def test_b60_a_sudden_change_in_a_still_picture_is_a_jump_at_its_time() -> None:
    seen = seen_of([100] * 30 + [200] * 30)

    findings = jump(seen, ANY)

    assert pairs(findings) == [(1, "one-frame jump at 1.00 s (100.0 against 0.0 around it)")]


def test_b60_a_picture_that_never_changes_has_no_jump() -> None:
    assert jump(seen_of([100] * 60), ANY) == []


def test_b60_a_change_of_two_shades_or_less_is_not_a_jump() -> None:
    assert jump(seen_of([100] * 30 + [102] * 30), ANY) == []


def test_b60_a_change_just_over_two_shades_is_a_jump() -> None:
    assert len(jump(seen_of([100] * 30 + [103] * 30), ANY)) == 1


def test_b60_a_change_as_big_as_the_changes_around_it_is_not_a_jump() -> None:
    """A busy picture changes a lot every frame: 100 against 100 around it is no jump."""
    busy = [100, 200] * 30

    assert jump(seen_of(busy), ANY) == []


def test_b60_a_change_must_be_four_times_the_changes_around_it() -> None:
    """The picture moves by 1 shade a frame, so 4 is not a jump but 5 is."""
    rising = list(range(100, 130))
    four_more = rising + list(range(133, 163))
    five_more = rising + list(range(134, 164))

    assert jump(seen_of(four_more), ANY) == []
    assert len(jump(seen_of(five_more), ANY)) == 1


def test_b60_a_planned_change_is_not_a_jump() -> None:
    seen = seen_of([100] * 30 + [200] * 30, planned_changes=(1.0,))

    assert jump(seen, ANY) == []


def test_b60_a_change_one_frame_from_the_planned_one_is_still_planned() -> None:
    before = seen_of([100] * 29 + [200] * 31, planned_changes=(1.0,))
    after = seen_of([100] * 31 + [200] * 29, planned_changes=(1.0,))

    assert jump(before, ANY) == []
    assert jump(after, ANY) == []


def test_b60_a_change_two_frames_from_the_planned_one_is_a_jump() -> None:
    before = seen_of([100] * 28 + [200] * 32, planned_changes=(1.0,))
    after = seen_of([100] * 32 + [200] * 28, planned_changes=(1.0,))

    assert len(jump(before, ANY)) == 1
    assert len(jump(after, ANY)) == 1


def test_b60_the_jump_is_named_by_the_scene_on_screen_then() -> None:
    frames = tuple(frame_of(100 if number < 45 else 200) for number in range(90))
    scenes = (SceneSpan(1, 0, 1, moving_until=0), SceneSpan(2, 1, 3, moving_until=1))
    seen = VideoSeen(VideoFacts(3), frames, FPS, scenes)

    assert [scene for scene, _ in pairs(jump(seen, ANY))] == [2]


def test_b42_a_clip_played_forward_then_backward_has_no_jump_and_no_odd_frame() -> None:
    """A 9 frame clip that moves one shade a frame, looped five times as the renderer does."""
    clip = [100 + step for step in range(9)]
    levels = [clip[ping_pong(number, len(clip))] for number in range(5 * 2 * (len(clip) - 1))]

    assert jump(seen_of(levels), ANY) == []
    assert odd_frame(seen_of(levels), ANY) == []


def test_b42_the_same_clip_looped_straight_round_jumps_where_it_starts_again() -> None:
    """Shows the check bites: without the ping-pong, the end of the clip leaps back to its start."""
    clip = [100 + step * 2 for step in range(9)]
    levels = [clip[number % len(clip)] for number in range(5 * len(clip))]

    findings = jump(seen_of(levels), ANY)

    assert [text.split(" (")[0] for _, text in pairs(findings)] == [
        f"one-frame jump at {len(clip) * loop / FPS:.2f} s" for loop in range(1, 5)
    ]


@pytest.mark.parametrize("distance", [-3, -2, -1, 1, 2, 3])
def test_b60_a_quarter_size_change_up_to_three_frames_away_hides_the_jump(distance: int) -> None:
    """Around it means three changes before and three after: a 25 next to a 100 is not 4 times."""
    changes = changes_with(100, {15 + distance: 25})

    assert jump(seen_of(levels_of(changes)), ANY) == []


@pytest.mark.parametrize("distance", [-4, 4])
def test_b60_the_same_change_four_frames_away_no_longer_hides_the_jump(distance: int) -> None:
    changes = changes_with(100, {15 + distance: 25})

    times = [text.split(" (")[0] for _, text in pairs(jump(seen_of(levels_of(changes)), ANY))]

    assert "one-frame jump at 0.53 s" in times  # change 15 shows the new picture at frame 16


@pytest.mark.parametrize(("index", "is_looked_at"), [(2, False), (3, True)])
def test_b60_the_first_changes_are_not_looked_at_but_the_edge_just_inside_is(
    index: int, is_looked_at: bool
) -> None:
    """Three changes are needed before it to know what is around it."""
    changes = [100 if number == index else 0 for number in range(40)]

    assert (jump(seen_of(levels_of(changes)), ANY) != []) is is_looked_at


@pytest.mark.parametrize(("from_end", "is_looked_at"), [(3, False), (4, True)])
def test_b60_the_last_changes_are_not_looked_at_but_the_edge_just_inside_is(
    from_end: int, is_looked_at: bool
) -> None:
    """Three changes are needed after it to know what is around it."""
    changes = [100 if number == 40 - from_end else 0 for number in range(40)]

    assert (jump(seen_of(levels_of(changes)), ANY) != []) is is_looked_at


def test_b60_half_the_pixels_moving_by_four_is_a_change_of_exactly_two_and_no_jump() -> None:
    assert jump(seen_of_frames([*half_moved(4)[:1] * 20, *half_moved(4)[1:] * 20]), ANY) == []


def test_b60_half_the_pixels_moving_by_five_is_a_change_of_two_and_a_half_and_a_jump() -> None:
    before, after = half_moved(5)

    assert len(jump(seen_of_frames([before] * 20 + [after] * 20), ANY)) == 1


def test_b60_a_planned_change_is_found_by_rounding_its_frame_not_cutting_it() -> None:
    """1.02 s at 30 a second is frame 30.6: frame 31, so frames 30 to 32 are planned, not 33."""
    seen = VideoSeen(VideoFacts(2), (), FPS, (), planned_changes=(1.02,))

    assert [seen.is_planned_change(number) for number in (29, 30, 32, 33)] == [
        False,
        True,
        True,
        False,
    ]


# --- odd frame ---------------------------------------------------------------------------------


def test_b60_one_different_frame_between_two_that_match_is_an_odd_frame() -> None:
    seen = seen_of([100] * 30 + [200] + [100] * 30)

    findings = odd_frame(seen, ANY)

    assert pairs(findings) == [(1, "one odd frame at 1.00 s (in 100.0, back 0.0)")]


def test_b60_a_change_that_stays_is_not_an_odd_frame() -> None:
    assert odd_frame(seen_of([100] * 30 + [200] * 30), ANY) == []


def test_b60_two_different_frames_in_a_row_are_not_an_odd_frame() -> None:
    assert odd_frame(seen_of([100] * 30 + [200, 200] + [100] * 30), ANY) == []


def test_b60_a_stray_frame_of_two_shades_or_less_is_not_odd() -> None:
    assert odd_frame(seen_of([100] * 30 + [102] + [100] * 30), ANY) == []


def test_b60_the_frame_after_must_match_to_within_a_third_of_the_change() -> None:
    """Change in 50, change out 40: matching to within 12 is odd (10), 13 is not."""
    odd = seen_of([100] * 10 + [150, 110] + [110] * 10)
    not_odd = seen_of([100] * 10 + [150, 113] + [113] * 10)

    assert len(odd_frame(odd, ANY)) == 1
    assert odd_frame(not_odd, ANY) == []


def test_b60_an_odd_frame_in_the_second_frame_of_the_video_is_found() -> None:
    seen = seen_of([100, 200, 100] + [100] * 10)

    assert pairs(odd_frame(seen, ANY)) == [(1, "one odd frame at 0.03 s (in 100.0, back 0.0)")]


def test_b60_an_odd_frame_in_the_second_last_frame_of_the_video_is_found() -> None:
    seen = seen_of([100] * 10 + [200, 100])

    assert len(odd_frame(seen, ANY)) == 1


def test_b60_half_the_pixels_moving_by_five_in_and_out_is_an_odd_frame_but_four_is_not() -> None:
    before, after = half_moved(5)
    small_before, small_after = half_moved(4)

    assert len(odd_frame(seen_of_frames([before] * 5 + [after] + [before] * 5), ANY)) == 1
    small = seen_of_frames([small_before] * 5 + [small_after] + [small_before] * 5)
    assert odd_frame(small, ANY) == []


def stray_frames(first: int, then: int, back: int) -> list[GreyFrame]:
    """Frames of 16 pixels where only the first differs: it is 100, then `first` more, then
    `then` more, then `back` more, so the changes are first/16, (first - then)/16, ..."""
    base = bytes([100]) * 15
    return [GreyFrame(4, 4, bytes([100 + shade]) + base) for shade in (first, then, back)]


def test_b60_a_change_of_exactly_two_going_out_is_not_odd_even_if_in_is_bigger() -> None:
    """In 2.5, out 2.0, back 0.5: the frames match to within 0.6, but out is not above 2."""
    stray = stray_frames(0, 40, 8)

    assert odd_frame(seen_of_frames([stray[0]] * 5 + stray[1:] + [stray[2]] * 5), ANY) == []


def test_b60_a_change_of_exactly_two_coming_in_is_not_odd_even_if_out_is_bigger() -> None:
    """In 2.0, out 2.5, back 0.5: the frames match to within 0.6, but in is not above 2."""
    stray = stray_frames(8, 40, 0)

    assert odd_frame(seen_of_frames([stray[0]] * 5 + stray[1:] + [stray[2]] * 5), ANY) == []


# --- empty frame -------------------------------------------------------------------------------

WIDE, TALL = 108, 192
BAND = TALL // 16


def striped_rows(rows: range, low: int = 0, high: int = 255) -> bytes:
    """Rows of alternating shades, one pixel wide: strong contrast in every cell they cross."""
    row = bytes([low, high] * (WIDE // 2))
    return b"".join(row if number in rows else bytes([128]) * WIDE for number in range(TALL))


def frame_with_bands(count: int) -> GreyFrame:
    """A frame whose top `count` of 16 bands have contrast and the rest are plain grey."""
    return GreyFrame(WIDE, TALL, striped_rows(range(count * BAND)))


def one_scene(frame: GreyFrame, count: int = FPS) -> VideoSeen:
    return VideoSeen(
        VideoFacts(1), (frame,) * count, FPS, (SceneSpan(1, 0, count / FPS, moving_until=0),)
    )


def test_b60_a_mostly_plain_frame_is_empty_and_the_share_is_told() -> None:
    findings = empty_frame(one_scene(frame_with_bands(4)), CheckSettings(max=0.65))

    assert pairs(findings) == [
        (1, "75% of the frame (top to bottom) is plain background at 0.50 s, the most is 65%")
    ]


def test_b60_a_frame_with_enough_in_it_is_not_empty() -> None:
    assert empty_frame(one_scene(frame_with_bands(6)), CheckSettings(max=0.65)) == []


def test_b60_the_share_at_the_limit_is_not_empty_but_a_band_more_is() -> None:
    """Ten bands plain is 62.5%; eleven are 68.75%."""
    at_limit = one_scene(frame_with_bands(6))
    one_more = one_scene(frame_with_bands(5))

    assert empty_frame(at_limit, CheckSettings(max=0.625)) == []
    assert len(empty_frame(one_more, CheckSettings(max=0.625))) == 1


def test_b60_a_band_with_a_faint_texture_is_plain() -> None:
    """Shades 125 and 131 vary by 3 (standard deviation), under the 8 that counts as something."""
    faint = GreyFrame(WIDE, TALL, striped_rows(range(TALL), low=125, high=131))

    assert len(empty_frame(one_scene(faint), CheckSettings(max=0.65))) == 1


def test_b60_a_band_with_a_texture_of_nine_shades_is_not_plain() -> None:
    clear = GreyFrame(WIDE, TALL, striped_rows(range(TALL), low=119, high=137))

    assert empty_frame(one_scene(clear), CheckSettings(max=0)) == []


def test_b60_five_bands_with_something_in_them_leave_69_percent_plain() -> None:
    findings = empty_frame(one_scene(frame_with_bands(5)), CheckSettings(max=0.5))

    assert [text[:3] for _, text in pairs(findings)] == ["69%"]


def test_b60_a_square_with_contrast_in_the_last_place_of_a_band_still_counts() -> None:
    """The frame is 9 squares wide: stripes only in the ninth make every band not plain."""
    last_square = bytes([128]) * (WIDE - BAND) + bytes([0, 255] * (BAND // 2))
    small_things = GreyFrame(WIDE, TALL, last_square * TALL)

    assert empty_frame(one_scene(small_things), CheckSettings(max=0)) == []


def test_b60_one_square_is_enough_to_make_a_band_not_plain() -> None:
    """In every band, only the first square (12 by 12) holds stripes: no band is plain."""
    stripes = bytes([0, 255] * (BAND // 2)) + bytes([128]) * (WIDE - BAND)
    small_things = GreyFrame(WIDE, TALL, stripes * TALL)

    assert empty_frame(one_scene(small_things), CheckSettings(max=0)) == []


def test_b60_an_empty_frame_is_looked_for_in_the_middle_of_each_scene() -> None:
    """Scene 2 shows from 1 s to 3 s, so its middle is 2 s: frame 60."""
    plain, full = frame_with_bands(0), frame_with_bands(16)
    scenes = (SceneSpan(1, 0, 1, moving_until=0), SceneSpan(2, 1, 3, moving_until=1))
    plain_in_the_middle = (full,) * 50 + (plain,) * 20 + (full,) * 20
    plain_only_at_the_start = (full,) * 30 + (plain,) * 20 + (full,) * 40

    middle = VideoSeen(VideoFacts(3), plain_in_the_middle, FPS, scenes)
    start = VideoSeen(VideoFacts(3), plain_only_at_the_start, FPS, scenes)

    assert [scene for scene, _ in pairs(empty_frame(middle, CheckSettings(max=0.65)))] == [2]
    assert empty_frame(start, CheckSettings(max=0.65)) == []


def test_b60_the_frames_after_the_last_scene_are_not_looked_at() -> None:
    """The end card follows the scenes and is allowed to be plain."""
    frames = (frame_with_bands(16),) * 30 + (frame_with_bands(0),) * 30
    seen = VideoSeen(VideoFacts(2), frames, FPS, (SceneSpan(1, 0, 1, moving_until=0),))

    assert empty_frame(seen, CheckSettings(max=0.65)) == []


def test_b60_a_scene_beyond_the_frames_is_skipped_not_an_error() -> None:
    seen = VideoSeen(
        VideoFacts(1), (frame_with_bands(0),), FPS, (SceneSpan(1, 5, 7, moving_until=5),)
    )

    assert empty_frame(seen, CheckSettings(max=0.65)) == []


def test_b60_a_scene_whose_middle_is_just_after_the_last_frame_is_skipped() -> None:
    """Scene 1 shows 0 to 2 s, so its middle is frame 30, and there are 30 frames (0 to 29)."""
    seen = VideoSeen(
        VideoFacts(1), (frame_with_bands(0),) * 30, FPS, (SceneSpan(1, 0, 2, moving_until=0),)
    )

    assert empty_frame(seen, CheckSettings(max=0.65)) == []


def test_b60_without_a_limit_the_empty_check_does_nothing() -> None:
    assert empty_frame(one_scene(frame_with_bands(0)), ANY) == []


# --- held view ---------------------------------------------------------------------------------


def test_b60_one_view_for_longer_than_the_limit_is_flagged_with_its_start() -> None:
    seen = seen_of([100] * 3 * FPS + [200] * 12 * FPS)

    findings = held_view(seen, CheckSettings(max=9))

    assert pairs(findings) == [(1, "one view held for 12.0 s from 3.00 s with no big change")]


def test_b60_a_view_of_exactly_the_limit_is_not_held_too_long() -> None:
    assert held_view(seen_of([100] * 9 * FPS), CheckSettings(max=9)) == []


def test_b60_a_view_a_little_over_the_limit_is_held_too_long() -> None:
    assert len(held_view(seen_of([100] * (9 * FPS + 6)), CheckSettings(max=9))) == 1


def test_b60_the_last_frame_is_part_of_the_view_that_ends_the_video() -> None:
    """9 s and one frame is a hair over 9 s; leave the last frame out and it is 9 s exactly."""
    assert len(held_view(seen_of([100] * (9 * FPS + 1)), CheckSettings(max=9))) == 1


def test_b60_a_change_of_fifteen_shades_starts_a_new_view_and_fourteen_does_not() -> None:
    split = seen_of([100] * 6 * FPS + [115] * 6 * FPS)
    one_view = seen_of([100] * 6 * FPS + [114] * 6 * FPS)

    assert held_view(split, CheckSettings(max=9)) == []
    assert len(held_view(one_view, CheckSettings(max=9))) == 1


def test_b60_a_slow_drift_is_measured_from_where_the_view_began() -> None:
    """The picture drifts 30 shades in 12 s, so far from its start after 6 s, though each frame
    is almost the same as the one before."""
    drift = [100 + number * 30 // (12 * FPS) for number in range(12 * FPS)]
    small_drift = [100 + number * 10 // (12 * FPS) for number in range(12 * FPS)]

    assert held_view(seen_of(drift), CheckSettings(max=9)) == []
    assert len(held_view(seen_of(small_drift), CheckSettings(max=9))) == 1


def test_b60_the_view_that_goes_on_to_the_last_frame_is_counted() -> None:
    assert len(held_view(seen_of([200] * 3 * FPS + [100] * 10 * FPS), CheckSettings(max=9))) == 1


def test_b60_no_frames_is_no_held_view() -> None:
    seen = VideoSeen(VideoFacts(0), (), FPS, ())

    assert pairs(held_view(seen, CheckSettings(max=9))) == []


def test_b60_the_held_view_names_the_scene_where_it_starts() -> None:
    frames = tuple(frame_of(100 if number < 2 * FPS else 200) for number in range(14 * FPS))
    scenes = (SceneSpan(1, 0, 2, moving_until=0), SceneSpan(2, 2, 14, moving_until=2))
    seen = VideoSeen(VideoFacts(14), frames, FPS, scenes)

    assert [scene for scene, _ in pairs(held_view(seen, CheckSettings(max=9)))] == [2]


@pytest.mark.parametrize("fps", [24, 30])
def test_b60_the_held_view_looks_at_the_rate_the_video_has(fps: int) -> None:
    frames = (frame_of(100),) * (10 * fps)
    seen = VideoSeen(VideoFacts(10), frames, fps, (SceneSpan(1, 0, 10, moving_until=0),))

    assert pairs(held_view(seen, CheckSettings(max=9))) == [
        (1, "one view held for 10.0 s from 0.00 s with no big change")
    ]


# --- exact edges of the picture rules (T4.2b review) ---------------------------------------------


def test_b60_a_return_of_exactly_30_percent_is_not_an_odd_frame_but_less_is() -> None:
    """In 13, out 10, back 3: back is 0.3 of the smaller of the two, so the frames do not match."""
    level = [100] * 5 + [113] + [103] * 5
    closer = [100] * 5 + [113] + [102] * 5

    assert odd_frame(seen_of(level), ANY) == []
    assert len(odd_frame(seen_of(closer), ANY)) == 1


def test_b60_shades_that_vary_by_exactly_8_are_plain_and_by_9_are_not() -> None:
    plain = GreyFrame(WIDE, TALL, striped_rows(range(TALL), low=120, high=136))

    varied = GreyFrame(WIDE, TALL, striped_rows(range(TALL), low=120, high=138))

    assert len(empty_frame(one_scene(plain), CheckSettings(max=0.65))) == 1
    assert empty_frame(one_scene(varied), CheckSettings(max=0.65)) == []


def test_b60_the_middle_of_a_scene_is_the_frame_cut_down_not_rounded() -> None:
    """A scene of 1.05 s has its middle at 15.75: frame 15 is full, frame 16 is plain."""
    frames = (frame_with_bands(16),) * 16 + (frame_with_bands(0),) * 15
    seen = VideoSeen(VideoFacts(1.05), frames, FPS, (SceneSpan(1, 0, 1.05, moving_until=0),))

    assert empty_frame(seen, CheckSettings(max=0.65)) == []


# --- hook: a full first frame, nothing popping in, motion in the first second -----------------


def seen_from_frames(frames: tuple[GreyFrame, ...]) -> VideoSeen:
    return VideoSeen(VideoFacts(len(frames) / FPS), frames, FPS, (SceneSpan(1, 0, 9, 9),))


def test_b54_a_first_frame_mostly_plain_is_flagged_with_its_share() -> None:
    seen = seen_from_frames((frame_with_bands(4),) * FPS)

    findings = hook_full_frame(seen, CheckSettings(max=0.5))

    assert pairs(findings) == [
        (1, "75% of the first frame (top to bottom) is plain background, the most is 50%")
    ]


def test_b54_a_first_frame_with_half_of_it_plain_is_full_enough_but_a_band_more_is_not() -> None:
    at_limit = seen_from_frames((frame_with_bands(8),) * FPS)
    one_more = seen_from_frames((frame_with_bands(7),) * FPS)

    assert hook_full_frame(at_limit, CheckSettings(max=0.5)) == []
    assert len(hook_full_frame(one_more, CheckSettings(max=0.5))) == 1


def test_b54_only_the_first_frame_counts_for_a_full_first_frame() -> None:
    seen = seen_from_frames((frame_with_bands(16), frame_with_bands(0)))

    assert hook_full_frame(seen, CheckSettings(max=0.5)) == []


def test_b54_the_hook_checks_say_nothing_without_frames_or_a_limit() -> None:
    empty = seen_from_frames(())
    full = seen_from_frames((frame_with_bands(0),) * FPS)

    assert hook_full_frame(empty, CheckSettings(max=0.5)) == []
    assert hook_full_frame(full, ANY) == []
    assert hook_pop_in(empty, CheckSettings(max=4)) == []
    assert hook_pop_in(full, ANY) == []
    assert hook_motion(empty, CheckSettings(min=0.08)) == []
    assert hook_motion(full, ANY) == []


def frames_at_half_seconds(first: int, second: int, third: int) -> tuple[GreyFrame, ...]:
    """Flat frames that are `first` at frame 0, `second` at frame 15 (half a second in) and
    `third` at frame 30; the frames between hold the shade before them."""
    shades = {0: first, 15: second, 30: third}
    levels: list[int] = []
    for number in range(45):
        levels.append(shades.get(number, levels[-1] if levels else first))
    return tuple(frame_of(level) for level in levels)


def test_b54_a_picture_that_changes_far_more_at_first_is_still_filling_in() -> None:
    """Change 20 in the first half second and 5 in the next: 15 more, over the 4 allowed."""
    seen = seen_from_frames(frames_at_half_seconds(100, 120, 125))

    findings = hook_pop_in(seen, CheckSettings(max=4))

    assert pairs(findings) == [
        (
            1,
            "the picture is still filling in: it changes by 20.0 in the first 0.5 s and 5.0 "
            "in the next, the most more is 4.0; have it complete on frame 0",
        )
    ]


def test_b54_a_camera_move_changes_the_picture_as_much_in_the_next_half_second() -> None:
    """Change 20 in both halves is a push in, not a picture filling in."""
    assert (
        hook_pop_in(seen_from_frames(frames_at_half_seconds(100, 120, 140)), CheckSettings(max=4))
        == []
    )


def test_b54_a_picture_that_changes_less_at_first_is_not_filling_in() -> None:
    assert (
        hook_pop_in(seen_from_frames(frames_at_half_seconds(100, 105, 140)), CheckSettings(max=4))
        == []
    )


def test_b54_4_more_in_the_first_half_second_is_allowed_and_5_more_is_not() -> None:
    allowed = seen_from_frames(frames_at_half_seconds(100, 109, 114))
    too_much = seen_from_frames(frames_at_half_seconds(100, 110, 115))

    assert hook_pop_in(allowed, CheckSettings(max=4)) == []
    assert len(hook_pop_in(too_much, CheckSettings(max=4))) == 1


def test_b54_the_difference_may_be_a_fraction_so_the_limit_is_not_rounded() -> None:
    """Half the pixels up by 8 and one more by 1 is 4.0625 on average; the next half is still."""
    moved = GreyFrame(4, 4, bytes([108]) * 8 + bytes([100]) * 7 + bytes([101]))
    frames = (frame_of(100),) * 15 + (moved,) * 30

    assert len(hook_pop_in(seen_from_frames(frames), CheckSettings(max=4))) == 1


def test_b54_only_the_frames_at_0_half_and_one_second_are_compared() -> None:
    """Every other frame is far from its neighbours, and none of that counts."""
    frames = tuple(frame_of(200 if number in (1, 14, 16, 29, 31) else 100) for number in range(45))

    assert hook_pop_in(seen_from_frames(frames), CheckSettings(max=4)) == []


def test_b54_a_video_shorter_than_a_second_has_no_pop_in_to_judge() -> None:
    assert (
        hook_pop_in(
            seen_from_frames(frames_at_half_seconds(0, 255, 255)[:30]), CheckSettings(max=4)
        )
        == []
    )
    assert (
        len(
            hook_pop_in(
                seen_from_frames(frames_at_half_seconds(0, 255, 255)[:31]), CheckSettings(max=4)
            )
        )
        == 1
    )


def changing_first_second(changes: int, at: int = 0) -> VideoSeen:
    """Flat frames where `changes` of the frame-to-frame changes (from index `at`) are 1 shade."""
    steps = [1 if at <= index < at + changes else 0 for index in range(60)]
    return seen_of(levels_of(steps))


def test_b54_a_still_first_second_is_flagged_with_its_change() -> None:
    findings = hook_motion(changing_first_second(0), CheckSettings(min=0.08))

    assert pairs(findings) == [
        (1, "almost nothing moves in the first second (change 0.00, the least is 0.08)")
    ]


def test_b54_the_change_over_the_first_second_must_average_at_least_the_minimum() -> None:
    """Three of the 30 changes in the first second are 1: an average of exactly 0.1."""
    assert hook_motion(changing_first_second(3), CheckSettings(min=0.1)) == []
    assert len(hook_motion(changing_first_second(2), CheckSettings(min=0.1))) == 1


def test_b54_the_change_in_the_30th_frame_pair_counts_and_the_31st_does_not() -> None:
    assert hook_motion(changing_first_second(1, at=29), CheckSettings(min=0.03)) == []
    assert len(hook_motion(changing_first_second(1, at=30), CheckSettings(min=0.03))) == 1


# --- the second a finding carries (B61) ----------------------------------------------------------


def odd_frame_seen() -> VideoSeen:
    return seen_of([100] * 30 + [200] + [100] * 30)


def empty_frame_seen() -> VideoSeen:
    return one_scene(frame_with_bands(4))


def held_view_seen() -> VideoSeen:
    return seen_of([100] * 3 * FPS + [200] * 12 * FPS)


@pytest.mark.parametrize(
    ("check", "seen", "settings"),
    [
        (jump, seen_of([100] * 30 + [200] * 30), ANY),
        (odd_frame, odd_frame_seen(), ANY),
        (empty_frame, empty_frame_seen(), CheckSettings(max=0.65)),
        (held_view, held_view_seen(), CheckSettings(max=9)),
    ],
    ids=["jump", "odd_frame", "empty_frame", "held_view"],
)
def test_b61_the_second_a_finding_carries_is_the_second_its_message_names(
    check: VideoCheck, seen: VideoSeen, settings: CheckSettings
) -> None:
    (finding,) = check(seen, settings)

    assert finding.at_seconds == pytest.approx(second_named_in(finding), abs=0.005)
