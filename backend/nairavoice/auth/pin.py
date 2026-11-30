"""PIN checks with lockout.

The PIN is entered on the tactile pad, sent once over TLS, compared against an
Argon2 hash and never logged or spoken. Three wrong tries lock it for ten
minutes. Failed attempts are persisted even though the request fails.
"""

from __future__ import annotations

import math
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.errors import DomainError, PinLocked, PinNotSet, WrongPin
from nairavoice.models import SessionToken, User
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
        from nairavoice.demo import guard  # imported here: demo imports this module's callers

        guard(user)  # the shared demo PIN is published and must keep working
        if current_pin is None:
            raise PinAlreadySet()
        verify_pin(session, user, current_pin, settings)
    if not is_valid_pin(pin):
        raise WeakPin()
    user.pin_hash = hash_secret(pin)
    user.failed_pin_attempts = 0
    user.locked_until = None
    audit.record(session, actor=f"user:{user.id}", action="pin_set", user_id=user.id)


MAX_LOCKOUT_MINUTES = 24 * 60
# After this many lockouts every session is signed out, so the next try
# needs a fresh one time password sent to the phone.
LOCKOUTS_BEFORE_SIGN_OUT = 3


class PinLockedSignIn(PinLocked):
    code = "pin_locked_sign_in"
    prompt = "pin_locked_sign_in"


def lock_user(session: Session, user: User) -> User:
    """Take the user's row lock for the rest of the transaction.

    Every PIN check and every payment confirm goes through here first, so
    two requests at once cannot both pass the daily limit or both count the
    same failed PIN. The row is refreshed so counters are current.
    """
    session.execute(select(User.id).where(User.id == user.id).with_for_update())
    session.refresh(user)
    return user


def verify_pin(session: Session, user: User, pin: str, settings: Settings) -> None:
    lock_user(session, user)
    now = utcnow()
    if user.pin_hash is None:
        raise PinNotSet()
    if user.locked_until is not None and user.locked_until > now:
        minutes = math.ceil((user.locked_until - now).total_seconds() / 60)
        raise PinLocked(minutes=minutes)

    if verify_secret(user.pin_hash, pin):
        user.failed_pin_attempts = 0
        user.pin_lockouts = 0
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
        # Each lockout is three times longer than the last: 10, 30, 90 minutes.
        user.failed_pin_attempts = 0
        user.pin_lockouts += 1
        minutes = min(
            settings.pin_lockout_minutes * 3 ** (user.pin_lockouts - 1), MAX_LOCKOUT_MINUTES
        )
        user.locked_until = now + timedelta(minutes=minutes)
        audit.record(
            session,
            actor=f"user:{user.id}",
            action="pin_locked",
            user_id=user.id,
            lockout=user.pin_lockouts,
            minutes=minutes,
        )
        if user.pin_lockouts >= LOCKOUTS_BEFORE_SIGN_OUT:
            revoke_all_sessions(session, user)
            raise PinLockedSignIn(minutes=minutes)
        raise PinLocked(minutes=minutes)
    raise WrongPin(attempts_left=settings.max_pin_attempts - user.failed_pin_attempts)


def revoke_all_sessions(session: Session, user: User) -> None:
    session.execute(
        update(SessionToken)
        .where(SessionToken.user_id == user.id, SessionToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
