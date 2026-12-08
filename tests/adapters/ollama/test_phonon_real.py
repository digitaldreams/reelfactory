"""Real calls to a running Ollama with the phonon model. Run with `--real`."""

import json
import urllib.request
import wave
from collections.abc import Iterator
from pathlib import Path

import pytest

from reelfactory.adapters.ollama import PhononSpeechSynthesizer
from reelfactory.domain.errors import ToolNotReadyError

pytestmark = pytest.mark.real


@pytest.fixture
def voice() -> Iterator[PhononSpeechSynthesizer]:
    """A phonon voice that unloads the model afterwards, even when the test fails."""
    phonon = PhononSpeechSynthesizer()
    yield phonon
    phonon.release()


def test_phonon_speaks_a_line_to_a_wav_file_with_its_true_length(
    voice: PhononSpeechSynthesizer, tmp_path: Path
) -> None:
    output = tmp_path / "voice" / "scene-1.wav"

    assert voice.speak("Hello from reelfactory.", None, output) is True

    with wave.open(str(output)) as audio:
        seconds = audio.getnframes() / audio.getframerate()
    assert 0.5 < seconds < 10


def test_phonon_is_ready(voice: PhononSpeechSynthesizer) -> None:
    voice.check_ready()


def test_phonon_readiness_does_not_load_the_model(voice: PhononSpeechSynthesizer) -> None:
    voice.release()
    voice.check_ready()

    assert not [name for name in _loaded_model_names() if name.startswith("phonon")]


def test_phonon_readiness_names_a_voice_it_lacks() -> None:
    voice = PhononSpeechSynthesizer(voice="Nobody At All")
    with pytest.raises(ToolNotReadyError, match="Nobody At All"):
        voice.check_ready()


def test_phonon_with_an_unknown_voice_names_the_voice(tmp_path: Path) -> None:
    voice = PhononSpeechSynthesizer(voice="Nobody At All")
    try:
        with pytest.raises(ToolNotReadyError, match="Nobody At All"):
            voice.speak("Hello.", None, tmp_path / "unused.wav")
    finally:
        voice.release()


def _loaded_model_names() -> list[str]:
    """The names of the models Ollama has loaded in memory right now."""
    with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as response:
        return [model["name"] for model in json.loads(response.read())["models"]]
