"""Contract tests for the speech synthesizer port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeSpeechSynthesizer
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer


@pytest.fixture(params=[FakeSpeechSynthesizer], ids=["fake"])
def voice(request: pytest.FixtureRequest) -> SpeechSynthesizer:
    return request.param()


@pytest.mark.parametrize("mood", [None, "warm"])
def test_speak_writes_the_file_and_says_true(
    voice: SpeechSynthesizer, tmp_path: Path, mood: str | None
) -> None:
    output = tmp_path / "voice" / "scene-1.wav"
    assert voice.speak("hello there", mood, output) is True
    assert output.is_file()
