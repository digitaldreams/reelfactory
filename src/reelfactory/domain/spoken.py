"""The spoken line in pieces, and the cue that points into it (decision 41).

A piece is a part of the written line and the words it becomes when spoken. A word that does not
change is its own piece. A number that is spoken as a whole (Bangla `৩৫০ টাকা`, spoken
«সাড়ে তিনশো টাকা») is one piece, so a cue on `৩৫০` still finds its spoken words.
"""

import unicodedata

from pydantic import BaseModel, ConfigDict, Field


class SpokenPiece(BaseModel):
    """One part of the written line and the words it becomes when spoken."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    written: str = Field(min_length=1)
    spoken: str = Field(min_length=1)


class SpokenLine(BaseModel):
    """The line as it is spoken, kept in pieces; joined, the spoken parts are the spoken line."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pieces: tuple[SpokenPiece, ...] = Field(min_length=1)

    @property
    def text(self) -> str:
        return " ".join(piece.spoken for piece in self.pieces)


def written_words(text: str) -> list[str]:
    """Split text into words, without the punctuation around them.

    Words are split on whitespace and stripped of punctuation by Unicode category, with no
    lowercasing, so it works for any language (Bangla `।` counts as punctuation). Text is put in
    Unicode NFC form first, so letters typed as one code point or as letter plus nukta (Bangla
    ড় and য়) compare equal. The brief reader and the cue search both use it, so they agree.
    """
    stripped = (_strip_punctuation(token) for token in unicodedata.normalize("NFC", text).split())
    return [word for word in stripped if word]


def _strip_punctuation(token: str) -> str:
    start, end = 0, len(token)
    while start < end and unicodedata.category(token[start]).startswith("P"):
        start += 1
    while end > start and unicodedata.category(token[end - 1]).startswith("P"):
        end -= 1
    return token[start:end]


class CuePosition(BaseModel):
    """Where a cue sits among the spoken words: the first one, and how many it covers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start: int = Field(ge=0)
    count: int = Field(ge=1)


def cue_position(line: SpokenLine, cue: str) -> CuePosition | None:
    """Return where the cue sits in the spoken words, or None when the cue is not in the line.

    The cue is written words (`140`, `৩৫০`). They are found in the written parts, and the answer
    covers every spoken word of every piece they touch. Spoken words are counted the way
    `SpokenLine.text` splits them, and the aligner gives one timing per spoken word, in order, so
    the renderer reads `word_timings[start]` and never searches by word. Converting the cue word
    alone could not work: `৩৫০` alone is not spoken the way `৩৫০ টাকা` is.
    """
    cue_words = written_words(cue)
    if not cue_words:
        return None
    # Every written word of the line, with the number of the piece that holds it.
    words_with_piece = [
        (word, index)
        for index, piece in enumerate(line.pieces)
        for word in written_words(piece.written)
    ]
    line_words = [word for word, _ in words_with_piece]
    size = len(cue_words)
    for first in range(len(line_words) - size + 1):
        if line_words[first : first + size] == cue_words:
            first_piece = words_with_piece[first][1]
            last_piece = words_with_piece[first + size - 1][1]
            return _position_of_pieces(line, first_piece, last_piece)
    return None


def _position_of_pieces(line: SpokenLine, first_piece: int, last_piece: int) -> CuePosition:
    before = sum(len(piece.spoken.split()) for piece in line.pieces[:first_piece])
    touched = line.pieces[first_piece : last_piece + 1]
    covered = sum(len(piece.spoken.split()) for piece in touched)
    return CuePosition(start=before, count=covered)


def word_weight(word: str) -> int:
    """A longer word takes longer to say. The 2 gives a short word its share of time.

    Length counts the characters that are not combining marks. A vowel sign or a virama is said
    together with its letter, so it adds no time: Bangla «সন্ন্যাসী» is 9 code points but 5 letters.
    English has no marks, so its length is the plain number of characters.
    """
    letters = sum(1 for character in word if not unicodedata.category(character).startswith("M"))
    return letters + 2
