"""Tests for a journey: the path through its stops and where the traveller is (README 131)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from reelfactory.domain.route import Place, Route
from reelfactory.domain.timeline import Journey, JourneyLook, JourneyStop

LOOK = JourneyLook(
    traveller_width=100, trail_colour="#AA0000", dot_size=10, dot_spacing=30, bend=0.0
)
A, B, C = Place(100, 100), Place(100, 500), Place(400, 500)


def journey(*arrivals: float, look: JourneyLook = LOOK) -> Journey:
    stops = tuple(
        JourneyStop(place=place, arrives=arrives)
        for place, arrives in zip((A, B, C), arrivals, strict=False)
    )
    return Journey(traveller_path=Path("cup.png"), look=look, stops=stops)


def test_a_straight_route_is_as_long_as_its_legs() -> None:
    assert Route((A, B, C), bend=0).stop_distances == pytest.approx([0, 400, 700])


def test_a_bent_leg_bows_out_by_its_share_and_still_meets_both_stops() -> None:
    route = Route((A, B), bend=0.25)
    length = route.stop_distances[-1]

    assert length > 400
    assert (route.place_at(0), route.place_at(length)) == (A, B)
    middle = route.place_at(length / 2)
    assert (middle.x, middle.y) == pytest.approx((200, 300), abs=0.5)


def test_a_place_before_the_start_or_past_the_end_is_the_first_or_last_stop() -> None:
    route = Route((A, B), bend=0)

    assert (route.place_at(-5), route.place_at(9999)) == (A, B)


def test_the_traveller_is_at_each_stop_at_its_second_and_waits_before_and_after() -> None:
    trip = journey(1.0, 2.0, 4.0)
    route = trip.route()

    distances = [trip.distance_at(seconds, route) for seconds in (0, 1, 1.5, 2, 3, 4, 9)]

    assert distances == pytest.approx([0, 0, 200, 400, 550, 700, 700])


def test_the_traveller_leaves_a_stop_softly() -> None:
    trip = journey(0.0, 1.0)

    assert trip.distance_at(0.1, trip.route()) < 0.1 * 400


@pytest.mark.parametrize("arrivals", [(1.0, 1.0), (2.0, 1.0)])
def test_a_stop_reached_no_later_than_the_one_before_is_refused(
    arrivals: tuple[float, float],
) -> None:
    with pytest.raises(ValidationError, match="reached later than the one before"):
        journey(*arrivals)
