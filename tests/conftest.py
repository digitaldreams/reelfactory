"""Shared pytest setup: `real` tests need --real; `paid` ones (they spend credits) also --paid."""

from collections.abc import Iterator

import pytest
from elevenlabs_server import PlayedElevenLabs
from openai_server import PlayedOpenAi


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--real", action="store_true", default=False, help="Run tests marked real.")
    parser.addoption(
        "--paid",
        action="store_true",
        default=False,
        help="Also run tests marked paid: they spend API credits. Use only with --real.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_real = pytest.mark.skip(reason="calls a real tool: run with --real (make test-real)")
    skip_paid = pytest.mark.skip(reason="spends paid credits: run with --real --paid, on request")
    for item in items:
        if item.get_closest_marker("real") is not None and not config.getoption("--real"):
            item.add_marker(skip_real)
        if item.get_closest_marker("paid") is not None and not config.getoption("--paid"):
            item.add_marker(skip_paid)


@pytest.fixture
def elevenlabs() -> Iterator[PlayedElevenLabs]:
    """A played ElevenLabs on this machine, so no test spends credits."""
    server = PlayedElevenLabs()
    yield server
    server.stop()


@pytest.fixture
def openai() -> Iterator[PlayedOpenAi]:
    """A played OpenAI on this machine, so no test spends credits."""
    server = PlayedOpenAi()
    yield server
    server.stop()
