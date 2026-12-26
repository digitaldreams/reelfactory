"""Tests for the pipeline: B90, B91, B92 and B97 across a whole run, and saving the job."""

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from factory_line import HOOK_PAINTS, RUN_START, FactoryLine

from reelfactory.adapters.fakes import FakeImageGenerator, FakePictureInspector
from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import NotEnoughSpaceError, UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.timeline import Timeline
from reelfactory.ports.tool import Tool

SCENE_ONE = "One two three.|A ship|Slow zoom"
SCENE_TWO = "Four five.|A sea"


class Spy:
    """A test station that does one action, uses the given tools and changes nothing in the job."""

    def __init__(self, action: Callable[[], None], tools: tuple[Tool, ...] = ()) -> None:
        self._action = action
        self._tools = tools

    @property
    def name(self) -> Station:
        return Station.VALIDATE

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return self._tools

    def run(self, job: Job) -> Job:
        self._action()
        return job


class Probe:
    """Wraps a real station and notes how often each fake was released when it started and ended.

    The count at the end is taken inside the run, before the pipeline's own release, so the
    difference is what the station released itself (README 145).
    """

    def __init__(self, station: StationRunner, fakes: tuple[FakeTool, ...]) -> None:
        self._station = station
        self._fakes = fakes
        self.release_counts_at_start: list[int] = []
        self.release_counts_at_end: list[int] = []

    @property
    def name(self) -> Station:
        return self._station.name

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return self._station.tools_used

    def run(self, job: Job) -> Job:
        self.release_counts_at_start = [fake.release_count for fake in self._fakes]
        result = self._station.run(job)
        self.release_counts_at_end = [fake.release_count for fake in self._fakes]
        return result


def fail() -> None:
    raise UnknownError("boom")


def total_calls(factory: FactoryLine) -> int:
    fakes = (factory.painter, factory.synthesizer, factory.animator, factory.renderer)
    return sum(len(fake.calls) for fake in (*fakes, factory.finisher))


