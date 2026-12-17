"""How Bangla says numbers, as people in Bangladesh say them (decision 106).

`say_written_word` is the way in: it reads one written word (`৩৫০`, `৳৩৫০`, `৮০%`, `১০-১২`,
`২০০টা`, `৩য়`) and returns the words to speak. It knows nothing about lines or the profile.

The rules, each with an example:

- Both digit scripts are read: the Bangla ones and ASCII `0-9`. Commas inside a number are only
  grouping (`১২,৩৪,৫৬৭`), in the South Asian way or any other.
- 0 to 99 each have their own word (`২১` «একুশ», `৯৯` «নিরানব্বই»): a table, no maths.
- Hundreds join the digit to «শো» (`৩২০` «তিনশো বিশ»). Above a thousand the groups are
  হাজার (1,000), লাখ (1,00,000) and কোটি (1,00,00,000): `২০২৮` «দুই হাজার আটাশ».
- Halves: `১৫০` «দেড়শো», `২৫০` «আড়াইশো», from 350 «সাড়ে তিনশো»; the same for a half of a
  হাজার, লাখ or কোটি: `১৫০০` «দেড় হাজার», `২৫০০` «আড়াই হাজার», `৩৫০০` «সাড়ে তিন হাজার».
- Years: a four-digit number from 1100 to 1999 is said in hundreds (`১৯৭১` «উনিশশো একাত্তর»),
  as long as it is not an amount. It is an amount when it has a comma, a unit word after it
  (`১৯৭১ টাকা`), a count suffix (টা টি জন গুলো ...: `১৯৭১টা`), a sign or a percent; any other
  suffix keeps a year a year (`১৯৭১-এর`, `১৯৭১-তে`). A year word after it
  (সাল, সালে, সনে ...) makes it a year whatever else. A bare `১৫০০` is an amount «দেড় হাজার»,
  but `১৫০০ সালে` is «পনেরোশো সালে». Other numbers are never years:
  `২০২৮` is «দুই হাজার আটাশ» either way.
- Money: `৳৩৫০` is «সাড়ে তিনশো টাকা»; `৳৩৫০.৫০` adds «পঞ্চাশ পয়সা». `৩৫০.৫০ টাকা` the same.
- A percent is «শতাংশ» after the number (`৮০%`, and `৮০ %` written apart).
- Decimals say «দশমিক» and then each digit (`৩.১৪` «তিন দশমিক এক চার»), except that a half
  after a whole number from 1 to 99 is said as a half (`২.৫` «আড়াই», `৩.৫` «সাড়ে তিন»).
- A range (`১০-১২`, with a hyphen or an en dash) is «দশ থেকে বারো».
- A suffix stays joined: `২০০টা` «দুশোটা». After 1 to 10 the suffixes ম য় র্থ ষ্ঠ শ make an
  ordinal word (`৩য়` «তৃতীয়»); an ordinal beyond ten cannot be said. A percent comes first:
  `৫০%-এ` is «পঞ্চাশ শতাংশে». A case suffix after a hyphen (`-এ`, `-এর`, `-তে`)
  is joined the way it is said: `২০২৮-এ` «দুই হাজার আটাশে», `১৯৮০-এর` «উনিশশো আশির».
  A day of the month has its own suffix: `১লা` «পয়লা», `২রা`
  «দোসরা», `৩রা` «তেসরা», `৪ঠা` «চৌঠা», `১৬ই` «ষোলোই», `২১শে` «একুশে»; those suffixes on
  any other number cannot be said.
- A number that only looks like one is refused, never read wrongly: a leading minus or dot
  (`-৫`, `.৫`), a leading zero (a phone number), a comma that is not a grouping.
"""

import re
import unicodedata

PERCENT = "%"
CURRENCY = "৳"
CURRENCIES = (CURRENCY,)
TAKA = "টাকা"


class CannotSayError(Exception):
    """A written number the rules cannot read; the line reader turns it into the domain error."""


# ---- the words ------------------------------------------------------------------------------

