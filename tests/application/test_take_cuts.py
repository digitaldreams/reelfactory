"""Tests for cutting one voice take into lines (README 123). A word of 8 letters weighs 10."""

import pytest

from reelfactory.application.take_cuts import choose_cuts
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.media import Pause, TakeSound
from reelfactory.domain.profile import VoiceTakeSettings

SETTINGS = VoiceTakeSettings(
    file="input/voice.mp3",
    quiet_level=0.012,
    shortest_break_seconds=0.6,
    length_tolerance=0.3,
    kept_quiet_seconds=0.1,
)
WORD = "eightlet"  # said in one second in these takes


def take(*parts: float) -> TakeSound:
    """Talk, pause, talk, pause, ... in seconds, starting with talk."""
    clock = 0.0
    pauses: list[Pause] = []
    for position, seconds in enumerate(parts):
        if position % 2 == 1:
            pauses.append(Pause(start=clock, end=clock + seconds))
        clock += seconds
    return TakeSound(total_seconds=clock, pauses=tuple(pauses))


def line_of(words: int) -> str:
    return " ".join([WORD] * words)


def times(lines: list[str], sound: TakeSound) -> list[tuple[float, float]]:
    return [(round(cut.start, 2), round(cut.end, 2)) for cut in choose_cuts(lines, sound, SETTINGS)]


def test_each_line_gets_its_stretch_with_a_little_quiet_around_it() -> None:
    sound = take(3, 1, 2, 1, 4)

    assert times([line_of(3), line_of(2), line_of(4)], sound) == [(0, 3.1), (3.9, 6.1), (6.9, 11)]


def test_quiet_before_the_first_word_and_after_the_last_is_no_break() -> None:
    sound = take(0, 0.8, 3, 1, 2, 0.9)

    assert times([line_of(3), line_of(2)], sound) == [(0.7, 3.9), (4.7, 6.9)]


def test_one_line_needs_no_pause() -> None:
    assert times([line_of(3)], take(3)) == [(0, 3)]


def test_a_long_pause_inside_a_line_is_not_a_cut_even_when_it_is_the_longest() -> None:
    sound = take(2, 2.0, 2, 1, 4)  # the 2.0 s pause is inside the first line

    first, second = choose_cuts([line_of(4), line_of(4)], sound, SETTINGS)

    assert (first.end, second.start) == (pytest.approx(6.1), pytest.approx(6.9))
    assert [pause.seconds for pause in first.pauses_inside] == [2.0]
    assert second.pauses_inside == ()


def test_of_two_cuts_that_fit_the_longer_pause_wins() -> None:
    sound = take(4, 0.6, 0.4, 1.2, 4)

    first, _ = choose_cuts([line_of(4), line_of(4)], sound, SETTINGS)

    assert first.end == pytest.approx(5.1)


def test_a_missing_line_or_two_lines_run_together_stop_with_too_few_pauses() -> None:
    with pytest.raises(NothingUsableError, match="1 long pauses, but 3 lines need 2"):
        choose_cuts([line_of(3), line_of(3), line_of(3)], take(3, 1, 3), SETTINGS)


def test_two_lines_run_together_stop_even_when_a_pause_inside_a_line_makes_up_the_count() -> None:
    sound = take(6, 1, 1.5, 1, 1.5)  # lines 1 and 2 together, then line 3 with a pause inside

    with pytest.raises(NothingUsableError, match=r"line 1 is 6\.0 s, about 3\.0 s expected"):
        choose_cuts([line_of(3), line_of(3), line_of(3)], sound, SETTINGS)


def test_a_line_said_twice_stops_and_asks_for_a_new_take() -> None:
    sound = take(3, 1, 3, 1, 3, 1, 3)

    with pytest.raises(NothingUsableError, match="make a new take"):
        choose_cuts([line_of(3), line_of(3), line_of(3)], sound, SETTINGS)


def phrases(*words: int) -> str:
    """One line with a phrase of each length, a comma after each."""
    return " ".join(line_of(count) + "," for count in words)


def test_a_fast_take_is_cut_by_its_punctuation_when_its_breaks_are_short() -> None:
    # The stop after the comma (0.5 s) is longer than the break between the lines (0.3 s).
    sound = take(1, 0.5, 3, 0.3, 2, 0.4, 3)

    first, second = choose_cuts([phrases(1, 3), phrases(2, 3)], sound, SETTINGS)

    assert (first.end, second.start) == (pytest.approx(4.6), pytest.approx(4.7))
    assert first.pauses_inside == ()  # a short stop is not worth a listen


def test_a_fast_take_may_run_over_a_comma_and_stop_for_a_breath() -> None:
    sound = take(4, 0.3, 2, 0.1, 3)  # no stop at the first comma; a breath in the second line

    first, second = choose_cuts([phrases(1, 3), line_of(5)], sound, SETTINGS)

    assert (first.end, second.start) == (pytest.approx(4.1), pytest.approx(4.2))


@pytest.mark.parametrize(
    "sound",
    [
        take(1, 0.5, 3, 0.3, 2, 0.4, 3),  # the third line is missing
        take(1, 0.5, 3, 0.3, 2, 0.4, 3, 0.3, 2, 0.4, 3, 0.3, 4),  # the second is said twice
    ],
)
def test_a_fast_take_with_a_wrong_line_still_stops(sound: TakeSound) -> None:
    with pytest.raises(NothingUsableError, match="make a new take"):
        choose_cuts([phrases(1, 3), phrases(2, 3), line_of(4)], sound, SETTINGS)
