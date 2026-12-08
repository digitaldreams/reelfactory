"""The text normalizer port: turns a written line into a line as it is spoken."""

from typing import Protocol

from reelfactory.domain.spoken import SpokenLine
from reelfactory.ports.tool import Tool


class TextNormalizer(Tool, Protocol):
    """Writes numbers as words so a voice never receives digits.

    An adapter returns the spoken line in pieces: each piece is a part of the written line and the
    words it becomes when spoken, and a word that does not change is its own piece. It never
    returns a digit in any spoken part. The written parts, joined, give back the written line's
    words in order. When it cannot say a number it raises NumberCannotBeSaidError.

    The language and the pronunciation list are options of the adapter, taken from the profile.
    """

    def to_spoken(self, written_text: str) -> SpokenLine:
        """Return the line as people say it: no digits, numbers as words in the line's language."""
        ...
