"""Putting a supplied picture on the frame: cover the frame, then zoom and slide.

Nothing is drawn here but the supplied picture itself, resized.
"""

from pathlib import Path

from PIL import Image

from reelfactory.domain.timeline import CameraView


def load_picture(path: Path) -> Image.Image:
    """Read a picture into memory once, so the file is not opened again for every frame."""
    with Image.open(path) as opened:
        return opened.convert("RGB")


def picture_on_frame(
    source: Image.Image, frame_size: tuple[int, int], view: CameraView
) -> Image.Image:
    """The picture scaled to fill the frame, seen as `view` says (zoom 1 = just filling).

    The visible part is cut out of the original picture and resized once, so a zoom never
    enlarges an already enlarged picture. The view's place is a share of the spare picture, the
    part outside the visible box, so the box never leaves the picture.
    """
    frame_width, frame_height = frame_size
    fill_scale = max(frame_width / source.width, frame_height / source.height)
    visible_width = frame_width / fill_scale / view.zoom
    visible_height = frame_height / fill_scale / view.zoom
    left = (source.width - visible_width) * view.across
    top = (source.height - visible_height) * view.down
    box = (left, top, left + visible_width, top + visible_height)
    return source.resize(frame_size, Image.Resampling.BICUBIC, box=box)
