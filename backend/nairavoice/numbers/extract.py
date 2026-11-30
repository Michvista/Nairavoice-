"""Find and parse the amount inside a spoken sentence."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from nairavoice.numbers.lexicon import (
    ENGLISH_ARTICLES,
    ENGLISH_CONNECTORS,
    ENGLISH_HALF,
    ENGLISH_SCALES,
    ENGLISH_TENS,
    ENGLISH_UNITS,
    SCALE_FIRST_LEXICONS,
    ScaleFirstLexicon,
)
from nairavoice.numbers.text import tokens as tokenise

_DIGITS = re.compile(r"^\d+(?:\.\d+)?$")
# Ten or more plain digits is an account or phone number, never an amount.
_IDENTIFIER_DIGITS = 10
_CURRENCY_WORDS = frozenset({"naira", "naira.", "nara", "kobo"})

ENGLISH = "en"


@dataclass(frozen=True)
class AmountParse:
    """One amount found in a sentence.

    ``candidates_kobo`` has one value when the phrase is clear and two when it
    is not (for example "one fifty" may mean 150 or 150,000 naira). Callers
    must ask the user to choose rather than pick one.
    """

    candidates_kobo: tuple[int, ...]
    start: int
    end: int
    # "colloquial" for "one fifty"; "several" when the sentence has more than
    # one amount, such as "I have 5 friends, send 500 to Bisi".
    reason: str | None = None
    # Token spans of every amount found, so names never swallow them.
    spans: tuple[tuple[int, int], ...] = ()

    @property
    def is_ambiguous(self) -> bool:
        return len(self.candidates_kobo) > 1

    @property
    def kobo(self) -> int:
        if self.is_ambiguous:
            raise ValueError("amount is ambiguous; ask the user to choose")
        return self.candidates_kobo[0]


@dataclass(frozen=True)
class _Run:
    family: str
    start: int
    end: int


def _is_digits(word: str) -> bool:
    if not _DIGITS.match(word):
        return False
    return "." in word or len(word) < _IDENTIFIER_DIGITS


def _is_english_number(word: str) -> bool:
    return (
        word in ENGLISH_UNITS
        or word in ENGLISH_TENS
        or word in ENGLISH_SCALES
        or word == ENGLISH_HALF
    )


def _family_of(word: str, lexicon: ScaleFirstLexicon | None) -> str | None:
    if lexicon is not None and lexicon.is_number_word(word):
        return lexicon.code
    if _is_english_number(word):
        return ENGLISH
    return None


def _find_runs(words: Sequence[str], lexicon: ScaleFirstLexicon | None) -> list[_Run]:
    runs: list[_Run] = []
    i = 0
    while i < len(words):
        word = words[i]
        family = _family_of(word, lexicon)
        starts_run = _is_digits(word) or family is not None
        if word in ENGLISH_ARTICLES and family == ENGLISH:
            following = words[i + 1] if i + 1 < len(words) else ""
            starts_run = following in ENGLISH_SCALES or following == ENGLISH_HALF
        if not starts_run:
            i += 1
            continue

        run_family = family  # None while only digits have been seen
        j = i + 1
        while j < len(words):
            nxt = words[j]
            nxt_family = _family_of(nxt, lexicon)
            if _is_digits(nxt):
                j += 1
                continue
            if nxt_family is not None and (run_family is None or nxt_family == run_family):
                run_family = nxt_family
                j += 1
                continue
            connectors = _connectors(run_family, lexicon)
            if nxt in connectors and j + 1 < len(words):
                after = words[j + 1]
                after_family = _family_of(after, lexicon)
                if _is_digits(after) or (
                    after_family is not None and after_family == (run_family or after_family)
                ):
                    j += 1
                    continue
            break
        runs.append(_Run(family=run_family or ENGLISH, start=i, end=j))
        i = j
    return runs


def _connectors(family: str | None, lexicon: ScaleFirstLexicon | None) -> frozenset[str]:
    if lexicon is not None and family == lexicon.code:
        return lexicon.outer_connectors | lexicon.inner_connectors
    return ENGLISH_CONNECTORS | {"a"}


def _to_kobo(naira: Decimal) -> int | None:
    kobo = naira * 100
    if kobo != kobo.to_integral_value() or kobo < 0:
        return None
    return int(kobo)


def _parse_english(words: Sequence[str]) -> list[Decimal] | None:
    total = Decimal(0)
    current = Decimal(0)
    saw_scale = False
    colloquial = False
    prev: str | None = None

    for index, word in enumerate(words):
        if _is_digits(word):
            try:
                current += Decimal(word)
            except InvalidOperation:
                return None
        elif word in ENGLISH_CONNECTORS:
            pass
        elif word in ENGLISH_ARTICLES:
            following = words[index + 1] if index + 1 < len(words) else ""
            if prev == ENGLISH_HALF or following == ENGLISH_HALF:
                pass
            else:
                current += 1
        elif word == ENGLISH_HALF:
            current += Decimal("0.5")
        elif word in ENGLISH_UNITS or word in ENGLISH_TENS:
            value = ENGLISH_UNITS.get(word, ENGLISH_TENS.get(word))
            assert value is not None
            prev_is_unit = prev in ENGLISH_UNITS and 1 <= ENGLISH_UNITS[prev] <= 9
            if prev_is_unit and value >= 10 and 0 < current < 10:
                # "one fifty": a hundreds digit followed by tens with no
                # "hundred" between. Nigerians often mean thousands here.
                current = current * 100 + value
                colloquial = True
            else:
                current += value
        elif word in ENGLISH_SCALES:
            scale = ENGLISH_SCALES[word]
            saw_scale = True
            if scale == 100:
                current = (current or Decimal(1)) * 100
            else:
                total += (current or Decimal(1)) * scale
                current = Decimal(0)
        else:
            return None
        prev = word

    total += current
    if colloquial and not saw_scale:
        return [total, total * 1000]
    return [total]


def _parse_scale_first(words: Sequence[str], lex: ScaleFirstLexicon) -> Decimal | None:
    position = 0

    def peek() -> str | None:
        return words[position] if position < len(words) else None

    def term(limit: int | None) -> Decimal | None:
        nonlocal position
        word = peek()
        if word is None:
            return None
        if word in lex.scales and (limit is None or lex.scales[word] < limit):
            position += 1
            scale = lex.scales[word]
            multiplier = inner(scale)
            return Decimal(scale) * (multiplier if multiplier is not None else 1)
        if word in lex.units and (limit is None or lex.units[word] < limit):
            position += 1
            return Decimal(lex.units[word])
        if _is_digits(word):
            position += 1
            return Decimal(word)
        return None

    def inner(limit: int) -> Decimal | None:
        # One multiplier term, optionally joined by inner connectors ("goma sha biyar").
        nonlocal position
        value = term(limit)
        if value is None:
            return None
        while peek() in lex.inner_connectors:
            save = position
            position += 1
            extra = term(limit)
            if extra is None:
                position = save
                break
            value += extra
        return value

    total = Decimal(0)
    found = False
    while position < len(words):
        if found and peek() in lex.outer_connectors | lex.inner_connectors:
            position += 1
        value = term(None)
        if value is None:
            return None
        total += value
        found = True
        while peek() in lex.inner_connectors:
            position += 1
            extra = term(None)
            if extra is None:
                return None
            total += extra
    return total if found else None


def _parse_run(words: Sequence[str], run: _Run, lexicon: ScaleFirstLexicon | None) -> list[int]:
    span = words[run.start : run.end]
    if lexicon is not None and run.family == lexicon.code:
        value = _parse_scale_first(span, lexicon)
        values = [value] if value is not None else []
    else:
        values = _parse_english(span) or []
    kobo = [k for k in (_to_kobo(v) for v in values) if k is not None and k > 0]
    return kobo


def _currency_runs(words: Sequence[str], runs: list[_Run]) -> list[_Run]:
    return [r for r in runs if r.end < len(words) and words[r.end] in _CURRENCY_WORDS]


def extract_amount(text: str, lang: str = ENGLISH) -> AmountParse | None:
    """Return the money amount in ``text`` or ``None`` if there is none.

    English number words and digits are always understood, because speakers
    of every language switch to English numbers for money. The scale first
    grammar of ``lang`` is added on top when ``lang`` is Hausa, Igbo or Yoruba.
    """
    words = tokenise(text)
    lexicon = SCALE_FIRST_LEXICONS.get(lang)
    parsed = [(run, _parse_run(words, run, lexicon)) for run in _find_runs(words, lexicon)]
    parsed = [(run, values) for run, values in parsed if values]
    if not parsed:
        return None
    spans = tuple((run.start, run.end) for run, _ in parsed)
    # Exactly one amount said with "naira" is the amount, whatever else is said.
    marked = [p for p in parsed if p[0] in _currency_runs(words, [r for r, _ in parsed])]
    if len(marked) == 1:
        parsed = marked
    if len(parsed) == 1:
        run, values = parsed[0]
        values = list(dict.fromkeys(values))
        return AmountParse(
            candidates_kobo=tuple(values),
            start=run.start,
            end=run.end,
            reason="colloquial" if len(values) > 1 else None,
            spans=spans,
        )
    # Several numbers: never pick one. The caller asks which was meant.
    values = list(dict.fromkeys(v for _, vs in parsed for v in vs))
    first = parsed[0][0]
    return AmountParse(
        candidates_kobo=tuple(values),
        start=first.start,
        end=first.end,
        reason="several" if len(values) > 1 else None,
        spans=spans,
    )


def extract_count(text: str, lang: str = ENGLISH) -> int | None:
    """Return a small whole count such as "last five transactions"."""
    parsed = extract_amount(text, lang)
    if parsed is None:
        return None
    naira = parsed.candidates_kobo[0] // 100
    if parsed.candidates_kobo[0] % 100:
        return None
    return naira
