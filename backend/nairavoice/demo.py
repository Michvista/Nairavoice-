"""The shared demo account, and starter contacts for every new tester.

Phone 08030000001, PIN 1357, published in the README so judges can try the
app at once. Because anyone can sign in to it:

* it resets to its starting state when the server starts and whenever the
  last reset is more than six hours old, checked at each demo sign in;
* changing its PIN, deleting its contacts and adding a helper are refused;
* every other new account gets the same starter contacts, so testers can
  use their own number and have a private copy instead.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.bank.base import AccountRef
from nairavoice.bank.sandbox import INTERNAL_BANK, SandboxBank
from nairavoice.bank.sandbox_models import SandboxAccount
from nairavoice.bank.seed import DEMO_BENEFICIARIES, DEMO_USER_PHONE, NAMED_ACCOUNTS
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.errors import Forbidden
from nairavoice.models import AuditEvent, Beneficiary, Helper, Payment, PaymentStatus, User
from nairavoice.security import hash_secret

DEMO_PIN = "1357"
RESET_EVERY = timedelta(hours=6)
# Internal account that absorbs balance changes made during demos, so the
# ledger stays balanced when the demo account is put back.
DEMO_RESET_ACCOUNT = AccountRef(INTERNAL_BANK.code, "0000000009")


class DemoLocked(Forbidden):
    code = "demo_locked"
    prompt = "demo_locked"


def _demo_account() -> tuple[str, str, int]:
    bank, number, _, _, naira = next(a for a in NAMED_ACCOUNTS if a[3] == DEMO_USER_PHONE)
    return bank, number, naira * 100


def is_demo(user: User) -> bool:
    return user.phone == DEMO_USER_PHONE


def guard(user: User) -> None:
    """Refuse changes that would spoil the shared demo account for everyone else."""
    if is_demo(user):
        raise DemoLocked()


def _starter_contacts(session: Session, user: User) -> None:
    ledger = SandboxBank(session, open_accounts_on_demand=False)
    for nickname, bank, number, name in DEMO_BENEFICIARIES:
        ref = AccountRef(bank, number)
        if ref == AccountRef(user.bank_code, user.account_number) or not ledger.has_account(ref):
            continue
        session.add(
            Beneficiary(
                user_id=user.id,
                nickname=nickname,
                bank_code=bank,
                account_number=number,
                account_name=name,
            )
        )


def give_starter_contacts(session: Session, user: User) -> None:
    """New testers get the same people to pay as the demo, in their own account."""
    _starter_contacts(session, user)
    session.flush()


def seed_demo_user(session: Session, settings: Settings) -> bool:
    if session.scalars(select(User).where(User.phone == DEMO_USER_PHONE)).first() is not None:
        return False
    bank_code, account_number, _ = _demo_account()
    user = User(
        phone=DEMO_USER_PHONE,
        bank_code=bank_code,
        account_number=account_number,
        pin_hash=hash_secret(DEMO_PIN),
        second_confirm_limit_kobo=settings.default_second_confirm_limit_kobo,
        daily_limit_kobo=settings.default_daily_limit_kobo,
    )
    session.add(user)
    session.flush()
    _starter_contacts(session, user)
    audit.record(session, actor="system", action="demo_reset", user_id=user.id)
    return True


def reset_demo(session: Session, settings: Settings) -> bool:
    """Put the demo account back exactly as it started. Returns False if there is none."""
    user = session.scalars(select(User).where(User.phone == DEMO_USER_PHONE)).first()
    if user is None:
        return False
    bank_code, account_number, opening = _demo_account()
    user.pin_hash = hash_secret(DEMO_PIN)
    user.failed_pin_attempts = 0
    user.pin_lockouts = 0
    user.locked_until = None
    user.language = "en"
    user.speak_amounts_without_earphones = False
    user.second_confirm_limit_kobo = settings.default_second_confirm_limit_kobo
    user.daily_limit_kobo = settings.default_daily_limit_kobo
    session.execute(delete(Beneficiary).where(Beneficiary.user_id == user.id))
    _starter_contacts(session, user)
    session.execute(
        update(Helper)
        .where(Helper.user_id == user.id, Helper.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    session.execute(
        update(Payment)
        .where(Payment.user_id == user.id, Payment.status == PaymentStatus.PENDING)
        .values(status=PaymentStatus.CANCELLED)
    )
    ledger = SandboxBank(session, open_accounts_on_demand=False)
    ledger.ensure_internal(DEMO_RESET_ACCOUNT, "DEMO RESET")
    own = AccountRef(bank_code, account_number)
    balance = session.scalars(
        select(SandboxAccount.balance_kobo).where(
            SandboxAccount.bank_code == bank_code, SandboxAccount.account_number == account_number
        )
    ).one()
    stamp = utcnow().strftime("%Y%m%d%H%M%S")
    if balance < opening:
        ledger.move(
            DEMO_RESET_ACCOUNT,
            own,
            opening - balance,
            reference=f"DEMO{stamp}",
            narration="Demo reset",
            source_label="Demo account reset",
        )
    elif balance > opening:
        ledger.move(
            own,
            DEMO_RESET_ACCOUNT,
            balance - opening,
            reference=f"DEMO{stamp}",
            narration="Demo reset",
            destination_label="Demo account reset",
        )
    audit.record(session, actor="system", action="demo_reset", user_id=user.id)
    session.flush()
    return True


def reset_demo_if_stale(session: Session, settings: Settings) -> bool:
    last = session.scalars(
        select(AuditEvent.created_at)
        .where(AuditEvent.action == "demo_reset")
        .order_by(AuditEvent.created_at.desc())
        .limit(1)
    ).first()
    if last is not None and utcnow() - last < RESET_EVERY:
        return False
    return reset_demo(session, settings)
