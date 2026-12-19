"""Finds unpainted paper at the edges of a painting, by its colour, without a model (README 116).

The painter sometimes stops before the edge and leaves the paper showing. A vision model judges
this badly, but the paper has one known colour, named by the profile. The limits below were tried
on 135 coffee paintings: 6 of the 8 with bare paper were found, and one other was refused.
"""

from collections.abc import Iterable

from reelfactory.domain.inspection import ColourPicture, Dot

# The size the picture is looked at, and how many dots deep an edge is.
WIDTH, HEIGHT = 200, 360
TOP_AND_BOTTOM_DEPTH, SIDE_DEPTH = 7, 5

# How far each of red, green and blue may be from the paper's. A pale sky is close to paper too,
# so the top must be closer.
NEAR, VERY_NEAR = 15, 10

# How much of an edge must be paper before the picture counts as unpainted there. The floor and
# the table are rarely paper-coloured, so less is enough at the bottom.
BOTTOM_SHARE, SIDE_SHARE, TOP_SHARE = 0.35, 0.85, 0.80


def has_bare_edge(picture: ColourPicture, paper_colour: str) -> bool:
    """True when paper shows along the bottom, a side or the top. `paper_colour` is "#RRGGBB"."""
    paper = (int(paper_colour[1:3], 16), int(paper_colour[3:5], 16), int(paper_colour[5:7], 16))
    rows = picture.rows
    top = [dot for row in rows[:TOP_AND_BOTTOM_DEPTH] for dot in row]
    bottom = [dot for row in rows[-TOP_AND_BOTTOM_DEPTH:] for dot in row]
    left = [dot for row in rows for dot in row[:SIDE_DEPTH]]
    right = [dot for row in rows for dot in row[-SIDE_DEPTH:]]
    return (
        _share(bottom, paper, NEAR) >= BOTTOM_SHARE
        or _share(left, paper, NEAR) >= SIDE_SHARE
        or _share(right, paper, NEAR) >= SIDE_SHARE
        or _share(top, paper, VERY_NEAR) >= TOP_SHARE
    )


def _share(dots: list[Dot], paper: Dot, near: int) -> float:
    """How much of these dots is paper, from 0 to 1."""
    return sum(_is_near(dot, paper, near) for dot in dots) / len(dots)


def _is_near(dot: Iterable[int], paper: Dot, near: int) -> bool:
    return all(abs(one - other) <= near for one, other in zip(dot, paper, strict=True))
