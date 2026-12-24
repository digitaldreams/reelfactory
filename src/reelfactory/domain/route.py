"""The path a traveller takes over a picture: soft curves from stop to stop (README 131).

Plain geometry, in pixels of the finished frame. It draws nothing and knows no time: the journey
in `timeline.py` says how far the traveller has come, and this says where that is.
"""

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

STEPS_PER_LEG = 60  # short straight pieces that make one curve; more would not be seen


@dataclass(frozen=True)
class Place:
    """A point of the frame, in pixels from its left and its top edge."""

    x: float
    y: float

    def distance_to(self, other: Place) -> float:
        return math.hypot(other.x - self.x, other.y - self.y)


class Route:
    """The whole path through the stops, measured along its curves."""

    def __init__(self, stops: Sequence[Place], bend: float) -> None:
        """`bend` is how far a leg bows out to its side, as a share of the leg's length."""
        self._points = [stops[0]]
        self._distances = [0.0]  # how far along the path each point is
        self.stop_distances = [0.0]
        for start, end in pairwise(stops):
            for point in _curve(start, end, bend):
                self._distances.append(self._distances[-1] + self._points[-1].distance_to(point))
                self._points.append(point)
            self.stop_distances.append(self._distances[-1])

    def place_at(self, distance: float) -> Place:
        """The point this far along the path; the first or the last stop when outside it."""
        if distance <= 0:
            return self._points[0]
        if distance >= self._distances[-1]:
            return self._points[-1]
        after = bisect_right(self._distances, distance)
        start, end = self._points[after - 1], self._points[after]
        piece = self._distances[after] - self._distances[after - 1]
        share = (distance - self._distances[after - 1]) / piece
        return Place(start.x + (end.x - start.x) * share, start.y + (end.y - start.y) * share)


def _curve(start: Place, end: Place, bend: float) -> list[Place]:
    """The points after `start` on a curve to `end` that bows out to one side."""
    # The pull point sits beside the middle of the leg; the curve goes half as far out as it.
    pull = Place(
        (start.x + end.x) / 2 + (end.y - start.y) * bend * 2,
        (start.y + end.y) / 2 - (end.x - start.x) * bend * 2,
    )
    points: list[Place] = []
    for step in range(1, STEPS_PER_LEG + 1):
        done = step / STEPS_PER_LEG
        left = 1 - done
        points.append(
            Place(
                left * left * start.x + 2 * left * done * pull.x + done * done * end.x,
                left * left * start.y + 2 * left * done * pull.y + done * done * end.y,
            )
        )
    return points
