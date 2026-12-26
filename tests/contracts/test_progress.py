"""Contract tests for the progress port (B110)."""

from datetime import UTC, datetime

import pytest

from reelfactory.adapters.fakes import FakeClock, FakeProgress
from reelfactory.adapters.terminal import TerminalProgress
from reelfactory.ports.progress import Progress

START = datetime(2026, 12, 26, 9, 5, 7, tzinfo=UTC)


def _terminal() -> Progress:
    return TerminalProgress(FakeClock(START))


@pytest.fixture(params=[FakeProgress, _terminal], ids=["fake", "terminal"])
def progress(request: pytest.FixtureRequest) -> Progress:
    return request.param()


def test_say_accepts_a_line(progress: Progress) -> None:
    """B110, the promise: a line is accepted without error."""
    progress.say("validate: started")


def test_fake_keeps_the_lines_in_order() -> None:
    fake = FakeProgress()
    fake.say("one")
    fake.say("two")
    assert fake.lines == ["one", "two"]


@pytest.mark.usefixtures("dhaka_time")
def test_terminal_puts_this_macs_time_in_front_on_standard_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """B110: `HH:MM:SS  line` on standard error, in this Mac's zone, nothing on standard output."""
    TerminalProgress(FakeClock(START)).say("pictures: started")
    captured = capsys.readouterr()
    assert captured.err == "15:05:07  pictures: started\n"  # 09:05:07 UTC is 15:05:07 in Dhaka
    assert captured.out == ""
