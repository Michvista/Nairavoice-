"""PIN checks with lockout.

The PIN is entered on the tactile pad, sent once over TLS, compared against an
Argon2 hash and never logged or spoken. Three wrong tries lock it for ten
minutes. Failed attempts are persisted even though the request fails.
"""

from __future__ import annotations

import math
from datetime import timedelta

from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.errors import DomainError, PinLocked, PinNotSet, WrongPin
from nairavoice.models import User
from nairavoice.security import hash_secret, is_valid_pin, verify_secret


class WeakPin(DomainError):
    status_code = 422
    code = "weak_pin"
    prompt = "pin_not_set"


class PinAlreadySet(DomainError):
    status_code = 409
    code = "pin_already_set"


def set_pin(
    session: Session, user: User, pin: str, settings: Settings, current_pin: str | None
) -> None:
    if user.pin_hash is not None:
        if current_pin is None:
            raise PinAlreadySet()
        verify_pin(session, user, current_pin, settings)
    if not is_valid_pin(pin):
        raise WeakPin()
    user.pin_hash = hash_secret(pin)
    user.failed_pin_attempts = 0
    user.locked_until = None
    audit.record(session, actor=f"user:{user.id}", action="pin_set", user_id=user.id)


def verify_pin(session: Session, user: User, pin: str, settings: Settings) -> None:
    now = utcnow()
    if user.pin_hash is None:
        raise PinNotSet()
    if user.locked_until is not None and user.locked_until > now:
        minutes = math.ceil((user.locked_until - now).total_seconds() / 60)
        raise PinLocked(minutes=minutes)

    if verify_secret(user.pin_hash, pin):
        user.failed_pin_attempts = 0
        user.locked_until = None
        return

    user.failed_pin_attempts += 1
    audit.record(
        session,
        actor=f"user:{user.id}",
        action="pin_failed",
        user_id=user.id,
        attempt=user.failed_pin_attempts,
    )
    if user.failed_pin_attempts >= settings.max_pin_attempts:
        user.failed_pin_attempts = 0
        user.locked_until = now + timedelta(minutes=settings.pin_lockout_minutes)
        raise PinLocked(minutes=settings.pin_lockout_minutes)
    raise WrongPin(attempts_left=settings.max_pin_attempts - user.failed_pin_attempts)
