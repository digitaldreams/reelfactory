"""Tests for the Check station and the video checks (B60, B61, B62, B54, README 91 to 95).

A fake inspector hands the station made-up small frames, so each fault is put at a known time
and the test reads where the station says it is. The scene times come from the real timeline
builder, so a fault in scene 2 is found by scene 2's own start.
"""

from array import array
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from factory_line import FACTS, FRONT, FactoryLine, brief_text_of, job_of, sample_profile
from finding_pairs import pairs, second_named_in
from timeline_parts import entry_of

from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.check import CheckStation, moving_until
from reelfactory.application.check_moments import scene_question_seconds
from reelfactory.application.sound_checks import SOUND_RATE
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.application.video_checks import (
    SceneSpan,
    VideoFinding,
    VideoSeen,
    black_seconds,
    frozen_seconds,
)
from reelfactory.domain.brief import Transition
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.inspection import ContactTile, GreyFrame, SoundSamples, VideoFacts
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.picture_questions import PictureQuestion
from reelfactory.domain.profile import (
    AdapterSettings,
    CheckSettings,
    EndCardSettings,
    Profile,
    ToolPort,
    VideoCheckPrompt,
)
from reelfactory.domain.project_layout import check_frame_file, check_sheet_file
from reelfactory.domain.timeline import CameraMove, Timeline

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


def video_of(
    timeline: Timeline, level_at: Callable[[float], int | None], extra_seconds: float = 0
) -> tuple[GreyFrame, ...]:
    """One frame per 1/FPS second for the whole timeline, and `extra_seconds` more (an end card).

    `level_at` gives a frame's shade; returning None means a busy frame.
    """
    count = round((timeline.entries[-1].end + extra_seconds) * FPS)
    frames: list[GreyFrame] = []
    for number in range(count):
        level = level_at(number / FPS)
        busy = BUSY_LEVELS[number % 2]
        frames.append(frame_of(busy if level is None else level))
    return tuple(frames)


def profile_with(checks: dict[str, dict[str, float]], end_card_seconds: float = 0) -> Profile:
    """The sample profile with only these video checks, each with these limits.

    A positive `end_card_seconds` also gives it an end card, the file `end.png`.
    """
    profile = sample_profile()
    changes: dict[str, object] = {
        "checks": {name: CheckSettings.model_validate(limits) for name, limits in checks.items()}
    }
    if end_card_seconds > 0:
        changes["end_card"] = EndCardSettings(file="end.png", seconds=end_card_seconds)
    settings = profile.settings.model_copy(update=changes)
    return Profile.model_validate(profile.model_dump() | {"settings": settings.model_dump()})


def station_with(factory: FactoryLine, **checks: dict[str, float]) -> CheckStation:
    """A Check station whose profile has only these video checks, each with these limits."""
    profile = profile_with(checks)
    return CheckStation(
        factory.inspector,
        factory.renderer,
        factory.vision,
        profile,
        factory.video_folder,
        factory.files,
    )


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


def test_b60_a_pan_is_not_a_frozen_picture_while_it_slides() -> None:
    """The scene moves until its move ends (or the scene does); a still move never moves."""
    pan = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=4, across_from=0.1, across_to=0.9)
    long_scene = entry_of(1, 10, 6, Path("pictures")).model_copy(update={"camera": pan})
    short_scene = long_scene.model_copy(update={"length": 3})
    still_scene = long_scene.model_copy(
        update={"camera": pan.model_copy(update={"across_to": 0.1})}
    )

    assert moving_until(long_scene) == 14
    assert moving_until(short_scene) == 13
    assert moving_until(still_scene) == 10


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

    assert pairs(findings) == [(1, "the picture is frozen from 1.00 s to 3.00 s (2.0 s)")]


