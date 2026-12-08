"""Fixtures shared by the station tests."""

from pathlib import Path

import pytest
from factory_line import FactoryLine


@pytest.fixture
def factory(tmp_path: Path) -> FactoryLine:
    return FactoryLine(tmp_path)
