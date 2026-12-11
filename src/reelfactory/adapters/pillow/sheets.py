"""Contact sheets: many small frames laid out in a grid on one picture (B57, B58).

This only arranges frames it is given. Which frames to show, and how many columns and rows,
is decided by the timeline's sheet numbers, never here.
"""

from collections.abc import Iterable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from reelfactory.adapters.pillow.text import wrap

BACKGROUND = (0, 0, 0)  # a cell with no frame stays black
CAPTION_COLOUR = (255, 255, 255)
# The caption is a note for the human reading the sheet, not part of the video's look, so its size
# follows the small picture: its letters are this share of the picture's width.
CAPTION_SIZE_SHARE = 1 / 14
CAPTION_LINE_HEIGHT = 1.3  # a caption line is this many times its letter size tall
CAPTION_LINES = 2  # room for two lines under each picture
CAPTION_MARGIN = 2  # pixels between a caption and the edge of its cell


def _cell_height(frame_width: int, frame_height: int, picture_width: int) -> int:
    """The height of a small picture: the video's shape, at `picture_width` across."""
    return max(1, round(picture_width * frame_height / frame_width))


def grid_sheet(
    frames: Iterable[Image.Image], columns: int, rows: int, picture_width: int
) -> Image.Image:
    """Shrink each frame to `picture_width` and place them left to right, top to bottom.

    The sheet always has `columns` x `rows` cells; frames beyond that are ignored. The frames
    are shrunk one at a time, so a long run of big frames is never held in memory together.
    """
    cells: list[Image.Image] = []
    for frame in frames:
        if len(cells) == columns * rows:
            break
        small_height = _cell_height(frame.width, frame.height, picture_width)
        cells.append(frame.resize((picture_width, small_height), Image.Resampling.LANCZOS))
    if not cells:
        raise ValueError("a sheet needs at least one frame")
    cell_height = cells[0].height
    sheet = Image.new("RGB", (columns * picture_width, rows * cell_height), BACKGROUND)
    for index, cell in enumerate(cells):
        row, column = divmod(index, columns)
        sheet.paste(cell, (column * picture_width, row * cell_height))
    return sheet


def contact_sheet(
    tiles: Iterable[tuple[Image.Image, str]],
    columns: int,
    picture_width: int,
    font_path: Path,
) -> Image.Image:
    """Shrink each picture to `picture_width`, write its caption under it, and grid them.

    The sheet has `columns` across and as many rows as the tiles need (README 93). The caption is
    drawn with the profile's font, so any language the font can draw may appear in it.
    """
    size = max(1, round(picture_width * CAPTION_SIZE_SHARE))
    font = ImageFont.truetype(font_path, size)
    caption_height = CAPTION_LINES * round(size * CAPTION_LINE_HEIGHT) + CAPTION_MARGIN
    cells: list[Image.Image] = []
    for picture, caption in tiles:
        small_height = _cell_height(picture.width, picture.height, picture_width)
        cell = Image.new("RGB", (picture_width, small_height + caption_height), BACKGROUND)
        cell.paste(picture.resize((picture_width, small_height), Image.Resampling.LANCZOS), (0, 0))
        text = wrap(caption, font, picture_width - 2 * CAPTION_MARGIN)
        ImageDraw.Draw(cell).multiline_text(
            (CAPTION_MARGIN, small_height + CAPTION_MARGIN), text, font=font, fill=CAPTION_COLOUR
        )
        cells.append(cell)
    if not cells:
        raise ValueError("a sheet needs at least one picture")
    cell_height = max(cell.height for cell in cells)
    rows = -(-len(cells) // columns)  # rounded up
    sheet = Image.new("RGB", (columns * picture_width, rows * cell_height), BACKGROUND)
    for index, cell in enumerate(cells):
        row, column = divmod(index, columns)
        sheet.paste(cell, (column * picture_width, row * cell_height))
    return sheet
