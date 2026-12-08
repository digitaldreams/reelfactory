"""Tests for the English text normalizer: the example table, pieces, pronunciation, errors."""

import re
import tomllib
from pathlib import Path
from typing import cast

import pytest

from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.domain.errors import NumberCannotBeSaidError
from reelfactory.domain.spoken import cue_position


def load_examples() -> list[tuple[str, str, str]]:
    """Every row of the table as (rule, written, spoken)."""
    table = tomllib.loads((Path(__file__).parent / "examples.toml").read_text(encoding="utf-8"))
    return [
        (rule, written, spoken) for rule, rows in table.items() for written, spoken in rows.items()
    ]


@pytest.mark.parametrize(
    ("rule", "written", "spoken"), load_examples(), ids=lambda value: str(value)[:30]
)
def test_the_example_table_gives_the_spoken_line_of_every_written_line(
    rule: str, written: str, spoken: str
) -> None:
    assert EnglishTextNormalizer().to_spoken(written).text == spoken


def test_a_number_with_its_unit_is_one_piece_and_punctuation_stays() -> None:
    line = EnglishTextNormalizer().to_spoken("We walked 5 km, in 2028.")

    assert [(piece.written, piece.spoken) for piece in line.pieces] == [
        ("We", "We"),
        ("walked", "walked"),
        ("5 km,", "five kilometres,"),
        ("in", "in"),
        ("2028.", "twenty twenty-eight."),
    ]


def test_a_range_is_one_piece_and_a_cue_on_it_covers_its_spoken_words() -> None:
    line = EnglishTextNormalizer().to_spoken("Pick 10-20 beans")

    assert [piece.written for piece in line.pieces] == ["Pick", "10-20", "beans"]
    position = cue_position(line, "10-20")
    assert position is not None
    assert (position.start, position.count) == (1, 3)


def test_a_possessive_keeps_its_s_after_the_rewritten_word() -> None:
    normalizer = EnglishTextNormalizer(["Chittagong = Chit-ta-gong"])

    line = normalizer.to_spoken("Chittagong\u2019s port and Chittagong's docks.")

    assert line.text == "Chit-ta-gong\u2019s port and Chit-ta-gong's docks."


def test_a_word_in_the_pronunciation_list_is_one_piece_spoken_the_listed_way() -> None:
    normalizer = EnglishTextNormalizer(["Chittagong = Chit-ta-gong"])

    line = normalizer.to_spoken("Ships left Chittagong, then Chittagongs and chittagong.")

    assert line.text == "Ships left Chit-ta-gong, then Chittagongs and chittagong."
    assert line.pieces[2].written == "Chittagong,"


@pytest.mark.parametrize(
    "written",
    [
        *("1.2.3", "B2B", "1,000,000,000,000", "৩৫০", "-5", "007", "1,5", "$5.5", "৳5.50"),
        *("1995s", "1,990s", "1-2-3", "10-20abc", "01st", "1nd", "11st"),
    ],
)
def test_a_number_it_cannot_read_raises_the_named_error_naming_it(written: str) -> None:
    with pytest.raises(NumberCannotBeSaidError, match=re.escape(written)):
        EnglishTextNormalizer().to_spoken(f"see {written} now")


def test_a_digit_word_in_the_pronunciation_list_can_be_said() -> None:
    line = EnglishTextNormalizer(["B2B = bee to bee"]).to_spoken("A B2B shop")

    assert line.text == "A bee to bee shop"


@pytest.mark.parametrize(
    "bad_option",
    [
        *("Chittagong", ["Chittagong"], ["Chittagong = "], ["= x"], ["Pi = 3"], [5], {"a": "b"}),
        *(["Dr. = Doctor"], ["(a) = b"]),
    ],
)
def test_a_wrong_pronunciation_option_is_refused_in_plain_words(bad_option: object) -> None:
    with pytest.raises(ValueError, match="pronounce"):
        EnglishTextNormalizer(cast("list[str]", bad_option))  # a wrong shape on purpose


def test_a_comma_after_a_number_ends_it_so_the_next_word_is_not_its_unit() -> None:
    """Review finding 2: `5, m` must keep its comma and its year."""
    assert EnglishTextNormalizer().to_spoken("We had 5, m left").text == "We had five, m left"
    assert EnglishTextNormalizer().to_spoken("In 2028, g").text == "In twenty twenty-eight, g"


def test_a_word_listed_twice_in_the_pronunciation_list_is_refused_naming_it() -> None:
    with pytest.raises(ValueError, match=r"'Dhaka'.*more than once"):
        EnglishTextNormalizer(["Dhaka = Daka", "Dhaka = Dacca"])
