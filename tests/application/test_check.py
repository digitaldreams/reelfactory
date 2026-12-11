"""Tests for the Check station and the video checks (B60, README 91, 92, 95).

A fake inspector hands the station made-up small frames, so each fault is put at a known time
and the test reads where the station says it is. The scene times come from the real timeline
builder, so a fault in scene 2 is found by scene 2's own start.
"""

from collections.abc import Callable

import pytest
from factory_line import FACTS, FRONT, FactoryLine, job_of, sample_profile

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.check import CheckStation
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.application.video_checks import SceneSpan, VideoSeen, black_seconds, frozen_seconds
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import GreyFrame, VideoFacts
from reelfactory.domain.job import Job, Station, WeakResultFlag
from reelfactory.domain.profile import CheckSettings, Profile
from reelfactory.domain.timeline import Timeline

SCENES = ("One.|A ship", "Two.|A sea", "Three.|A port")
FPS = 30
SIDE = 4  # a tiny frame is enough: the checks only look at shades
BUSY_LEVELS = (100, 200)  # frames that swap between these never look the same twice


def frame_of(level: int) -> GreyFrame:
    return GreyFrame.flat(level, SIDE, SIDE)


@pytest.fixture
def rendered(factory: FactoryLine) -> Job:
    return factory.render.run(factory.made_before_motion(job_of(*SCENES)))


def timeline_of_job(factory: FactoryLine, job: Job) -> Timeline:
    return TimelineBuilder(sample_profile(), factory.video_folder, factory.files).build(job)


def video_of(timeline: Timeline, level_at: Callable[[float], int | None]) -> tuple[GreyFrame, ...]:
    """One frame per 1/FPS second for the whole timeline.

    `level_at` gives a frame's shade; returning None means a busy frame.
    """
    count = round(timeline.entries[-1].end * FPS)
    frames: list[GreyFrame] = []
    for number in range(count):
        level = level_at(number / FPS)
        busy = BUSY_LEVELS[number % 2]
        frames.append(frame_of(busy if level is None else level))
    return tuple(frames)


def station_with(factory: FactoryLine, **checks: dict[str, float]) -> CheckStation:
    """A Check station whose profile has only these video checks, each with these limits."""
    profile = sample_profile()
    settings = profile.settings.model_copy(
        update={
            "checks": {
                name: CheckSettings.model_validate(limits) for name, limits in checks.items()
            }
        }
    )
    changed = Profile.model_validate(profile.model_dump() | {"settings": settings.model_dump()})
    return CheckStation(factory.inspector, changed, factory.video_folder, factory.files)


def flags_of(job: Job) -> tuple[WeakResultFlag, ...]:
    record = job.record_for(None, Station.CHECK)
    assert record is not None
    return record.flags


def test_b60_a_clean_video_is_not_flagged(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, lambda _: None)
    factory.inspector.seconds = 30
    station = station_with(
        factory, video_seconds={"max": 80}, black_seconds={"max": 0}, frozen_seconds={"max": 1}
    )

    checked = station.run(rendered)

    assert flags_of(checked) == ()
    assert checked.flags == ()


def test_b60_a_too_long_video_is_flagged_for_the_whole_video(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.inspector.seconds = 81.5
    station = station_with(factory, video_seconds={"max": 80})

    flags = flags_of(station.run(rendered))

    assert len(flags) == 1
    assert flags[0].scene_number is None
    assert flags[0].station is Station.CHECK
    assert flags[0].what == "the video is 81.5 s, the most is 80.0 s"


def test_b60_a_video_at_the_limit_is_not_too_long(factory: FactoryLine, rendered: Job) -> None:
    factory.inspector.seconds = 80
    station = station_with(factory, video_seconds={"max": 80})

    assert flags_of(station.run(rendered)) == ()


def test_b60_black_frames_are_flagged_at_their_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1].start
    black_from, black_to = second + 0.2, second + 0.6
    factory.inspector.frames = video_of(
        timeline, lambda t: 0 if black_from <= t < black_to - 0.001 else None
    )
    station = station_with(factory, black_seconds={"max": 0})

    flags = flags_of(station.run(rendered))

    assert len(flags) == 1
    assert flags[0].scene_number == 2
    assert flags[0].what == f"black frames from {black_from:.2f} s to {black_to:.2f} s"
    assert flags[0].reasons == ("check black_seconds",)