_WORDS_0_TO_99 = (
    # 0-9
    *("শূন্য", "এক", "দুই", "তিন", "চার", "পাঁচ", "ছয়", "সাত", "আট", "নয়"),
    # 10-19
    *("দশ", "এগারো", "বারো", "তেরো", "চৌদ্দ", "পনেরো", "ষোলো", "সতেরো", "আঠারো", "উনিশ"),
    # 20-29
    *("বিশ", "একুশ", "বাইশ", "তেইশ", "চব্বিশ", "পঁচিশ", "ছাব্বিশ", "সাতাশ", "আটাশ", "উনত্রিশ"),
    # 30-39
    *("ত্রিশ", "একত্রিশ", "বত্রিশ", "তেত্রিশ", "চৌত্রিশ", "পঁয়ত্রিশ", "ছত্রিশ", "সাঁইত্রিশ"),
    *("আটত্রিশ", "উনচল্লিশ"),
    # 40-49
    *("চল্লিশ", "একচল্লিশ", "বিয়াল্লিশ", "তেতাল্লিশ", "চুয়াল্লিশ", "পঁয়তাল্লিশ", "ছেচল্লিশ"),
    *("সাতচল্লিশ", "আটচল্লিশ", "উনপঞ্চাশ"),
    # 50-59
    *("পঞ্চাশ", "একান্ন", "বায়ান্ন", "তিপ্পান্ন", "চুয়ান্ন", "পঞ্চান্ন", "ছাপ্পান্ন", "সাতান্ন"),
    *("আটান্ন", "উনষাট"),
    # 60-69
    *("ষাট", "একষট্টি", "বাষট্টি", "তেষট্টি", "চৌষট্টি", "পঁয়ষট্টি", "ছেষট্টি", "সাতষট্টি"),
    *("আটষট্টি", "উনসত্তর"),
    # 70-79
    *("সত্তর", "একাত্তর", "বাহাত্তর", "তিয়াত্তর", "চুয়াত্তর", "পঁচাত্তর", "ছিয়াত্তর"),
    *("সাতাত্তর", "আটাত্তর", "উনআশি"),
    # 80-89
    *("আশি", "একাশি", "বিরাশি", "তিরাশি", "চুরাশি", "পঁচাশি", "ছিয়াশি", "সাতাশি", "অষ্টাশি"),
    *("উননব্বই",),
    # 90-99
    *("নব্বই", "একানব্বই", "বিরানব্বই", "তিরানব্বই", "চুরানব্বই", "পঁচানব্বই", "ছিয়ানব্বই"),
    *("সাতানব্বই", "আটানব্বই", "নিরানব্বই"),
)
# 100, 200 ... 900: «দুশো», not «দুইশো», the way it is said.
_HUNDREDS = ("একশো", "দুশো", "তিনশো", "চারশো", "পাঁচশো", "ছয়শো", "সাতশো", "আটশো", "নয়শো")
_ORDINALS = (
    *("প্রথম", "দ্বিতীয়", "তৃতীয়", "চতুর্থ", "পঞ্চম"),
    *("ষষ্ঠ", "সপ্তম", "অষ্টম", "নবম", "দশম"),
)
_ORDINAL_SUFFIXES = ("ম", "য়", "র্থ", "ষ্ঠ", "শ")
# Groups above a hundred, biggest first: (size, name).
_GROUPS = ((10**7, "কোটি"), (10**5, "লাখ"), (10**3, "হাজার"))
_TOO_BIG = 10**14

_HALF_OF_ONE = "দেড়"
_HALF_OF_TWO = "আড়াই"
_HALF_PLUS = "সাড়ে"

