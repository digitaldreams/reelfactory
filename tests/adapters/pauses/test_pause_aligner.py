"""The pause aligner finds word timings from the pauses in a WAV built from known parts."""

import itertools
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from spoken_wav import write_phrases, write_wav

from reelfactory.adapters.pauses import PauseAligner

TOLERANCE = 0.2  # seconds: the "done when" of T2.3


def test_b34_each_phrase_starts_and_ends_where_it_was_laid_out(tmp_path: Path) -> None:
    """B34: three phrases split by pauses of 0.3 s and 0.4 s land within 0.2 s of known times."""
    audio = tmp_path / "voice.wav"
    first, second, third = write_phrases(audio, [0.6, 2.0, 0.9], [0.3, 0.4])

    timings = PauseAligner().align(audio, "Hi. We left by boat at dawn, then sailed home.")

    assert len(timings) == 10
    assert (timings[0].start, timings[0].end) == pytest.approx(
        (first.start, first.end), abs=TOLERANCE
    )
    assert (timings[1].start, timings[6].end) == pytest.approx(
        (second.start, second.end), abs=TOLERANCE
    )
    assert (timings[7].start, timings[9].end) == pytest.approx(
        (third.start, third.end), abs=TOLERANCE
    )


def test_the_words_of_a_phrase_fill_it_from_its_start_to_its_end(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    phrases = write_phrases(audio, [1.0, 1.0], [0.3])

    timings = PauseAligner().align(audio, "one two. three four.")

    assert timings[0].start == pytest.approx(phrases[0].start, abs=TOLERANCE)
    assert timings[1].end == pytest.approx(phrases[0].end, abs=TOLERANCE)
    assert timings[2].start == pytest.approx(phrases[1].start, abs=TOLERANCE)
    assert timings[3].end == pytest.approx(phrases[1].end, abs=TOLERANCE)


def test_a_cut_with_no_pause_nearby_keeps_its_rough_time(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 4.0)])  # no pause at all

    timings = PauseAligner().align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(2.0, abs=0.01)  # half of the 4 s, by length
    assert timings[2].start == pytest.approx(2.0, abs=0.01)


def test_rough_cuts_share_the_time_by_phrase_length_in_characters(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 4.0)])  # no pause at all

    timings = PauseAligner().align(audio, "a b. cccccccc dddddddd.")

    # Both phrases have two words. "a b." is 4 characters and "cccccccc dddddddd." is 8 + 1 + 9
    # = 18, so the first phrase is 4 of 22 characters in all.
    cut = 4.0 * 4 / (4 + 18)
    assert timings[1].end == pytest.approx(cut, abs=0.01)
    assert timings[2].start == pytest.approx(cut, abs=0.01)


def test_a_pause_shorter_than_the_shortest_is_ignored(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    # A 0.08 s dip at 1.5 s, in reach of the rough cut at 2.0 s of the equal phrases.
    write_wav(audio, [("tone", 1.5), ("silence", 0.08), ("tone", 2.42)])

    timings = PauseAligner().align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(2.0, abs=0.01)


def test_a_pause_that_is_long_enough_is_found(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 1.5), ("silence", 0.15), ("tone", 2.35)])

    timings = PauseAligner().align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(1.5, abs=0.02)
    assert timings[2].start == pytest.approx(1.65, abs=0.02)


def test_quiet_at_the_start_is_not_a_pause(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    # Quiet 0 to 1.6 s (middle 0.8 s), then tone to 4 s. The rough cut of the equal phrases is
    # 2.0 s, and 0.8 s is in reach of it at 1.3 s, so only the edge rule keeps it out.
    write_wav(audio, [("silence", 1.6), ("tone", 2.4)])

    timings = PauseAligner(snap_within_seconds=1.3).align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(2.0, abs=0.01)
    assert timings[2].start == pytest.approx(2.0, abs=0.01)


def test_quiet_at_the_end_is_not_a_pause(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    # Tone to 2.4 s, then quiet to 4 s (middle 3.2 s), 1.2 s from the rough cut at 2.0 s.
    write_wav(audio, [("tone", 2.4), ("silence", 1.6)])

    timings = PauseAligner(snap_within_seconds=1.3).align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(2.0, abs=0.01)
    assert timings[2].start == pytest.approx(2.0, abs=0.01)


def test_a_phrase_shares_its_time_between_its_words_by_their_length(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 1.3)])

    timings = PauseAligner().align(audio, "a bbbbbbbb")

    # Weights are length plus 2: 3 for "a" and 10 for the 8 letters, so "a" gets 3/13.
    assert timings[0].end == pytest.approx(1.3 * 3 / 13, abs=0.01)
    assert timings[1].start == pytest.approx(1.3 * 3 / 13, abs=0.01)
    assert timings[1].end == pytest.approx(1.3, abs=0.01)


