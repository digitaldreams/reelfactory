"""The switches every tool fake shares: not ready, queued failures, recorded calls, releases."""

from datetime import UTC, datetime

import pytest

from reelfactory.adapters.fakes import FakeNotifier, FakeVisionModel
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError


def test_b95_groundwork_not_ready_raises_with_its_fix_hint() -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    notifier = FakeNotifier()
    notifier.set_not_ready("start the tool")
    with pytest.raises(ToolNotReadyError) as raised:
        notifier.check_ready()
    assert raised.value.fix_hint == "start the tool"


def test_b93_groundwork_queued_failures_come_out_in_order_then_work_resumes() -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    retry_at = datetime(2026, 12, 8, 9, 30, tzinfo=UTC)
    first = TemporaryError("busy", retry_at)
    second = TemporaryError("busy again")
    notifier = FakeNotifier()
    notifier.fail_next(first)
    notifier.fail_next(second)
    with pytest.raises(TemporaryError) as raised_first:
        notifier.notify("one")
    with pytest.raises(TemporaryError) as raised_second:
        notifier.notify("two")
    assert raised_first.value is first
    assert raised_second.value is second
    notifier.notify("three")
    assert notifier.messages == ["three"]


def test_a_queued_not_ready_error_is_raised_by_the_next_work_call() -> None:
    notifier = FakeNotifier()
    notifier.fail_next(ToolNotReadyError("down", "start it"))
    with pytest.raises(ToolNotReadyError, match="down"):
        notifier.notify("hello")


def test_calls_are_recorded_in_order_including_failed_ones() -> None:
    notifier = FakeNotifier()
    notifier.fail_next(TemporaryError("busy"))
    with pytest.raises(TemporaryError):
        notifier.notify("one")
    notifier.notify("two")
    assert notifier.calls == [Call("notify", ("one",)), Call("notify", ("two",))]


def test_b97_groundwork_releases_are_counted() -> None:
    """Groundwork only: the full proof of this behaviour comes in T1.9 or T1.10."""
    notifier = FakeNotifier()
    assert notifier.release_count == 0
    notifier.release()
    notifier.release()
    assert notifier.release_count == 2


def test_a_release_is_noted_in_the_shared_list_with_the_fakes_name_and_not_in_calls() -> None:
    shared: list[Call] = []
    checker = FakeVisionModel(shared_calls=shared)

    checker.release()

    assert shared == [Call("release", ("FakeVisionModel",))]
    assert checker.calls == []
    assert checker.release_count == 1
