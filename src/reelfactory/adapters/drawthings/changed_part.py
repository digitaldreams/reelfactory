"""Keep only the changed part of a new painting, and the old picture everywhere else (README 134).

A painter that starts from a picture gives the whole picture back, with the light a little
different and small things moved by a hair. A cut to it makes the whole scene flicker. So the new
painting is first given the old one's colours, then only the places that really differ are taken
from it, with a soft edge.

The numbers were tried on ten changes of five coffee paintings (T15.1): beans roasting, leaves
falling, a mug filling, grounds sinking and buds opening.
"""

from collections.abc import Callable

from PIL import Image, ImageChops, ImageFilter, ImageStat

SOFTEN = 1.5  # blur both a little first, so a thing moved by one dot is no difference
SURELY_STILL_BELOW = 34  # dots that differ less than this say how the colours shifted
COLOUR_ROUNDS = 2  # the second round measures with the first one's better colours
CHANGED_ABOVE = 22  # after that, a dot that differs more than this has changed
SPECK_SIZE = 5  # single changed dots are noise
SMALLER = 4  # the mask is worked out at a quarter of the size, which is faster
PART_ABOVE = 60  # of 255: how much of a small square must have changed
GROW, SHRINK = 31, 25  # close the holes inside the changed thing, and keep a small margin
SOFT_EDGE = 5


def only_the_changed_part(before: Image.Image, painted: Image.Image) -> Image.Image:
    """`before` with the changed part of `painted` in it. Both have the same size."""
    for _ in range(COLOUR_ROUNDS):
        painted = _with_the_colours_of(before, painted)
    return Image.composite(painted, before, _changed_part(before, painted))


def _difference(before: Image.Image, painted: Image.Image) -> Image.Image:
    """How much each dot differs, 0 to 255: the most of its red, green and blue."""
    soft = ImageFilter.GaussianBlur(SOFTEN)
    red, green, blue = ImageChops.difference(before.filter(soft), painted.filter(soft)).split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def _with_the_colours_of(before: Image.Image, painted: Image.Image) -> Image.Image:
    """Shift each colour so that the places that did not change look as they did before."""
    still = _difference(before, painted).point(_yes_or_no(lambda v: v < SURELY_STILL_BELOW))
    if still.getbbox() is None:
        return painted  # nothing stayed the same, so there is nothing to measure by
    old, new = ImageStat.Stat(before, still), ImageStat.Stat(painted, still)
    channels: list[Image.Image] = []
    for index, channel in enumerate(painted.split()):
        spread = old.stddev[index] / new.stddev[index] if new.stddev[index] else 1
        middle, target = new.mean[index], old.mean[index]
        channels.append(
            channel.point([_as_level((v - middle) * spread + target) for v in range(256)])
        )
    return Image.merge("RGB", channels)


def _changed_part(before: Image.Image, painted: Image.Image) -> Image.Image:
    """The mask: white where the new painting is used."""
    small_size = (max(before.width // SMALLER, 1), max(before.height // SMALLER, 1))
    return (
        _difference(before, painted)
        .point(_yes_or_no(lambda v: v > CHANGED_ABOVE))
        .filter(ImageFilter.MedianFilter(SPECK_SIZE))
        .resize(small_size, Image.Resampling.BOX)
        .point(_yes_or_no(lambda v: v > PART_ABOVE))
        .filter(ImageFilter.MaxFilter(GROW))
        .filter(ImageFilter.MinFilter(SHRINK))
        .resize(before.size, Image.Resampling.BICUBIC)
        .filter(ImageFilter.GaussianBlur(SOFT_EDGE))
    )


def _yes_or_no(test: Callable[[int], bool]) -> list[int]:
    """A table for `Image.point`: white for the levels that pass, black for the others."""
    return [255 if test(level) else 0 for level in range(256)]


def _as_level(value: float) -> int:
    return max(0, min(255, round(value)))
