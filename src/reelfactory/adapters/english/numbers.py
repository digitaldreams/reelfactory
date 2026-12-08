"""How English says numbers: whole numbers, years, decades, decimals, ordinals,
units, money and ranges.

British style (decision 45): `one hundred and forty`, `kilometres`, `pence`.
Year rule (decision 43): a bare four-digit number from 1100 to 2099 is a year (`1885` is
"eighteen eighty-five", `2005` "two thousand five"); anything else is an amount (`2,005` is
"two thousand and five"). A number with a unit, a percent or a currency is an amount, never a
year (`1500 km`, `2001-2005 km`, `10-20%`), whether the unit is a sign or a written word
(`1850 taka`, `1990 degrees`), but not a word that is no unit alone (`2020 Fahrenheit`
is a year).
Only digits 0-9 are read; a digit of another script cannot be said.

`say_written_word` is the way in: it reads one written word. It knows nothing about lines,
punctuation or the profile.
"""

import re
from dataclasses import dataclass


class CannotSayError(Exception):
    """A written number the rules cannot read; the line reader turns it into the domain error."""


# ---- plain whole numbers -------------------------------------------------------------------

_ONES = (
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
_BILLION_AND_MILLION = ((10**9, "billion"), (10**6, "million"))
_TOO_BIG = 10**12


def _say_under_thousand(number: int) -> str:
    """`140` is "one hundred and forty": British English puts "and" before the last tens."""
    if number < 20:
        return _ONES[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        return _TENS[tens - 2] if ones == 0 else f"{_TENS[tens - 2]}-{_ONES[ones]}"
    hundreds, rest = divmod(number, 100)
    start = f"{_ONES[hundreds]} hundred"
    return start if rest == 0 else f"{start} and {_say_under_thousand(rest)}"


def _say_then_rest(start: str, rest: int) -> str:
    """Add what follows a scale word: `two thousand` then 5 is "two thousand and five"."""
    if rest == 0:
        return start
    joiner = " and " if rest < 100 else " "
    return f"{start}{joiner}{_say_whole(rest)}"


def _say_whole(number: int) -> str:
    """`1500` is "one thousand five hundred"; `2005` as an amount is "two thousand and five"."""
    if number >= _TOO_BIG:
        raise CannotSayError
    if number < 1000:
        return _say_under_thousand(number)
    for size, name in _BILLION_AND_MILLION:
        if number >= size:
            count, rest = divmod(number, size)
            return _say_then_rest(f"{_say_under_thousand(count)} {name}", rest)
    thousands, rest = divmod(number, 1000)
    return _say_then_rest(f"{_say_under_thousand(thousands)} thousand", rest)


# A number as written: digits with optional comma thousands, and optional decimals.
_NUMBER = r"[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?"


def _say_count(written: str) -> str:
    """Say `1,500`, `140`, `3.5` or `0.25` as an amount, never as a year."""
    whole, _, decimals = written.partition(".")
    whole_digits = whole.replace(",", "")
    if len(whole_digits) > 1 and whole_digits.startswith("0"):
        raise CannotSayError  # `007` loses its zeros if said as "seven"
    words = _say_whole(int(whole_digits))
    if decimals:
        words += " point " + " ".join(_ONES[int(digit)] for digit in decimals)
    return words


# ---- years (decision 43) -------------------------------------------------------------------


def _looks_like_a_year(written: str) -> bool:
    return re.fullmatch(r"[0-9]{4}", written) is not None and 1100 <= int(written) <= 2099


def _say_year(year: int) -> str:
    """`1885` "eighteen eighty-five", `1905` "nineteen oh five", `2005` "two thousand five"."""
    if 2000 <= year <= 2009:
        ones = year - 2000
        return "two thousand" if ones == 0 else f"two thousand {_ONES[ones]}"
    first_half, second_half = divmod(year, 100)
    start = _say_under_thousand(first_half)
    if second_half == 0:
        return f"{start} hundred"
    if second_half < 10:
        return f"{start} oh {_ONES[second_half]}"
    return f"{start} {_say_under_thousand(second_half)}"


def _say_decade(written_year: str) -> str:
    """`1990s` is "nineteen nineties", `1900s` "nineteen hundreds", `2000s` "two thousands"."""
    if not _looks_like_a_year(written_year) or not written_year.endswith("0"):
        raise CannotSayError
    year = int(written_year)
    if year == 2000:
        return "two thousands"
    first_half, second_half = divmod(year, 100)
    start = _say_under_thousand(first_half)
    if second_half == 0:
        return f"{start} hundreds"
    tens = _say_under_thousand(second_half)
    plural = "tens" if tens == "ten" else tens[:-1] + "ies"
    return f"{start} {plural}"


def _say_number(written: str) -> str:
    """A bare number: a year when it looks like one, else an amount."""
    return _say_year(int(written)) if _looks_like_a_year(written) else _say_count(written)


# ---- ordinals ------------------------------------------------------------------------------

_ORDINAL_ENDINGS = ("st", "nd", "rd", "th")
_IRREGULAR_ORDINALS = {
    "one": "first",
    "two": "second",
    "three": "third",
    "five": "fifth",
    "eight": "eighth",
    "nine": "ninth",
    "twelve": "twelfth",
}


def _ordinal_ending(written: str) -> str:
    """The ending people write after this number: 1st, 2nd, 3rd, 4th, 11th, 12th, 13th, 21st."""
    if written[-2:] in ("11", "12", "13"):
        return "th"
    return {"1": "st", "2": "nd", "3": "rd"}.get(written[-1], "th")


def _say_ordinal(written: str, ending: str) -> str:
    """`21st` is "twenty-first": only the last word of the number changes."""
    if not written.isascii() or not written.isdigit():
        raise CannotSayError
    if len(written) > 1 and written.startswith("0"):
        raise CannotSayError  # same as `007`: leading zeros are refused
    if ending != _ordinal_ending(written):
        raise CannotSayError  # `1nd` is a typo; do not guess
    words = _say_whole(int(written))
    last_word = re.search(r"[a-z]+$", words)
    assert last_word is not None  # every spoken number ends in a word
    last = last_word.group()
    if last in _IRREGULAR_ORDINALS:
        ordinal = _IRREGULAR_ORDINALS[last]
    elif last.endswith("y"):
        ordinal = last[:-1] + "ieth"
    else:
        ordinal = last + "th"
    return words[: last_word.start()] + ordinal


# ---- units, percent and money --------------------------------------------------------------


@dataclass(frozen=True)
class _Name:
    """A word that is said one way for 1 and another way for any other amount."""

    one: str
    many: str


_UNITS = {
    "km": _Name("kilometre", "kilometres"),
    "m": _Name("metre", "metres"),
    "cm": _Name("centimetre", "centimetres"),
    "mm": _Name("millimetre", "millimetres"),
    "kg": _Name("kilogram", "kilograms"),
    "g": _Name("gram", "grams"),
    "ml": _Name("millilitre", "millilitres"),
    "l": _Name("litre", "litres"),
    "°C": _Name("degree Celsius", "degrees Celsius"),
    "°F": _Name("degree Fahrenheit", "degrees Fahrenheit"),
}


def _unit_name(word: str, one: bool) -> str | None:
    """The spoken name of a unit word or `%`, or None when the word is not a unit."""
    if word == "%":
        return "percent"
    if word not in _UNITS:
        return None
    return _UNITS[word].one if one else _UNITS[word].many


@dataclass(frozen=True)
class _Currency:
    """A currency's names, and its small coin if people say amounts in it (taka has none)."""

    main: _Name
    small: _Name | None = None


CURRENCIES = {
    "$": _Currency(_Name("dollar", "dollars"), _Name("cent", "cents")),
    "£": _Currency(_Name("pound", "pounds"), _Name("penny", "pence")),
    "€": _Currency(_Name("euro", "euros"), _Name("cent", "cents")),
    "৳": _Currency(_Name("taka", "taka")),
}


def _say_money(symbol: str, written: str) -> str:
    """`$5.50` is "five dollars fifty cents"; `$5` "five dollars"; `$1` "one dollar"."""
    currency = CURRENCIES[symbol]
    whole, _, small = written.partition(".")
    if small and (currency.small is None or len(small) != 2):
        raise CannotSayError
    small_amount = int(small) if small else 0
    parts: list[str] = []
    if int(whole.replace(",", "")) > 0 or small_amount == 0:
        name = currency.main.one if whole == "1" else currency.main.many
        parts.append(f"{_say_count(whole)} {name}")
    if small_amount > 0 and currency.small is not None:
        name = currency.small.one if small_amount == 1 else currency.small.many
        parts.append(f"{_say_whole(small_amount)} {name}")
    return " ".join(parts)


def _all_spoken_names() -> frozenset[str]:
    """Every word the tables above can say after a number: units, currencies, `percent`.

    Built from the tables, so a new unit or currency is a sign of an amount without more work.
    """
    names: list[_Name] = list(_UNITS.values())
    for currency in CURRENCIES.values():
        names.append(currency.main)
        if currency.small is not None:
            names.append(currency.small)
    words = {"percent"}
    for name in names:
        # A one-word name adds both forms; a two-word name adds only its first plural word
        # ("degrees" of "degrees Celsius"), as "Celsius" or "degree" alone is not a unit.
        plural_words = name.many.lower().split()
        if len(plural_words) == 1:
            words.add(name.one.lower())
        words.add(plural_words[0])
    return frozenset(words)


_SPOKEN_NAMES = _all_spoken_names()


def _is_spoken_name(word: str | None) -> bool:
    """True for a unit or currency written out (`kilometres`, `taka`): it makes an amount."""
    return word is not None and word.lower() in _SPOKEN_NAMES


_SCALE_WORDS = ("thousand", "million", "billion")


def _say_money_in_scale(symbol: str, written: str, scale: str) -> str:
    """`$5 million` is "five million dollars": the scale word comes before the currency name."""
    return f"{_say_count(written)} {scale} {CURRENCIES[symbol].main.many}"


# ---- ranges --------------------------------------------------------------------------------


def _say_range(first: str, last: str, suffix: str, next_core: str | None) -> tuple[str, bool]:
    """`1-2 km` is "one to two kilometres": a range takes the plural unit.

    With a unit the ends are amounts (`2001-2005 km`); without one they follow the year rule.
    """
    if suffix != "":
        name = _unit_name(suffix, one=False)
        if name is None:
            raise CannotSayError
        return f"{_say_count(first)} to {_say_count(last)} {name}", False
    next_name = _unit_name(next_core, one=False) if next_core is not None else None
    if next_name is not None:
        return f"{_say_count(first)} to {_say_count(last)} {next_name}", True
    if _is_spoken_name(next_core):
        return f"{_say_count(first)} to {_say_count(last)}", False
    return f"{_say_number(first)} to {_say_number(last)}", False


# ---- one written word -----------------------------------------------------------------

# Between the two numbers: a hyphen or an en dash (\u2013); a unit or `%` may be stuck to the end.
_RANGE = re.compile(rf"({_NUMBER})[-\u2013]({_NUMBER})(\D*)")
_MONEY = re.compile(rf"([{''.join(CURRENCIES)}])({_NUMBER})")
_NUMBER_THEN_SUFFIX = re.compile(rf"({_NUMBER})(\D*)")


def say_written_word(core: str, next_core: str | None) -> tuple[str, bool]:
    """Say a written word that holds a digit; also say whether it used `next_core` as its unit.

    `next_core` is the word after it, taken as the unit when it is one (`5 km`, `$5 million`).
    Raises `CannotSayError` when the rules cannot read the word.
    """
    if match := _RANGE.fullmatch(core):
        return _say_range(match[1], match[2], match[3], next_core)
    if match := _MONEY.fullmatch(core):
        if next_core in _SCALE_WORDS:
            return _say_money_in_scale(match[1], match[2], next_core), True
        return _say_money(match[1], match[2]), False
    match = _NUMBER_THEN_SUFFIX.fullmatch(core)
    if match is None:
        raise CannotSayError
    number, suffix = match[1], match[2]
    if suffix == "":
        return _say_number_with_next_word(number, next_core)
    if suffix == "s":
        return _say_decade(number), False
    name = _unit_name(suffix, one=number == "1")
    if name is not None:
        return f"{_say_count(number)} {name}", False
    if suffix in _ORDINAL_ENDINGS:
        return _say_ordinal(number, suffix), False
    raise CannotSayError


def _say_number_with_next_word(number: str, next_core: str | None) -> tuple[str, bool]:
    """A bare number takes the next word as its unit when that word is one (`5 km`)."""
    if next_core is not None:
        name = _unit_name(next_core, one=number == "1")
        if name is not None:
            return f"{_say_count(number)} {name}", True
    if _is_spoken_name(next_core):
        return _say_count(number), False  # `1850 taka` is an amount; the word is said as it is
    return _say_number(number), False
