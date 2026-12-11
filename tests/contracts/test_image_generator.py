"""Contract tests for the image generator port: the fake and, with --real, Draw Things."""

from pathlib import Path

import pytest
from PIL import Image

from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.adapters.fakes import FakeImageGenerator
from reelfactory.ports.image_generator import ImageGenerator


def small_painter() -> DrawThingsImageGenerator:
    """A small size keeps the real picture quick."""
    return DrawThingsImageGenerator(width=256, height=448)


@pytest.fixture(
    params=[
        FakeImageGenerator,
        pytest.param(small_painter, marks=pytest.mark.real),
    ],
    ids=["fake", "drawthings"],
)
def painter(request: pytest.FixtureRequest) -> ImageGenerator:
    return request.param()


def test_generate_writes_the_file_and_says_true(painter: ImageGenerator, tmp_path: Path) -> None:
    output = tmp_path / "pictures" / "scene-1-a.png"
    assert painter.generate("a red boat at dawn", "flat colours", output) is True
    assert output.is_file()


@pytest.mark.real
def test_b10_a_real_picture_has_the_size_the_options_ask_for(tmp_path: Path) -> None:
    output = tmp_path / "scene-1-a.png"

    assert small_painter().generate("a red boat at dawn", "flat colours", output)

    assert Image.open(output).size == (256, 448)
