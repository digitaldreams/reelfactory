"""Tests for the Voice station: spoken text without digits, word timings, and B90 (station side)."""

from pathlib import Path

import pytest

from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.adapters.fakes import FakeAligner, FakeSpeechSynthesizer, FakeTextNormalizer
from reelfactory.adapters.local_disk import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.station import StationRunner
from reelfactory.application.voice import VoiceStation
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'


def job_with_lines(*lines: str) -> Job:
    text = FRONT + "".join(
        f"## Scene {number}\n- Line: {line}\n- Picture: A ship\n\n"
        for number, line in enumerate(lines, start=1)
    )
    return Job(brief=read_brief(text))


class Setup:
    """The fake voice tools and a station built from them."""

    def __init__(self, root: Path, voice_choice: str = "") -> None:
        texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
        texts[SETTINGS_FILE] += voice_choice
        self.video_folder = root / "videos" / "demo"
        self.normalizer = FakeTextNormalizer()
        self.synthesizer = FakeSpeechSynthesizer()
        self.aligner = FakeAligner()
        self.station = VoiceStation(
            self.normalizer,
            self.synthesizer,
            self.aligner,
            load_profile("sample", texts),
            self.video_folder,
            LocalDiskProjectFiles(root),
        )

    def spoken_texts(self) -> list[object]:
        return [call.arguments[0] for call in self.synthesizer.calls]


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    return Setup(tmp_path)


def test_the_voice_receives_no_digits_and_the_timings_land_in_the_record(setup: Setup) -> None:
    result = setup.station.run(job_with_lines("It costs 350 dollars."))

    assert setup.spoken_texts() == ["It costs three hundred fifty dollars."]
    record = result.record_for(1, Station.VOICE)
    assert record is not None
    assert record.result == "voice/scene-1.wav"
    assert [timing.word for timing in record.word_timings] == [
        "It",
        "costs",
        "three",
        "hundred",
        "fifty",
        "dollars.",
    ]
    assert record.spoken_text == "It costs three hundred fifty dollars."
    assert record.spoken_line is not None
    number_piece = record.spoken_line.pieces[2]
    assert (number_piece.written, number_piece.spoken) == ("350", "three hundred fifty")
    assert (setup.video_folder / record.result).is_file()


