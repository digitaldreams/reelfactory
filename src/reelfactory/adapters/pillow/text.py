"""Text pictures (sprites) for the title and the labels, drawn once and faded per frame.

The style, the sizes and the places all come from the timeline's text style. The one decision
made here is a plain one: lines wrap at the widest line, and text is centred on the frame.
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from reelfactory.domain.route import Place
from reelfactory.domain.timeline import TextStyle


@dataclass(frozen=True)
class Sprite:
    """A small picture with see-through parts, and where its top left corner sits on the frame."""

    image: Image.Image
    left: int
    top: int

    def faded(self, opacity: float) -> Image.Image:
        """The picture with its see-through channel scaled: 1 is as drawn, 0 is invisible."""
        if opacity >= 1:
            return self.image
        copy = self.image.copy()
        scaled_levels = [round(level * opacity) for level in range(256)]
        copy.putalpha(self.image.getchannel("A").point(scaled_levels))
        return copy


def load_font(style: TextStyle, size: int) -> ImageFont.FreeTypeFont:
    """The style's font at one size.

    Pillow uses its raqm layout engine whenever this machine has it. Without raqm, Bangla vowel
    signs are drawn in the wrong places, so the renderer is only ready when raqm is there
    (README decision 58). There is no plain-layout fallback.
    """
    return ImageFont.truetype(style.font_path, size)


def wrap(text: str, font: ImageFont.FreeTypeFont, widest_line: int) -> str:
    """Break `text` into lines no wider than `widest_line` pixels, only between words.

    A single word wider than the limit stays whole on its own line.
    """
    lines: list[str] = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if line and font.getlength(candidate) > widest_line:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    return "\n".join(lines)


def words_wider_than(text: str, font_path: Path, size: int, widest_line: int) -> tuple[str, ...]:
    """The words of `text` wider than `widest_line` pixels, each once, in order of appearance.

    Measured with the same layout as the drawing, so it agrees with `wrap`.
    """
    font = ImageFont.truetype(font_path, size)
    return tuple(word for word in dict.fromkeys(text.split()) if font.getlength(word) > widest_line)


def title_sprite(text: str, style: TextStyle, frame_width: int) -> Sprite:
    """The title: coloured text with an outline, centred on the frame at the title's height."""
    font = load_font(style, style.title_size)
    wrapped = wrap(text, font, style.widest_line)
    outline = style.title_outline_width
    box = _measure(wrapped, font, outline)
    # Start from the text colour at no opacity, so soft edges blend into the picture cleanly.
    image = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), style.title_colour + "00")
    ImageDraw.Draw(image).multiline_text(
        (-box[0], -box[1]),
        wrapped,
        font=font,
        fill=style.title_colour,
        align="center",
        stroke_width=outline,
        stroke_fill=style.title_outline_colour,
    )
    return Sprite(image, (frame_width - image.width) // 2, style.title_height - image.height // 2)


def label_sprites(texts: tuple[str, ...], style: TextStyle, frame_width: int) -> tuple[Sprite, ...]:
    """The labels of one scene on pills, stacked downward from the label height.

    The first label's centre sits at the label height; each next one sits below the one before,
    with the profile's gap between them. Positions do not depend on when a label shows.
    """
    font = load_font(style, style.label_size)
    sprites: list[Sprite] = []
    next_top: int | None = None
    for text in texts:
        pill = text_pill(wrap(text, font, style.widest_line), font, style)
        top = style.label_height - pill.height // 2 if next_top is None else next_top
        sprites.append(Sprite(pill, (frame_width - pill.width) // 2, top))
        next_top = top + pill.height + style.label_gap
    return tuple(sprites)


def name_sprite(text: str, under: Place, style: TextStyle, frame_width: int) -> Sprite:
    """The name of a stop on a pill, centred just below its place, moved in from the side edges."""
    font = load_font(style, style.label_size)
    pill = text_pill(wrap(text, font, style.widest_line), font, style)
    furthest_left = frame_width - pill.width - style.label_gap
    left = max(min(round(under.x) - pill.width // 2, furthest_left), style.label_gap)
    return Sprite(pill, left, round(under.y) + style.label_gap)


def text_pill(wrapped: str, font: ImageFont.FreeTypeFont, style: TextStyle) -> Image.Image:
    """The text on a rounded background, with the profile's space around the text.

    Public because the thumbnail maker puts the reel's number on the same pill (README 154).
    """
    box = _measure(wrapped, font, stroke_width=0)
    padding = style.label_padding
    size = (box[2] - box[0] + 2 * padding, box[3] - box[1] + 2 * padding)
    image = Image.new("RGBA", size, style.label_background_colour + "00")
    draw = ImageDraw.Draw(image)
    first_line = _measure(wrapped.split("\n")[0], font, stroke_width=0)
    radius = (first_line[3] - first_line[1]) // 2 + padding  # half a one-line pill's height
    last_pixel = (size[0] - 1, size[1] - 1)  # a rectangle's end is inclusive
    draw.rounded_rectangle((0, 0, *last_pixel), radius=radius, fill=style.label_background_colour)
    draw.multiline_text(
        (padding - box[0], padding - box[1]),
        wrapped,
        font=font,
        fill=style.label_colour,
        align="center",
    )
    return image


def _measure(
    wrapped: str, font: ImageFont.FreeTypeFont, stroke_width: int
) -> tuple[int, int, int, int]:
    """The box the text covers, measured from where it is drawn (its left and top can be off 0)."""
    scratch = ImageDraw.Draw(Image.new("L", (1, 1)))
    left, top, right, bottom = scratch.multiline_textbbox(
        (0, 0), wrapped, font=font, align="center", stroke_width=stroke_width
    )
    return round(left), round(top), round(right), round(bottom)
