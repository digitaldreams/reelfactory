"""Cut a thin blank strip off the edges of a painted picture (B18, README 71).

The painter sometimes leaves a strip of plain paper along an edge. A strip of up to 8% of a
side is cut off and the picture is scaled back to its size, so the strip never reaches the
checks or the video. A wider blank area is left alone: that is a real weak picture, and the
checks should see it.

Ported from the coffee project, with Pillow alone (no numpy).
"""

from PIL import Image, ImageStat

BLANK_MEAN_ABOVE = 200  # a blank line is light paper: each colour's mean is above this
BLANK_VARIATION_BELOW = 12  # and nearly flat: each colour's standard deviation is below this
BLANK_COLOUR_SPREAD_BELOW = 20  # and grey: the three colour means are this close together
SOFT_EDGE_PIXELS = 3  # the strip's edge fades, so cut a few pixels past it
SIDES = ("top", "bottom", "left", "right")


def trim_blank_edges(picture: Image.Image, largest_strip: float) -> Image.Image:
    """The picture without its thin blank edge strips, at the same size; the same picture if none.

    `largest_strip` is the share of a side that may be cut (0.08 is 8%).
    """
    width, height = picture.size
    cuts = {side: _strip_to_cut(picture, side, largest_strip) for side in SIDES}
    if not any(cuts.values()):
        return picture
    left, top = cuts["left"], cuts["top"]
    right, bottom = width - cuts["right"], height - cuts["bottom"]
    left, top, right, bottom = _back_to_the_shape(width, height, (left, top, right, bottom))
    return picture.crop((left, top, right, bottom)).resize(
        (width, height), Image.Resampling.LANCZOS
    )


def _strip_to_cut(picture: Image.Image, side: str, largest_strip: float) -> int:
    """How many pixels to cut from one side: 0 when there is no strip or it is too wide."""
    width, height = picture.size
    side_length = height if side in ("top", "bottom") else width
    limit = int(side_length * largest_strip)
    blank_lines = 0
    while blank_lines < limit and _is_blank(_line(picture, side, blank_lines)):
        blank_lines += 1
    if blank_lines == 0 or blank_lines >= limit:
        return 0
    return blank_lines + SOFT_EDGE_PIXELS


def _line(picture: Image.Image, side: str, distance_from_edge: int) -> Image.Image:
    """One row or column of pixels, counted inwards from the given side."""
    width, height = picture.size
    if side == "top":
        return picture.crop((0, distance_from_edge, width, distance_from_edge + 1))
    if side == "bottom":
        row = height - 1 - distance_from_edge
        return picture.crop((0, row, width, row + 1))
    if side == "left":
        return picture.crop((distance_from_edge, 0, distance_from_edge + 1, height))
    column = width - 1 - distance_from_edge
    return picture.crop((column, 0, column + 1, height))


def _is_blank(line: Image.Image) -> bool:
    """A line of plain, light, grey paper: a pale blue band is a colour, not paper."""
    statistics = ImageStat.Stat(line)
    return (
        min(statistics.mean) > BLANK_MEAN_ABOVE
        and max(statistics.stddev) < BLANK_VARIATION_BELOW
        and max(statistics.mean) - min(statistics.mean) < BLANK_COLOUR_SPREAD_BELOW
    )


def _back_to_the_shape(
    width: int, height: int, box: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    """Trim the other direction evenly, so the cut area has the picture's original shape."""
    left, top, right, bottom = box
    box_width, box_height = right - left, bottom - top
    if box_width * height > box_height * width:  # too wide: trim the sides
        extra = box_width - round(box_height * width / height)
        return left + extra // 2, top, right - (extra - extra // 2), bottom
    extra = box_height - round(box_width * height / width)  # too tall: trim top and bottom
    return left, top + extra // 2, right, bottom - (extra - extra // 2)
