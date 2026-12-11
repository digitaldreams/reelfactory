"""Putting a supplied picture on the frame: cover the frame, then zoom in slowly.

Nothing is drawn here but the supplied picture itself, resized.
"""

from pathlib import Path

from PIL import Image

from reelfactory.domain.timeline import CameraMove


def load_picture(path: Path) -> Image.Image:
    """Read a picture into memory once, so the file is not opened again for every frame."""
    with Image.open(path) as opened:
        return opened.convert("RGB")


def zoom_at(move: CameraMove, seconds_into_scene: float) -> float:
    """The zoom at a moment: it moves in a straight line over the move's seconds, then holds."""
    progress = min(max(seconds_into_scene / move.seconds, 0), 1)
    return move.zoom_from + (move.zoom_to - move.zoom_from) * progress


def picture_on_frame(source: Image.Image, frame_size: tuple[int, int], zoom: float) -> Image.Image:
    """The picture scaled to fill the frame (centre crop), zoomed in by `zoom` (1 = just filling).

    The visible part is cut out of the original picture and resized once, so a zoom never
    enlarges an already enlarged picture.
    """
    frame_width, frame_height = frame_size
    fill_scale = max(frame_width / source.width, frame_height / source.height)
    visible_width = frame_width / fill_scale / zoom
    visible_height = frame_height / fill_scale / zoom
    left = (source.width - visible_width) / 2
    top = (source.height - visible_height) / 2
    box = (left, top, left + visible_width, top + visible_height)
    return source.resize(frame_size, Image.Resampling.BICUBIC, box=box)
