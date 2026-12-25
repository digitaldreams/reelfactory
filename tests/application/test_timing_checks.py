"""Tests for the timing checks (B07, README 55, 61): each has a timeline that triggers it.

A different limit in the profile changes the result, and the warnings reach the report. A timing
check needs the timeline, so it is run by the Render station and never by `run_checks`.
"""

from pathlib import Path

import pytest
from factory_line import SAMPLE, FactoryLine, brief_text_of
from timeline_parts import entry_of, timeline_of

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.checks import (
    CHECKS,
    check_settings_problems,
    run_checks,
    run_timing_checks,
)
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.domain.brief import Brief, Transition
from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job, Station
from reelfactory.domain.media import WordTiming
from reelfactory.domain.profile import PROFILE_FILES, CheckSettings
from reelfactory.domain.timeline import (
    CameraMove,
    HeldPicture,
    Label,
    Sound,
    Timeline,
    TimelineEntry,
)
from reelfactory.domain.validation import ValidationWarning

FOLDER = Path("pictures")
ZOOM = CameraMove(zoom_from=1.1, zoom_to=1.2, seconds=3)


def entry(number: int, length: float = 4.0, **changes: object) -> TimelineEntry:
    """A scene of `length` seconds laid out one after another; `changes` replace any field."""
    return entry_of(number, (number - 1) * 10.0, length, FOLDER).model_copy(update=changes)


def timeline_and_brief(*entries: TimelineEntry) -> tuple[Timeline, Brief]:
    """The timeline of these scenes, and a brief with the same scenes."""
    scenes = [f"Line {item.scene_number}. | A picture" for item in entries]
    return timeline_of(*entries), read_brief(brief_text_of(*scenes))


def timing_warnings(
    name: str, timeline: Timeline, brief: Brief, **limits: float
) -> tuple[ValidationWarning, ...]:
    checks = {name: CheckSettings.model_validate(limits)}
    return run_timing_checks(timeline, brief, checks)


def label(start: float) -> Label:
    return Label(text="140 years", start=start, fade_out_seconds=0)


def same_picture(number: int, length: float = 4.0) -> TimelineEntry:
    return entry(number, length, picture_path=FOLDER / "shared.png")


def changing(number: int, length: float, *starts: float) -> TimelineEntry:
    """A scene that cuts to a new picture at each of these seconds."""
    changes = tuple(
        HeldPicture(picture_path=FOLDER / f"{number}-{start}.png", start=start) for start in starts
    )
    return entry(number, length, changes=changes)


def words_ending_at(end: float) -> tuple[WordTiming, ...]:
    return (WordTiming(word="Last", start=end - 0.4, end=end),)


def sound(level: float) -> Sound:
    return Sound(file_path=Path("ding.wav"), start=0, level=level)


# For each timing check: a timeline that triggers it, the limit that does, the scene the warning
# names (None: the whole video), and a limit that is loose enough for the same timeline to pass.
TRIGGERS = [
    pytest.param(
        "label_seconds",
        (entry(1, 4.0, labels=(label(3.0),)),),
        {"min": 2},
        1,
        {"min": 1},
        id="label_seconds",
    ),
    pytest.param(
        "label_before_line_end",
        (entry(1, 6.0, labels=(label(4.8),), word_timings=words_ending_at(5.0)),),
        {"min": 0.5},
        1,
        {"min": 0.1},
        id="label_before_line_end",
    ),
    pytest.param(
        "picture_seconds",
        (same_picture(1, 4.0), same_picture(2, 4.0)),
        {"max": 7},
        1,
        {"max": 9},
        id="picture_seconds",
    ),
    pytest.param(
        "still_seconds",
        (entry(1, 5.0),),
        {"max": 4.5},
        1,
        {"max": 6},
        id="still_seconds",
    ),
    pytest.param(
        "change_picture_seconds",
        (changing(1, 4.0, 2.0, 2.8), entry(2, 0.5)),
        {"min": 1},
        1,
        {"min": 0.8},
        id="change_picture_seconds",
    ),
    pytest.param(
        "same_picture_per_video",
        (same_picture(1), entry(2), same_picture(3), entry(4), same_picture(5), same_picture(6)),
        {"max": 3},
        None,
        {"max": 4},
        id="same_picture_per_video",
    ),
    pytest.param(
        "same_picture_in_a_row",
        (same_picture(1), same_picture(2), same_picture(3)),
        {"max": 2},
        None,
        {"max": 3},
        id="same_picture_in_a_row",
    ),
    pytest.param(
        "camera_moves_per_video",
        (entry(1, camera=ZOOM), entry(2, camera=ZOOM)),
        {"max": 1},
        None,
        {"max": 2},
        id="camera_moves_per_video",
    ),
    pytest.param(
        "sound_effects_per_scene",
        (entry(1, sounds=(sound(0.3), sound(0.3), sound(0.3))),),
        {"max": 2},
        1,
        {"max": 3},
        id="sound_effects_per_scene",
    ),
    pytest.param(
        "loudest_sound_effect",
        (entry(1, sounds=(sound(0.3), sound(0.8))),),
        {"max": 0.6},
        None,
        {"max": 0.8},
        id="loudest_sound_effect",
    ),
    pytest.param(
        "short_scene_dissolve",
        (
            entry(1),
            entry(2, 2.0, comes_in=Transition.DISSOLVE, dissolve_seconds=0.5),
        ),
        {"min": 3},
        2,
        {"min": 2},
        id="short_scene_dissolve",
    ),
]


