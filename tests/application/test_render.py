"""Tests for the Render station: the timeline, the finished video, B91 (render side), B90."""

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Station
from reelfactory.domain.timeline import Timeline


def rendered_timeline(factory: FactoryLine) -> Timeline:
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    return timeline


def test_the_timeline_holds_every_scene_in_order_with_its_files_and_length(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One two three.|A ship", "Four five.|A sea"))

    factory.render.run(job)

    first, second = rendered_timeline(factory).entries
    assert (first.scene_number, first.start) == (1, 0.0)
    assert first.length == pytest.approx(1.5)  # 1.2 s of words and the 0.3 s tail
    assert (second.scene_number, second.start) == (2, first.length)
    assert second.length == pytest.approx(1.1)
    assert first.picture_path == factory.video_folder / "pictures" / "scene-1.png"
    assert second.voice_path == factory.video_folder / "voice" / "scene-2.wav"
    assert [timing.word for timing in second.word_timings] == ["Four", "five."]


def test_a_finished_video_appears_in_the_output_folder(factory: FactoryLine) -> None:
    result = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    assert len(factory.renderer.calls) == len(factory.finisher.calls) == 1
    record = result.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo.mp4"
    assert (factory.video_folder / record.result).is_file()
    assert factory.finisher.calls[0].arguments == (
        factory.video_folder / "work" / "frames",
        factory.video_folder / "work" / "audio.wav",
        factory.video_folder / "output" / "demo.mp4",
    )


def test_b91_render_side_a_removed_scene_leaves_its_old_records_ignored(
    factory: FactoryLine,
) -> None:
    full = factory.made_before_motion(job_of("One.|A ship", "Two.|A sea"))
    shorter = job_of("One.|A ship").model_copy(update={"records": full.records})

    result = factory.render.run(shorter)

    assert [entry.scene_number for entry in rendered_timeline(factory).entries] == [1]
    assert result.record_for(None, Station.RENDER) is not None


def test_b90_station_side_the_second_run_calls_no_tool(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    second = factory.render.run(first)

    assert len(factory.renderer.calls) == len(factory.finisher.calls) == 1
    assert second == first


def test_b90_station_side_a_changed_voice_line_renders_again(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    changed = job_of("Other.|A ship").model_copy(update={"records": first.records})

    second = factory.render.run(factory.voice.run(changed))

    assert len(factory.renderer.calls) == 2
    assert second.record_for(None, Station.RENDER) != first.record_for(None, Station.RENDER)


def test_a_scene_without_picture_and_voice_records_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    job = job_of("One.|A ship")

    with pytest.raises(UnknownError, match="scene 1"):
        factory.render.run(job)
    assert factory.renderer.calls == []


def test_the_station_names_the_tools_it_used_and_releases_none(factory: FactoryLine) -> None:
    station: StationRunner = factory.render

    assert station.tools_used == (factory.renderer, factory.finisher)
    assert factory.renderer.release_count == 0


def test_a_picture_file_that_vanished_is_an_unknown_error_naming_it(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One.|A ship"))
    (factory.video_folder / "pictures" / "scene-1.png").unlink()

    with pytest.raises(UnknownError, match=r"scene 1: .pictures/scene-1\.png. is gone"):
        factory.render.run(job)


def test_b90_station_side_moving_a_scene_renders_again_in_the_new_order(
    factory: FactoryLine,
) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship", "Two.|A sea")))
    swapped = job_of("One.|A ship", "Two.|A sea")
    swapped = swapped.model_copy(
        update={
            "brief": swapped.brief.model_copy(update={"scenes": swapped.brief.scenes[::-1]}),
            "records": first.records,
        }
    )

    factory.render.run(swapped)

    assert len(factory.renderer.calls) == 2
    assert [entry.scene_number for entry in rendered_timeline(factory).entries] == [2, 1]
