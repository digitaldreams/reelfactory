"""Contract tests for the image generator port: the fake, and with --real the real painters."""

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from comfyui_folder import MODEL, TEXT_ENCODER, VAE, played_comfyui
from openai_real import SMALLEST_SIZE, real_openai_painter
from openai_server import KEY, PlayedOpenAi
from PIL import Image

from reelfactory.adapters.comfyui import ComfyUiImageGenerator
from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.adapters.fakes import FakeImageGenerator
from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.ports.image_generator import ImageGenerator


def small_painter() -> DrawThingsImageGenerator:
    """A small size keeps the real picture quick."""
    return DrawThingsImageGenerator(width=256, height=448)


def small_comfyui_painter() -> ComfyUiImageGenerator:
    """A small size and few steps keep the real picture quick; the default folders."""
    return ComfyUiImageGenerator(width=256, height=448, steps=4)


@pytest.fixture(
    params=[
        "fake",
        "openai-played",
        "comfyui-played",
        pytest.param("drawthings", marks=pytest.mark.real),
        pytest.param("comfyui", marks=pytest.mark.real),
        pytest.param("openai", marks=[pytest.mark.real, pytest.mark.paid]),
    ]
)
def painter(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[ImageGenerator]:
    """Each adapter by name; the played ones are local, so they run by default.

    The painter is released at the end, also when the test fails: a real ComfyUI would else
    stay running with its model loaded.
    """
    match request.param:
        case "fake":
            made: ImageGenerator = FakeImageGenerator()
        case "openai-played":
            server: PlayedOpenAi = request.getfixturevalue("openai")
            made = OpenAiImageGenerator(api_key=KEY, url=server.url)
        case "comfyui-played":
            played = played_comfyui(tmp_path / "comfyui", real_picture=True)
            made = ComfyUiImageGenerator(
                folder=str(played.folder),
                models_folder=str(played.models_folder),
                model=MODEL,
                text_encoder=TEXT_ENCODER,
                vae=VAE,
                width=256,
                height=448,
                sleep=lambda _: time.sleep(0.01),
            )
        case "drawthings":
            made = small_painter()
        case "comfyui":
            made = small_comfyui_painter()
        case _:
            made = real_openai_painter()
    try:
        yield made
    finally:
        made.release()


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
def test_b10_a_real_comfyui_picture_has_the_size_the_options_ask_for(tmp_path: Path) -> None:
    output = tmp_path / "scene-1-a.png"
    painter = small_comfyui_painter()
    try:
        assert painter.generate("a red boat at dawn", "flat colours", output)
    finally:
        painter.release()

    assert Image.open(output).size == (256, 448)


@pytest.mark.real
@pytest.mark.paid
def test_b10_a_real_openai_picture_has_the_size_the_options_ask_for(tmp_path: Path) -> None:
    output = tmp_path / "scene-1-a.png"

    assert real_openai_painter().generate("a red boat at dawn", "flat colours", output)

    assert Image.open(output).size == SMALLEST_SIZE
