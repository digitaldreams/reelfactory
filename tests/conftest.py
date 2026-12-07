"""Shared pytest setup: tests marked `real` call real tools and run only with --real."""

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--real", action="store_true", default=False, help="Run tests marked real.")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--real"):
        return
    skip_real = pytest.mark.skip(reason="calls a real tool: run with --real (make test-real)")
    for item in items:
        if item.get_closest_marker("real") is not None:
            item.add_marker(skip_real)
