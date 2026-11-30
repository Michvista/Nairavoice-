"""Sandbox sign in by phone number and one time password."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.bank import BankAdapter
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.demo import give_starter_contacts, is_demo, reset_demo_if_stale
from nairavoice.errors import DomainError, RateLimited, Unauthorised
from nairavoice.models import OtpChallenge, SessionToken, User
from nairavoice.security import (
    hash_secret,
    new_otp,
    new_session_token,
    normalise_phone,
    token_digest,
    verify_secret,
)

MAX_OTP_REQUESTS_PER_WINDOW = 5
OTP_WINDOW = timedelta(minutes=10)
MAX_OTP_ATTEMPTS = 5


class InvalidPhone(DomainError):
    status_code = 422
    code = "invalid_phone"


class WrongOtp(Unauthorised):
    code = "wrong_otp"
    persist_changes = True


class NoLinkedAccount(DomainError):
    status_code = 404
    code = "no_linked_account"
    prompt = "account_not_found"


@dataclass(frozen=True)
class OtpIssued:
    phone: str
    expires_in_seconds: int
    # Only populated in the sandbox so testers can sign in without an SMS.
    code: str


@dataclass(frozen=True)
class SignedIn:
    token: str
    user: User
    is_new_user: bool


def request_otp(session: Session, raw_phone: str, settings: Settings) -> OtpIssued:
    phone = normalise_phone(raw_phone)
    if phone is None:
        raise InvalidPhone()
    now = utcnow()
    recent = session.scalar(
        select(func.count())
        .select_from(OtpChallenge)
        .where(OtpChallenge.phone == phone, OtpChallenge.created_at > now - OTP_WINDOW)
    )
    if (recent or 0) >= MAX_OTP_REQUESTS_PER_WINDOW:
        raise RateLimited()
    code = new_otp()
    session.add(
        OtpChallenge(
            phone=phone,
            code_hash=hash_secret(code),
            expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
        )
    )
    return OtpIssued(phone, settings.otp_ttl_seconds, code)


def verify_otp(
    session: Session, raw_phone: str, code: str, bank: BankAdapter, settings: Settings
) -> SignedIn:
    phone = normalise_phone(raw_phone)
    if phone is None:
        raise InvalidPhone()
    now = utcnow()
    challenge = session.scalars(
        select(OtpChallenge)
        .where(
            OtpChallenge.phone == phone,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.expires_at > now,
        )
        .order_by(OtpChallenge.created_at.desc())
    ).first()
    if challenge is None or challenge.attempts >= MAX_OTP_ATTEMPTS:
        raise Unauthorised("no valid code")
    if not verify_secret(challenge.code_hash, code):
        challenge.attempts += 1
        raise WrongOtp()
    challenge.consumed_at = now

    user = session.scalars(select(User).where(User.phone == phone)).one_or_none()
    is_new = user is None
    if user is None:
        account = bank.resolve_customer_account(phone)
        if account is None:
            raise NoLinkedAccount()
        user = User(
            phone=phone,
            bank_code=account.bank_code,
            account_number=account.account_number,
            second_confirm_limit_kobo=settings.default_second_confirm_limit_kobo,
            daily_limit_kobo=settings.default_daily_limit_kobo,
        )
        session.add(user)
        session.flush()
        audit.record(session, actor=f"user:{user.id}", action="user_created", user_id=user.id)
        if settings.seed_sandbox:
            give_starter_contacts(session, user)
    elif settings.seed_sandbox and is_demo(user):
        reset_demo_if_stale(session, settings)

    token = new_session_token()
    session.add(
        SessionToken(
            user_id=user.id,
            token_hash=token_digest(token),
            expires_at=now + timedelta(hours=settings.session_ttl_hours),
        )
    )
    return SignedIn(token, user, is_new)


def user_for_token(session: Session, token: str) -> User:
    row = session.scalars(
        select(SessionToken).where(SessionToken.token_hash == token_digest(token))
    ).one_or_none()
    if row is None or row.revoked_at is not None or row.expires_at <= utcnow():
        raise Unauthorised()
    return row.user


def revoke(session: Session, token: str) -> None:
    row = session.scalars(
        select(SessionToken).where(SessionToken.token_hash == token_digest(token))
    ).one_or_none()
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