_YEAR_WORDS = (
    *("সাল", "সালে", "সনে", "সালের", "সনের", "সালটা"),
    *("খ্রিস্টাব্দ", "খ্রিস্টাব্দে", "খ্রিষ্টাব্দ", "খ্রিষ্টাব্দে", "বঙ্গাব্দ", "বঙ্গাব্দে"),
)
# A year is never an amount of these (`১৯৭১ টাকা`).
_UNIT_WORDS = (
    *(TAKA, "পয়সা", "ডলার", "ইউরো", "গ্রাম", "কেজি", "কিলোগ্রাম", "কিলো", "মিটার"),
    *("কিলোমিটার", "সেন্টিমিটার", "মিলিমিটার", "লিটার", "মিলিলিটার", "ফুট", "ইঞ্চি"),
    *("ডিগ্রি", "কাপ", "ঘণ্টা", "মিনিট", "সেকেন্ড", "দিন", "বছর", "জন", "একর", "হেক্টর"),
)
# A count suffix makes a number an amount (`১৯৭১টা`); any other suffix leaves a year a year
# (`১৯৭১-এর যুদ্ধ`, `১৯৮০-এর দশকে`, `১৯৭১-তে`).
_COUNT_SUFFIXES = (
    *("টা", "টি", "টার", "টির", "টাকে", "টিকে", "টাতে", "টিতে", "খানা", "খানি"),
    *("জন", "জনের", "জনকে", "গুলো", "গুলি", "গুলোর"),
)
# A day of the month: ১লা «পয়লা», ২রা «দোসরা», ৩রা «তেসরা», ৪ঠা «চৌঠা», ৫ই to ১৮ই, ১৯শে to ৩১শে.
_FIRST_DAYS = {(1, "লা"): "পয়লা", (2, "রা"): "দোসরা", (3, "রা"): "তেসরা", (4, "ঠা"): "চৌঠা"}
_DAY_SUFFIXES = ("লা", "রা", "ঠা", "ই", "শে")

_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# One written word: [৳] number [-number] [%] [-suffix]. The range dash is a hyphen or en dash.
_DIGIT = "[\u09e6-\u09ef0-9]"  # the Bangla digits and the ASCII digits
# Commas only as proper grouping: South Asian (১২,৩৪,৫৬৭) or Western (১২৩,৪৫৬); ১,২৩ is refused.
_GROUPED = rf"{_DIGIT}{{1,2}}(?:,{_DIGIT}{{2}})*,{_DIGIT}{{3}}|{_DIGIT}{{1,3}}(?:,{_DIGIT}{{3}})+"
_NUMBER = rf"(?:{_GROUPED}|{_DIGIT}+)(?:\.{_DIGIT}+)?"
# The letters and vowel signs of the Bangla block, without its digits, currency signs, numerators.
_LETTERS = "\u0980-\u09e5\u09f0\u09f1"
_WRITTEN_WORD = re.compile(
    rf"(?P<sign>৳)?(?P<first>{_NUMBER})(?:[-\u2013](?P<second>{_NUMBER}))?(?P<percent>%)?"
    rf"(?:(?P<joint>-)?(?P<suffix>[{_LETTERS}]+))?"
)


# ---- whole numbers --------------------------------------------------------------------------


def _say_below_thousand(number: int) -> str:
    """1 to 999: `৩২০` «তিনশো বিশ»."""
    hundreds, rest = divmod(number, 100)
    if hundreds == 0:
        return _WORDS_0_TO_99[rest]
    hundreds_word = _HUNDREDS[hundreds - 1]
    return hundreds_word if rest == 0 else f"{hundreds_word} {_WORDS_0_TO_99[rest]}"


def _say_half_head(whole: int) -> str:
    """The words before a half: `১` «দেড়», `২` «আড়াই», `৩` «সাড়ে তিন»."""
    if whole == 1:
        return _HALF_OF_ONE
    if whole == 2:
        return _HALF_OF_TWO
    return f"{_HALF_PLUS} {say_whole(whole)}"


def _say_half(number: int) -> str | None:
    """A number that is a whole count of a group plus half of it, as people say it; else None.

    `১৫০` «দেড়শো», `৩৫০` «সাড়ে তিনশো», `২৫০০` «আড়াই হাজার»; the same for লাখ and কোটি.
    """
    if number < 1000:
        count, rest = divmod(number, 100)
        if count == 0 or rest != 50:
            return None
        if count == 1:
            return f"{_HALF_OF_ONE}শো"
        if count == 2:
            return f"{_HALF_OF_TWO}শো"
        return f"{_HALF_PLUS} {_HUNDREDS[count - 1]}"
    for size, name in _GROUPS:
        count, rest = divmod(number, size)
        if 1 <= count < 100 and rest == size // 2:
            return f"{_say_half_head(count)} {name}"
    return None


