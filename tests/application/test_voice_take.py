"""Tests for the Voice station of a page whose voice is one supplied take (README 123)."""

from pathlib import Path

import pytest
from sample_project import FRONT

from reelfactory.adapters.fakes import FakeAligner, FakeTakeCutter, FakeTextNormalizer
from reelfactory.adapters.local_disk import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.voice_take import VoiceTakeStation
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.media import Pause, TakeSound
from reelfactory.domain.profile import PROFILE_FILES, VoiceTakeSettings

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
TWO_LINES = ("One calm line.", "It is 5 lines.")
SETTINGS = VoiceTakeSettings(
    file="input/voice.mp3",
    quiet_level=0.012,
    shortest_break_seconds=0.6,
    length_tolerance=0.4,
    kept_quiet_seconds=0.1,
)


def job_with_lines(*lines: str, after: Job | None = None) -> Job:
    text = FRONT + "".join(
        f"## Scene {number}\n- Line: {line}\n- Picture: A ship\n\n"
        for number, line in enumerate(lines, start=1)
    )
    records = () if after is None else after.records
    return Job(brief=read_brief(text), records=records)


class Setup:
    """The station with fake tools, on a real folder that holds the take."""

    def __init__(self, root: Path) -> None:
        self.video_folder = root / "videos" / "demo"
        self.take = self.video_folder / SETTINGS.file
        self.cutter = FakeTakeCutter(self.take)
        self.station = VoiceTakeStation(
            FakeTextNormalizer(),
            self.cutter,
            FakeAligner(),
            load_profile("sample", {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}),
            SETTINGS,
            self.video_folder,
            LocalDiskProjectFiles(root),
        )
        self.save_take(TakeSound(total_seconds=5, pauses=(Pause(start=2, end=3),)))

    def save_take(self, sound: TakeSound) -> None:
        self.take.parent.mkdir(parents=True, exist_ok=True)
        self.take.write_text(sound.model_dump_json(), encoding="utf-8")

    def cuts(self) -> list[tuple[object, ...]]:
        return [call.arguments[:2] for call in self.cutter.calls if call.method == "cut"]


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    return Setup(tmp_path)


def test_each_scene_gets_its_file_its_spoken_words_and_their_timings(setup: Setup) -> None:
    job = setup.station.run(job_with_lines(*TWO_LINES))

    record = job.record_for(2, Station.VOICE)
    assert record is not None
    assert record.result == "voice/scene-2.wav"
    assert record.spoken_text == "It is five lines."
    assert [timing.word for timing in record.word_timings] == ["It", "is", "five", "lines."]
    assert setup.cuts() == [(0, 2.1), (2.9, 5)]
    assert (setup.video_folder / "voice" / "scene-1.wav").is_file()


def test_a_second_run_with_the_same_take_cuts_nothing(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))

    assert setup.station.run(first) == first
    assert len(setup.cuts()) == 2


def test_a_replaced_take_is_cut_again(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))
    setup.save_take(TakeSound(total_seconds=6, pauses=(Pause(start=2.4, end=3.4),)))

    second = setup.station.run(first)

    assert setup.cuts()[2:] == [(0, 2.5), (3.3, 6)]
    assert second.record_for(1, Station.VOICE) != first.record_for(1, Station.VOICE)


def test_a_line_changed_after_the_take_stops_and_names_its_scene(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))
    changed = job_with_lines(TWO_LINES[0], "It is 6 lines.", after=first)

    with pytest.raises(NothingUsableError, match=r"\(scene 2\): make a new take"):
        setup.station.run(changed)
    assert len(setup.cuts()) == 2


def test_a_scene_taken_away_after_the_take_stops_too(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))

    with pytest.raises(NothingUsableError, match="lines changed after the voice take was made: "):
        setup.station.run(job_with_lines(TWO_LINES[0], after=first))


def test_a_changed_line_with_a_new_take_is_cut(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))
    setup.save_take(TakeSound(total_seconds=5.5, pauses=(Pause(start=2, end=3),)))

    second = setup.station.run(job_with_lines(TWO_LINES[0], "It is 6 lines.", after=first))

    record = second.record_for(2, Station.VOICE)
    assert record is not None
    assert record.spoken_text == "It is six lines."


def test_a_long_pause_left_inside_a_line_is_flagged(setup: Setup) -> None:
    setup.save_take(
        TakeSound(total_seconds=6, pauses=(Pause(start=1, end=2), Pause(start=3, end=4)))
    )

    job = setup.station.run(job_with_lines(*TWO_LINES))

    flags = [flag for record in job.records for flag in record.flags]
    assert [(flag.scene_number, flag.what) for flag in flags] == [
        (1, "a long pause inside the line")
    ]


def test_the_station_names_the_tools_it_used(setup: Setup) -> None:
    assert setup.cutter in setup.station.tools_used
    assert len(setup.station.tools_used) == 3


def sound_of(setup: Setup, number: int) -> Path:
    return setup.video_folder / "voice" / f"scene-{number}.wav"


def without_file_keys(job: Job) -> Job:
    """The job as an older build saved it: no fingerprint of the sound file in its records."""
    for record in job.records:
        old = {
            key: value
            for key, value in record.made_from.items()
            if not key.startswith("file.voice/")
        }
        job = job.with_record(record.model_copy(update={"made_from": old}))
    return job


def test_b31_a_new_record_holds_the_fingerprint_of_its_sound_file(setup: Setup) -> None:
    job = setup.station.run(job_with_lines(*TWO_LINES))

    record = job.record_for(2, Station.VOICE)
    assert record is not None
    assert "file.voice/scene-2.wav" in record.made_from


def test_b90_a_deleted_sound_file_is_cut_again_without_a_new_take(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))
    sound_of(setup, 1).unlink()

    second = setup.station.run(first)

    assert len(setup.cuts()) == 4
    assert sound_of(setup, 1).is_file()
    assert second.records == first.records


def test_b90_a_swapped_sound_file_is_noticed_and_cut_again(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))
    sound_of(setup, 2).write_bytes(b"swapped by hand")

    setup.station.run(first)

    assert len(setup.cuts()) == 4


def test_b90_an_old_job_with_its_files_in_place_makes_nothing(setup: Setup) -> None:
    old = without_file_keys(setup.station.run(job_with_lines(*TWO_LINES)))

    assert setup.station.run(old) == old
    assert len(setup.cuts()) == 2


def test_b90_an_old_job_with_one_file_deleted_is_cut_again_and_ends_well(setup: Setup) -> None:
    old = without_file_keys(setup.station.run(job_with_lines(*TWO_LINES)))
    sound_of(setup, 1).unlink()

    again = setup.station.run(old)

    assert len(setup.cuts()) == 4
    assert setup.station.run(again) == again


def test_b90_an_unchanged_new_job_makes_nothing_on_a_rerun(setup: Setup) -> None:
    first = setup.station.run(job_with_lines(*TWO_LINES))

    assert setup.station.run(first) == first
    assert len(setup.cuts()) == 2
