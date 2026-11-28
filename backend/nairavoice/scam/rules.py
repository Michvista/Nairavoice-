"""Scam Guard rules.

Rules come first because each warning must tell the user why in plain words.
A learned classifier may be added later only if it beats these rules on the
labelled message set (docs/evaluation.md), and even then a rule reason is
always given.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from nairavoice.numbers.text import normalise


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class ScamReason:
    code: str
    # Extra detail for the prompt, for example which secret was asked for.
    subject: str | None = None


@dataclass(frozen=True)
class ScamVerdict:
    risk: Risk
    reasons: tuple[ScamReason, ...]


_SECRETS: dict[str, str] = {
    "pin": "pin",
    "otp": "otp",
    "one time password": "otp",
    "token": "otp",
    "bvn": "bvn",
    "bank verification number": "bvn",
    "nin": "nin",
    "cvv": "card",
    "card number": "card",
    "card details": "card",
    "password": "password",
}
_REQUEST_WORDS = (
    "send",
    "share",
    "provide",
    "reply",
    "verify",
    "confirm",
    "update",
    "enter",
    "submit",
    "call",
    "click",
    "forward",
    "give",
    "drop",
)
# Real banks say these next to an OTP; remove them before looking for requests.
# A message that warns about secrets is a bank safety notice, not a request.
_SAFETY_NOTICE = (
    "never disclose",
    "beware",
    "disregard",
    "never ask",
    "will never",
    "be careful",
    "fraudsters",
)

_SAFE_DISCLAIMERS = (
    "do not share",
    "dont share",
    "never share",
    "do not disclose",
    "dont disclose",
    "will never ask",
    "never ask",
    "do not give",
    "dont give",
)
_PRESSURE = (
    "blocked",
    "block",
    "suspended",
    "suspend",
    "restricted",
    "deactivated",
    "deactivate",
    "upgrade",
    "verify",
    "expire",
    "expired",
    "urgent",
    "immediately",
    "unblock",
    "frozen",
    "locked",
    "reactivate",
)
# Promises of winnings. Weak words such as "bonus" and "reward" are left out
# on purpose: every network sends recharge bonus offers, and flagging them
# trains users to ignore warnings.
_PRIZE = (
    "won",
    "winner",
    "lucky winner",
    "prize",
    "lottery",
    "cash gift",
    "refund",
    "you have been selected",
    "you have been chosen",
)
_BANK_CLAIMS = (
    "bank",
    "gtbank",
    "gtb",
    "access",
    "first bank",
    "uba",
    "zenith",
    "opay",
    "palmpay",
    "moniepoint",
    "kuda",
    "customer care",
    "cbn",
)
# Phrases a bank uses when it speaks to a customer. A friend texting their own
# account details mentions a bank too, so a bank name alone is not enough.
_BANK_VOICE = (
    "dear customer",
    "dear valued customer",
    "valued customer",
    "your account",
    "your acct",
    "customer care",
    "customer service",
    "your bvn",
    "your card",
    "account has been",
    "account will be",
    "we have",
    "our records",
)
_EMAIL = re.compile(r"\S+@\S+\.\S+")
_LINK = re.compile(
    r"(https?://|www\.|\b[a-z0-9-]+\.(?:com|ng|net|org|xyz|info|link|top|online|site)\b"
    r"|bit\.ly|tinyurl|wa\.me)",
    re.IGNORECASE,
)
# USSD codes such as *885*PIN# name a PIN placeholder; they do not ask for one.
_USSD = re.compile(r"\*[0-9a-z*]+#", re.IGNORECASE)
_PHONE_SENDER = re.compile(r"^\+?(?:234|0)[789][01]\d{8}$")


def _contains(text: str, phrases: tuple[str, ...] | list[str]) -> str | None:
    padded = f" {text} "
    for phrase in phrases:
        if f" {phrase} " in padded:
            return phrase
    return None


def _first_secret(text: str) -> str | None:
    """Return the secret mentioned first, so the warning names what was asked."""
    padded = f" {text} "
    found = [
        (padded.find(f" {phrase} "), kind)
        for phrase, kind in _SECRETS.items()
        if f" {phrase} " in padded
    ]
    return min(found)[1] if found else None


def check_message(text: str, sender: str | None = None) -> ScamVerdict:
    """Check one SMS or chat message and explain any warning signs."""
    has_link = bool(_LINK.search(_EMAIL.sub(" ", text)))
    norm = normalise(_USSD.sub(" ", text))
    cleaned = norm
    for disclaimer in _SAFE_DISCLAIMERS:
        cleaned = cleaned.replace(disclaimer, " ")

    reasons: list[ScamReason] = []
    secret = _first_secret(norm)
    is_notice = _contains(norm, _SAFETY_NOTICE) is not None
    if secret and not is_notice and _contains(cleaned, _REQUEST_WORDS):
        reasons.append(ScamReason("asks_for_secret", secret))
    if has_link and _contains(norm, _PRESSURE):
        reasons.append(ScamReason("link_with_pressure"))
    if _contains(norm, _PRIZE):
        reasons.append(ScamReason("prize_or_refund"))
    sender_clean = (sender or "").replace(" ", "")
    speaks_as_bank = _contains(norm, _BANK_CLAIMS) and _contains(norm, _BANK_VOICE)
    if _PHONE_SENDER.match(sender_clean) and speaks_as_bank:
        reasons.append(ScamReason("bank_from_phone_number"))

    codes = {r.code for r in reasons}
    if codes & {"asks_for_secret", "link_with_pressure"} or len(codes) >= 2:
        risk = Risk.HIGH
    elif codes:
        risk = Risk.MEDIUM
    else:
        risk = Risk.LOW
    return ScamVerdict(risk, tuple(reasons))
