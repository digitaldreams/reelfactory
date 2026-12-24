"""Tests for how effects move in time (README 132)."""

import pytest

from reelfactory.domain.effects import (
    BOUNCE_SECONDS,
    Effects,
    EffectsLook,
    LightWakes,
    Steam,
    flicker,
    height_above,
    share_lit,
)
from reelfactory.domain.route import Place

LOOK = EffectsLook(
    night_colour="#202040",
    glow_colour="#FFCC66",
    light_seconds=2.0,
    steam_colour="#FFFFFF",
    rain_colour="#FFFFFF",
    landing_height=100,
    landing_seconds=0.4,
)


def test_the_light_spreads_from_nothing_to_everything_and_stays() -> None:
    shares = [share_lit(seconds, LOOK.light_seconds) for seconds in (-1, 0, 1, 2, 9)]

    assert shares == pytest.approx([0, 0, 0.75, 1, 1])


def test_a_lamp_flickers_only_a_little() -> None:
    strengths = [flicker(step / 10) for step in range(200)]

    assert 0.8 < min(strengths) < 1 < max(strengths) < 1.2


def test_an_arriving_thing_falls_hops_once_and_stands() -> None:
    landed = LOOK.landing_seconds

    assert height_above(0, LOOK) == 100
    assert height_above(landed / 2, LOOK) == pytest.approx(75)
    assert height_above(landed, LOOK) == pytest.approx(0)
    assert height_above(landed + BOUNCE_SECONDS / 2, LOOK) == pytest.approx(7)
    assert height_above(landed + BOUNCE_SECONDS + 0.01, LOOK) == 0


def test_steam_and_lamps_never_rest_but_a_landed_cup_does() -> None:
    steam = Effects(look=LOOK, steam=(Steam(place=Place(1, 1), width=5, start=0),))
    lamp = Effects(look=LOOK, lights=(LightWakes(lamps=(Place(1, 1),), start=0),))

    assert steam.never_rests
    assert lamp.never_rests
    assert not Effects(look=LOOK).never_rests
