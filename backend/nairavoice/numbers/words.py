"""Turn amounts into words for read back before PIN entry.

Read back uses English number words for every language for now. Speakers of
Yoruba, Hausa and Igbo commonly use English numbers for money, and we will not
ship machine translated number words. Native speaker versions replace this per
language once reviewed (docs/languages.md).
"""

_UNITS = [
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
]
_TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_SCALES = ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand"))


def _below_thousand(value: int) -> str:
    parts: list[str] = []
    hundreds, rest = divmod(value, 100)
    if hundreds:
        parts.append(f"{_UNITS[hundreds]} hundred")
    if rest:
        if hundreds:
            parts.append("and")
        if rest < 20:
            parts.append(_UNITS[rest])
        else:
            tens, units = divmod(rest, 10)
            parts.append(_TENS[tens] if not units else f"{_TENS[tens]} {_UNITS[units]}")
    return " ".join(parts)


def naira_to_words(value: int) -> str:
    """``2500`` becomes ``"two thousand, five hundred"``."""
    if value < 0:
        raise ValueError("amount cannot be negative")
    if value == 0:
        return "zero"
    chunks: list[str] = []
    remaining = value
    for size, name in _SCALES:
        count, remaining = divmod(remaining, size)
        if count:
            chunks.append(f"{_below_thousand(count)} {name}")
    if remaining:
        chunks.append(_below_thousand(remaining))
    return ", ".join(chunks)


def kobo_to_words(kobo: int) -> str:
    """``250050`` becomes ``"two thousand, five hundred naira and fifty kobo"``."""
    naira, rest = divmod(kobo, 100)
    spoken = f"{naira_to_words(naira)} naira"
    if rest:
        spoken += f" and {naira_to_words(rest)} kobo"
    return spoken