def test_b60_a_playing_clip_that_stops_changing_is_flagged() -> None:
    frames = busy(FPS // 2) + same(3 * FPS) + busy(FPS)
    seen = moving_scene_seen(frames, moving_seconds=len(frames) / FPS)

    findings = frozen_seconds(seen, CheckSettings(max=1))

    assert pairs(findings) == [(1, "the picture is frozen from 0.50 s to 3.50 s (3.0 s)")]


def test_b60_a_hold_after_the_camera_move_is_not_frozen() -> None:
    seen = moving_scene_seen(busy(3 * FPS) + same(9 * FPS), moving_seconds=3)

    assert frozen_seconds(seen, CheckSettings(max=1)) == []


def test_b60_a_stretch_of_exactly_the_limit_is_not_frozen_but_a_frame_more_is() -> None:
    at_limit = moving_scene_seen(same(FPS) + busy(FPS), moving_seconds=2)
    one_more = moving_scene_seen(same(FPS + 1) + busy(FPS), moving_seconds=2)

    assert frozen_seconds(at_limit, CheckSettings(max=1)) == []
    assert len(frozen_seconds(one_more, CheckSettings(max=1))) == 1


def test_b60_a_small_change_like_a_real_clips_is_not_frozen() -> None:
    """A filmed clip changes 0.18 or more from frame to frame; here 0.2 (20 of 100 pixels by 1)."""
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


def test_check_uses_the_inspector_the_renderer_and_the_vision_model(factory: FactoryLine) -> None:
    """So the pipeline releases each one after Check, the vision model too (README 97)."""
    assert factory.check.tools_used == (factory.inspector, factory.renderer, factory.vision)


def test_b60_black_frames_to_the_end_and_after_the_last_scene_are_flagged_without_a_scene() -> None:
    frames = (frame_of(200),) * 5 + (frame_of(0),) * 5
    seen = VideoSeen(VideoFacts(1), frames, FPS, (SceneSpan(1, 0, 0.1, moving_until=0),))

    findings = black_seconds(seen, CheckSettings(max=0))

    assert pairs(findings) == [(None, "black frames from 0.17 s to 0.33 s")]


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


# --- faults of the picture: jump, odd frame, empty frame, held view (B60) ----------------------


def step_at(seconds: float, before: int = 100, after: int = 200) -> Callable[[float], int | None]:
    """A picture that holds one shade and changes at once to another at `seconds`."""
    return lambda t: before if t < seconds - 0.001 else after


def test_b60_a_jump_in_the_middle_of_a_scene_is_flagged_at_its_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    when = round((second.start + second.length / 2) * FPS) / FPS  # on a frame
    factory.inspector.frames = video_of(timeline, step_at(when))
    station = station_with(factory, jump={})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(2, ("check jump",))]
    assert flags[0].what == f"one-frame jump at {when:.2f} s (100.0 against 0.0 around it)"


def test_b60_the_same_change_where_a_scene_cuts_in_is_planned_and_not_a_jump(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, step_at(timeline.entries[1].start))
    station = station_with(factory, jump={})

    assert flags_of(station.run(rendered)) == ()


