"""A fake text normalizer: writes whole numbers from 0 to 999 as English words.

It is a fake. The real number rules per language come in step 2 (T2.1) and step 6. It uses
English words only because the sample profile is English.
"""

import re

from reelfactory.adapters.fakes.fake_tool import FakeTool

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


def _spell_number(match: re.Match[str]) -> str:
    written = match.group()
    if not written.isdigit() or int(written) > 999:
        raise ValueError(f"the fake normalizer cannot say this number: {written}")
    return _words_for(int(written))


class FakeTextNormalizer(FakeTool):
    def to_spoken(self, written_text: str) -> str:
        self._start_work("to_spoken", written_text)
        spoken_text = _NUMBER.sub(_spell_number, written_text)
        # `\d` misses digits such as "²" or "①" that `str.isdigit()` counts, so check again.
        if any(character.isdigit() for character in spoken_text):
            raise ValueError(f"the fake normalizer cannot say a digit in: {written_text!r}")
        return spoken_text