@pytest.mark.parametrize(("name", "entries", "limits", "scene", "looser"), TRIGGERS)
def test_b07_each_timing_check_triggers_at_its_limit_and_a_looser_limit_gives_nothing(
    name: str,
    entries: tuple[TimelineEntry, ...],
    limits: dict[str, float],
    scene: int | None,
    looser: dict[str, float],
) -> None:
    timeline, brief = timeline_and_brief(*entries)

    (warning,) = timing_warnings(name, timeline, brief, **limits)

    assert warning.check == name
    assert warning.scene_number == scene
    assert timing_warnings(name, timeline, brief, **looser) == ()


def test_b07_still_seconds_ignores_a_scene_with_a_camera_move_or_a_clip() -> None:
    timeline, brief = timeline_and_brief(
        entry(1, 9.0, camera=ZOOM), entry(2, 9.0, clip_folder=Path("clip")), entry(3, 9.0)
    )

    warnings = timing_warnings("still_seconds", timeline, brief, max=4.5)

    assert [warning.scene_number for warning in warnings] == [3]  # only the plain still scene


@pytest.mark.parametrize("name", ["picture_seconds", "still_seconds"])
def test_134_each_picture_of_a_changing_scene_counts_by_itself(name: str) -> None:
    timeline, brief = timeline_and_brief(changing(1, 9.0, 3.0, 6.0), changing(2, 9.0, 1.0))

    (warning,) = timing_warnings(name, timeline, brief, max=4.5)

    assert warning.scene_number == 2
    assert "8.0 s" in warning.message


def test_134_a_change_cued_after_the_scene_ends_is_never_seen() -> None:
    timeline, brief = timeline_and_brief(changing(1, 4.0, 5.0))

    (warning,) = timing_warnings("change_picture_seconds", timeline, brief, min=1)

    assert warning.message == "picture 2 of the change shows for 0.0 s, the least is 1.0 s"


def test_b07_a_pan_is_a_camera_move_so_its_scene_is_not_nothing_changes() -> None:
    pan = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=4, across_from=0.1, across_to=0.9)
    timeline, brief = timeline_and_brief(entry(1, 9.0, camera=pan), entry(2, 9.0))

    warnings = timing_warnings("still_seconds", timeline, brief, max=4.5)

    assert [warning.scene_number for warning in warnings] == [2]


def test_b07_a_pan_counts_as_a_camera_move_per_video() -> None:
    tilt = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=4, down_from=0.9, down_to=0.1)
    timeline, brief = timeline_and_brief(entry(1, camera=tilt), entry(2, camera=ZOOM))

    assert len(timing_warnings("camera_moves_per_video", timeline, brief, max=1)) == 1


def test_b07_a_scene_whose_brief_asks_for_motion_but_has_no_clip_is_a_still_scene() -> None:
    timeline, _ = timeline_and_brief(entry(1, 9.0))
    brief = read_brief(brief_text_of("Line 1. | A picture | mist"))

    warnings = timing_warnings("still_seconds", timeline, brief, max=4.5)

    assert [warning.scene_number for warning in warnings] == [1]


