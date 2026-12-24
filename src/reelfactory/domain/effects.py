"""Effects: something small that happens inside a scene's picture (README 132).

The painting itself is never bent. Light spreads over it, steam or rain is drawn over it, or a
small supplied picture lands on it. Places are pixels of the finished frame when the picture just
fills it; the camera then moves the picture and its effects together. Every time is in seconds
from the start of the scene.
"""

import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from reelfactory.domain.colour import Colour
from reelfactory.domain.route import Place

BOUNCE_SHARE = 0.07  # how high a landed thing hops, as a share of the height it fell
BOUNCE_SECONDS = 0.22


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class EffectsLook(_Part):
    """The profile's `[effects]` table: how every effect of the page looks.

    - `night_colour`: a scene whose light wakes is first seen through this colour
    - `glow_colour`: the warm shine around each lamp once it is lit
    - `light_seconds`: how long the light takes to spread over the whole picture
    - `steam_colour`, `rain_colour`: what steam and rain are drawn in
    - `landing_height`, `landing_seconds`: how far above its place an arriving thing starts, in
      pixels, and how long it falls
    """

    night_colour: Colour
    glow_colour: Colour
    light_seconds: float = Field(gt=0, strict=True)
    steam_colour: Colour
    rain_colour: Colour
    landing_height: int = Field(gt=0, strict=True)
    landing_seconds: float = Field(gt=0, strict=True)


class LightWakes(_Part):
    """The picture is dark until `start`; then light spreads from the lamps over all of it."""

    lamps: tuple[Place, ...] = Field(min_length=1)
    start: float = Field(ge=0)


class Steam(_Part):
    """Steam that rises from a place, as wide as `width`, from `start` on."""

    place: Place
    width: int = Field(gt=0)
    start: float = Field(ge=0)


class Rain(_Part):
    """Rain inside an area (its corners in order), from `start` on."""

    corners: tuple[Place, ...] = Field(min_length=3)
    start: float = Field(ge=0)


class Arrival(_Part):
    """A small see-through picture that drops at `start` and stands on its place from then on."""

    picture_path: Path
    place: Place
    width: int = Field(gt=0)
    start: float = Field(ge=0)


class Effects(_Part):
    """Every effect of one scene, and the page's look for them."""

    look: EffectsLook
    lights: tuple[LightWakes, ...] = ()
    steam: tuple[Steam, ...] = ()
    rain: tuple[Rain, ...] = ()
    arrivals: tuple[Arrival, ...] = ()

    @property
    def never_rests(self) -> bool:
        """True when something moves until the scene ends: steam, rain or a burning lamp."""
        return bool(self.lights or self.steam or self.rain)


def share_lit(seconds_since_start: float, light_seconds: float) -> float:
    """How far the light has spread: 0 before it wakes, 1 when it covers the picture."""
    share = min(max(seconds_since_start / light_seconds, 0), 1)
    return 1 - (1 - share) ** 2  # quick at first, as a lamp catches, then slower


def flicker(seconds: float) -> float:
    """The strength of a lamp's glow at a moment, near 1: two slow waves that never line up."""
    return 1 + 0.10 * math.sin(seconds * 7.1) + 0.06 * math.sin(seconds * 11.7 + 1)


def height_above(seconds_since_start: float, look: EffectsLook) -> float:
    """How far above its place an arriving thing is: it falls, hops once and stands."""
    if seconds_since_start < look.landing_seconds:
        fallen = max(seconds_since_start, 0) / look.landing_seconds
        return look.landing_height * (1 - fallen * fallen)
    hop = (seconds_since_start - look.landing_seconds) / BOUNCE_SECONDS
    if hop >= 1:
        return 0
    return look.landing_height * BOUNCE_SHARE * 4 * hop * (1 - hop)
