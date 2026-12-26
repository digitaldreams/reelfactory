"""README 134: only the changed part of a new painting is used; the rest stays the old picture."""

from table_pictures import striped_table, with_cup

from reelfactory.pixels.changed_part import only_the_changed_part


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