def say_whole(number: int) -> str:
    """Any whole number below the limit: `২০২৮` «দুই হাজার আটাশ»; raise CannotSayError past it."""
    if number >= _TOO_BIG:
        raise CannotSayError(str(number))
    half = _say_half(number)
    if half is not None:
        return half
    for size, name in _GROUPS:
        if number >= size:
            count, rest = divmod(number, size)
            head = f"{say_whole(count)} {name}"
            return head if rest == 0 else f"{head} {say_whole(rest)}"
    return _say_below_thousand(number)


def _say_year(year: int) -> str:
    """`১৯৭১` «উনিশশো একাত্তর», `১৯০০` «উনিশশো»."""
    hundreds, rest = divmod(year, 100)
    head = f"{_WORDS_0_TO_99[hundreds]}শো"
    return head if rest == 0 else f"{head} {_WORDS_0_TO_99[rest]}"


# ---- one written number ---------------------------------------------------------------------


def _integer_of(digits: str) -> int:
    """`১২,৩৪,৫৬৭` -> 1234567."""
    return int(digits.translate(_TO_ASCII).replace(",", ""))


def _refuse_leading_zero(number: str | None) -> None:
    """A number like 07 or a phone number is not an amount: raise instead of reading it as 7."""
    if number is None:
        return
    whole = number.partition(".")[0].translate(_TO_ASCII)
    if len(whole) > 1 and whole.startswith("0"):
        raise CannotSayError(number)


def _say_each_digit(digits: str) -> str:
    return " ".join(_WORDS_0_TO_99[int(digit)] for digit in digits.translate(_TO_ASCII))


def _split_decimal(number: str) -> tuple[str, str | None]:
    whole, _, fraction = number.partition(".")
    return whole, (fraction if fraction else None)


def _say_decimal(number: str) -> str:
    """`২.৫` «আড়াই», `৩.১৪` «তিন দশমিক এক চার»."""
    whole_digits, fraction = _split_decimal(number)
    whole = _integer_of(whole_digits)
    if fraction is None:
        return say_whole(whole)
    if fraction.translate(_TO_ASCII) == "5" and 1 <= whole <= 99:
        return _say_half_head(whole)
    return f"{say_whole(whole)} দশমিক {_say_each_digit(fraction)}"


def _say_money(number: str) -> str:
    """`৩৫০` «সাড়ে তিনশো টাকা»; `৩৫০.৫০` «সাড়ে তিনশো টাকা পঞ্চাশ পয়সা»."""
    whole_digits, fraction = _split_decimal(number)
    taka = _integer_of(whole_digits)
    paisa = 0
    if fraction is not None:
        if len(fraction) > 2:
            raise CannotSayError(number)
        paisa = int(fraction.translate(_TO_ASCII).ljust(2, "0"))
    spoken: list[str] = []
    if taka > 0 or paisa == 0:
        spoken.append(f"{say_whole(taka)} {TAKA}")
    if paisa > 0:
        spoken.append(f"{say_whole(paisa)} পয়সা")
    return " ".join(spoken)


def _say_ordinal(number: str, suffix: str) -> str:
    if "." in number or "," in number:
        raise CannotSayError(number)
    value = _integer_of(number)
    if not 1 <= value <= len(_ORDINALS):
        raise CannotSayError(f"{number}{suffix}")
    return _ORDINALS[value - 1]


def _is_year(number: str, suffix: str, percent: bool, next_word: str | None) -> bool:
    """The year rule of the module docstring, for one number written alone."""
    digits = number.translate(_TO_ASCII)
    if not (len(digits) == 4 and digits.isdigit() and 1100 <= int(digits) <= 1999):
        return False
    if next_word in _YEAR_WORDS:
        return True
    if int(digits) % 1000 == 500:
        return False  # `১৫০০`, `১৫০০ টাকা`: far more often an amount, «দেড় হাজার»
    return not percent and next_word not in _UNIT_WORDS and suffix not in _COUNT_SUFFIXES


