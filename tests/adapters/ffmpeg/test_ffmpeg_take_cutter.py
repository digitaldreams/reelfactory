"""The ffmpeg take cutter: reading its silence finder's report, and one real cut."""

import wave
from pathlib import Path

import pytest
from spoken_wav import write_wav

from reelfactory.adapters.ffmpeg import FfmpegTakeCutter
from reelfactory.adapters.ffmpeg.take_cutter import read_pauses

REPORT = """[Parsed_silencedetect_0 @ 0x1] silence_start: -0.0012
[Parsed_silencedetect_0 @ 0x1] silence_end: 0.5 | silence_duration: 0.5012
[Parsed_silencedetect_0 @ 0x1] silence_start: 3.75
"""


def pairs(report: str, total_seconds: float) -> list[tuple[float, float]]:
    return [(pause.start, pause.end) for pause in read_pauses(report, total_seconds)]


def test_a_start_below_zero_is_zero_and_an_open_silence_ends_with_the_take() -> None:
    assert pairs(REPORT, 5.0) == [(0, 0.5), (3.75, 5)]


def test_an_end_past_the_take_is_its_end() -> None:
    closed = REPORT + "[Parsed_silencedetect_0 @ 0x1] silence_end: 5.02 | silence_duration: 1.27\n"

    assert pairs(closed, 5.0) == [(0, 0.5), (3.75, 5)]


def test_no_silence_is_no_pause() -> None:
    assert pairs("size=N/A time=00:00:05", 5.0) == []


@pytest.mark.real
def test_a_cut_is_a_16_bit_mono_wav_of_the_asked_length(tmp_path: Path) -> None:
    take = tmp_path / "take.wav"
    write_wav(take, [("tone", 1), ("silence", 1), ("tone", 1)], channels=1)
    output = tmp_path / "line.wav"

    FfmpegTakeCutter(take).cut(1.9, 3.0, output)

    with wave.open(str(output)) as audio:
        assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (1, 2, 24000)
        assert audio.getnframes() / audio.getframerate() == pytest.approx(1.1, abs=0.01)
