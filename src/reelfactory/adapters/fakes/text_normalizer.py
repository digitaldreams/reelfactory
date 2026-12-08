"""A fake text normalizer: writes whole numbers from 0 to 999 as English words.

It is a fake. The real number rules per language come in step 2 (T2.1) and step 6. It uses
English words only because the sample profile is English.

Every word of the line (a run of characters between spaces) is one piece. A number keeps the
punctuation stuck to it: `999.` is spoken `nine hundred ninety-nine.`. A number it cannot say
raises NumberCannotBeSaidError.
"""

import re

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.errors import NumberCannotBeSaidError
from reelfactory.domain.spoken import SpokenLine, SpokenPiece

# `\d` matches a digit of any script, so Bangla digits are found too.
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

_UNDER_TWENTY = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _words_for(number: int) -> str:
    if number < 20:
        return _UNDER_TWENTY[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        return _TENS[tens - 2] if ones == 0 else f"{_TENS[tens - 2]}-{_UNDER_TWENTY[ones]}"
    hundreds, rest = divmod(number, 100)
    start = f"{_UNDER_TWENTY[hundreds]} hundred"
    return start if rest == 0 else f"{start} {_words_for(rest)}"


def _spell_number(written: str, written_text: str) -> str:
    if not written.isdigit() or int(written) > 999:
        raise NumberCannotBeSaidError(written, written_text)
    return _words_for(int(written))


def _spoken_word(word: str, written_text: str) -> str:
    spoken = _NUMBER.sub(lambda match: _spell_number(match.group(), written_text), word)
    # `\d` misses digits such as "²" or "①" that `str.isdigit()` counts, so check again.
    for character in spoken:
        if character.isdigit():
            raise NumberCannotBeSaidError(word, written_text)
    return spoken


class FakeTextNormalizer(FakeTool):
    def to_spoken(self, written_text: str) -> SpokenLine:
        self._start_work("to_spoken", written_text)
        pieces = tuple(
            SpokenPiece(written=word, spoken=_spoken_word(word, written_text))
            for word in written_text.split()
        )
        return SpokenLine(pieces=pieces)
