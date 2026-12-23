"""Tests for the Motion station: one clip for a scene that asks for motion."""

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.application.motion import MotionStation
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Station


def test_a_brief_with_one_motion_scene_makes_exactly_one_clip(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One.|A ship", "Two.|A sea|mist drifts"))

    result = factory.motion.run(job)

    assert len(factory.animator.calls) == 1
    assert factory.animator.calls[0].arguments == (
        "mist drifts. A sea.",
        factory.video_folder / "clips" / "scene-2",
    )
    assert result.record_for(1, Station.MOTION) is None
    record = result.record_for(2, Station.MOTION)
    assert record is not None
    assert record.result == "clips/scene-2"
    assert (factory.video_folder / record.result / "0000.jpg").is_file()
    assert record.flags == ()


def test_b44_a_second_run_keeps_the_clip_and_calls_no_tool(factory: FactoryLine) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))

    second = factory.motion.run(first)

    assert len(factory.animator.calls) == 1
    assert second == first


def test_b94_a_tool_that_makes_no_clip_leaves_the_picture_flagged_and_the_run_goes_on(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One.|A ship|mist drifts", "Two.|A sea|waves roll"))
    factory.animator.make_nothing_next()

    result = factory.motion.run(job)

    first = result.record_for(1, Station.MOTION)
    assert first is not None
    assert first.result == "pictures/scene-1-1.png"  # the still picture itself
    (flag,) = first.flags
    assert (flag.scene_number, flag.station) == (1, Station.MOTION)
    assert flag.what == "the motion tool made no clip; the scene stays a still picture"
    second = result.record_for(2, Station.MOTION)
    assert second is not None
    assert second.result == "clips/scene-2"
    assert result.flags == (flag,)


def test_a_scene_whose_clip_was_not_made_is_tried_again_on_the_next_run(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One.|A ship|mist drifts"))
    factory.animator.make_nothing_next()
    first = factory.motion.run(job)

    second = factory.motion.run(first)

    assert len(factory.animator.calls) == 2
    record = second.record_for(1, Station.MOTION)
    assert record is not None
    assert (record.result, record.flags) == ("clips/scene-1", ())


@pytest.mark.parametrize("scene", ["One.|A big ship|mist drifts", "One.|A ship|rain falls"])
def test_124_changed_words_film_the_shot_again(factory: FactoryLine, scene: str) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    changed = job_of(scene).model_copy(update={"records": first.records})

    second = factory.motion.run(factory.pictures.run(changed))

    assert len(factory.animator.calls) == 2
    assert second.record_for(1, Station.MOTION) != first.record_for(1, Station.MOTION)


def test_124_a_picture_painted_again_from_the_same_words_keeps_the_clip(
    factory: FactoryLine,
) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    (factory.video_folder / "pictures" / "scene-1-1.png").unlink()

    factory.motion.run(factory.pictures.run(first))

    assert len(factory.animator.calls) == 1


def test_124_a_scene_with_a_supplied_image_has_no_words_to_film(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One.|A ship|mist drifts"))
    (scene,) = job.brief.scenes
    supplied = scene.model_copy(update={"picture": None, "image": "input/a.png"})
    brief = job.brief.model_copy(update={"scenes": (supplied,)})

    with pytest.raises(UnknownError, match="scene 1: a shot is filmed from a Picture"):
        factory.motion.run(job.model_copy(update={"brief": brief}))


def test_the_station_names_the_tools_it_used_and_releases_none(factory: FactoryLine) -> None:
    station: StationRunner = factory.motion

    assert station.tools_used == (factory.animator,)
    assert factory.animator.release_count == 0


def test_a_scene_without_a_picture_record_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="scene 1"):
        factory.motion.run(job_of("One.|A ship|mist drifts"))
    assert factory.animator.calls == []


def test_removing_the_motion_line_drops_the_old_record(factory: FactoryLine) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    without_motion = job_of("One.|A ship").model_copy(update={"records": first.records})

    second = factory.motion.run(without_motion)

    assert second.record_for(1, Station.MOTION) is None


def test_removing_the_motion_line_of_a_flagged_scene_clears_its_flag(
    factory: FactoryLine,
) -> None:
    factory.animator.make_nothing_next()
    flagged = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    assert len(flagged.flags) == 1
    without_motion = job_of("One.|A ship").model_copy(update={"records": flagged.records})

    second = factory.motion.run(without_motion)

    assert second.flags == ()


def test_124_the_picture_styles_look_follows_the_scenes_words(factory: FactoryLine) -> None:
    plain = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    in_clay = factory.profile.model_copy(update={"motion_look": "clay miniature"})
    station = MotionStation(factory.animator, in_clay, factory.video_folder)

    result = station.run(plain)

    assert [call.arguments[0] for call in factory.animator.calls] == [
        "mist drifts. A ship.",
        "mist drifts. A ship. clay miniature.",
    ]
    record = result.record_for(1, Station.MOTION)
    assert record is not None
    assert record.made_from["style.motion"] == "clay miniature"
