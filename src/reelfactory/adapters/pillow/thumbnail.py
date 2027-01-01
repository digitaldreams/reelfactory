"""The Pillow thumbnail maker: the first picture filling the frame, the reel's number on a pill.

It reuses the label pill and the frame-filling the renderer uses, so the number looks like the
page's own text. The source picture is only read.
"""

from PIL import Image

from reelfactory.adapters.pillow.pictures import load_picture, picture_on_frame
from reelfactory.adapters.pillow.text import load_font, text_pill
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.thumbnail import NumberedThumbnail
from reelfactory.domain.timeline import CameraView

FILLING = CameraView(zoom=1, across=0.5, down=0.5)  # the middle of the picture, as it fills


class PillowThumbnailMaker:
    """Makes the numbered thumbnail with Pillow."""

    def make(self, request: NumberedThumbnail) -> None:
        try:
            frame = self._frame_with_number(request)
            request.output.parent.mkdir(parents=True, exist_ok=True)
            frame.convert("RGB").save(request.output, format="PNG")
        except OSError as error:  # a picture or font Pillow cannot read, or a file it cannot write
            raise UnknownError(
                f"the thumbnail {request.output.name} cannot be made: {error}"
            ) from error

    def _frame_with_number(self, request: NumberedThumbnail) -> Image.Image:
        frame_size = (request.frame_width, request.frame_height)
        frame = picture_on_frame(load_picture(request.source), frame_size, FILLING).convert("RGBA")
        font = load_font(request.style, request.style.label_size)
        number = text_pill(request.text, font, request.style)
        left = request.frame_width - number.width - request.from_right
        top = request.from_top
        if left < 0 or top + number.height > request.frame_height:
            raise UnknownError(
                f"the number {request.text} does not fit inside the {request.frame_width} x "
                f"{request.frame_height} thumbnail: make thumbnail_number.size smaller"
            )
        frame.alpha_composite(number, (left, top))
        return frame