def test_b60_a_black_stretch_within_the_profiles_limit_is_not_flagged(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    start = timeline.entries[0].start + 1
    factory.inspector.frames = video_of(timeline, lambda t: 0 if start <= t < start + 0.1 else None)
    station = station_with(factory, black_seconds={"max": 0.2})

    assert flags_of(station.run(rendered)) == ()


def test_b60_a_dark_picture_is_not_black(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, lambda _: 20)
    station = station_with(factory, black_seconds={"max": 0})

    assert flags_of(station.run(rendered)) == ()


def test_b60_a_frozen_camera_move_is_flagged_in_its_scene_only(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    move_ends = second.start + min(second.camera.seconds, second.length)
    factory.inspector.frames = video_of(
        timeline, lambda t: 128 if second.start <= t < second.end else None
    )
    station = station_with(factory, frozen_seconds={"max": 0.5})

    flags = flags_of(station.run(rendered))

    assert len(flags) == 1
    assert flags[0].scene_number == 2
    assert flags[0].reasons == ("check frozen_seconds",)
    stalled = move_ends - second.start
    assert flags[0].what == (
        f"the picture is frozen from {second.start:.2f} s to {move_ends:.2f} s ({stalled:.1f} s)"
    )


def test_b60_two_frozen_scenes_in_a_row_are_judged_one_scene_at_a_time(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    first, second = timeline.entries[:2]
    longest_move = max(min(e.camera.seconds, e.length) for e in (first, second))
    factory.inspector.frames = video_of(timeline, lambda t: 128 if t < second.end else None)
    station = station_with(factory, frozen_seconds={"max": longest_move + 0.05})

    assert flags_of(station.run(rendered)) == ()


def moving_scene_seen(frames: tuple[GreyFrame, ...], moving_seconds: float) -> VideoSeen:
    """One scene as long as `frames`, whose picture should move for its first `moving_seconds`."""
    seconds = len(frames) / FPS
    scene = SceneSpan(1, 0, seconds, moving_until=moving_seconds)
    return VideoSeen(VideoFacts(seconds), frames, FPS, (scene,))


def busy(count: int) -> tuple[GreyFrame, ...]:
    return tuple(frame_of(BUSY_LEVELS[number % 2]) for number in range(count))


def same(count: int) -> tuple[GreyFrame, ...]:
    return (frame_of(128),) * count


def test_b60_a_still_scene_is_never_frozen_however_long() -> None:
    seen = moving_scene_seen(same(20 * FPS), moving_seconds=0)

    assert frozen_seconds(seen, CheckSettings(max=1)) == []


def test_b60_a_camera_move_that_stops_changing_is_flagged_at_its_time() -> None:
    frames = busy(1 * FPS) + same(2 * FPS) + busy(9 * FPS)
    seen = moving_scene_seen(frames, moving_seconds=3)

    findings = frozen_seconds(seen, CheckSettings(max=1))

    assert findings == [(1, "the picture is frozen from 1.00 s to 3.00 s (2.0 s)")]


def test_b60_a_playing_clip_that_stops_changing_is_flagged() -> None:
    frames = busy(FPS // 2) + same(3 * FPS) + busy(FPS)
    seen = moving_scene_seen(frames, moving_seconds=len(frames) / FPS)

    findings = frozen_seconds(seen, CheckSettings(max=1))

    assert findings == [(1, "the picture is frozen from 0.50 s to 3.50 s (3.0 s)")]


def test_b60_a_hold_after_the_camera_move_is_not_frozen() -> None:
    seen = moving_scene_seen(busy(3 * FPS) + same(9 * FPS), moving_seconds=3)

    assert frozen_seconds(seen, CheckSettings(max=1)) == []


def test_b60_a_stretch_of_exactly_the_limit_is_not_frozen_but_a_frame_more_is() -> None:
    at_limit = moving_scene_seen(same(FPS) + busy(FPS), moving_seconds=2)
    one_more = moving_scene_seen(same(FPS + 1) + busy(FPS), moving_seconds=2)

    assert frozen_seconds(at_limit, CheckSettings(max=1)) == []
    assert len(frozen_seconds(one_more, CheckSettings(max=1))) == 1


def test_b60_a_small_change_like_a_real_clips_is_not_frozen() -> None:
    """A Wan clip changes 0.18 or more from frame to frame; here 0.2 (20 of 100 pixels by 1)."""
    plain = GreyFrame(10, 10, bytes([100]) * 100)
    speckled = GreyFrame(10, 10, bytes([100]) * 80 + bytes([101]) * 20)
    frames = (plain, speckled) * (5 * FPS)
    seen = moving_scene_seen(frames, moving_seconds=len(frames) / FPS)

    assert frozen_seconds(seen, CheckSettings(max=1)) == []


def test_b60_a_fault_never_stops_the_build(factory: FactoryLine, rendered: Job) -> None:
    factory.inspector.seconds = 100
    station = station_with(factory, video_seconds={"max": 80})

    checked = station.run(rendered)

    assert [flag.station for flag in checked.flags] == [Station.CHECK]


def test_b60_a_check_the_profile_leaves_out_is_not_run(factory: FactoryLine, rendered: Job) -> None:
    factory.inspector.seconds = 100
    station = station_with(factory, video_seconds={"on": False, "max": 80})

    assert flags_of(station.run(rendered)) == ()


def test_decision_95_check_is_skipped_while_the_video_and_the_settings_are_the_same(
    factory: FactoryLine, rendered: Job
) -> None:
    station = station_with(factory, video_seconds={"max": 80})
    first = station.run(rendered)
    calls = len(factory.inspector.calls)

    assert station.run(first) == first
    assert len(factory.inspector.calls) == calls


def test_decision_95_a_changed_video_file_is_checked_again(
    factory: FactoryLine, rendered: Job
) -> None:
    station = station_with(factory, video_seconds={"max": 80})
    first = station.run(rendered)
    record = rendered.record_for(None, Station.RENDER)
    assert record is not None
    (factory.video_folder / record.result).write_bytes(b"a different video")
    factory.inspector.seconds = 90

    second = station.run(first)

    assert [flag.what for flag in flags_of(second)] == ["the video is 90.0 s, the most is 80.0 s"]


def test_decision_95_changed_check_settings_are_checked_again(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.inspector.seconds = 90
    first = station_with(factory, video_seconds={"max": 100}).run(rendered)
    assert flags_of(first) == ()

    second = station_with(factory, video_seconds={"max": 80}).run(first)

    assert len(flags_of(second)) == 1


def test_decision_95_a_video_rebuilt_after_a_hand_delete_is_checked_again(
    factory: FactoryLine,
) -> None:
    job = job_of(*SCENES)
    rendered_once = factory.render.run(factory.made_before_motion(job))
    station = station_with(factory, video_seconds={"max": 80})
    checked = station.run(rendered_once)
    record = rendered_once.record_for(None, Station.RENDER)
    assert record is not None
    (factory.video_folder / record.result).unlink()
    factory.inspector.seconds = 90

    rebuilt = factory.render.run(checked)
    second = station.run(rebuilt)

    assert len(flags_of(second)) == 1


def test_check_before_the_render_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="rendered"):
        factory.check.run(job_of(*SCENES))


def test_a_recorded_video_that_is_gone_is_an_unknown_error(
    factory: FactoryLine, rendered: Job
) -> None:
    record = rendered.record_for(None, Station.RENDER)
    assert record is not None
    (factory.video_folder / record.result).unlink()

    with pytest.raises(UnknownError, match="missing"):
        factory.check.run(rendered)


def test_check_uses_the_video_inspector(factory: FactoryLine) -> None:
    assert factory.check.tools_used == (factory.inspector,)


def test_b60_black_frames_to_the_end_and_after_the_last_scene_are_flagged_without_a_scene() -> None:
    frames = (frame_of(200),) * 5 + (frame_of(0),) * 5
    seen = VideoSeen(VideoFacts(1), frames, FPS, (SceneSpan(1, 0, 0.1, moving_until=0),))

    findings = black_seconds(seen, CheckSettings(max=0))

    assert findings == [(None, "black frames from 0.17 s to 0.33 s")]


LONG_LINE = " ".join(["word"] * 20) + "."  # 8 s spoken: longer than any camera move in the profile


def long_scene_job(*fields: str) -> Job:
    """One scene with a long line, so a camera move ends well before the scene does."""
    text = f"{FRONT}## Scene 1\n- Line: {LONG_LINE}\n- Picture: A ship\n"
    text += "".join(f"- {field}\n" for field in fields)
    return Job(brief=read_brief(text + "\n" + FACTS))


def rendered_long_scene(factory: FactoryLine, *fields: str) -> tuple[Job, Timeline]:
    """Render the long scene (running Motion when it asks for a clip) and rebuild its timeline."""
    job = factory.made_before_motion(long_scene_job(*fields))
    rendered_job = factory.render.run(factory.motion.run(job))
    return rendered_job, timeline_of_job(factory, rendered_job)


def test_b60_a_still_camera_scene_is_not_frozen_however_long(factory: FactoryLine) -> None:
    job, timeline = rendered_long_scene(factory, "Camera: still")
    (entry,) = timeline.entries
    assert entry.length > 5  # a long hold
    factory.inspector.frames = video_of(timeline, lambda _: 128)
    # The limit must be shorter than the still move's `seconds` (1), or a wrong window would hide.
    station = station_with(factory, frozen_seconds={"max": 0.5})

    assert flags_of(station.run(job)) == ()


def test_b60_frames_that_stall_during_a_camera_move_are_flagged_up_to_its_end(
    factory: FactoryLine,
) -> None:
    job, timeline = rendered_long_scene(factory)  # the profile's default move, 3 s
    (entry,) = timeline.entries
    assert entry.camera.seconds == 3 < entry.length
    stall_from = 1.0
    factory.inspector.frames = video_of(timeline, lambda t: 128 if t >= stall_from else None)
    station = station_with(factory, frozen_seconds={"max": 1})

    flags = flags_of(station.run(job))

    assert [flag.what for flag in flags] == ["the picture is frozen from 1.00 s to 3.00 s (2.0 s)"]


def test_b60_a_hold_after_the_camera_move_is_not_flagged_by_the_station(
    factory: FactoryLine,
) -> None:
    job, timeline = rendered_long_scene(factory)
    (entry,) = timeline.entries
    factory.inspector.frames = video_of(
        timeline, lambda t: None if t < entry.camera.seconds else 128
    )
    station = station_with(factory, frozen_seconds={"max": 1})

    assert flags_of(station.run(job)) == ()


def test_b60_a_clip_that_stalls_after_the_camera_moves_time_is_flagged_to_the_scenes_end(
    factory: FactoryLine,
) -> None:
    job, timeline = rendered_long_scene(factory, "Motion: mist")
    (entry,) = timeline.entries
    assert entry.clip_folder is not None
    stall_from = 4.0  # after the 3 s a camera move would have lasted
    factory.inspector.frames = video_of(timeline, lambda t: 128 if t >= stall_from else None)
    station = station_with(factory, frozen_seconds={"max": 1})

    flags = flags_of(station.run(job))

    stalled = entry.end - stall_from
    assert [flag.what for flag in flags] == [
        f"the picture is frozen from 4.00 s to {entry.end:.2f} s ({stalled:.1f} s)"
    ]
