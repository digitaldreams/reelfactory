"""Contract tests for the tool port: what every tool fake (and later every real tool) promises."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from comfyui_folder import MODEL, TEXT_ENCODER, VAE, played_comfyui
from elevenlabs_real import real_elevenlabs_voice
from elevenlabs_server import PlayedElevenLabs
from indicf5_folder import played_indicf5
from mlx_audio_folder import played_mlx_audio

from reelfactory.adapters.claude import ClaudeArtReviewer
from reelfactory.adapters.comfyui import ComfyUiImageGenerator, ComfyUiPictureChanger
from reelfactory.adapters.drawthings import DrawThingsImageGenerator, DrawThingsPictureChanger
from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.adapters.fakes import (
    FakeAligner,
    FakeArtReviewer,
    FakeImageGenerator,
    FakeMotionGenerator,
    FakeNotifier,
    FakePictureChanger,
    FakeRenderer,
    FakeSpeechSynthesizer,
    FakeTextNormalizer,
    FakeVideoFinisher,
    FakeVideoInspector,
    FakeVisionModel,
)
from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher, FfmpegVideoInspector
from reelfactory.adapters.indicf5 import IndicF5SpeechSynthesizer
from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.adapters.ollama import MolmoVisionModel, PhononSpeechSynthesizer
from reelfactory.adapters.pauses import PauseAligner
from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.adapters.terminal import TerminalNotifier
from reelfactory.ports.tool import Tool


@pytest.fixture(
    params=[
        FakeTextNormalizer,
        FakeSpeechSynthesizer,
        FakeAligner,
        FakeNotifier,
        FakeArtReviewer,
        FakeImageGenerator,
        FakePictureChanger,
        FakeVisionModel,
        FakeMotionGenerator,
        FakeRenderer,
        FakeVideoFinisher,
        FakeVideoInspector,
        TerminalNotifier,
        EnglishTextNormalizer,
        PauseAligner,
        PillowRenderer,
        pytest.param(PhononSpeechSynthesizer, marks=pytest.mark.real),
        pytest.param(MlxAudioSpeechSynthesizer, marks=pytest.mark.real),
        pytest.param(real_elevenlabs_voice, marks=pytest.mark.real),
        pytest.param(DrawThingsImageGenerator, marks=pytest.mark.real),
        pytest.param(DrawThingsPictureChanger, marks=pytest.mark.real),
        pytest.param(ComfyUiImageGenerator, marks=pytest.mark.real),
        pytest.param(ComfyUiPictureChanger, marks=pytest.mark.real),
        pytest.param(StrataVisionModel, marks=pytest.mark.real),
        pytest.param(MolmoVisionModel, marks=pytest.mark.real),
        pytest.param(ClaudeArtReviewer, marks=pytest.mark.real),
        pytest.param(FfmpegVideoFinisher, marks=pytest.mark.real),
        pytest.param(FfmpegVideoInspector, marks=pytest.mark.real),
    ],
    ids=lambda adapter: adapter.__name__,
)
def tool(request: pytest.FixtureRequest) -> Iterator[Tool]:
    made: Tool = request.param()
    try:
        yield made
    finally:
        made.release()  # a real ComfyUI must never stay running after a test


def test_a_new_tool_is_ready(tool: Tool) -> None:
    tool.check_ready()


def test_release_is_safe_to_call_twice(tool: Tool) -> None:
    tool.release()
    tool.release()


def test_a_tool_is_still_ready_after_release(tool: Tool) -> None:
    """A station that paints and checks releases its painter between rounds, then uses it again."""
    tool.release()
    tool.check_ready()


def test_a_played_elevenlabs_is_ready_and_releases_safely(elevenlabs: PlayedElevenLabs) -> None:
    """The ElevenLabs voice against a played server: the same promises, no credits spent."""
    voice: Tool = ElevenLabsSpeechSynthesizer(voice="a-voice", api_key="a-key", url=elevenlabs.url)

    voice.check_ready()
    voice.release()
    voice.release()


def test_a_played_indicf5_is_ready_and_releases_safely(tmp_path: Path) -> None:
    voice: Tool = IndicF5SpeechSynthesizer(str(played_indicf5(tmp_path)))

    voice.check_ready()
    voice.release()
    voice.release()


def test_a_played_mlx_audio_is_ready_and_releases_safely(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh"])
    voice: Tool = MlxAudioSpeechSynthesizer(folder=str(played.folder), model=played.model)

    try:
        voice.check_ready()
        voice.release()
        voice.release()
        voice.check_ready()
    finally:
        voice.release()
    assert not played.was_started()


def test_a_played_comfyui_is_ready_and_releases_safely(tmp_path: Path) -> None:
    played = played_comfyui(tmp_path)
    painter: Tool = ComfyUiImageGenerator(
        folder=str(played.folder),
        models_folder=str(played.models_folder),
        model=MODEL,
        text_encoder=TEXT_ENCODER,
        vae=VAE,
    )

    painter.check_ready()
    painter.release()
    painter.release()
    painter.check_ready()


def test_a_played_comfyui_changer_is_ready_and_releases_safely(tmp_path: Path) -> None:
    played = played_comfyui(tmp_path)
    changer: Tool = ComfyUiPictureChanger(
        folder=str(played.folder),
        models_folder=str(played.models_folder),
        model=MODEL,
        text_encoder=TEXT_ENCODER,
        vae=VAE,
    )

    changer.check_ready()
    changer.release()
    changer.release()
    changer.check_ready()
