"""Small words for counts, so the lines that say how many are worded once."""


def pictures_text(count: int) -> str:
    """ "1 picture" or "3 pictures", for the lines that say how many are checked."""
    return "1 picture" if count == 1 else f"{count} pictures"