def test_b60_a_change_a_frame_after_the_cut_is_planned_and_two_frames_after_is_a_jump(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    cut = timeline.entries[1].start
    one_frame_late = step_at(cut + 1 / FPS)
    two_frames_late = step_at(cut + 2 / FPS)
    station = station_with(factory, jump={})

    factory.inspector.frames = video_of(timeline, one_frame_late)
    assert flags_of(station.run(rendered)) == ()
    factory.inspector.frames = video_of(timeline, two_frames_late)
    assert len(flags_of(station.run(rendered))) == 1


def dissolving_job() -> Job:
    """Scene 2 dissolves in; scenes 1 and 3 cut in."""
    text = brief_text_of(*SCENES).replace(
        "## Scene 2\n- Line: Two.\n", "## Scene 2\n- Transition: dissolve\n- Line: Two.\n"
    )
    return Job(brief=read_brief(text))


def test_b60_a_dissolve_blends_smoothly_so_it_is_not_flagged_but_is_not_a_planned_cut(
    factory: FactoryLine,
) -> None:
    job = factory.render.run(factory.made_before_motion(dissolving_job()))
    timeline = timeline_of_job(factory, job)
    second = timeline.entries[1]
    assert second.comes_in is Transition.DISSOLVE

    def blending(t: float) -> int:
        """100 before the dissolve, then a straight slope up to 200 over the dissolve."""
        return round(100 + 100 * min(max((t - second.start) / second.dissolve_seconds, 0), 1))

    station = station_with(factory, jump={})
    factory.inspector.frames = video_of(timeline, blending)
    assert flags_of(station.run(job)) == ()
    factory.inspector.frames = video_of(timeline, step_at(second.start))
    assert [flag.scene_number for flag in flags_of(station.run(job))] == [2]


def job_with_label_in_scene_2(*extra_fields: str) -> Job:
    """The three scenes, with these `- Text:` lines added to scene 2."""
    fields = "".join(f"- Text: {field}\n" for field in extra_fields)
    text = brief_text_of(*SCENES).replace("- Line: Two.\n", f"- Line: Two.\n{fields}")
    return Job(brief=read_brief(text))


def test_b60_a_label_pops_in_at_once_so_a_big_step_at_its_start_is_not_a_jump(
    factory: FactoryLine,
) -> None:
    """A label does not fade in: a wide pill is a big change in one frame, planned (README 92)."""
    job = factory.render.run(factory.made_before_motion(job_with_label_in_scene_2("Late @ 0.2s")))
    timeline = timeline_of_job(factory, job)
    second = timeline.entries[1]
    assert second.length >= 0.7
    appears = round((second.start + 0.2) * FPS) / FPS
    elsewhere = round((second.start + 0.5) * FPS) / FPS
    station = station_with(factory, jump={})

    factory.inspector.frames = video_of(timeline, step_at(appears))
    assert flags_of(station.run(job)) == ()
    factory.inspector.frames = video_of(timeline, step_at(elsewhere))
    assert [flag.scene_number for flag in flags_of(station.run(job))] == [2]


def test_b60_a_label_with_no_cue_in_a_dissolving_scene_is_planned_at_the_scenes_start(
    factory: FactoryLine,
) -> None:
    text = brief_text_of(*SCENES).replace(
        "- Line: Two.\n", "- Transition: dissolve\n- Line: Two.\n- Text: Early\n"
    )
    job = factory.render.run(factory.made_before_motion(Job(brief=read_brief(text))))
    timeline = timeline_of_job(factory, job)
    second = timeline.entries[1]
    assert second.comes_in is Transition.DISSOLVE
    assert second.labels[0].start == 0
    factory.inspector.frames = video_of(timeline, step_at(second.start))
    station = station_with(factory, jump={})

    assert flags_of(station.run(job)) == ()


def test_b60_the_change_to_the_end_card_is_planned_and_not_a_jump(factory: FactoryLine) -> None:
    job = factory.render.run(factory.made_before_motion(job_of(*SCENES)))
    (factory.video_folder / "end.png").write_bytes(b"x")
    timeline = timeline_of_job(factory, job)
    card_starts = timeline.entries[-1].end
    factory.inspector.frames = video_of(timeline, step_at(card_starts), extra_seconds=2)

    profile = profile_with({"jump": {}}, end_card_seconds=2)
    with_card = CheckStation(
        factory.inspector,
        factory.renderer,
        factory.vision,
        profile,
        factory.video_folder,
        factory.files,
    )
    without_card = station_with(factory, jump={})

    assert flags_of(with_card.run(job)) == ()
    assert len(flags_of(without_card.run(job))) == 1


def test_b60_one_odd_frame_in_a_scene_is_flagged_at_its_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    when = round((second.start + second.length / 2) * FPS) / FPS
    factory.inspector.frames = video_of(timeline, lambda t: 200 if abs(t - when) < 0.001 else 100)
    station = station_with(factory, odd_frame={})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(2, ("check odd_frame",))]
    assert flags[0].what == f"one odd frame at {when:.2f} s (in 100.0, back 0.0)"


def test_b60_a_planned_cut_is_not_an_odd_frame(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, step_at(timeline.entries[1].start))
    station = station_with(factory, odd_frame={})

    assert flags_of(station.run(rendered)) == ()


def big_frames_of(timeline: Timeline, plain_from: float, plain_to: float) -> tuple[GreyFrame, ...]:
    """Full size frames, all full of detail but plain between the two seconds."""
    stripes = bytes([0, 255] * 54) * 192
    detailed = GreyFrame(108, 192, stripes)
    plain = GreyFrame.flat(128, 108, 192)
    count = round(timeline.entries[-1].end * FPS)
    return tuple(plain if plain_from <= n / FPS < plain_to else detailed for n in range(count))


