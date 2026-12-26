"""Small pictures for tests of the picture changers: a table, and the same table with a cup."""

from PIL import Image

SIZE = (270, 480)  # not a multiple of 16 or of 64
TABLE, CUP = (150, 90, 50), (240, 240, 235)
CUP_BOX = (90, 200, 180, 300)


def striped_table(size: tuple[int, int] = SIZE, lighter: int = 0) -> Image.Image:
    """A table with a darker stripe, so the colours have something to be measured by."""
    red, green, blue = (level + lighter for level in TABLE)
    table = Image.new("RGB", size, (red, green, blue))
    table.paste((red - 60, green - 50, blue - 30), (0, 0, size[0], size[1] // 4))
    return table


def with_cup(table: Image.Image) -> Image.Image:
    table.paste(CUP, CUP_BOX)
    return table
