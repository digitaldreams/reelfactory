"""Tests for the Motion station: one clip for a scene that asks for motion."""

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Station


def test_a_brief_with_one_motion_scene_makes_exactly_one_clip(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One.|A ship", "Two.|A sea|mist drifts"))

    result = factory.motion.run(job)

    assert len(factory.animator.calls) == 1
    assert factory.animator.calls[0].arguments == (
        factory.video_folder / "pictures" / "scene-2-1.png",
        "mist drifts",
        factory.video_folder / "clips" / "scene-2.mp4",
    )
    assert result.record_for(1, Station.MOTION) is None
    record = result.record_for(2, Station.MOTION)
    assert record is not None
    assert record.result == "clips/scene-2.mp4"
    assert (factory.video_folder / record.result).is_file()


def test_b90_station_side_the_second_run_calls_no_tool(factory: FactoryLine) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))

    second = factory.motion.run(first)

    assert len(factory.animator.calls) == 1
    assert second == first


def test_b90_station_side_a_changed_picture_makes_the_clip_again(factory: FactoryLine) -> None:
    first = factory.motion.run(factory.made_before_motion(job_of("One.|A ship|mist drifts")))
    changed = job_of("One.|A big ship|mist drifts").model_copy(update={"records": first.records})

    second = factory.motion.run(factory.pictures.run(changed))

    assert len(factory.animator.calls) == 2
    assert second.record_for(1, Station.MOTION) != first.record_for(1, Station.MOTION)


def test_the_station_names_the_tools_it_used_and_releases_none(factory: FactoryLine) -> None:
    station: StationRunner = factory.motion

    assert station.tools_used == (factory.animator,)
    assert factory.animator.release_count == 0


def test_a_scene_without_a_picture_record_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="scene 1"):
        factory.motion.run(job_of("One.|A ship|mist drifts"))
    assert factory.animator.calls == []


def test_a_picture_file_that_vanished_is_an_unknown_error_naming_it(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One.|A ship|mist drifts"))
    (factory.video_folder / "pictures" / "scene-1-1.png").unlink()

    with pytest.raises(
        UnknownError, match=r"scene 1: the picture .pictures/scene-1-1\.png. is gone"
    ):
        factory.motion.run(job)
    assert factory.animator.calls == []