def test_b60_an_empty_frame_in_a_scene_is_flagged_with_the_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    factory.inspector.frames = big_frames_of(timeline, second.start, second.end)
    station = station_with(factory, empty_frame={"max": 0.65})

    flags = flags_of(station.run(rendered))

    middle = (second.start + second.end) / 2
    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(2, ("check empty_frame",))]
    assert flags[0].what == (
        f"100% of the frame (top to bottom) is plain background at {middle:.2f} s, the most is 65%"
    )


def test_b60_a_scene_with_enough_in_it_is_not_empty(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = big_frames_of(timeline, 0, 0)
    station = station_with(factory, empty_frame={"max": 0.65})

    assert flags_of(station.run(rendered)) == ()


def test_b60_scenes_that_show_one_picture_are_one_held_view(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, lambda _: 100)
    total = timeline.entries[-1].end
    station = station_with(factory, held_view={"max": total - 0.5})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(1, ("check held_view",))]
    assert flags[0].what == f"one view held for {total:.1f} s from 0.00 s with no big change"


def test_b60_scenes_that_show_different_pictures_are_separate_views(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    first, second, third = timeline.entries
    shades = {1: 50, 2: 150, 3: 50}

    def level_at(t: float) -> int:
        number = 1 if t < second.start else (2 if t < third.start else 3)
        return shades[number]

    factory.inspector.frames = video_of(timeline, level_at)
    longest = max(entry.length for entry in (first, second, third))
    station = station_with(factory, held_view={"max": longest + 0.2})

    assert flags_of(station.run(rendered)) == ()


def test_b60_a_held_view_that_starts_in_a_later_scene_names_that_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    """The picture changes 0.2 s into scene 2; what follows is held for the rest of the video."""
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    change = round((second.start + 0.2) * 10) / 10  # the held view looks every 0.1 s
    factory.inspector.frames = video_of(timeline, lambda t: 50 if t < change - 0.001 else 150)
    held = timeline.entries[-1].end - change
    station = station_with(factory, held_view={"max": held - 0.1})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.what) for flag in flags] == [
        (2, f"one view held for {held:.1f} s from {change:.2f} s with no big change")
    ]


def test_b60_the_fake_inspectors_default_picture_is_clean_for_every_video_check(
    factory: FactoryLine, rendered: Job
) -> None:
    """A run of fakes is clean until a test plants a fault, however long the video is."""
    factory.inspector.seconds = 30
    station = station_with(
        factory,
        black_seconds={"max": 0},
        frozen_seconds={"max": 1},
        jump={},
        odd_frame={},
        empty_frame={"max": 0.65},
        held_view={"max": 9},
        hook_full_frame={"max": 0.5},
        hook_pop_in={"max": 4},
        hook_motion={"min": 0.08},
        hook_voice={"max": 0.5},
        audio_clipping={},
        audio_click={},
    )

    assert flags_of(station.run(rendered)) == ()


# --- sound and the hook through the station ------------------------------------------------------


def sound_of(timeline: Timeline, level_at: Callable[[float], float]) -> SoundSamples:
    """The sound for the whole timeline at the rate the station asks for, from a level function."""
    count = round(timeline.entries[-1].end * SOUND_RATE)
    return SoundSamples(SOUND_RATE, array("f", (level_at(n / SOUND_RATE) for n in range(count))))


def test_b60_the_sound_is_read_only_when_a_sound_check_is_on(
    factory: FactoryLine, rendered: Job
) -> None:
    station_with(factory, black_seconds={"max": 0}, hook_motion={"min": 0.08}).run(rendered)
    assert "sound_samples" not in [call.method for call in factory.inspector.calls]

    station_with(factory, audio_click={}).run(rendered)

    sound_calls = [call for call in factory.inspector.calls if call.method == "sound_samples"]
    assert [call.arguments[1] for call in sound_calls] == [SOUND_RATE]


