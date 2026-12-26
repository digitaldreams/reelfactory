"""README 134: only the changed part of a new painting is used; the rest stays the old picture."""

from PIL import Image

from reelfactory.pixels.changed_part import only_the_changed_part

SIZE = (270, 480)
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


def test_134_only_the_changed_part_of_the_new_painting_is_used() -> None:
    before = striped_table()

    after = only_the_changed_part(before, with_cup(striped_table(lighter=12)))

    assert after.getpixel((135, 250)) != before.getpixel((135, 250))
    for far_from_the_cup in ((5, 5), (5, 250), (260, 470)):
        assert after.getpixel(far_from_the_cup) == before.getpixel(far_from_the_cup)


def test_134_a_painting_with_only_other_light_changes_nothing() -> None:
    before = striped_table()

    after = only_the_changed_part(before, striped_table(lighter=12))

    assert after.tobytes() == before.tobytes()
