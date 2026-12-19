"""The Pillow renderer: draws the timeline's frames and mixes its sound (README decisions 39, 51,
57 and 58). It needs Pillow with raqm, so Bangla letters are joined. The picture inspector reads
the colours of a painted picture (README 116)."""

from reelfactory.adapters.pillow.picture_inspector import PillowPictureInspector
from reelfactory.adapters.pillow.renderer import PillowRenderer

__all__ = ["PillowPictureInspector", "PillowRenderer"]
