"""Hashing and token helpers. Nothing here logs a secret."""

from __future__ import annotations

import hashlib
import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
_PIN = re.compile(r"^\d{4}$")
_PHONE_LOCAL = re.compile(r"^0[789][01]\d{8}$")


def hash_secret(value: str) -> str:
    return _hasher.hash(value)


def verify_secret(stored_hash: str, value: str) -> bool:
    try:
        return _hasher.verify(stored_hash, value)
    except (VerificationError, InvalidHashError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def is_valid_pin(pin: str) -> bool:
    """Four digits, not all the same and not a straight run like 1234."""
    if not _PIN.match(pin):
        return False
    if len(set(pin)) == 1:
        return False
    steps = {int(b) - int(a) for a, b in zip(pin, pin[1:], strict=False)}
    return steps not in ({1}, {-1})


def normalise_phone(raw: str) -> str | None:
    """Return a Nigerian mobile number in local 0XXXXXXXXXX form, or None."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("234") and len(digits) == 13:
        digits = "0" + digits[3:]
    return digits if _PHONE_LOCAL.match(digits) else None
