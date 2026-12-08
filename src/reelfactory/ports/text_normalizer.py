"""The text normalizer port: turns a written line into a line as it is spoken."""

from typing import Protocol

from reelfactory.ports.tool import Tool


class TextNormalizer(Tool, Protocol):
    """Writes numbers as words so a voice never receives digits.

    The language and the pronunciation list are options of the adapter, taken from the profile.
    """

    def to_spoken(self, written_text: str) -> str:
        """Return the line as people say it: no digits, numbers as words in the line's language."""
        ...
