"""Drawing a journey: a supplied picture that travels, and the dotted trail behind it (README 131).

Every place, time, size and colour comes from the timeline.
"""

import math

from PIL import Image, ImageDraw

from reelfactory.domain.route import Place
from reelfactory.domain.timeline import Journey

SMOOTHING = 4  # a dot is drawn this many times larger, then made small, so its edge is soft


class JourneyDrawing:
    """One scene's journey, with everything drawn more than once made once here."""

    def __init__(self, journey: Journey) -> None:
        self._journey = journey
        self._route = journey.route()
        self._traveller = _traveller(journey)
        self._dot = _dot(journey.look.dot_size, journey.look.trail_colour)

    def draw_on(self, frame: Image.Image, into_scene: float) -> None:
        """The trail so far, then the traveller standing on the point it has reached."""
        distance = self._journey.distance_at(into_scene, self._route)
        spacing = self._journey.look.dot_spacing
        for number in range(math.floor(distance / spacing) + 1):
            _paste_centred(frame, self._dot, self._route.place_at(number * spacing))
        here = self._route.place_at(distance)
        # Its bottom edge is on the point: it stands there.
        _paste_centred(frame, self._traveller, Place(here.x, here.y - self._traveller.height / 2))


def _paste_centred(frame: Image.Image, picture: Image.Image, middle: Place) -> None:
    left = round(middle.x - picture.width / 2)
    top = round(middle.y - picture.height / 2)
    frame.paste(picture, (left, top), picture)


def _traveller(journey: Journey) -> Image.Image:
    """The travelling picture at its size on the frame, its see-through parts kept."""
    with Image.open(journey.traveller_path) as opened:
        picture = opened.convert("RGBA")
    width = journey.look.traveller_width
    height = max(1, round(picture.height * width / picture.width))
    return picture.resize((width, height), Image.Resampling.LANCZOS)


def _dot(size: int, colour: str) -> Image.Image:
    large = Image.new("RGBA", (size * SMOOTHING, size * SMOOTHING), colour + "00")
    ImageDraw.Draw(large).ellipse((0, 0, large.width - 1, large.height - 1), fill=colour)
    return large.resize((size, size), Image.Resampling.LANCZOS)
