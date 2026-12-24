"""Drawing a scene's effects on its painting (README 132): light, steam, rain and arrivals.

They are drawn on the painting before the camera looks at it, so a zoom or a slide moves the
painting and its effects as one. Every place, time and colour comes from the timeline.
"""

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from reelfactory.domain.effects import (
    Effects,
    LightWakes,
    Rain,
    Steam,
    flicker,
    height_above,
    share_lit,
)
from reelfactory.domain.route import Place
from reelfactory.domain.timeline import eased

SOFT_EDGE = 0.45  # the light's edge, as a share of the way it spreads
GLOW_REACH = 0.16  # how far a lamp's own shine reaches, as a share of the same way
GLOW_STRENGTH = 105  # of 255
STEAM_STRENGTH = 150  # of 255
STEAM_HEIGHT = 2.6  # of the steam's width
RAIN_STRENGTH = 150  # of 255
RAIN_LENGTH = 0.05  # one streak, as a share of the painting's height
RAIN_FALLS_PER_SECOND = 0.75  # painting heights a drop falls in a second
AREA_PER_DROP = 9000  # square pixels of the painting


class EffectsDrawing:
    """One scene's effects, with everything that is used in every frame made once."""

    def __init__(self, effects: Effects, painting: Image.Image, frame: tuple[int, int]) -> None:
        self._effects = effects
        self._painting = painting
        self._scale = min(painting.width / frame[0], painting.height / frame[1])
        self._left = (painting.width - frame[0] * self._scale) / 2
        self._top = (painting.height - frame[1] * self._scale) / 2
        self._lights = [_Light(self, light) for light in effects.lights]
        self._rain = [_RainArea(self, rain) for rain in effects.rain]
        self._arriving = [
            _small_picture(item.picture_path, round(item.width * self._scale))
            for item in effects.arrivals
        ]

    @property
    def painting(self) -> Image.Image:
        return self._painting

    @property
    def effects(self) -> Effects:
        return self._effects

    def on_painting(self, place: Place) -> Place:
        """A place of the frame as a place of the painting, which has its own size."""
        return Place(self._left + place.x * self._scale, self._top + place.y * self._scale)

    def picture_at(self, into_scene: float) -> Image.Image:
        """The painting with its effects at this moment of the scene."""
        picture = self._painting.copy()
        for item, small in zip(self._effects.arrivals, self._arriving, strict=True):
            self._draw_arrival(picture, small, item.place, into_scene - item.start)
        for steam in self._effects.steam:
            if into_scene >= steam.start:
                self._draw_steam(picture, steam, into_scene)
        for rain in self._rain:
            rain.draw_on(picture, into_scene)
        for light in self._lights:
            picture = light.over(picture, into_scene)
        return picture

    def _draw_arrival(
        self, picture: Image.Image, small: Image.Image, place: Place, since_start: float
    ) -> None:
        if since_start < 0:
            return
        look = self._effects.look
        stands = self.on_painting(place)
        above = height_above(since_start, look) * self._scale
        corner = (round(stands.x - small.width / 2), round(stands.y - small.height - above))
        shown = min(since_start / (look.landing_seconds / 2), 1)  # it fades in while it falls
        alpha = small.getchannel("A").point([round(level * shown) for level in range(256)])
        picture.paste(small, corner, alpha)

    def _draw_steam(self, picture: Image.Image, steam: Steam, into_scene: float) -> None:
        mask = _steam_mask(round(steam.width * self._scale), into_scene, into_scene - steam.start)
        foot = self.on_painting(steam.place)
        corner = (round(foot.x - mask.width / 2), round(foot.y - mask.height))
        colour = Image.new("RGB", mask.size, self._effects.look.steam_colour)
        picture.paste(colour, corner, mask)


class _Light:
    """A picture that is dark until its lamps are lit, and then glows softly."""

    def __init__(self, drawing: EffectsDrawing, light: LightWakes) -> None:
        self._look = drawing.effects.look
        self._start = light.start
        size = drawing.painting.size
        self._night = Image.new("RGB", size, self._look.night_colour)
        self._glow = Image.new("RGB", size, self._look.glow_colour)
        self._distance = _distance_from([drawing.on_painting(lamp) for lamp in light.lamps], size)
        furthest = self._distance.getextrema()[1]
        assert isinstance(furthest, int | float), "a one-channel picture has one pair of extremes"
        self._furthest = max(furthest, 1)

    def over(self, picture: Image.Image, into_scene: float) -> Image.Image:
        lit = share_lit(into_scene - self._start, self._look.light_seconds)
        if lit < 1:
            dark = ImageChops.multiply(picture, self._night)
            picture = Image.composite(picture, dark, self._distance.point(self._spread(lit)))
        if lit > 0:
            strength = GLOW_STRENGTH * lit * flicker(into_scene)
            shine = self._distance.point(self._shine(strength))
            picture = Image.composite(ImageChops.screen(picture, self._glow), picture, shine)
        return picture

    def _spread(self, lit: float) -> list[int]:
        """How much of the lit picture shows at each distance from the nearest lamp."""
        edge = lit * (1 + SOFT_EDGE)
        levels = [(edge - level / self._furthest) / SOFT_EDGE for level in range(256)]
        return [round(255 * eased(min(max(level, 0), 1))) for level in levels]

    def _shine(self, strength: float) -> list[int]:
        near = [max(1 - level / (self._furthest * GLOW_REACH), 0) for level in range(256)]
        return [round(min(strength * level * level, 255)) for level in near]


