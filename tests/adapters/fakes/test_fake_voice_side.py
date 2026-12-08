"""What is special to the voice-side fakes: digits, make-nothing, time, broken job files."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from reelfactory.adapters.fakes import (
    FakeClock,
    FakeJobStore,
    FakeSpeechSynthesizer,
    FakeTextNormalizer,
)
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.domain.errors import NumberCannotBeSaidError, UnknownError

START = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("0", "zero"),
        ("in 2 days", "in two days"),
        ("21 boats", "twenty-one boats"),
        ("999.", "nine hundred ninety-nine."),
        ("100", "one hundred"),
        ("৩৫০ টাকা", "three hundred fifty টাকা"),
    ],
)
def test_the_fake_normalizer_spells_simple_whole_numbers(written: str, spoken: str) -> None:
    assert FakeTextNormalizer().to_spoken(written).text == spoken


@pytest.mark.parametrize("unknown", ["1000", "3.5", "1,000", "২০২৮"])
def test_the_fake_normalizer_refuses_a_number_it_does_not_know(unknown: str) -> None:
    with pytest.raises(NumberCannotBeSaidError, match=unknown):
        FakeTextNormalizer().to_spoken(f"in {unknown} we left")


@pytest.mark.parametrize("written", ["x²", "step ①"])
def test_the_fake_normalizer_refuses_digits_its_number_finder_misses(written: str) -> None:
    with pytest.raises(NumberCannotBeSaidError):
        FakeTextNormalizer().to_spoken(written)


def test_the_fake_normalizer_makes_a_number_with_its_punctuation_one_piece() -> None:
    line = FakeTextNormalizer().to_spoken("in 999. Go")
    assert [(piece.written, piece.spoken) for piece in line.pieces] == [
        ("in", "in"),
        ("999.", "nine hundred ninety-nine."),
        ("Go", "Go"),
    ]


def test_the_fake_normalizer_records_the_lines_it_was_asked() -> None:
    normalizer = FakeTextNormalizer()
    normalizer.to_spoken("one 1")
    assert normalizer.calls == [Call("to_spoken", ("one 1",))]


@pytest.mark.parametrize("text", ["in 2028", "৩৫০ টাকা", "page ٣"])
def test_the_fake_voice_refuses_a_digit_of_any_script(text: str, tmp_path: Path) -> None:
    output = tmp_path / "line.wav"
    with pytest.raises(ValueError, match="never receives digits"):
        FakeSpeechSynthesizer().speak(text, None, output)
    assert not output.exists()


def test_the_fake_voice_records_everything_it_was_asked(tmp_path: Path) -> None:
    voice = FakeSpeechSynthesizer()
    output = tmp_path / "a.wav"
    voice.speak("hello", "warm", output)
    assert voice.calls == [Call("speak", ("hello", "warm", output))]


def test_b94_groundwork_the_fake_voice_can_make_nothing(tmp_path: Path) -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    voice = FakeSpeechSynthesizer()
    voice.make_nothing_next(2)
    outputs = [tmp_path / f"{number}.wav" for number in range(3)]
    answers = [voice.speak("hello", None, output) for output in outputs]
    assert answers == [False, False, True]
    assert [output.exists() for output in outputs] == [False, False, True]


def test_b93_groundwork_the_fake_clock_moves_at_once_and_records_the_wait() -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    clock = FakeClock(START)
    later = START + timedelta(hours=2)
    clock.wait_until(later)
    assert clock.now() == later
    assert clock.waits == [later]


def test_the_fake_clock_never_goes_backwards() -> None:
    clock = FakeClock(START)
    earlier = START - timedelta(hours=1)
    clock.wait_until(earlier)
    assert clock.now() == START
    assert clock.waits == [earlier]


def test_the_fake_clock_refuses_a_naive_start() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        FakeClock(datetime(2026, 12, 8, 9, 0))


def test_a_broken_job_file_raises_unknown_error() -> None:
    store = FakeJobStore()
    folder = Path("/project/videos/demo")
    store.texts[folder] = "{not json"
    with pytest.raises(UnknownError, match="demo"):
        store.load(folder)
