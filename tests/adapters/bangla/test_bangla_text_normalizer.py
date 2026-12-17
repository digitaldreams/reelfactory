"""Tests for the Bangla text normalizer: the example table, pieces, pronunciation, errors."""

import re
import tomllib
import unicodedata
from pathlib import Path
from typing import cast

import pytest

from reelfactory.adapters.bangla import BanglaTextNormalizer
from reelfactory.adapters.bangla.numbers import say_whole
from reelfactory.domain.errors import NumberCannotBeSaidError
from reelfactory.domain.spoken import cue_position


def load_examples() -> list[tuple[str, str, str]]:
    """Every row of the table as (kind, written, spoken)."""
    table = tomllib.loads((Path(__file__).parent / "examples.toml").read_text(encoding="utf-8"))
    return [
        (kind, written, spoken) for kind, rows in table.items() for written, spoken in rows.items()
    ]


@pytest.mark.parametrize(
    ("kind", "written", "spoken"), load_examples(), ids=lambda value: str(value)[:30]
)
def test_the_example_table_gives_the_spoken_line_of_every_written_line(
    kind: str, written: str, spoken: str
) -> None:
    line = BanglaTextNormalizer().to_spoken(written)

    assert line.text == spoken
    assert not any(character.isdigit() for character in line.text)


def test_every_number_up_to_ninety_nine_has_its_own_word_and_all_are_different() -> None:
    words = [say_whole(number) for number in range(100)]

    assert len(set(words)) == 100


def test_every_spoken_word_is_in_the_unicode_form_the_aligner_compares() -> None:
    for kind, _, spoken in load_examples():
        assert unicodedata.normalize("NFC", spoken) == spoken, kind


def test_a_suffix_written_with_the_precomposed_letter_is_read_too() -> None:
    assert BanglaTextNormalizer().to_spoken("৩\u09df").text == "তৃতীয়"


def test_the_number_is_one_piece_and_its_unit_word_stays_its_own_piece() -> None:
    line = BanglaTextNormalizer().to_spoken("মোট ৩৫০ টাকা, ২০২৮ সালে।")

    assert [(piece.written, piece.spoken) for piece in line.pieces] == [
        ("মোট", "মোট"),
        ("৩৫০", "সাড়ে তিনশো"),
        ("টাকা,", "টাকা,"),
        ("২০২৮", "দুই হাজার আটাশ"),
        ("সালে।", "সালে।"),
    ]


def test_a_cue_on_a_number_finds_its_spoken_words() -> None:
    """B41: `@ ৩৫০` covers the two words «সাড়ে তিনশো»."""
    line = BanglaTextNormalizer().to_spoken("এক কাপ ৩৫০ টাকা")

    position = cue_position(line, "৩৫০")

    assert position is not None
    assert (position.start, position.count) == (2, 2)


def test_a_cue_on_a_number_with_a_suffix_finds_its_one_spoken_word() -> None:
    line = BanglaTextNormalizer().to_spoken("আমরা ২০০টা কাপ দিই")

    position = cue_position(line, "২০০টা")

    assert position is not None
    assert (position.start, position.count) == (1, 1)


def test_a_cue_on_a_number_with_a_joined_case_suffix_finds_its_spoken_words() -> None:
    """README 109: `২০২৮-এ` is said «দুই হাজার আটাশে»; a cue on it covers three words."""
    line = BanglaTextNormalizer().to_spoken("আমরা ২০২৮-এ ফিরব")

    assert line.text == "আমরা দুই হাজার আটাশে ফিরব"
    position = cue_position(line, "২০২৮-এ")
    assert position is not None
    assert (position.start, position.count) == (1, 3)


def test_a_range_is_one_piece_and_a_cue_on_it_covers_its_spoken_words() -> None:
    line = BanglaTextNormalizer().to_spoken("১০-১২ মিনিট লাগে")

    assert [piece.written for piece in line.pieces] == ["১০-১২", "মিনিট", "লাগে"]
    position = cue_position(line, "১০-১২")
    assert position is not None
    assert (position.start, position.count) == (0, 3)


def test_a_money_sign_and_a_percent_written_apart_join_their_number_in_one_piece() -> None:
    line = BanglaTextNormalizer().to_spoken("৳ ২৫০ আর ৮০ % ছাড়")

    assert [piece.written for piece in line.pieces] == ["৳ ২৫০", "আর", "৮০ %", "ছাড়"]
    assert line.text == "আড়াইশো টাকা আর আশি শতাংশ ছাড়"


def test_a_word_in_the_pronunciation_list_is_one_piece_spoken_the_listed_way() -> None:
    """B32: the profile's list changes the spoken line only."""
    normalizer = BanglaTextNormalizer(["ইয়ার্গাচেফে = ইয়ারগাশেফ"])

    line = normalizer.to_spoken("ইয়ার্গাচেফে, ইয়ার্গাচেফেটা।")

    assert line.text == "ইয়ারগাশেফ, ইয়ার্গাচেফেটা।"
    assert line.pieces[0].written == "ইয়ার্গাচেফে,"


@pytest.mark.parametrize(
    "written",
    [
        *("১.২.৩", "B২B", "1,00,00,00,00,00,00,00,000", "২০শ", "১১শ", "১১য়", "৩য়-৫"),
        *("৳১০-২০", "৳১০%", "১২১১১১১১১১১১১১১১", "٣٥٠", "১০-২০-৩০", "৳১.২৩৪"),
        *("-৫", ".৫", "\u09e6\u09ed", "07", "01711-223344", "00", "১,২৩", "১২,৩৪৫৬", "১২৩,৪৫"),
        *("৫০০ই", "৪লা", "৩ঠা", "১৮শে", "৩২শে", "৪ই", "১.৫লা"),
    ],
)
def test_a_number_it_cannot_read_raises_the_named_error_naming_it(written: str) -> None:
    with pytest.raises(NumberCannotBeSaidError, match=re.escape(written)):
        BanglaTextNormalizer().to_spoken(f"দেখুন {written} এখন")


def test_a_digit_word_in_the_pronunciation_list_can_be_said() -> None:
    line = BanglaTextNormalizer(["বি২বি = বি টু বি"]).to_spoken("একটা বি২বি দোকান")

    assert line.text == "একটা বি টু বি দোকান"


@pytest.mark.parametrize(
    "bad_option",
    [
        *("ঢাকা", ["ঢাকা"], ["ঢাকা = "], ["= x"], ["পাই = ৩"], [5], {"a": "b"}),
        *(["ড. = ডক্টর"], ["(ক) = খ"]),
    ],
)
def test_a_wrong_pronunciation_option_is_refused_in_plain_words(bad_option: object) -> None:
    with pytest.raises(ValueError, match="pronounce"):
        BanglaTextNormalizer(cast("list[str]", bad_option))  # a wrong shape on purpose


def test_a_comma_after_a_number_ends_it_so_the_next_word_is_not_its_unit() -> None:
    assert BanglaTextNormalizer().to_spoken("১৫৭৬, গ্রাম").text == "পনেরোশো ছিয়াত্তর, গ্রাম"


def test_a_word_listed_twice_in_the_pronunciation_list_is_refused_naming_it() -> None:
    with pytest.raises(ValueError, match=r"'ঢাকা'.*more than once"):
        BanglaTextNormalizer(["ঢাকা = ঢাক্কা", "ঢাকা = ঢাকা"])
