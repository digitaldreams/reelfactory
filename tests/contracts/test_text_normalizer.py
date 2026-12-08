"""Contract tests for the text normalizer port: every adapter must keep these promises."""

import pytest

from reelfactory.adapters.fakes import FakeTextNormalizer
from reelfactory.ports.text_normalizer import TextNormalizer


@pytest.fixture(params=[FakeTextNormalizer], ids=["fake"])
def normalizer(request: pytest.FixtureRequest) -> TextNormalizer:
    return request.param()


@pytest.mark.parametrize("written", ["in 28 we left", "page 7", "no numbers here"])
def test_no_digit_of_any_script_survives(normalizer: TextNormalizer, written: str) -> None:
    assert not any(character.isdigit() for character in normalizer.to_spoken(written))


def test_the_words_around_a_number_are_kept(normalizer: TextNormalizer) -> None:
    spoken = normalizer.to_spoken("we left in 42 by boat")
    assert spoken.startswith("we left in ")
    assert spoken.endswith(" by boat")
    assert spoken != "we left in  by boat"


def test_a_line_without_numbers_is_unchanged(normalizer: TextNormalizer) -> None:
    assert normalizer.to_spoken("Hello, world.") == "Hello, world."


def test_bangla_digits_never_come_back_as_digits(normalizer: TextNormalizer) -> None:
    """An adapter may speak the number or raise ValueError; it must not return a digit."""
    try:
        spoken = normalizer.to_spoken("৩৫০ টাকা")
    except ValueError:
        return
    assert not any(character.isdigit() for character in spoken)