def _say_plain(number: str, suffix: str, percent: bool, next_word: str | None) -> str:
    """One number, as a year, a decimal or a whole number."""
    if "." in number:
        return _say_decimal(number)
    if _is_year(number, suffix, percent, next_word):
        return _say_year(_integer_of(number))
    return say_whole(_integer_of(number))


def _say_day(number: str, suffix: str) -> str:
    """A day of the month; the suffix belongs only to these numbers (`১লা` is «পয়লা», not «একলা»)."""
    day = _integer_of(number)
    if (day, suffix) in _FIRST_DAYS:
        return _FIRST_DAYS[(day, suffix)]
    if suffix == "ই" and 5 <= day <= 18:
        return f"{say_whole(day)}ই"
    if suffix == "শে" and 19 <= day <= 31:
        return f"{say_whole(day).removesuffix('শ')}শে"  # `২১শে` «একুশে», not «একুশশে»
    raise CannotSayError(f"{number}{suffix}")


# A hyphen suffix after a number is joined the way it is said (README 109). The first row of each
# pair is for a word ending in a consonant sound, the second for a vowel ending; the third is
# for a word ending in the letter ই or উ, which takes «য়» before «ের».
_CASE_SUFFIXES = {
    "এ": ("ে", "তে", "তে"),
    "তে": ("ে", "তে", "তে"),
    "এর": ("ের", "র", "য়ের"),
}
_VOWEL_SIGNS = "\u09be\u09bf\u09c0\u09c1\u09c2\u09c3\u09c7\u09c8\u09cb\u09cc"  # া ি ী ু ূ ৃ ে ৈ ো ৌ


def _join_case_suffix(spoken: str, suffix: str) -> str:
    """`২০২৮-এ` «আটাশে», `১৯৮০-এর` «আশির», `৯০-এর` «নব্বইয়ের»: a vowel ending needs another form."""
    consonant, vowel, long_vowel = _CASE_SUFFIXES[suffix]
    last = spoken[-1]
    if last in "ইউ":
        return f"{spoken}{long_vowel}"
    if last in _VOWEL_SIGNS or "\u0985" <= last <= "\u0994":
        return f"{spoken}{vowel}"
    return f"{spoken}{consonant}"


def _with_suffix(spoken: str, joint: str, suffix: str) -> str:
    """Join the suffix as it is said: `২০০টা` «দুশোটা», `২০২৮-এ` «দুই হাজার আটাশে»."""
    if joint and suffix in _CASE_SUFFIXES:
        return _join_case_suffix(spoken, suffix)
    return f"{spoken}{joint}{suffix}"


def say_written_word(word: str, next_word: str | None = None) -> tuple[str, bool]:
    """Read one written word that has a digit; return the words and whether `next_word` was used.

    `next_word` is the written word after it, or None. It decides a year from an amount, and a
    lone `%` or «টাকা» after a number belongs to it. Raise CannotSayError for anything unreadable.
    """
    match = _WRITTEN_WORD.fullmatch(unicodedata.normalize("NFC", word))
    if match is None:
        raise CannotSayError(word)
    first, second = match["first"], match["second"]
    for number in (first, second):
        _refuse_leading_zero(number)
    suffix = match["suffix"] or ""
    percent = match["percent"] is not None
    used_next = False
    if next_word == PERCENT and not percent and not suffix and match["sign"] is None:
        percent, used_next = True, True
    if match["sign"] is not None:
        if second or percent or suffix:
            raise CannotSayError(word)
        return _say_money(first), False
    if suffix in _DAY_SUFFIXES:
        if second or percent or match["joint"] or "." in first or "," in first:
            raise CannotSayError(word)
        return _say_day(first, suffix), used_next
    if suffix in _ORDINAL_SUFFIXES:
        if second or percent:
            raise CannotSayError(word)
        return _say_ordinal(first, suffix), used_next
    if next_word == TAKA and "." in first and not (second or percent or suffix):
        return _say_money(first), True
    spoken = _say_plain(first, suffix, percent, next_word)
    if second is not None:
        spoken = f"{spoken} থেকে {_say_plain(second, suffix, percent, next_word)}"
    if percent:
        spoken = f"{spoken} শতাংশ"
    return _with_suffix(spoken, match["joint"] or "", suffix), used_next
