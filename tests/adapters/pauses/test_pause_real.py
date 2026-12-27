"""mlx-audio speaks, the pause aligner times the words. Run with `--real`."""

import wave
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path

import pytest

from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.adapters.pauses import PauseAligner

pytestmark = pytest.mark.real

TEXT = "We left the harbour at dawn. The sea was calm and the sky was clear."


@pytest.fixture
def voice() -> Iterator[MlxAudioSpeechSynthesizer]:
    speaker = MlxAudioSpeechSynthesizer()
    yield speaker
    speaker.release()


def test_the_second_sentence_starts_after_a_real_pause(
    voice: MlxAudioSpeechSynthesizer, tmp_path: Path
) -> None:
    audio = tmp_path / "scene-1.wav"
    assert voice.speak(TEXT, None, audio) is True

    timings = PauseAligner().align(audio, TEXT)

    assert [timing.word for timing in timings] == TEXT.split()
    assert all(earlier.end <= later.start for earlier, later in pairwise(timings))
    with wave.open(str(audio)) as sound:
        seconds = sound.getnframes() / sound.getframerate()
    assert 0 < timings[-1].end <= seconds
    first_of_second = TEXT.split().index("The")
    pause = timings[first_of_second].start - timings[first_of_second - 1].end
    assert pause >= 0.12
