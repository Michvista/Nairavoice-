"""Rule based intent parser.

Rules first because they are predictable, testable and cheap, and because the
reason for every decision can be explained. A learned classifier may be added
behind the same interface later (ml/intent), but it will never decide an amount
or a recipient on its own: those always come from the deterministic slot
extractors below.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache
from importlib import resources

import yaml

from nairavoice.intent.lexicon import (
    BANK_ALIASES,
    NAME_STOPWORDS,
    NETWORK_ALIASES,
    RECIPIENT_MARKERS,
)
from nairavoice.intent.model import (
    NEEDS_PIN,
    PRIORITY,
    REQUIRED_SLOTS,
    Intent,
    ParsedIntent,
    Slots,
)
from nairavoice.numbers import extract_amount, extract_count
from nairavoice.numbers.text import normalise

SUPPORTED_LANGUAGES = ("en", "pcm", "yo", "ha", "ig")
DEFAULT_TRANSACTION_COUNT = 5
MAX_TRANSACTION_COUNT = 20

_ACCOUNT_NUMBER = re.compile(r"\b(\d{10})\b")
_PHONE = re.compile(r"\b(0[789][01]\d{8}|234[789][01]\d{8})\b")

Trigger = frozenset[str]


@lru_cache
def _load_triggers(lang: str) -> dict[Intent, list[Trigger]]:
    merged: dict[Intent, list[Trigger]] = {}
    for code in dict.fromkeys(("en", lang)):
        path = resources.files("nairavoice.intent").joinpath(f"triggers/{code}.yaml")
        if not path.is_file():
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for name, sets in (data.get("intents") or {}).items():
            intent = Intent(name)
            merged.setdefault(intent, []).extend(
                frozenset(normalise(" ".join(str(w) for w in words)).split()) for words in sets
            )
    return merged


def _match_intent(words: set[str], lang: str) -> tuple[Intent, int, int]:
    """Return the best intent, its specificity and how many intents matched."""
    best: tuple[Intent, int] = (Intent.UNKNOWN, 0)
    matched = 0
    triggers = _load_triggers(lang)
    for intent in PRIORITY:
        score = max((len(t) for t in triggers.get(intent, []) if t <= words), default=0)
        if score:
            matched += 1
            if score > best[1]:
                best = (intent, score)
    return best[0], best[1], matched


def _find_alias(text: str, aliases: dict[str, tuple[str, ...]]) -> tuple[str, str] | None:
    padded = f" {text} "
    for code, names in aliases.items():
        for name in sorted(names, key=len, reverse=True):
            if f" {name} " in padded:
                return code, name
    return None


def _strip_phrases(words: list[str], phrases: Iterable[str]) -> list[str]:
    text = f" {' '.join(words)} "
    for phrase in phrases:
        text = text.replace(f" {phrase} ", " ")
    return text.split()


def _extract_recipient(
    words: list[str], amount_span: tuple[int, int] | None, bank_name: str | None, lang: str
) -> str | None:
    kept = [
        w
        for i, w in enumerate(words)
        if not amount_span or not amount_span[0] <= i < amount_span[1]
    ]
    if bank_name:
        kept = _strip_phrases(kept, [bank_name])
    markers = RECIPIENT_MARKERS.get(lang, frozenset()) | RECIPIENT_MARKERS["en"]
    for index, word in enumerate(kept):
        if word not in markers:
            continue
        name: list[str] = []
        for candidate in kept[index + 1 :]:
            if candidate in NAME_STOPWORDS or candidate.isdigit() or candidate in markers:
                if name:
                    break
                continue
            name.append(candidate)
            if len(name) == 3:
                break
        if name:
            return " ".join(name)
    return None


def extract_slots(text: str, lang: str, intent: Intent) -> Slots:
    norm = normalise(text)
    words = norm.split()
    slots = Slots()

    account = _ACCOUNT_NUMBER.search(norm)
    phone = _PHONE.search(norm)
    if phone:
        slots.phone = phone.group(1)
    if account and not phone:
        slots.account_number = account.group(1)

    bank = _find_alias(norm, BANK_ALIASES)
    if bank:
        slots.bank_code = bank[0]
    network = _find_alias(norm, NETWORK_ALIASES)
    if network:
        slots.network = network[0]

    if intent == Intent.LAST_TRANSACTIONS:
        count = extract_count(norm, lang) or DEFAULT_TRANSACTION_COUNT
        slots.count = max(1, min(count, MAX_TRANSACTION_COUNT))
        return slots

    amount = extract_amount(norm, lang)
    span = None
    if amount is not None:
        span = (amount.start, amount.end)
        slots.amount_candidates_kobo = list(amount.candidates_kobo)
        if not amount.is_ambiguous:
            slots.amount_kobo = amount.kobo

    if intent == Intent.SEND_MONEY and slots.account_number is None:
        slots.recipient = _extract_recipient(words, span, bank[1] if bank else None, lang)
    return slots


def _follow_up(intent: Intent, slots: Slots, missing: list[str]) -> str | None:
    if slots.amount_kobo is None and len(slots.amount_candidates_kobo) > 1:
        return "ask_amount_ambiguous"
    if "amount" in missing:
        return "ask_amount"
    if "recipient" in missing:
        return "ask_recipient"
    if "phone" in missing:
        return "ask_helper_phone"
    return None


def parse(text: str, lang: str = "en", threshold: float = 0.7) -> ParsedIntent:
    """Parse one transcript into an intent, slots and a confidence score.

    Confidence is a transparent heuristic, not a probability: a trigger match
    gives a base score, a unique match and complete slots raise it, competing
    matches lower it. Below ``threshold`` the caller asks a follow up question.
    """
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"unsupported language: {lang}")

    words = set(normalise(text).split())
    intent, specificity, matched = _match_intent(words, lang)
    slots = extract_slots(text, lang, intent)

    if intent == Intent.UNKNOWN:
        # A bare amount and a name is almost certainly a transfer, but we are
        # not sure enough to act without asking.
        transfer_slots = extract_slots(text, lang, Intent.SEND_MONEY)
        if transfer_slots.amount_candidates_kobo and transfer_slots.has("recipient"):
            intent, slots = Intent.SEND_MONEY, transfer_slots
            confidence = 0.55
        else:
            return ParsedIntent(Intent.UNKNOWN, 0.0, slots, [], False, "not_understood")
    else:
        confidence = 0.75 + min(specificity - 1, 2) * 0.05
        if matched > 1:
            confidence -= 0.1

    missing = [s for s in REQUIRED_SLOTS.get(intent, ()) if not slots.has(s)]
    if not missing and intent in REQUIRED_SLOTS:
        confidence += 0.1
    confidence = round(max(0.0, min(confidence, 0.99)), 2)

    follow_up = _follow_up(intent, slots, missing)
    if follow_up is None and confidence < threshold:
        follow_up = "confirm_intent"
    return ParsedIntent(intent, confidence, slots, missing, intent in NEEDS_PIN, follow_up)