def test_b90_station_side_the_second_run_on_the_same_job_calls_no_tool(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines."))
    calls = len(setup.synthesizer.calls)

    second = setup.station.run(first)

    assert len(setup.synthesizer.calls) == calls == 2
    assert len(setup.normalizer.calls) == 2
    assert len(setup.aligner.calls) == 2
    assert second == first


def test_b90_station_side_changing_one_line_respeaks_only_that_line(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines."))
    changed = job_with_lines("One line.", "Three lines.").model_copy(
        update={"records": first.records}
    )

    second = setup.station.run(changed)

    assert setup.spoken_texts() == ["One line.", "Two lines.", "Three lines."]
    assert second.record_for(1, Station.VOICE) == first.record_for(1, Station.VOICE)
    assert second.record_for(2, Station.VOICE) != first.record_for(2, Station.VOICE)


def test_a_voice_that_makes_nothing_leaves_the_scene_with_nothing_usable(
    setup: Setup,
) -> None:
    setup.synthesizer.make_nothing_next()
    with pytest.raises(NothingUsableError, match="scene 1"):
        setup.station.run(job_with_lines("One line."))
    assert setup.aligner.calls == []


def test_the_station_names_the_tools_it_used_and_releases_none(setup: Setup) -> None:
    station: StationRunner = setup.station
    station.run(job_with_lines("One line."))

    assert station.tools_used == (setup.normalizer, setup.synthesizer, setup.aligner)
    assert setup.synthesizer.release_count == 0


def test_b32_the_voice_gets_the_rewritten_word_and_the_screen_keeps_the_spelling(
    tmp_path: Path,
) -> None:
    """The label never passes through the normalizer, so it keeps its spelling and digits."""
    text = FRONT + (
        "## Scene 1\n- Line: The ships left Chittagong in 2028.\n- Picture: A ship\n"
        "- Text: Chittagong 2028\n\n"
    )
    job = Job(brief=read_brief(text))
    setup = Setup(tmp_path)
    station = VoiceStation(
        EnglishTextNormalizer(["Chittagong = Chit-ta-gong"]),
        setup.synthesizer,
        setup.aligner,
        load_profile("sample", {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}),
        setup.video_folder,
        LocalDiskProjectFiles(tmp_path),
    )

    result = station.run(job)

    assert setup.spoken_texts() == ["The ships left Chit-ta-gong in twenty twenty-eight."]
    assert result.brief.scenes[0].labels[0].text == "Chittagong 2028"


def test_b30_each_scene_gets_one_audio_file_in_the_voice_folder(setup: Setup) -> None:
    setup.station.run(job_with_lines("One line.", "Two lines.", "Three lines."))

    files = sorted(path.name for path in (setup.video_folder / "voice").iterdir())
    assert files == ["scene-1.wav", "scene-2.wav", "scene-3.wav"]


def test_b31_editing_one_line_respeaks_one_file(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines.", "Three lines."))
    changed = job_with_lines("One line.", "Two lines.", "Four lines.").model_copy(
        update={"records": first.records}
    )

    setup.station.run(changed)

    assert setup.spoken_texts()[3:] == ["Four lines."]


def test_b31_changing_a_voice_option_respeaks_every_file(tmp_path: Path) -> None:
    """The voice's options are part of what a file was made from."""
    options = '\n[adapters.speech_synthesizer.options]\nvoice = "{voice}"\n'
    old_voice = Setup(tmp_path / "old", options.format(voice="Hugh"))
    first = old_voice.station.run(job_with_lines("One line.", "Two lines."))
    new_voice = Setup(tmp_path / "new", options.format(voice="Imogen"))

    second = new_voice.station.run(first)

    assert new_voice.spoken_texts() == ["One line.", "Two lines."]
    assert second.record_for(1, Station.VOICE) != first.record_for(1, Station.VOICE)


def sound_of(setup: Setup, number: int) -> Path:
    return setup.video_folder / "voice" / f"scene-{number}.wav"


def without_file_keys(job: Job) -> Job:
    """The job as an older build saved it: no fingerprint of the sound file in its records."""
    for record in job.records:
        old = {key: value for key, value in record.made_from.items() if not key.startswith("file.")}
        job = job.with_record(record.model_copy(update={"made_from": old}))
    return job


def test_b31_a_new_record_holds_the_fingerprint_of_its_sound_file(setup: Setup) -> None:
    job = setup.station.run(job_with_lines("One line."))

    record = job.record_for(1, Station.VOICE)
    assert record is not None
    assert "file.voice/scene-1.wav" in record.made_from


def test_b90_a_deleted_sound_file_is_spoken_again_for_that_line_only(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines."))
    sound_of(setup, 1).unlink()

    second = setup.station.run(first)

    assert setup.spoken_texts() == ["One line.", "Two lines.", "One line."]
    assert sound_of(setup, 1).is_file()
    assert second.record_for(2, Station.VOICE) == first.record_for(2, Station.VOICE)


def test_b90_a_swapped_sound_file_is_noticed_and_spoken_again(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines."))
    sound_of(setup, 2).write_bytes(b"swapped by hand")

    setup.station.run(first)

    assert setup.spoken_texts() == ["One line.", "Two lines.", "Two lines."]


def test_b90_an_old_job_with_its_files_in_place_makes_nothing(setup: Setup) -> None:
    old = without_file_keys(setup.station.run(job_with_lines("One line.", "Two lines.")))
    calls = len(setup.synthesizer.calls)

    assert setup.station.run(old) == old
    assert len(setup.synthesizer.calls) == calls


def test_b90_an_old_job_with_one_file_deleted_speaks_that_line_and_ends_well(
    setup: Setup,
) -> None:
    old = without_file_keys(setup.station.run(job_with_lines("One line.", "Two lines.")))
    sound_of(setup, 2).unlink()

    again = setup.station.run(old)

    assert setup.spoken_texts()[2:] == ["Two lines."]
    assert sound_of(setup, 2).is_file()
    assert again.record_for(1, Station.VOICE) == old.record_for(1, Station.VOICE)
    assert setup.station.run(again) == again


def test_b90_an_unchanged_new_job_makes_nothing_on_a_rerun(setup: Setup) -> None:
    first = setup.station.run(job_with_lines("One line.", "Two lines."))

    assert setup.station.run(first) == first
    assert len(setup.synthesizer.calls) == 2
