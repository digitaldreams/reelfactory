"""The Pillow width question (B60): it agrees with how `wrap` measures a word."""

import math
from pathlib import Path

from PIL import ImageFont

from reelfactory.adapters.pillow.text import words_wider_than

FONTS = Path(__file__).parents[3] / "shared" / "fonts"
INTER = FONTS / "InterDisplay-Bold.ttf"
HIND = FONTS / "HindSiliguri-Bold.ttf"
SIZE = 100


def width_of(word: str, font_path: Path = INTER) -> float:
    return ImageFont.truetype(font_path, SIZE).getlength(word)


def test_b60_a_word_just_inside_the_line_fits() -> None:
    line = math.ceil(width_of("coffee"))  # the width has a fraction, so this is just wider
    assert words_wider_than("coffee", INTER, SIZE, line) == ()


def test_b60_a_word_just_over_the_line_is_reported() -> None:
    line = math.floor(width_of("coffee"))
    assert words_wider_than("coffee", INTER, SIZE, line) == ("coffee",)


def test_b60_the_same_long_word_fits_at_a_small_size() -> None:
    assert words_wider_than("extraordinarily", INTER, 20, 960) == ()
    assert words_wider_than("extraordinarily", INTER, 200, 960) == ("extraordinarily",)


def test_b60_bangla_words_are_split_on_spaces_and_measured_in_their_font() -> None:
    text = "কফি কফিকফিকফি"
    long_word = text.split()[1]
    line = math.floor(width_of(long_word, HIND))

    assert words_wider_than(text, HIND, SIZE, line) == (long_word,)
