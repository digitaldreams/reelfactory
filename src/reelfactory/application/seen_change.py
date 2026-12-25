"""Finds how much of a picture a change altered, by its colours, without a model (README 134).

A painter asked for a small change sometimes gives the same picture back, or paints another one.
A vision model does not compare two pictures, but plain code can. The limits below were tried on
the coffee paintings of T15.1.
"""

from reelfactory.domain.inspection import ColourPicture

# The size both pictures are looked at.
WIDTH, HEIGHT = 90, 160
# How far one of red, green and blue must move before a dot counts as changed.
FAR = 25
# Less than this and a viewer sees no change; more and it is another picture.
LEAST_SHARE, MOST_SHARE = 0.01, 0.6


def changed_share(before: ColourPicture, after: ColourPicture) -> float:
    """How much of the picture changed, from 0 to 1. Both must have the same size."""
    pairs = [
        (one, other)
        for row, other_row in zip(before.rows, after.rows, strict=True)
        for one, other in zip(row, other_row, strict=True)
    ]
    changed = sum(
        any(abs(a - b) > FAR for a, b in zip(one, other, strict=True)) for one, other in pairs
    )
    return changed / len(pairs)


def can_be_seen(share: float) -> bool:
    return share >= LEAST_SHARE


def is_the_same_scene(share: float) -> bool:
    return share <= MOST_SHARE
