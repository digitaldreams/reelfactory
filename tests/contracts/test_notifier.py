"""Contract tests for the notifier port."""

import pytest

from reelfactory.adapters.fakes import FakeNotifier
from reelfactory.adapters.terminal import TerminalNotifier
from reelfactory.ports.notifier import Notifier


@pytest.fixture(params=[FakeNotifier, TerminalNotifier], ids=["fake", "terminal"])
def notifier(request: pytest.FixtureRequest) -> Notifier:
    return request.param()


def test_notify_accepts_a_message(notifier: Notifier) -> None:
    """The promise: a message is accepted without error."""
    notifier.notify("The video is done.")
