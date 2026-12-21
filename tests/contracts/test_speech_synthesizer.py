"""Contract tests for the speech synthesizer port."""

from pathlib import Path

import pytest
from elevenlabs_real import real_elevenlabs_voice
from elevenlabs_server import PlayedElevenLabs

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.adapters.fakes import FakeSpeechSynthesizer
from reelfactory.adapters.ollama import PhononSpeechSynthesizer
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer

# Each case is an adapter and a mood. The real ElevenLabs gets one case only: it spends credits,
# so it is also marked `paid` and speaks one line, one word (no --paid, no spending).
CASES = [
    pytest.param(("fake", None), id="fake-no-mood"),
    pytest.param(("fake", "warm"), id="fake-warm"),
    pytest.param(("elevenlabs-played", None), id="elevenlabs-played-no-mood"),
    pytest.param(("elevenlabs-played", "warm"), id="elevenlabs-played-warm"),
    pytest.param(("phonon", None), id="phonon-no-mood", marks=pytest.mark.real),
    pytest.param(("phonon", "warm"), id="phonon-warm", marks=pytest.mark.real),
    pytest.param(
        ("elevenlabs", None),
        id="elevenlabs-no-mood",
        marks=[pytest.mark.real, pytest.mark.paid],
    ),
]


@pytest.fixture(params=CASES)
def case(request: pytest.FixtureRequest) -> tuple[str, str | None]:
    return request.param


@pytest.fixture
def voice(case: tuple[str, str | None], request: pytest.FixtureRequest) -> SpeechSynthesizer:
    """The adapter of the case; ElevenLabs is met on a played server, so no credits are spent."""
    match case[0]:
        case "fake":
            return FakeSpeechSynthesizer()
        case "elevenlabs-played":
            server: PlayedElevenLabs = request.getfixturevalue("elevenlabs")
            return ElevenLabsSpeechSynthesizer(voice="a-voice", api_key="a-key", url=server.url)
        case "phonon":
            return PhononSpeechSynthesizer()
        case _:
            return real_elevenlabs_voice()


@pytest.fixture
def spoken_text(voice: SpeechSynthesizer) -> str:
    """A short line with no digit. The real ElevenLabs gets one Bangla word, to spend the least."""
    return "কফি" if isinstance(voice, ElevenLabsSpeechSynthesizer) else "hello there"


def test_speak_writes_the_file_and_says_true(
    voice: SpeechSynthesizer, case: tuple[str, str | None], spoken_text: str, tmp_path: Path
) -> None:
    output = tmp_path / "voice" / "scene-1.wav"
    assert voice.speak(spoken_text, case[1], output) is True
    assert output.is_file()
    assert output.stat().st_size > 0


def test_the_text_to_send_holds_the_whole_line_and_no_digit(
    voice: SpeechSynthesizer, case: tuple[str, str | None], spoken_text: str
) -> None:
    text = voice.text_to_send(spoken_text, case[1])
    assert text.endswith(spoken_text)
    assert not any(character.isdigit() for character in text)