def test_a_cut_snaps_to_the_nearest_pause_in_reach(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    # Pauses with middles at 1.0 s and 1.8 s; the rough cut is 2.0 s, so 1.8 s is nearer.
    write_wav(
        audio,
        [("tone", 0.9), ("silence", 0.2), ("tone", 0.6), ("silence", 0.2), ("tone", 2.1)],
    )

    timings = PauseAligner(snap_within_seconds=1.5).align(audio, "aaaa bbbb. cccc dddd.")

    assert timings[1].end == pytest.approx(1.7, abs=0.02)
    assert timings[2].start == pytest.approx(1.9, abs=0.02)


def test_the_timings_stay_in_order_when_a_pause_reaches_past_the_next_cut(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    # Three equal phrases: rough cuts at 1.5 s and 3.0 s of 4.5 s. The only pause is 1.5 to 3.5 s,
    # so cut 1 snaps to it, and cut 2 has no pause after it and must start where that pause ends.
    write_wav(audio, [("tone", 1.5), ("silence", 2.0), ("tone", 1.0)])

    timings = PauseAligner(snap_within_seconds=2.0).align(audio, "aa. bb. cc.")

    assert timings[0].end == pytest.approx(1.5, abs=0.02)
    assert timings[1].start == pytest.approx(3.5, abs=0.02)  # where cut 1's pause ends
    assert timings[1].end == pytest.approx(3.5, abs=0.02)  # cut 2 is held at that time
    assert timings[2].start == pytest.approx(3.5, abs=0.02)
    for before, after in itertools.pairwise(timings):
        assert before.end <= after.start + 1e-9


def test_a_pause_beyond_reach_is_not_used(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 1.8), ("silence", 0.3), ("tone", 2.2)])  # pause middle 1.95 s

    near = PauseAligner(snap_within_seconds=0.5).align(audio, "aa bb cc dd. ee ff gg hh.")
    far = PauseAligner(snap_within_seconds=0.1).align(audio, "aa bb cc dd. ee ff gg hh.")

    assert near[3].end == pytest.approx(1.8, abs=0.02)  # the rough cut, 2.15 s, is in reach
    assert far[3].end == pytest.approx(2.15, abs=0.01)


def test_the_bangla_full_stop_splits_phrases(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    phrases = write_phrases(audio, [1.5, 1.5], [0.3])

    timings = PauseAligner().align(audio, "আমি যাই। সে আসে না")

    assert timings[2].start == pytest.approx(phrases[1].start, abs=TOLERANCE)


def test_the_punctuation_comes_from_the_option(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    phrases = write_phrases(audio, [1.5, 1.5], [0.3])
    text = "hi there; my good friend"

    default = PauseAligner().align(audio, text)
    custom = PauseAligner(sentence_punctuation=";").align(audio, text)

    assert default[2].start != pytest.approx(phrases[1].start, abs=TOLERANCE)  # one phrase
    assert custom[2].start == pytest.approx(phrases[1].start, abs=TOLERANCE)


@pytest.mark.parametrize(
    "text",
    ["", "one", "one. two", "a, b, c, d.", "...", "a . b", "  spaced   out.  words  ", "x!? y…"],
)
def test_there_is_one_timing_for_each_spoken_word(tmp_path: Path, text: str) -> None:
    audio = tmp_path / "voice.wav"
    write_phrases(audio, [0.5, 0.5, 0.5], [0.2, 0.2])

    timings = PauseAligner().align(audio, text)

    assert [timing.word for timing in timings] == text.split()


def test_text_with_no_words_does_not_need_the_file(tmp_path: Path) -> None:
    assert PauseAligner().align(tmp_path / "missing.wav", "  ") == ()


@pytest.mark.parametrize(
    ("channels", "width", "message"),
    [(2, 2, "16-bit mono"), (1, 1, "16-bit mono")],
)
def test_stereo_or_8_bit_sound_is_refused_with_a_clear_message(
    tmp_path: Path, channels: int, width: int, message: str
) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 1.0)], channels=channels, width=width)

    with pytest.raises(ValueError, match=message):
        PauseAligner().align(audio, "hello there")


def test_a_missing_or_broken_file_is_refused_with_a_clear_message(tmp_path: Path) -> None:
    broken = tmp_path / "broken.wav"
    broken.write_bytes(b"not sound")

    with pytest.raises(ValueError, match=r"cannot read .*missing\.wav"):
        PauseAligner().align(tmp_path / "missing.wav", "hello")
    with pytest.raises(ValueError, match=r"cannot read .*broken\.wav"):
        PauseAligner().align(broken, "hello")


def test_a_header_with_no_sound_rate_is_refused(tmp_path: Path) -> None:
    audio = tmp_path / "voice.wav"
    write_wav(audio, [("tone", 1.0)])
    data = bytearray(audio.read_bytes())
    data[24:28] = (0).to_bytes(4, "little")  # the frame rate sits at byte 24 of a WAV header
    audio.write_bytes(bytes(data))

    with pytest.raises(ValueError, match="no sound rate"):
        PauseAligner().align(audio, "hello there")


def test_a_cut_off_file_gives_a_shorter_audio_not_a_crash(tmp_path: Path) -> None:
    whole = tmp_path / "whole.wav"
    write_wav(whole, [("tone", 2.0)])
    cut_off = tmp_path / "cut_off.wav"
    cut_off.write_bytes(whole.read_bytes()[:-24001])  # 0.5 s short; the header still promises 2 s

    timings = PauseAligner().align(cut_off, "hello there")

    assert timings[-1].end == pytest.approx(1.5, abs=0.01)


def test_the_aligner_is_always_ready() -> None:
    aligner = PauseAligner()
    aligner.check_ready()
    aligner.release()


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: PauseAligner(sentence_punctuation=""), "'sentence_punctuation' must be text"),
        (
            lambda: PauseAligner(sentence_punctuation=cast("str", 5)),
            "'sentence_punctuation' must be text",
        ),
        (lambda: PauseAligner(loudness_level=0), "'loudness_level' must be"),
        (lambda: PauseAligner(loudness_level=1), "'loudness_level' must be"),
        (lambda: PauseAligner(loudness_level=cast("float", "x")), "'loudness_level' must be"),
        (lambda: PauseAligner(shortest_pause_seconds=0), "'shortest_pause_seconds' must be"),
        (lambda: PauseAligner(snap_within_seconds=-1), "'snap_within_seconds' must be"),
    ],
)
def test_a_bad_option_is_refused_with_a_message_naming_it(
    build: Callable[[], PauseAligner], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build()
