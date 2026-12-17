"""B34 on Bangla: word timing with `।` and `,` as phrase ends, on a WAV built from known parts."""

import unicodedata
from pathlib import Path

import pytest
from spoken_wav import write_phrases, write_wav

from reelfactory.adapters.pauses import PauseAligner

TOLERANCE = 0.2  # seconds: the "done when" of T2.3

# Built to be spoken at about 0.07 s a character, so the length-based first guess is near.
# Two sentences ended by the Bangla full stop; the second has a comma inside.
FIRST = "কফির গল্প শুরু হয়েছিল পাহাড়ে।"
SECOND = "আজ এক কাপের দাম,"
THIRD = "সাড়ে তিনশো টাকা।"


def test_b34_bangla_phrases_cut_at_the_bangla_full_stop_and_the_comma(tmp_path: Path) -> None:
    """B34: three phrases (`।`, `,`, `।`) land within 0.2 s of where they were laid out."""
    audio = tmp_path / "voice.wav"
    first, second, third = write_phrases(audio, [2.2, 1.1, 1.2], [0.4, 0.3])

    timings = PauseAligner().align(audio, f"{FIRST} {SECOND} {THIRD}")

    assert len(timings) == 5 + 4 + 3
    assert (timings[0].start, timings[4].end) == pytest.approx(
        (first.start, first.end), abs=TOLERANCE
    )
    assert (timings[5].start, timings[8].end) == pytest.approx(
        (second.start, second.end), abs=TOLERANCE
    )
    assert (timings[9].start, timings[11].end) == pytest.approx(
        (third.start, third.end), abs=TOLERANCE
    )


def test_b34_a_line_with_only_the_bangla_full_stop_splits_there(tmp_path: Path) -> None:
    """No Latin full stop anywhere: only `।` can have made the cut."""
    audio = tmp_path / "voice.wav"
    first, second = write_phrases(audio, [2.2, 2.3], [0.5])

    timings = PauseAligner().align(audio, f"{FIRST} আজ এক কাপের দাম সাড়ে তিনশো টাকা।")

    assert timings[4].end == pytest.approx(first.end, abs=TOLERANCE)
    assert timings[5].start == pytest.approx(second.start, abs=TOLERANCE)


def test_b34_bangla_words_share_their_phrase_by_length(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_phrases(audio, [2.0], [])

    timings = PauseAligner().align(audio, FIRST)

    assert [timing.word for timing in timings] == FIRST.split()
    assert timings[0].start == pytest.approx(0.1, abs=TOLERANCE)
    assert timings[-1].end == pytest.approx(2.1, abs=TOLERANCE)
    # The longer word takes the longer time: "হয়েছিল" (7 characters) against "গল্প" (4).
    lengths = [timing.end - timing.start for timing in timings]
    assert lengths[3] > lengths[1]


def test_b34_a_real_coffee_phrase_with_vowel_signs_and_conjuncts_times_each_word(
    tmp_path: Path,
) -> None:
    """B34: each word of a real coffee phrase lands within 0.2 s of where it was laid out.

    Each word is built to last as long as its letters (combining marks not counted, plus 2, at
    0.09 s each), with a short gap between words that is too short to be a pause. Counting code
    points instead of letters puts «ছুঁড়ে» and «সন্ন্যাসী» about 0.24 s off.
    """
    audio = tmp_path / "voice.wav"
    words = ["সন্ন্যাসী", "সেগুলো", "ছুঁড়ে", "ফেললেন..."]
    gap = 0.03
    parts: list[tuple[str, float]] = [("silence", 0.1)]
    laid_out: list[tuple[float, float]] = []
    clock = 0.1
    for word in words:
        seconds = 0.09 * (_letters(word) + 2)
        parts += [("tone", seconds), ("silence", gap)]
        laid_out.append((clock, clock + seconds))
        clock += seconds + gap
    parts.append(("silence", 0.1))
    write_wav(audio, parts)

    timings = PauseAligner().align(audio, " ".join(words))

    for timing, (start, end) in zip(timings, laid_out, strict=True):
        assert (timing.start, timing.end) == pytest.approx((start, end), abs=TOLERANCE)


def _letters(word: str) -> int:
    """Letters as a reader counts them: combining marks (vowel signs, virama) add none."""
    return sum(1 for character in word if not unicodedata.category(character).startswith("M"))
