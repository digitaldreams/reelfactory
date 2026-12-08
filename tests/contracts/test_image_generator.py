"""Contract tests for the image generator port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeImageGenerator
from reelfactory.ports.image_generator import ImageGenerator


@pytest.fixture(params=[FakeImageGenerator], ids=["fake"])
def painter(request: pytest.FixtureRequest) -> ImageGenerator:
    return request.param()


def test_generate_writes_the_file_and_says_true(painter: ImageGenerator, tmp_path: Path) -> None:
    output = tmp_path / "pictures" / "scene-1-a.png"
    assert painter.generate("a red boat at dawn", "flat colours", output) is True
    assert output.is_file()
