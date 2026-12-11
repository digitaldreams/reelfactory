"""Contact sheets: many small frames laid out in a grid on one picture (B57, B58).

This only arranges frames it is given. Which frames to show, and how many columns and rows,
is decided by the timeline's sheet numbers, never here.
"""

from collections.abc import Iterable

from PIL import Image

BACKGROUND = (0, 0, 0)  # a cell with no frame stays black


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
