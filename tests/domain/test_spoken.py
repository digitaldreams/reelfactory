"""Unit tests for the spoken line in pieces and the cue that points into it (decision 41)."""

from reelfactory.domain.spoken import CuePosition, SpokenLine, SpokenPiece, cue_position


def piece(written: str, spoken: str | None = None) -> SpokenPiece:
    return SpokenPiece(written=written, spoken=spoken or written)


ENGLISH = SpokenLine(
    pieces=(
        piece("first"),
        piece("grew"),
        piece("140", "one hundred forty"),
        piece("years"),
        piece("ago."),
    )
)

# «৩৫০ টাকা» is spoken as a whole, so the number and its noun are one piece.
BANGLA = SpokenLine(
    pieces=(
        piece("দাম"),
        piece("৩৫০ টাকা", "সাড়ে তিনশো টাকা"),
        piece("মাত্র।"),
    )
)


def test_the_spoken_parts_joined_are_the_spoken_line() -> None:
    assert ENGLISH.text == "first grew one hundred forty years ago."


def test_a_cue_on_a_number_finds_its_spoken_words_in_english() -> None:
    assert cue_position(ENGLISH, "140") == CuePosition(start=2, count=3)


def test_a_cue_on_a_number_finds_its_spoken_words_in_bangla() -> None:
    assert cue_position(BANGLA, "৩৫০") == CuePosition(start=1, count=3)


def test_a_cue_on_the_noun_of_a_spoken_whole_gives_the_whole_piece() -> None:
    assert cue_position(BANGLA, "টাকা") == CuePosition(start=1, count=3)


def test_a_cue_that_starts_inside_a_piece_runs_on_into_the_next_piece() -> None:
    assert cue_position(BANGLA, "টাকা মাত্র") == CuePosition(start=1, count=4)


def test_a_cue_on_a_plain_word_finds_that_word() -> None:
    assert cue_position(ENGLISH, "ago") == CuePosition(start=6, count=1)


def test_a_cue_of_several_words_takes_every_piece_it_touches() -> None:
    assert cue_position(ENGLISH, "140 years") == CuePosition(start=2, count=4)


def test_the_position_is_exact_when_the_first_spoken_word_appears_earlier() -> None:
    line = SpokenLine(
        pieces=(
            piece("In"),
            piece("1", "one"),
            piece("year"),
            piece("we"),
            piece("sold"),
            piece("100", "one hundred"),
            piece("cups"),
        )
    )
    assert cue_position(line, "100") == CuePosition(start=5, count=2)


def test_a_cue_that_is_not_in_the_line_finds_nothing() -> None:
    assert cue_position(ENGLISH, "boat") is None
    assert cue_position(ENGLISH, "  ") is None
