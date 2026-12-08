"""Contract tests for the tool port: what every tool fake (and later every real tool) promises.

Part 2 of the fakes (T1.7b) adds the picture-side fakes to this list.
"""

import pytest

from reelfactory.adapters.fakes import (
    FakeAligner,
    FakeNotifier,
    FakeSpeechSynthesizer,
    FakeTextNormalizer,
)
from reelfactory.ports.tool import Tool


@pytest.fixture(
    params=[FakeTextNormalizer, FakeSpeechSynthesizer, FakeAligner, FakeNotifier],
    ids=lambda adapter: adapter.__name__,
)
def tool(request: pytest.FixtureRequest) -> Tool:
    return request.param()


def test_a_new_tool_is_ready(tool: Tool) -> None:
    tool.check_ready()


def test_release_is_safe_to_call_twice(tool: Tool) -> None:
    tool.release()
    tool.release()
