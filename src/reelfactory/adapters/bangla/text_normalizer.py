"""The Bangla text normalizer: writes every number of a line as the words people say (decision 106).

Our own rules, no number library (decision 40). Choosing this adapter in the profile is the
language choice. This file reads the line (words, punctuation, pronunciation); `numbers.py`
knows how Bangla says each number. The danda `।` is punctuation and stays where it is.
A lone `%` or `৳` written apart from its number (`৮০ %`, `৳ ২৫০`) belongs to the number.

The profile's `pronounce` option is a list of `"word = how to say it"` entries. It rewrites a
whole word (case matters, punctuation stuck to the word stays) in the spoken line only. The
brief's labels never pass through here, so the screen keeps the spelling (B32).
"""

import re
import unicodedata
from dataclasses import dataclass

from reelfactory.adapters.bangla.numbers import CURRENCIES, CannotSayError, say_written_word
from reelfactory.domain.errors import NumberCannotBeSaidError
from reelfactory.domain.spoken import SpokenLine, SpokenPiece


@dataclass(frozen=True)
class _Token:
    """A word of the line: the punctuation before it, the word itself, the punctuation after."""

    text: str
    lead: str
    core: str
    trail: str


def _is_punctuation(character: str) -> bool:
    """The same rule as the domain's `written_words`: Unicode category starts with "P"."""
    return unicodedata.category(character).startswith("P")


def _split_token(text: str) -> _Token:
    """Cut punctuation off both ends, but keep a `%`, a leading `-` and a leading `.`.

    Those marks can belong to a number (`৮০%`, `৮০ %`, `-৫`, `.৫`), so the number rules must see
    them: a number the rules cannot read raises the named error instead of losing the mark.
    """
    start = 0
    while start < len(text) and _is_punctuation(text[start]) and text[start] not in "-.%":
        start += 1
    end = len(text)
    while end > start and _is_punctuation(text[end - 1]) and text[end - 1] != "%":
        end -= 1
    return _Token(text, lead=text[:start], core=text[start:end], trail=text[end:])


def _join_lone_symbols(tokens: list[_Token]) -> list[_Token]:
    """Make `৳ ২৫০` one word: a lone currency sign joins the number written after it."""
    joined: list[_Token] = []
    for token in tokens:
        before = joined[-1] if joined else None
        starts_with_digit = re.match("[\u09e6-\u09ef0-9]", token.core) is not None
        if (
            before is not None
            and before.core in CURRENCIES
            and before.trail == ""
            and token.lead == ""
            and starts_with_digit
        ):
            joined[-1] = _Token(
                f"{before.text} {token.text}", before.lead, before.core + token.core, token.trail
            )
        else:
            joined.append(token)
    return joined


_PRONOUNCE_SHAPE = "option 'pronounce' must be a list of text like \"word = how to say it\""


def _read_pronounce(entries: list[str]) -> dict[str, str]:
    """Turn `["ঢাকা = ঢাকা"]` into a table; raise ValueError when it is not valid."""
    if not isinstance(entries, list):
        raise ValueError(_PRONOUNCE_SHAPE)
    table: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, str) or "=" not in entry:
            raise ValueError(_PRONOUNCE_SHAPE)
        word, _, said = (part.strip() for part in entry.partition("="))
        if not word or not said or any(character.isdigit() for character in said):
            raise ValueError(f"option 'pronounce': '{entry}' needs a word and words without digits")
        if _is_punctuation(word[0]) or _is_punctuation(word[-1]):
            raise ValueError(
                f"option 'pronounce': '{entry}' cannot start or end with punctuation "
                "(write the word without it)"
            )
        if word in table:
            raise ValueError(f"option 'pronounce': the word '{word}' is listed more than once")
        table[word] = said
    return table


class BanglaTextNormalizer:
    """Needs nothing outside this program, so it is always ready and holds nothing to release."""

    def __init__(self, pronounce: list[str] | None = None) -> None:
        self._pronounce = _read_pronounce([] if pronounce is None else pronounce)

    def check_ready(self) -> None:
        """Nothing to check: the rules are plain code."""

    def release(self) -> None:
        """Nothing was loaded."""

    def to_spoken(self, written_text: str) -> SpokenLine:
        tokens = _join_lone_symbols([_split_token(text) for text in written_text.split()])
        pieces: list[SpokenPiece] = []
        index = 0
        while index < len(tokens):
            following = tokens[index + 1] if index + 1 < len(tokens) else None
            piece, used = self._piece_at(tokens[index], following, written_text)
            pieces.append(piece)
            index += used
        return SpokenLine(pieces=tuple(pieces))

    def _piece_at(
        self, token: _Token, following: _Token | None, written_text: str
    ) -> tuple[SpokenPiece, int]:
        """The piece that starts at `token`, and how many words of the line it covers (1 or 2)."""
        if token.core in self._pronounce:
            return self._piece(token, token, self._pronounce[token.core]), 1
        if not any(character.isdigit() for character in token.core):
            return self._piece(token, token, token.core), 1
        # Punctuation after the number ends it (`২০২৮, কেজি`): the next word is not its unit.
        next_word = None
        if following is not None and following.lead == "" and token.trail == "":
            next_word = following.core
        try:
            spoken, used_next = say_written_word(token.core, next_word)
        except CannotSayError as error:
            raise NumberCannotBeSaidError(token.core, written_text) from error
        if used_next and following is not None:
            return self._piece(token, following, spoken), 2
        return self._piece(token, token, spoken), 1

    def _piece(self, first: _Token, last: _Token, spoken_core: str) -> SpokenPiece:
        """Put the punctuation back: before the first word, after the last."""
        written = first.text if first is last else f"{first.text} {last.text}"
        return SpokenPiece(written=written, spoken=f"{first.lead}{spoken_core}{last.trail}")
