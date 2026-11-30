"""Trusted helper mode.

The user stays in charge. They choose one helper, set the helper's daily
limit and scopes, and can remove the helper at any time. A helper can view a
balance (if allowed) and request a transfer, but can never approve one: the
request is spoken on the user's phone and only the user's PIN moves money.
A helper cannot change the PIN or add another helper, because every helper
endpoint acts on the helper's own scopes only.

Removing a helper needs no PIN on purpose: taking access away must always be
fast and possible, even when the helper is in the room.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.auth.pin import verify_pin
from nairavoice.bank import AccountRef, BankAdapter
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.demo import guard
from nairavoice.errors import DailyLimitExceeded, DomainError, Forbidden, NotFound
from nairavoice.models import Helper, HelperAction, HelperScope, Payment, PaymentStatus, User
from nairavoice.payments.service import PaymentService, PendingPayment, start_of_day
from nairavoice.security import normalise_phone


class HelperExists(DomainError):
    status_code = 409
    code = "helper_exists"


class InvalidHelper(DomainError):
    status_code = 422
    code = "invalid_helper"
    prompt = "ask_helper_phone"


class HelperService:
    def __init__(self, session: Session, bank: BankAdapter, settings: Settings) -> None:
        self.session = session
        self.bank = bank
        self.settings = settings
        self.payments = PaymentService(session, bank, settings)

    # The user's side

    def active_helper(self, user: User) -> Helper | None:
        return self.session.scalars(
            select(Helper).where(Helper.user_id == user.id, Helper.revoked_at.is_(None))
        ).first()

    def add(
        self,
        user: User,
        name: str,
        raw_phone: str,
        daily_limit_kobo: int,
        scopes: list[HelperScope],
        pin: str,
    ) -> Helper:
        guard(user)
        verify_pin(self.session, user, pin, self.settings)
        phone = normalise_phone(raw_phone)
        if phone is None or phone == user.phone:
            raise InvalidHelper()
        if daily_limit_kobo <= 0 or daily_limit_kobo > user.daily_limit_kobo or not scopes:
            raise InvalidHelper()
        if self.active_helper(user) is not None:
            raise HelperExists()
        helper = Helper(
            user_id=user.id,
            name=name.strip(),
            phone=phone,
            daily_limit_kobo=daily_limit_kobo,
            scopes=sorted({s.value for s in scopes}),
        )
        self.session.add(helper)
        self.session.flush()
        audit.record(
            self.session,
            actor=f"user:{user.id}",
            action="helper_added",
            user_id=user.id,
            helper_id=helper.id,
            daily_limit_kobo=daily_limit_kobo,
            scopes=helper.scopes,
        )
        return helper

    def remove(self, user: User, helper_id: str) -> Helper:
        helper = self.session.get(Helper, helper_id)
        if helper is None or helper.user_id != user.id:
            raise NotFound()
        if helper.revoked_at is None:
            helper.revoked_at = utcnow()
            audit.record(
                self.session,
                actor=f"user:{user.id}",
                action="helper_removed",
                user_id=user.id,
                helper_id=helper.id,
            )
        return helper

    def history(self, user: User, limit: int = 20) -> list[HelperAction]:
        return list(
            self.session.scalars(
                select(HelperAction)
                .join(Helper, Helper.id == HelperAction.helper_id)
                .where(Helper.user_id == user.id)
                .order_by(HelperAction.created_at.desc())
                .limit(limit)
            )
        )

    # The helper's side

    def helping(self, helper_user: User) -> list[Helper]:
        return list(
            self.session.scalars(
                select(Helper).where(Helper.phone == helper_user.phone, Helper.revoked_at.is_(None))
            )
        )

    def _grant(self, helper_user: User, helper_id: str, scope: HelperScope) -> Helper:
        helper = self.session.get(Helper, helper_id)
        if helper is None or helper.phone != helper_user.phone or not helper.is_active:
            raise NotFound()
        if scope.value not in helper.scopes:
            raise Forbidden()
        return helper

    def view_balance(self, helper_user: User, helper_id: str) -> tuple[Helper, int]:
        helper = self._grant(helper_user, helper_id, HelperScope.VIEW_BALANCE)
        owner = self.session.get(User, helper.user_id)
        assert owner is not None
        balance = self.bank.get_balance(AccountRef(owner.bank_code, owner.account_number))
        self._log(helper, "view_balance", None, "done")
        return helper, balance

    def request_transfer(
        self, helper_user: User, helper_id: str, destination: AccountRef, amount_kobo: int
    ) -> PendingPayment:
        helper = self._grant(helper_user, helper_id, HelperScope.REQUEST_TRANSFER)
        if self._helper_spent_today(helper) + amount_kobo > helper.daily_limit_kobo:
            self._log(helper, "request_transfer", amount_kobo, "refused")
            raise DailyLimitExceeded(limit_kobo=helper.daily_limit_kobo)
        owner = self.session.get(User, helper.user_id)
        assert owner is not None
        pending = self.payments.create_transfer(owner, destination, amount_kobo, helper=helper)
        self._log(helper, "request_transfer", amount_kobo, "pending", pending.payment.id)
        return pending

    def _helper_spent_today(self, helper: Helper) -> int:
        """Approved requests today, plus pending ones that can still be approved.

        A request that expired, was cancelled or failed no longer uses up the
        helper's limit, even before anyone tries to confirm it.
        """
        now = utcnow()
        total = self.session.scalar(
            select(func.coalesce(func.sum(HelperAction.amount_kobo), 0))
            .join(Payment, Payment.id == HelperAction.payment_id)
            .where(
                HelperAction.helper_id == helper.id,
                HelperAction.action == "request_transfer",
                HelperAction.created_at >= start_of_day(now),
                or_(
                    Payment.status == PaymentStatus.COMPLETED,
                    (Payment.status == PaymentStatus.PENDING) & (Payment.expires_at > now),
                ),
            )
        )
        return int(total or 0)

    def _log(
        self,
        helper: Helper,
        action: str,
        amount_kobo: int | None,
        status: str,
        payment_id: str | None = None,
    ) -> None:
        self.session.add(
            HelperAction(
                helper_id=helper.id,
                action=action,
                amount_kobo=amount_kobo,
                status=status,
                payment_id=payment_id,
            )
        )
        audit.record(
            self.session,
            actor=f"helper:{helper.id}",
            action=f"helper_{action}",
            user_id=helper.user_id,
            amount_kobo=amount_kobo,
            status=status,
        )