def test_b60_clipping_in_scene_2_is_flagged_at_its_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    at = timeline.entries[1].start + 0.5
    factory.inspector.sound = sound_of(timeline, lambda t: 1.0 if at <= t < at + 0.01 else 0.3)

    flags = flags_of(station_with(factory, audio_clipping={}).run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(2, ("check audio_clipping",))]
    assert flags[0].what.startswith(f"audio clipping at {at:.2f} s")


def test_b60_a_click_in_scene_3_is_flagged_at_its_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    at = timeline.entries[2].start + 0.5
    factory.inspector.sound = sound_of(timeline, lambda t: 0.1 if t < at else 0.4)

    flags = flags_of(station_with(factory, audio_click={}).run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(3, ("check audio_click",))]
    assert flags[0].what.startswith(f"audio click at {at:.2f} s")


def test_b54_a_voice_that_starts_late_is_flagged_in_the_scene_it_starts_in(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.sound = sound_of(timeline, lambda t: 0.3 if t >= 0.8 else 0.0)

    flags = flags_of(station_with(factory, hook_voice={"max": 0.5}).run(rendered))

    scene = next(entry.scene_number for entry in timeline.entries if entry.end > 0.8)
    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(scene, ("check hook_voice",))]
    assert flags[0].what == "the voice starts late, at 0.80 s, the most is 0.50 s"


def test_b54_a_plain_first_frame_is_flagged_in_scene_1(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = big_frames_of(timeline, 0, 0.1)
    station = station_with(factory, hook_full_frame={"max": 0.5})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [
        (1, ("check hook_full_frame",))
    ]
    assert flags[0].what.startswith("100% of the first frame")


def test_b54_a_picture_that_fills_in_after_frame_0_is_flagged_for_pop_in_and_not_for_motion(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, lambda t: 100 if t < 0.2 else 200)
    station = station_with(factory, hook_motion={"min": 0.08}, hook_pop_in={"max": 4})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(1, ("check hook_pop_in",))]


