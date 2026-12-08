"""Contract tests for the clock port."""

from datetime import UTC, datetime, timedelta

import pytest

from reelfactory.adapters.fakes import FakeClock
from reelfactory.adapters.system import SystemClock
from reelfactory.ports.clock import Clock

START = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


@pytest.fixture(params=[lambda: FakeClock(START), SystemClock], ids=["fake", "system"])
def clock(request: pytest.FixtureRequest) -> Clock:
    return request.param()


def test_now_is_timezone_aware(clock: Clock) -> None:
    assert clock.now().tzinfo is not None


def test_after_waiting_it_is_at_least_that_moment(clock: Clock) -> None:
    moment = clock.now() + timedelta(milliseconds=20)
    clock.wait_until(moment)
    assert clock.now() >= moment


def test_waiting_for_a_past_moment_returns_at_once(clock: Clock) -> None:
    before = clock.now()
    clock.wait_until(before - timedelta(hours=1))
    assert clock.now() >= before
