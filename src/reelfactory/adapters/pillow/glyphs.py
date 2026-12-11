"""Find the characters a font file has no picture for (B05).

A font that lacks a character draws its "missing" shape instead (often an empty box), and
Pillow gives no direct answer. So each character is drawn alone with the plain layout, on a
blank canvas, and compared byte for byte with U+FFFF, a code point no font has: if they match,
the font has nothing of its own for that character. U+FFFF and not a private-use code point,
because some fonts, Inter among them, draw their own symbols there.
"""

import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NOT_A_CHARACTER = "\uffff"
SAMPLE_SIZE = 40
CANVAS_SIZE = (4 * SAMPLE_SIZE, 4 * SAMPLE_SIZE)
ORIGIN = (SAMPLE_SIZE, SAMPLE_SIZE)


def characters_without_glyph(text: str, font_path: Path) -> tuple[str, ...]:
    """The characters of `text` the font cannot draw, each once, in order of first appearance.

    Spaces and invisible format characters (zero-width joiners and the like) are never
    reported: they are meant to draw nothing.
    """
    font = ImageFont.truetype(font_path, SAMPLE_SIZE, layout_engine=ImageFont.Layout.BASIC)
    missing_shape = _shape_of(font, NOT_A_CHARACTER)
    drawable = (character for character in text if _is_visible(character))
    return tuple(
        character
        for character in dict.fromkeys(drawable)
        if _shape_of(font, character) == missing_shape
    )


def _is_visible(character: str) -> bool:
    """False for whitespace and `Cf` (format) characters, which draw nothing on purpose."""
    return not character.isspace() and unicodedata.category(character) != "Cf"


def _shape_of(font: ImageFont.FreeTypeFont, character: str) -> bytes:
    """The pixels of one character drawn alone on a blank canvas."""
    canvas = Image.new("L", CANVAS_SIZE)
    ImageDraw.Draw(canvas).text(ORIGIN, character, font=font, fill=255)
    return canvas.tobytes()
