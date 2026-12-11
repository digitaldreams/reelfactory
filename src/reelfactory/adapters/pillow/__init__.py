"""The Pillow renderer: draws the timeline's frames and mixes its sound (README decisions 39, 51,
57 and 58). It needs Pillow with raqm, so Bangla letters are joined."""

from reelfactory.adapters.pillow.renderer import PillowRenderer

__all__ = ["PillowRenderer"]