def test_b54_a_frozen_opening_is_flagged_for_motion(factory: FactoryLine, rendered: Job) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.inspector.frames = video_of(timeline, lambda t: 100)
    station = station_with(factory, hook_motion={"min": 0.08})

    flags = flags_of(station.run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [(1, ("check hook_motion",))]


# --- the contact sheet and the vision check (B61, B62, B54, README 93, 94, 95) ---

TEXT_FADE_OUT_SECONDS = sample_profile().settings.timing.text_fade_out_seconds
SCENE_QUESTIONS = ("Is every label visible?", "Is the subject clear?")
HOOK_QUESTIONS = ("Is the title readable?",)
WHOLE_QUESTIONS = ("One consistent look?",)


def profile_asking(prompt: VideoCheckPrompt) -> Profile:
    """The sample profile with its video-check prompt changed to this one."""
    return sample_profile().model_copy(update={"video_check": prompt})


def station_asking(factory: FactoryLine, prompt: VideoCheckPrompt) -> CheckStation:
    """A Check station with no video check on: only the contact sheet and the vision check run."""
    profile = profile_asking(prompt)
    settings = profile.settings.model_copy(update={"checks": {}})
    profile = profile.model_copy(update={"settings": settings})
    return CheckStation(
        factory.inspector,
        factory.renderer,
        factory.vision,
        profile,
        factory.video_folder,
        factory.files,
    )


def as_questions(texts: tuple[str, ...]) -> tuple[PictureQuestion, ...]:
    return tuple(PictureQuestion(text=text) for text in texts)


ALL_QUESTIONS = VideoCheckPrompt(
    judging_prompt="Judge it.",
    scene_questions=as_questions(SCENE_QUESTIONS),
    hook_questions=as_questions(HOOK_QUESTIONS),
    whole_video_questions=as_questions(WHOLE_QUESTIONS),
)


def frame_file(factory: FactoryLine, seconds: float) -> Path:
    """Where Check saves the frame at `seconds`."""
    return factory.video_folder / check_frame_file(seconds)


def scene_end_frame_of(factory: FactoryLine, timeline: Timeline, index: int) -> Path:
    """Where Check saves the frame it asks scene `index + 1`'s questions of (README 94).

    That is one frame before the text starts to fade out at the end of the scene.
    """
    entry = timeline.entries[index]
    return frame_file(factory, entry.end - TEXT_FADE_OUT_SECONDS - 1 / FPS)


def sheet_calls(factory: FactoryLine) -> list[Call]:
    return [call for call in factory.renderer.calls if call.method == "make_contact_sheet"]


def sheet_tiles(factory: FactoryLine) -> list[tuple[ContactTile, ...]]:
    """The tiles of every contact sheet the renderer was asked to draw."""
    return [cast("tuple[ContactTile, ...]", call.arguments[1]) for call in sheet_calls(factory)]


def video_check_calls(factory: FactoryLine) -> list[Call]:
    """The vision model's questions about the video, not the ones Pictures asked earlier."""
    return [
        call
        for call in factory.vision.calls
        if call.method == "answer_yes_no"
        and "pictures" not in cast("Path", call.arguments[0]).parts
    ]


def questions_asked(factory: FactoryLine) -> list[tuple[Path, tuple[str, ...]]]:
    return [
        (cast("Path", call.arguments[0]), cast("tuple[str, ...]", call.arguments[1]))
        for call in video_check_calls(factory)
    ]


def test_b61_the_sheet_has_a_tile_for_every_scene_change_with_its_time_and_scene(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    station = station_asking(factory, ALL_QUESTIONS)

    station.run(rendered)

    (tiles,) = sheet_tiles(factory)
    assert [tile.caption for tile in tiles] == [
        f"{entry.start:.2f} s  #{entry.scene_number}" for entry in timeline.entries
    ]
    assert all(tile.picture_path.is_file() for tile in tiles)


def test_b61_the_sheet_file_is_drawn_into_the_output_folder_with_the_builds_number(
    factory: FactoryLine, rendered: Job
) -> None:
    station_asking(factory, ALL_QUESTIONS).run(rendered)

    sheet = factory.video_folder / check_sheet_file("demo", 1)
    assert sheet.is_file()
    assert [call.arguments[2] for call in sheet_calls(factory)] == [sheet]


def test_b61_a_flagged_moment_has_its_own_tile_named_by_the_check_and_in_time_order(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    second = timeline.entries[1]
    when = round((second.start + second.length / 2) * FPS) / FPS
    factory.inspector.frames = video_of(timeline, step_at(when))
    station = station_with(factory, jump={})

    station.run(rendered)

    (tiles,) = sheet_tiles(factory)
    captions = [tile.caption for tile in tiles]
    assert len(captions) == len(timeline.entries) + 1
    assert f"{when:.2f} s  #2  jump" in captions
    times = [float(caption.split(" s")[0]) for caption in captions]
    assert times == sorted(times)
    flagged = next(tile for tile in tiles if tile.caption.endswith("jump"))
    assert flagged.picture_path == frame_file(factory, when)


def test_b61_a_check_with_no_moment_of_its_own_adds_no_tile(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.inspector.seconds = 90
    station = station_with(factory, video_seconds={"max": 80})

    station.run(rendered)

    (tiles,) = sheet_tiles(factory)
    assert len(tiles) == 3  # the three scene changes only


def test_b62_a_no_to_a_scene_question_is_a_flag_naming_the_scene_and_the_question(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.vision.say_no_to(scene_end_frame_of(factory, timeline, 1), SCENE_QUESTIONS[1])

    checked = station_asking(factory, ALL_QUESTIONS).run(rendered)

    (flag,) = flags_of(checked)
    assert flag.scene_number == 2
    assert flag.station is Station.CHECK
    assert flag.reasons == (f"missed: {SCENE_QUESTIONS[1]}",)
    assert "end" in flag.what
    assert checked.record_for(None, Station.CHECK) is not None  # the job goes on


def test_b62_a_frame_near_the_end_of_every_scene_is_asked_the_scene_questions(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)

    station_asking(factory, ALL_QUESTIONS).run(rendered)

    asked = questions_asked(factory)
    for index in range(3):
        assert (scene_end_frame_of(factory, timeline, index), SCENE_QUESTIONS) in asked
    assert {call.arguments[2] for call in video_check_calls(factory)} == {"Judge it."}


def test_b54_a_no_to_a_hook_question_is_a_flag_for_the_first_frame(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.vision.say_no_to(frame_file(factory, 0.0), HOOK_QUESTIONS[0])

    (flag,) = flags_of(station_asking(factory, ALL_QUESTIONS).run(rendered))

    assert flag.scene_number is None
    assert flag.reasons == (f"missed: {HOOK_QUESTIONS[0]}",)
    assert "first frame" in flag.what


def test_b62_a_no_to_a_whole_video_question_is_a_flag_for_the_contact_sheet(
    factory: FactoryLine, rendered: Job
) -> None:
    sheet = factory.video_folder / check_sheet_file("demo", 1)
    factory.vision.say_no_to(sheet, WHOLE_QUESTIONS[0])

    (flag,) = flags_of(station_asking(factory, ALL_QUESTIONS).run(rendered))

    assert flag.scene_number is None
    assert flag.reasons == (f"missed: {WHOLE_QUESTIONS[0]}",)
    assert "contact sheet" in flag.what


def test_b62_no_answer_is_a_flag_that_says_the_checker_could_not_answer(
    factory: FactoryLine, rendered: Job
) -> None:
    timeline = timeline_of_job(factory, rendered)
    factory.vision.no_answer_for(scene_end_frame_of(factory, timeline, 0))

    flags = flags_of(station_asking(factory, ALL_QUESTIONS).run(rendered))

    assert [(flag.scene_number, flag.reasons) for flag in flags] == [
        (1, (f"could not answer: {question}",)) for question in SCENE_QUESTIONS
    ]
    assert all("no answer" in flag.what for flag in flags)


def test_b62_a_question_list_that_is_empty_is_not_asked(
    factory: FactoryLine, rendered: Job
) -> None:
    prompt = ALL_QUESTIONS.model_copy(update={"hook_questions": (), "whole_video_questions": ()})

    station_asking(factory, prompt).run(rendered)

    assert len(questions_asked(factory)) == 3  # the three scenes' late frames only


def test_b62_the_vision_flags_come_after_the_video_check_flags_and_the_run_goes_on(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.inspector.seconds = 90
    factory.vision.say_no_to(frame_file(factory, 0.0), HOOK_QUESTIONS[0])
    profile = profile_with({"video_seconds": {"max": 80}}).model_copy(
        update={"video_check": ALL_QUESTIONS}
    )
    station = CheckStation(
        factory.inspector,
        factory.renderer,
        factory.vision,
        profile,
        factory.video_folder,
        factory.files,
    )

    flags = flags_of(station.run(rendered))

    assert [flag.reasons for flag in flags] == [
        ("check video_seconds",),
        (f"missed: {HOOK_QUESTIONS[0]}",),
    ]


def test_95_a_changed_video_check_prompt_checks_again(factory: FactoryLine, rendered: Job) -> None:
    checked = station_asking(factory, ALL_QUESTIONS).run(rendered)
    asked_before = len(questions_asked(factory))

    station_asking(factory, ALL_QUESTIONS).run(checked)
    assert len(questions_asked(factory)) == asked_before  # nothing changed: nothing asked

    changed = ALL_QUESTIONS.model_copy(
        update={"scene_questions": as_questions(("Another question?",))}
    )
    station_asking(factory, changed).run(checked)
    assert len(questions_asked(factory)) > asked_before


def test_95_a_changed_judging_prompt_alone_checks_again(
    factory: FactoryLine, rendered: Job
) -> None:
    checked = station_asking(factory, ALL_QUESTIONS).run(rendered)
    asked_before = len(questions_asked(factory))

    stricter = ALL_QUESTIONS.model_copy(update={"judging_prompt": "Be strict."})
    station_asking(factory, stricter).run(checked)

    assert len(questions_asked(factory)) > asked_before


def test_b61_a_recorded_video_with_no_build_number_cannot_name_its_sheet(
    factory: FactoryLine, rendered: Job
) -> None:
    old = factory.video_folder / "output" / "demo.mp4"
    old.write_bytes(b"an old video")
    old_record = StationRecord(scene_number=None, station=Station.RENDER, result="output/demo.mp4")

    with pytest.raises(UnknownError, match="build number"):
        station_asking(factory, ALL_QUESTIONS).run(rendered.with_record(old_record))


@pytest.mark.parametrize(
    ("check", "seen", "settings"),
    [
        (
            frozen_seconds,
            moving_scene_seen(busy(FPS) + same(2 * FPS) + busy(9 * FPS), moving_seconds=3),
            CheckSettings(max=1),
        ),
        (
            black_seconds,
            VideoSeen(
                VideoFacts(1),
                (frame_of(200),) * 5 + (frame_of(0),) * 5,
                FPS,
                (SceneSpan(1, 0, 0.1, moving_until=0),),
            ),
            CheckSettings(max=0),
        ),
    ],
    ids=["frozen_seconds", "black_seconds"],
)
def test_b61_the_second_a_finding_carries_is_the_second_its_message_names(
    check: Callable[[VideoSeen, CheckSettings], list[VideoFinding]],
    seen: VideoSeen,
    settings: CheckSettings,
) -> None:
    (finding,) = check(seen, settings)

    assert finding.at_seconds == pytest.approx(second_named_in(finding), abs=0.005)


def test_b61_a_dissolving_scenes_tile_is_taken_once_the_dissolve_is_over(
    factory: FactoryLine,
) -> None:
    """At the entry's start a dissolve still shows the previous scene (a cut has a length of 0)."""
    job = factory.render.run(factory.made_before_motion(dissolving_job()))
    second = timeline_of_job(factory, job).entries[1]
    assert second.comes_in is Transition.DISSOLVE
    arrived = second.start + second.dissolve_seconds

    station_asking(factory, ALL_QUESTIONS).run(job)

    (tiles,) = sheet_tiles(factory)
    assert f"{arrived:.2f} s  #2" in [tile.caption for tile in tiles]
    assert frame_file(factory, arrived) in [tile.picture_path for tile in tiles]
    assert frame_file(factory, second.start) not in [tile.picture_path for tile in tiles]


def test_b62_a_label_cued_late_is_on_screen_when_the_scene_is_asked_about(
    factory: FactoryLine,
) -> None:
    """A label shows until its scene ends, so a moment near the end holds every one (README 94)."""
    text = brief_text_of("One.|A ship", "One two three four five.|A sea").replace(
        "- Line: One two three four five.\n",
        "- Line: One two three four five.\n- Text: Late @ five\n",
    )
    job = factory.render.run(factory.made_before_motion(Job(brief=read_brief(text))))
    second = timeline_of_job(factory, job).entries[1]
    (label,) = second.labels

    moment = scene_question_seconds(second, TEXT_FADE_OUT_SECONDS, FPS)

    assert second.start + label.start <= moment  # the label has come in
    assert moment <= second.end - label.fade_out_seconds  # and has not begun to fade out


def test_b62_a_scene_shorter_than_its_fade_is_asked_about_when_it_has_arrived(
    tmp_path: Path,
) -> None:
    entry = entry_of(1, 5.0, 0.2, tmp_path)

    assert scene_question_seconds(entry, 0.28, FPS) == entry.start


def test_95_a_changed_vision_model_adapter_checks_again(
    factory: FactoryLine, rendered: Job
) -> None:
    checked = station_asking(factory, ALL_QUESTIONS).run(rendered)
    asked_before = len(questions_asked(factory))
    profile = profile_asking(ALL_QUESTIONS)
    adapters = dict(profile.settings.adapters)
    adapters[ToolPort.VISION_MODEL] = AdapterSettings(use="fake", options={"model": "another"})
    settings = profile.settings.model_copy(update={"checks": {}, "adapters": adapters})
    other = profile.model_copy(update={"settings": settings})

    CheckStation(
        factory.inspector,
        factory.renderer,
        factory.vision,
        other,
        factory.video_folder,
        factory.files,
    ).run(checked)

    assert len(questions_asked(factory)) > asked_before


def test_b62_a_no_in_a_full_run_reaches_the_report(factory: FactoryLine) -> None:
    question = sample_profile().video_check.hook_questions[0].text
    factory.vision.say_no_to(frame_file(factory, 0.0), question)
    factory.write_brief(*SCENES)

    job = factory.run()

    report = (factory.video_folder / "report.md").read_text(encoding="utf-8")
    assert f"vision check: no for the first frame (missed: {question})" in report
    assert job.record_for(None, Station.REPORT) is not None