def test_b90_a_changed_line_respeaks_only_that_scene_and_renders_again(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    factory.run()
    first_spoken = len(factory.synthesizer.calls)

    factory.write_brief(SCENE_ONE, "Six seven eight.|A sea")
    factory.run()

    assert first_spoken == 2
    assert len(factory.synthesizer.calls) == 3
    assert factory.synthesizer.calls[-1].arguments[0] == "Six seven eight."
    assert len(factory.painter.calls) == HOOK_PAINTS + 1
    assert len(factory.animator.calls) == 1
    assert len(factory.renders) == 2


def test_b90_a_changed_description_makes_that_picture_and_its_clip_again(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    factory.run()

    factory.write_brief("One two three.|A harbour|Slow zoom", SCENE_TWO)
    factory.run()

    assert len(factory.painter.calls) == 2 * HOOK_PAINTS + 1  # the hook is painted again
    assert len(factory.animator.calls) == 2
    assert len(factory.renders) == 2
    assert len(factory.synthesizer.calls) == 2


def test_b90_a_second_run_with_nothing_changed_calls_no_tool(factory: FactoryLine) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    first = factory.run()
    calls_before = total_calls(factory)

    second = factory.run()

    assert total_calls(factory) == calls_before
    assert second.records == first.records


def test_b91_a_removed_scene_blocks_nothing_and_no_tool_works_for_it(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    factory.run()
    calls_before = total_calls(factory)

    factory.write_brief(SCENE_ONE)
    job = factory.run()

    assert len(factory.synthesizer.calls) == 2
    assert len(factory.painter.calls) == HOOK_PAINTS + 1
    assert len(factory.renders) == 2  # the video changed, so it is made again
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    assert [entry.scene_number for entry in timeline.entries] == [1]
    # preview, render, finish, look sheet, the check's contact sheet and the review's two sheets
    assert total_calls(factory) == calls_before + 7
    assert job.record_for(2, Station.VOICE) is not None  # kept, but nobody reads it


def test_b92_the_run_uses_the_brief_copy_taken_at_the_start(factory: FactoryLine) -> None:
    factory.write_brief(SCENE_ONE)

    def edit_the_brief() -> None:
        factory.write_brief("Edited line.|A different picture")

    stations = factory.stations()
    stations.insert(1, Spy(edit_the_brief))  # after Validate, before Pictures
    job = factory.run(stations)

    assert job.brief.scenes[0].line == "One two three."
    assert factory.synthesizer.calls[0].arguments[0] == "One two three."
    assert "different" not in str(factory.painter.calls[0].arguments)
    assert "Edited line." in factory.brief_path.read_text(encoding="utf-8")


def test_b97_each_tool_is_released_right_after_its_station_and_not_before(
    factory: FactoryLine,
) -> None:
    """The pipeline releases after a station; a station lets go only of its own painter (B24)."""
    factory.write_brief(SCENE_ONE)
    probes = [Probe(station, factory.tool_fakes) for station in factory.stations()]
    painters = (factory.painter, factory.changer)

    factory.run(list(probes))

    # The renderer serves two stations (Validate and Render), so it is released after each.
    released_by_pipeline: list[Tool] = []
    released_by_stations: list[int] = [0] * len(factory.tool_fakes)
    for probe in probes:
        expected = [
            released_by_pipeline.count(fake) + released_by_stations[index]
            for index, fake in enumerate(factory.tool_fakes)
        ]
        assert probe.release_counts_at_start == expected
        for index, fake in enumerate(factory.tool_fakes):
            own = probe.release_counts_at_end[index] - probe.release_counts_at_start[index]
            assert own == 0 or fake in painters  # nothing else is released in the middle
            released_by_stations[index] += own
        released_by_pipeline.extend(probe.tools_used)
    assert [fake.release_count for fake in factory.tool_fakes] == [
        released_by_pipeline.count(fake) + released_by_stations[index]
        for index, fake in enumerate(factory.tool_fakes)
    ]
    assert all(fake in released_by_pipeline for fake in factory.tool_fakes)  # each has a station


def test_b97_tools_are_released_when_their_station_raises(factory: FactoryLine) -> None:
    factory.write_brief(SCENE_ONE)
    stations: list[StationRunner] = [Spy(fail, tools=(factory.painter,))]

    with pytest.raises(UnknownError):
        factory.run(stations)

    assert factory.painter.release_count == 1


def test_the_job_gets_this_runs_start_time_from_the_clock(factory: FactoryLine) -> None:
    factory.write_brief(SCENE_ONE)
    first = factory.run()
    factory.clock.wait_until(factory.clock.now() + timedelta(hours=1))

    second = factory.run()

    assert first.started_at == RUN_START
    assert second.started_at == RUN_START + timedelta(hours=1)


def test_the_job_is_saved_after_each_station(factory: FactoryLine) -> None:
    factory.write_brief(SCENE_ONE)
    stations = factory.stations()[:4]  # Validate, Pictures, Changes, Voice
    stations.append(Spy(fail))

    with pytest.raises(UnknownError):
        factory.run(stations)

    saved = factory.job_store.load(factory.video_folder)
    assert saved is not None
    assert saved.record_for(1, Station.PICTURES) is not None
    assert saved.record_for(1, Station.VOICE) is not None
    assert saved.record_for(None, Station.RENDER) is None


def test_b109_a_full_disk_stops_before_drawing_with_the_pictures_and_voice_saved(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE)
    factory.files.free_bytes = 0

    with pytest.raises(NotEnoughSpaceError):
        factory.run()

    saved = factory.job_store.load(factory.video_folder)
    assert saved is not None
    assert saved.record_for(1, Station.PICTURES) is not None
    assert saved.record_for(1, Station.VOICE) is not None
    assert saved.record_for(None, Station.RENDER) is None
    assert factory.renderer.calls == []

    factory.files.free_bytes = 10**15
    painted_before = len(factory.painter.calls)
    factory.run()
    assert len(factory.painter.calls) == painted_before  # the rerun is quick: nothing painted again


class NewPaintingEveryTime(FakeImageGenerator):
    """A painter whose every painting differs, as a real one's would."""

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        made = super().generate(description, style_prompt, output_path)
        output_path.write_bytes(f"{description} #{len(self.calls)}".encode())
        return made


def test_114_a_deleted_picture_is_painted_again_and_the_video_follows_but_not_its_clip(
    factory: FactoryLine,
) -> None:
    factory.painter = NewPaintingEveryTime()
    factory.pictures = PicturesStation(
        factory.painter,
        factory.vision,
        FakePictureInspector(),
        factory.profile,
        factory.video_folder,
        factory.files,
        factory.progress,
    )
    factory.write_brief("One two three.|A ship", "Four five.|A sea|Slow zoom")
    factory.run()
    paints, clips, renders = (
        len(factory.painter.calls),
        len(factory.animator.calls),
        len(factory.renders),
    )
    (factory.video_folder / "pictures" / "scene-2-1.png").unlink()

    factory.run()

    assert [call.arguments[0] for call in factory.painter.calls[paints:]] == ["A sea"]
    assert len(factory.animator.calls) == clips  # filmed from the same words (README 124)
    assert len(factory.renders) == renders + 1


class OldBuildVoice:
    """The Voice station as an older build ran it: its records have no sound file fingerprint.

    Everything after it (Render's `depends.voice.<n>`, and what depends on Render) is then made
    honestly from the stripped records, as the owner's built reels were.
    """

    def __init__(self, station: StationRunner) -> None:
        self._station = station

    @property
    def name(self) -> Station:
        return self._station.name

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return self._station.tools_used

    def run(self, job: Job) -> Job:
        job = self._station.run(job)
        for record in job.records:
            if record.station is Station.VOICE:
                stripped = {k: v for k, v in record.made_from.items() if not k.startswith("file.")}
                job = job.with_record(record.model_copy(update={"made_from": stripped}))
        return job


def run_as_an_older_build(factory: FactoryLine) -> None:
    """One full run whose Voice station saves old-style records."""
    stations = [
        OldBuildVoice(station) if station is factory.voice else station
        for station in factory.stations()
    ]
    factory.run(stations)


def test_b90_an_old_job_with_its_voice_files_in_place_renders_nothing_again(
    factory: FactoryLine,
) -> None:
    """Protects the built reels: a job saved before the sound file's fingerprint stays good."""
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    run_as_an_older_build(factory)
    calls_before = total_calls(factory)

    factory.run()

    assert total_calls(factory) == calls_before


def test_b90_an_old_job_with_one_voice_file_deleted_speaks_it_and_renders_again(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    run_as_an_older_build(factory)
    renders = len(factory.renders)
    (factory.video_folder / "voice" / "scene-1.wav").unlink()

    factory.run()

    assert len(factory.synthesizer.calls) == 3
    assert len(factory.renders) == renders + 1


# --- B110: the pipeline says when a station starts and when it is done ---


def test_b110_a_whole_run_says_every_stations_start_and_done_and_the_pictures(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)

    factory.run()

    options = factory.profile.settings.pictures.options
    assert factory.progress.lines == [
        "validate: started",
        "validate: done",
        "pictures: started",
        "scene 1, option 1: painted (picture 1 of 2)",
        "scene 2, option 1: painted (picture 2 of 2)",
        "checking 2 pictures",
        # the hook is painted in every option, one picture alone in each later round
        *[
            line
            for number in range(2, options + 1)
            for line in (
                f"scene 1, option {number}: painted (picture 1 of 1)",
                "checking 1 picture",
            )
        ],
        "pictures: done",
        *[
            f"{name}: {what}"
            for name in ("changes", "voice", "motion", "render", "check", "review", "report")
            for what in ("started", "done")
        ],
    ]


def test_b110_a_rerun_with_nothing_to_do_says_only_the_stations_lines(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE, SCENE_TWO)
    factory.run()
    factory.progress.lines.clear()

    factory.run()

    assert factory.progress.lines == [
        f"{name}: {what}"
        for name in (
            "validate",
            "pictures",
            "changes",
            "voice",
            "motion",
            "render",
            "check",
            "review",
            "report",
        )
        for what in ("started", "done")
    ]


def test_b110_a_station_that_raises_has_a_start_line_and_no_done_line(
    factory: FactoryLine,
) -> None:
    factory.write_brief(SCENE_ONE)

    with pytest.raises(UnknownError):
        factory.run([Spy(fail)])

    assert factory.progress.lines == ["validate: started"]
