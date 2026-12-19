"""Contract tests for the image generator port: the fake, and with --real Draw Things and OpenAI."""

from pathlib import Path

import pytest
from openai_real import SMALLEST_SIZE, real_openai_painter
from openai_server import KEY, PlayedOpenAi
from PIL import Image

from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.adapters.fakes import FakeImageGenerator
from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.ports.image_generator import ImageGenerator


def small_painter() -> DrawThingsImageGenerator:
    """A small size keeps the real picture quick."""
    return DrawThingsImageGenerator(width=256, height=448)


@pytest.fixture(
    params=[
        "fake",
        "openai-played",
        pytest.param("drawthings", marks=pytest.mark.real),
        pytest.param("openai", marks=[pytest.mark.real, pytest.mark.paid]),
    ]
)
def painter(request: pytest.FixtureRequest) -> ImageGenerator:
    """Each adapter by name; the played OpenAI is a local server, so it runs by default."""
    match request.param:
        case "fake":
            return FakeImageGenerator()
        case "openai-played":
            server: PlayedOpenAi = request.getfixturevalue("openai")
            return OpenAiImageGenerator(api_key=KEY, url=server.url)
        case "drawthings":
            return small_painter()
        case _:
            return real_openai_painter()


def test_generate_writes_the_file_and_says_true(painter: ImageGenerator, tmp_path: Path) -> None:
    output = tmp_path / "pictures" / "scene-1-a.png"
    assert painter.generate("a red boat at dawn", "flat colours", output) is True
    assert output.is_file()


@pytest.mark.real
def test_b10_a_real_picture_has_the_size_the_options_ask_for(tmp_path: Path) -> None:
    output = tmp_path / "scene-1-a.png"

    assert small_painter().generate("a red boat at dawn", "flat colours", output)

    assert Image.open(output).size == (256, 448)


@pytest.mark.real
@pytest.mark.paid
def test_b10_a_real_openai_picture_has_the_size_the_options_ask_for(tmp_path: Path) -> None:
    output = tmp_path / "scene-1-a.png"

    assert real_openai_painter().generate("a red boat at dawn", "flat colours", output)

    assert Image.open(output).size == SMALLEST_SIZE