def test_b07_the_messages_name_the_scene_and_the_numbers_with_one_decimal() -> None:
    timeline, brief = timeline_and_brief(entry(1, 4.0, labels=(label(3.0),)))

    (warning,) = timing_warnings("label_seconds", timeline, brief, min=2)

    assert warning.message == "the label '140 years' shows for 1.0 s, the least is 2.0 s"


def test_b07_a_label_cued_late_in_its_line_is_flagged_even_when_the_scene_goes_on() -> None:
    timeline, brief = timeline_and_brief(
        entry(1, 6.0, labels=(label(4.8),), word_timings=words_ending_at(5.0))
    )

    assert timing_warnings("label_seconds", timeline, brief, min=1) == ()
    assert len(timing_warnings("label_before_line_end", timeline, brief, min=0.5)) == 1


def test_b07_a_timing_check_that_is_off_or_not_listed_warns_nothing() -> None:
    timeline, brief = timeline_and_brief(entry(1, 20.0))

    off = {"still_seconds": CheckSettings(on=False, max=4.5)}
    assert run_timing_checks(timeline, brief, off) == ()
    assert run_timing_checks(timeline, brief, {}) == ()


def test_b07_every_timing_check_the_engine_knows_is_in_the_trigger_table() -> None:
    timing_checks = {name for name, known in CHECKS.items() if known.on_timeline is not None}
    in_table = {case.values[0] for case in TRIGGERS}
    assert in_table == timing_checks


def test_b07_every_check_is_exactly_one_of_a_brief_library_text_timing_or_video_check() -> None:
    for name, known in CHECKS.items():
        kinds = [known.on_brief, known.on_library, known.on_text, known.on_timeline, known.on_video]
        assert sum(kind is not None for kind in kinds) == 1, name


def test_b07_brief_checks_do_not_run_timing_checks_and_the_other_way_round() -> None:
    timeline, brief = timeline_and_brief(entry(1, 20.0))
    checks = {
        "still_seconds": CheckSettings(max=4.5),
        "shots_per_video": CheckSettings(max=0),
    }

    assert [warning.check for warning in run_checks(brief, checks)] == ["shots_per_video"]
    assert [warning.check for warning in run_timing_checks(timeline, brief, checks)] == [
        "still_seconds"
    ]


def test_b07_a_timing_check_name_is_known_and_an_unknown_name_is_still_a_profile_error() -> None:
    known = {"still_seconds": CheckSettings(max=4.5)}
    unknown = {"stil_seconds": CheckSettings(max=4.5)}

    assert check_settings_problems(known) == []
    (problem,) = check_settings_problems(unknown)
    assert "checks.stil_seconds: unknown check" in problem
    assert "still_seconds" in problem


def test_b07_a_timing_check_that_is_on_needs_a_limit() -> None:
    problems = check_settings_problems({"label_seconds": CheckSettings()})

    assert problems == ["checks.label_seconds: needs a min or a max"]


# The Render station: README 55 and 61.

LINE = "One two three four five six seven eight."


def with_picture_limit(factory: FactoryLine, seconds: int) -> RenderStation:
    """A Render station whose profile holds one picture at most `seconds`, the sample's being 7."""
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    old = "[checks.picture_seconds]\non = true\nmax = 7"
    assert old in texts["settings.toml"]
    texts["settings.toml"] = texts["settings.toml"].replace(old, old[:-1] + str(seconds))
    profile = load_profile("sample", texts)
    return RenderStation(
        factory.renderer, factory.finisher, profile, factory.video_folder, factory.files
    )


def run_with(factory: FactoryLine, render: RenderStation) -> Job:
    """One whole run of the pipeline with `render` in place of the factory's Render station."""
    factory.write_brief(f"{LINE}|A ship")
    stations = [render if station is factory.render else station for station in factory.stations()]
    return factory.run(stations)


def picture_warnings(job: Job) -> list[ValidationWarning]:
    return [warning for warning in job.warnings if warning.check == "picture_seconds"]