class _RainArea:
    """Slanted streaks that fall for ever inside one area of the painting."""

    def __init__(self, drawing: EffectsDrawing, rain: Rain) -> None:
        self._start = rain.start
        self._colour = drawing.effects.look.rain_colour
        self._length = drawing.painting.height * RAIN_LENGTH
        self._speed = drawing.painting.height * RAIN_FALLS_PER_SECOND
        corners = [drawing.on_painting(corner) for corner in rain.corners]
        self._left = math.floor(min(corner.x for corner in corners))
        self._top = math.floor(min(corner.y for corner in corners))
        self._width = math.ceil(max(corner.x for corner in corners)) - self._left
        self._height = math.ceil(max(corner.y for corner in corners)) - self._top
        self._area = Image.new("L", (self._width, self._height), 0)
        ImageDraw.Draw(self._area).polygon(
            [(corner.x - self._left, corner.y - self._top) for corner in corners], fill=255
        )
        chance = random.Random(1)  # the same rain in every run
        self._drops = [
            (chance.random(), chance.random(), chance.uniform(0.75, 1.25), chance.uniform(0.4, 1))
            for _ in range(max(1, self._width * self._height // AREA_PER_DROP))
        ]

    def draw_on(self, picture: Image.Image, into_scene: float) -> None:
        if into_scene < self._start:
            return
        streaks = Image.new("L", self._area.size, 0)
        pen = ImageDraw.Draw(streaks)
        way = self._height + self._length
        for across, began, pace, strength in self._drops:
            low = (began * way + into_scene * self._speed * pace) % way
            x = across * self._width
            pen.line(
                (x + self._length * 0.12, low - self._length * pace, x, low),
                fill=round(RAIN_STRENGTH * strength),
                width=2 if strength > 0.7 else 1,
            )
        colour = Image.new("RGB", self._area.size, self._colour)
        soft = ImageChops.multiply(streaks.filter(ImageFilter.GaussianBlur(0.6)), self._area)
        picture.paste(colour, (self._left, self._top), soft)


def _distance_from(places: list[Place], size: tuple[int, int]) -> Image.Image:
    """Each pixel's distance to the nearest place, 255 being the picture's longer diagonal way."""
    reach = math.ceil(math.hypot(*size))
    # Pillow's own round gradient: 0 in the middle, 255 at the middle of a side.
    circle = Image.radial_gradient("L").resize((reach * 2, reach * 2), Image.Resampling.BILINEAR)
    nearest = Image.new("L", size, 255)
    for place in places:
        left, top = round(reach - place.x), round(reach - place.y)
        nearest = ImageChops.darker(
            nearest, circle.crop((left, top, left + size[0], top + size[1]))
        )
    return nearest


def _steam_mask(width: int, seconds: float, since_start: float) -> Image.Image:
    """Two soft ribbons that wave as they rise, thin at the foot and gone at the top."""
    height = round(width * STEAM_HEIGHT)
    mask = Image.new("L", (width * 2, height), 0)
    pen = ImageDraw.Draw(mask)
    grown = eased(min(since_start / 1.2, 1))
    for middle, phase, share in ((0.86, 0.0, 1.0), (1.16, 2.4, 0.78)):
        for step in range(height):
            up = step / height
            if up > share * grown:
                break
            sway = math.sin(up * 7.5 - seconds * 2.3 + phase) * width * 0.26 * up**0.7
            half = width * (0.03 + 0.13 * math.sin(math.pi * min(up / share, 1)) ** 0.8)
            fade = min(up * 9, 1) * (1 - up / share) ** 0.7
            y, x = height - 1 - step, width * middle + sway
            pen.line((x - half, y, x + half, y), fill=round(STEAM_STRENGTH * fade))
    return mask.filter(ImageFilter.GaussianBlur(max(width * 0.025, 1)))


def _small_picture(path: Path, width: int) -> Image.Image:
    with Image.open(path) as opened:
        picture = opened.convert("RGBA")
    height = max(1, round(picture.height * width / picture.width))
    return picture.resize((max(width, 1), height), Image.Resampling.LANCZOS)
