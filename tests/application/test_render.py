"""Tests for the Render station: the timeline, the finished video, B91 (render side), B90."""

from pathlib import Path

import pytest
from factory_line import SAMPLE, FactoryLine, job_of
from finish_parts import targets_of

from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.station import StationRunner
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.domain.errors import NotEnoughSpaceError, UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE
from reelfactory.domain.timeline import Timeline, frames_size_bytes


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
    assert first.picture_path == factory.video_folder / "pictures" / "scene-1-1.png"
    assert second.voice_path == factory.video_folder / "voice" / "scene-2.wav"
    assert [timing.word for timing in second.word_timings] == ["Four", "five."]


def test_a_finished_video_appears_in_the_output_folder(factory: FactoryLine) -> None:
    result = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    assert len(factory.renders) == len(factory.finisher.calls) == 1
    record = result.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-1.mp4"
    assert (factory.video_folder / record.result).is_file()
    assert factory.finisher.calls[0].arguments == (
        factory.video_folder / "work" / "frames",
        factory.video_folder / "work" / "audio.wav",
        factory.video_folder / "output" / "demo-1.mp4",
        30,  # the sample profile's frame rate
        targets_of(),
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

    assert len(factory.renders) == len(factory.finisher.calls) == 1
    assert second == first


def test_b90_station_side_a_changed_voice_line_renders_again(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    changed = job_of("Other.|A ship").model_copy(update={"records": first.records})

    second = factory.render.run(factory.voice.run(changed))

    assert len(factory.renders) == 2
    assert second.record_for(None, Station.RENDER) != first.record_for(None, Station.RENDER)


def test_b56_b90_a_changed_finish_target_finishes_the_video_again(
    factory: FactoryLine,
) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    texts[SETTINGS_FILE] = texts[SETTINGS_FILE].replace("max_megabytes = 80", "max_megabytes = 50")
    stricter = RenderStation(
        factory.renderer,
        factory.finisher,
        load_profile("sample", texts),
        factory.video_folder,
        factory.files,
    )

    stricter.run(first)

    assert len(factory.finisher.calls) == 2
    second_call = factory.finisher.calls[1]
    assert second_call.method == "finish"
    *_, targets_asked_for = second_call.arguments
    assert targets_asked_for == targets_of(max_megabytes=50)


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
    (factory.video_folder / "pictures" / "scene-1-1.png").unlink()

    with pytest.raises(UnknownError, match=r"scene 1: .pictures/scene-1-1\.png. is gone"):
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

    assert len(factory.renders) == 2
    assert [entry.scene_number for entry in rendered_timeline(factory).entries] == [2, 1]


def test_b57_the_preview_is_asked_for_before_the_render_and_lies_in_the_video_folder(
    factory: FactoryLine, monkeypatch: pytest.MonkeyPatch
) -> None:
    preview = factory.video_folder / "preview.png"
    preview_seen_by_render: list[bool] = []
    real_render = factory.renderer.render

    def render_and_look_for_preview(timeline: Timeline, frames: Path, audio: Path) -> None:
        preview_seen_by_render.append(preview.is_file())
        real_render(timeline, frames, audio)

    monkeypatch.setattr(factory.renderer, "render", render_and_look_for_preview)

    factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    assert preview_seen_by_render == [True]
    methods = [call.method for call in factory.renderer.calls]
    assert methods == ["make_preview_sheet", "render", "make_look_sheet"]
    assert factory.renderer.calls[0].arguments[1] == preview
    assert preview.is_file()
    assert (factory.video_folder / "output" / "demo-1.mp4").is_file()


def test_b58_one_look_sheet_lies_next_to_the_video(factory: FactoryLine) -> None:
    factory.render.run(factory.made_before_motion(job_of("One.|A ship", "Two.|A sea")))

    look_calls = [call for call in factory.renderer.calls if call.method == "make_look_sheet"]
    assert len(look_calls) == 1
    assert look_calls[0].arguments[1:] == (
        factory.video_folder / "work" / "frames",
        factory.video_folder / "output" / "demo-1-look.png",
    )
    assert sorted(path.name for path in (factory.video_folder / "output").iterdir()) == [
        "demo-1-look.png",
        "demo-1.mp4",
    ]


def test_the_timeline_carries_the_profile_sheet_numbers(factory: FactoryLine) -> None:
    factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    sheets = rendered_timeline(factory).sheets
    assert sheets.preview_moments == (0.3, 0.85)
    assert (sheets.look_columns, sheets.look_rows, sheets.picture_width) == (4, 3, 270)


def output_names(factory: FactoryLine) -> list[str]:
    return sorted(path.name for path in (factory.video_folder / "output").iterdir())


def rebuilt_with_line(factory: FactoryLine, first: Job, line: str = "Other.") -> Job:
    """Change the spoken line, which counts in "made from", and run the station again."""
    changed = job_of(f"{line}|A ship").model_copy(update={"records": first.records})
    return factory.render.run(factory.voice.run(changed))


def test_b98_a_rebuild_keeps_the_earlier_video(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    second = rebuilt_with_line(factory, first)

    record = second.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-2.mp4"
    assert output_names(factory) == [
        "demo-1-look.png",
        "demo-1.mp4",
        "demo-2-look.png",
        "demo-2.mp4",
    ]


def test_b98_a_rerun_that_changes_nothing_makes_no_new_file(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))

    factory.render.run(first)

    assert output_names(factory) == ["demo-1-look.png", "demo-1.mp4"]


def test_b98_deleting_old_files_by_hand_never_reuses_a_number(factory: FactoryLine) -> None:
    job = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    job = rebuilt_with_line(factory, job, "Two.")
    job = rebuilt_with_line(factory, job, "Three.")
    for path in (factory.video_folder / "output").iterdir():
        path.unlink()

    fourth = rebuilt_with_line(factory, job, "Four.")

    record = fourth.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-4.mp4"
    assert output_names(factory) == ["demo-4-look.png", "demo-4.mp4"]


def test_b98_a_number_whose_file_exists_is_skipped(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One.|A ship"))
    output = factory.video_folder / "output"
    output.mkdir()
    (output / "demo-1.mp4").write_bytes(b"liked")
    (output / "demo-2.mp4").write_bytes(b"liked too")

    result = factory.render.run(job)

    record = result.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-3.mp4"
    assert (output / "demo-1.mp4").read_bytes() == b"liked"
    assert (output / "demo-2.mp4").read_bytes() == b"liked too"


def test_readme_65_a_recorded_video_deleted_by_hand_is_built_again(
    factory: FactoryLine,
) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    (factory.video_folder / "output" / "demo-1.mp4").unlink()

    second = factory.render.run(first)

    assert len(factory.renders) == 2
    record = second.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-2.mp4"
    assert (factory.video_folder / record.result).is_file()


def test_an_old_record_without_a_number_starts_the_count_at_one(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One.|A ship")))
    first_record = first.record_for(None, Station.RENDER)
    assert first_record is not None
    old = first_record.model_copy(update={"result": "output/demo.mp4"})
    job = first.with_record(old)

    result = factory.render.run(job)

    record = result.record_for(None, Station.RENDER)
    assert record is not None
    assert record.result == "output/demo-2.mp4"  # demo-1.mp4 exists from the first build


# --- T17.2: the free disk space is asked before anything is drawn (B109) ---


def frames_need(factory: FactoryLine, job: Job) -> int:
    """What the frames of this job can need, worked out the way the station does."""
    builder = TimelineBuilder(factory.profile, factory.video_folder, factory.files)
    return frames_size_bytes(builder.build(job))


def test_b109_too_little_space_stops_before_the_preview_and_the_first_frame(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One two three.|A ship"))
    need = frames_need(factory, job)
    factory.files.free_bytes = need - 1

    with pytest.raises(NotEnoughSpaceError) as stopped:
        factory.render.run(job)

    assert (stopped.value.needed_bytes, stopped.value.disk_free_bytes) == (need, need - 1)
    assert factory.renderer.calls == []
    assert factory.finisher.calls == []


def test_b109_exactly_enough_space_is_allowed(factory: FactoryLine) -> None:
    job = factory.made_before_motion(job_of("One two three.|A ship"))
    factory.files.free_bytes = frames_need(factory, job)

    factory.render.run(job)

    assert len(factory.renders) == 1


def test_b109_a_rebuild_that_fits_only_because_its_old_frames_go_is_allowed(
    factory: FactoryLine,
) -> None:
    job = factory.made_before_motion(job_of("One two three.|A ship"))
    old_frames = factory.video_folder / "work" / "frames" / "frame-000001.png"
    old_frames.parent.mkdir(parents=True)
    old_frames.write_bytes(b"x" * 1000)
    need = frames_need(factory, job)

    factory.files.free_bytes = need - 1001
    with pytest.raises(NotEnoughSpaceError):
        factory.render.run(job)
    assert factory.renderer.calls == []

    factory.files.free_bytes = need - 1000
    factory.render.run(job)
    assert len(factory.renders) == 1


def test_b109_an_up_to_date_video_asks_nothing_and_is_not_stopped_by_a_full_disk(
    factory: FactoryLine,
) -> None:
    first = factory.render.run(factory.made_before_motion(job_of("One two three.|A ship")))
    factory.files.free_bytes = 0

    second = factory.render.run(first)

    assert second == first
    assert len(factory.renders) == 1
