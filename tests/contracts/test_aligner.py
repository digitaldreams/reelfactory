"""Contract tests for the aligner port.

A real aligner needs a real audio file of the same words, so each case hands out an aligner, an
audio file and the text spoken in it. The fake ignores the file; the pause aligner reads it.
"""

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import pytest
from spoken_wav import write_phrases

from reelfactory.adapters.fakes import FakeAligner
from reelfactory.adapters.pauses import PauseAligner
from reelfactory.ports.aligner import Aligner

SPOKEN_TEXT = "we left, by boat."


@dataclass(frozen=True)
class AlignerCase:
    aligner: Aligner
    audio_path: Path
    spoken_text: str


@pytest.fixture(params=[FakeAligner, PauseAligner], ids=["fake", "pauses"])
def case(request: pytest.FixtureRequest, tmp_path: Path) -> AlignerCase:
    audio_path = tmp_path / "scene-1.wav"
    write_phrases(audio_path, [0.8, 0.8], [0.3])
    return AlignerCase(request.param(), audio_path, SPOKEN_TEXT)


def test_one_timing_per_word_in_order(case: AlignerCase) -> None:
    timings = case.aligner.align(case.audio_path, case.spoken_text)
    assert [timing.word for timing in timings] == ["we", "left,", "by", "boat."]


def test_timings_follow_each_other_without_overlap(case: AlignerCase) -> None:
    timings = case.aligner.align(case.audio_path, case.spoken_text)
    for earlier, later in pairwise(timings):
        assert earlier.end <= later.start


def test_a_line_with_no_words_has_no_timings(case: AlignerCase) -> None:
    assert case.aligner.align(case.audio_path, "") == ()
