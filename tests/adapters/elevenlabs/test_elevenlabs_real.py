"""One real call to ElevenLabs. It costs credits: run it only when the owner asks (`--real --paid`).

It speaks the shortest Bangla line there is, one word. Never run it by habit.
"""

import wave
from pathlib import Path

import pytest
from elevenlabs_real import real_elevenlabs_voice

pytestmark = [pytest.mark.real, pytest.mark.paid]


def test_elevenlabs_speaks_one_bangla_word_to_a_wav_file(tmp_path: Path) -> None:
    output = tmp_path / "voice" / "scene-1.wav"

    assert real_elevenlabs_voice().speak("কফি", None, output) is True

    with wave.open(str(output)) as audio:
        assert audio.getnframes() > 0