def test_b07_the_render_station_adds_the_timing_warnings_and_the_report_lists_them(
    factory: FactoryLine,
) -> None:
    job = run_with(factory, with_picture_limit(factory, 1))

    (warning,) = picture_warnings(job)
    assert warning.scene_number == 1
    assert exit_code_of(job) is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    report = (factory.video_folder / "report.md").read_text(encoding="utf-8")
    assert f"- Warning (picture_seconds), scene 1: {warning.message}" in report


def test_b07_a_looser_profile_limit_leaves_the_render_station_without_a_warning(
    factory: FactoryLine,
) -> None:
    job = run_with(factory, with_picture_limit(factory, 30))

    assert picture_warnings(job) == []


def test_b07_the_sample_profile_has_the_coffee_limits_for_four_timing_checks(
    factory: FactoryLine,
) -> None:
    job = run_with(factory, factory.render)

    assert picture_warnings(job) == []  # the sample's limit is 7 s and this scene is shorter
    limits = load_profile(
        "sample", {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    ).settings.checks
    assert (limits["label_seconds"].min, limits["label_before_line_end"].min) == (2, 0.5)
    assert (limits["picture_seconds"].max, limits["short_scene_dissolve"].min) == (7, 3)


def test_b07_readme_61_an_up_to_date_video_still_gets_its_timing_warnings_once(
    factory: FactoryLine,
) -> None:
    render = with_picture_limit(factory, 1)
    run_with(factory, render)
    renders_after_first_run = len(factory.renders)

    job = run_with(factory, render)

    assert len(factory.renders) == renders_after_first_run  # nothing was drawn again
    assert len(picture_warnings(job)) == 1  # and the warning is there, not doubled


def test_b07_a_timing_warning_does_not_stop_the_build(factory: FactoryLine) -> None:
    job = run_with(factory, with_picture_limit(factory, 1))

    assert job.record_for(None, Station.RENDER) is not None
    assert (factory.video_folder / "output" / "demo-1.mp4").is_file()


def test_b07_loudest_sound_effect_has_nothing_to_say_when_there_are_no_sounds() -> None:
    timeline, brief = timeline_and_brief(entry(1))

    assert timing_warnings("loudest_sound_effect", timeline, brief, max=0.1) == ()


def test_b07_a_line_with_no_word_timings_ends_with_its_scene() -> None:
    timeline, brief = timeline_and_brief(entry(1, 4.0, labels=(label(3.8),)))

    assert len(timing_warnings("label_before_line_end", timeline, brief, min=0.5)) == 1


@pytest.mark.parametrize("name", ["label_seconds", "label_before_line_end", "short_scene_dissolve"])
def test_b07_a_check_that_means_at_least_takes_only_a_min(name: str) -> None:
    problems = check_settings_problems({name: CheckSettings(min=3, max=5)})

    assert problems == [f"checks.{name}: this check takes only a min"]


@pytest.mark.parametrize("name", ["label_before_line_end", "short_scene_dissolve"])
def test_b07_a_min_check_given_no_limit_finds_nothing(name: str) -> None:
    timeline, brief = timeline_and_brief(entry(1, 4.0, labels=(label(5.0),)))
    check = CHECKS[name].on_timeline
    assert check is not None

    assert check(timeline, brief, CheckSettings()) == []


def test_b07_a_value_that_shows_as_the_limit_is_not_a_warning() -> None:
    timeline, brief = timeline_and_brief(entry(1, 7.04))

    assert timing_warnings("still_seconds", timeline, brief, max=7) == ()


def test_b07_a_label_cued_after_the_last_word_says_how_long_after() -> None:
    timeline, brief = timeline_and_brief(
        entry(1, 6.0, labels=(label(5.3),), word_timings=words_ending_at(5.0))
    )

    (warning,) = timing_warnings("label_before_line_end", timeline, brief, min=0.5)

    assert warning.message == (
        "the label '140 years' starts 0.3 s after the line ends, the least before is 0.5 s"
    )


def test_b07_a_label_just_after_the_line_end_says_after_never_minus_zero() -> None:
    timeline, brief = timeline_and_brief(
        entry(1, 6.0, labels=(label(5.04),), word_timings=words_ending_at(5.0))
    )

    (warning,) = timing_warnings("label_before_line_end", timeline, brief, min=0.5)

    assert warning.message == (
        "the label '140 years' starts 0.0 s after the line ends, the least before is 0.5 s"
    )
