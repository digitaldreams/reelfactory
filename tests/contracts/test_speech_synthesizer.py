"""Contract tests for the speech synthesizer port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeSpeechSynthesizer
from reelfactory.adapters.ollama import PhononSpeechSynthesizer
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer


@pytest.fixture(
    params=[
        pytest.param(FakeSpeechSynthesizer, id="fake"),
        pytest.param(PhononSpeechSynthesizer, id="phonon", marks=pytest.mark.real),
    ]
)
def voice(request: pytest.FixtureRequest) -> SpeechSynthesizer:
    return request.param()


@pytest.mark.parametrize("mood", [None, "warm"])
def test_speak_writes_the_file_and_says_true(
    voice: SpeechSynthesizer, tmp_path: Path, mood: str | None
) -> None:
    output = tmp_path / "voice" / "scene-1.wav"
    assert voice.speak("hello there", mood, output) is True
    assert output.is_file()
    assert output.stat().st_size > 0
