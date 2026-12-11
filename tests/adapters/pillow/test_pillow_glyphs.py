"""B05 with the real font files: which characters a font cannot draw."""

from pathlib import Path

from reelfactory.adapters.pillow.glyphs import characters_without_glyph

FONTS = Path(__file__).parents[3] / "shared" / "fonts"
INTER = FONTS / "InterDisplay-Bold.ttf"
HIND = FONTS / "HindSiliguri-Bold.ttf"


def test_b05_inter_cannot_draw_bangla_but_hind_can() -> None:
    assert characters_without_glyph("\u0995\u09ab\u09bf", INTER) == ("\u0995", "\u09ab", "\u09bf")
    assert characters_without_glyph("\u0995\u09ab\u09bf", HIND) == ()


def test_b05_a_latin_letter_hind_lacks_is_reported_for_hind_and_not_for_inter() -> None:
    assert characters_without_glyph("\u0126", HIND) == ("\u0126",)
    assert characters_without_glyph("\u0126", INTER) == ()


def test_b05_digits_and_dashes_both_fonts_have_are_not_reported() -> None:
    text = "2028 \u2013 \u09e9\u09eb\u09e6"  # Bangla digits are Hind's and Inter lacks them

    assert characters_without_glyph(text, HIND) == ()
    assert characters_without_glyph("2028 \u2013", INTER) == ()
