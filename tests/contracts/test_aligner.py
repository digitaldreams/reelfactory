"""Contract tests for the aligner port."""

from itertools import pairwise
from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeAligner
from reelfactory.ports.aligner import Aligner

AUDIO = Path("/videos/demo/voice/scene-1.wav")


@pytest.fixture(params=[FakeAligner], ids=["fake"])
def aligner(request: pytest.FixtureRequest) -> Aligner:
    return request.param()


def test_one_timing_per_word_in_order(aligner: Aligner) -> None:
    timings = aligner.align(AUDIO, "we left by boat")
    assert [timing.word for timing in timings] == ["we", "left", "by", "boat"]


def test_timings_follow_each_other_without_overlap(aligner: Aligner) -> None:
    timings = aligner.align(AUDIO, "we left by boat")
    for earlier, later in pairwise(timings):
        assert earlier.end <= later.start


def test_a_line_with_no_words_has_no_timings(aligner: Aligner) -> None:
    assert aligner.align(AUDIO, "") == ()
