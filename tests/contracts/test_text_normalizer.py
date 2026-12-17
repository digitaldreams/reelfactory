"""Contract tests for the text normalizer port: every adapter must keep these promises."""

import pytest

from reelfactory.adapters.bangla import BanglaTextNormalizer
from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.adapters.fakes import FakeTextNormalizer
from reelfactory.domain.errors import NumberCannotBeSaidError
from reelfactory.domain.spoken import written_words
from reelfactory.ports.text_normalizer import TextNormalizer

# Past every adapter's range, so each must raise instead of guessing.
TOO_BIG = "1" + "0" * 15


@pytest.fixture(
    params=[FakeTextNormalizer, EnglishTextNormalizer, BanglaTextNormalizer],
    ids=["fake", "english", "bangla"],
)
def normalizer(request: pytest.FixtureRequest) -> TextNormalizer:
    return request.param()


@pytest.mark.parametrize("written", ["in 28 we left", "page 7", "no numbers here"])
def test_no_digit_of_any_script_survives_in_any_spoken_part(
    normalizer: TextNormalizer, written: str
) -> None:
    line = normalizer.to_spoken(written)
    assert not any(character.isdigit() for piece in line.pieces for character in piece.spoken)


def test_the_spoken_parts_joined_are_the_spoken_line(normalizer: TextNormalizer) -> None:
    line = normalizer.to_spoken("we left in 42 by boat")
    assert line.text.startswith("we left in ")
    assert line.text.endswith(" by boat")
    assert line.text != "we left in  by boat"


def test_the_written_parts_give_back_the_words_of_the_line_in_order(
    normalizer: TextNormalizer,
) -> None:
    written = "Did you know, 42 boats left?"
    line = normalizer.to_spoken(written)
    joined = " ".join(piece.written for piece in line.pieces)
    assert written_words(joined) == written_words(written)


def test_a_line_without_numbers_is_unchanged(normalizer: TextNormalizer) -> None:
    assert normalizer.to_spoken("Hello, world.").text == "Hello, world."


def test_a_number_it_cannot_say_raises_the_named_error_naming_it(
    normalizer: TextNormalizer,
) -> None:
    with pytest.raises(NumberCannotBeSaidError, match=TOO_BIG):
        normalizer.to_spoken(f"we sold {TOO_BIG} cups")


def test_bangla_digits_never_come_back_as_digits(normalizer: TextNormalizer) -> None:
    """An adapter may speak the number or raise the named error; it must not return a digit."""
    try:
        line = normalizer.to_spoken("৩৫০ টাকা")
    except NumberCannotBeSaidError:
        return
    assert not any(character.isdigit() for character in line.text)
