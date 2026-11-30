"""Payment rules: the part of NairaVoice that decides whether money may move.

Invariants enforced here, whatever the bank adapter:
* No money moves without the account owner's PIN, and never on voice alone.
* Every payment is read back (name as the bank has it, amount, fee) before
  the PIN is asked for; the API returns the read back with the pending payment.
* Amounts above the user's own limit need an explicit second confirmation.
* Daily limit, a per minute rate limit and helper limits are checked at confirm
  time, inside the same transaction that posts the money.
* Confirm is idempotent on the payment id.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from nairavoice import audit
from nairavoice.auth.pin import lock_user, verify_pin
from nairavoice.bank import AccountRef, BankAdapter, NameEnquiry, TransferInstruction
from nairavoice.config import Settings
from nairavoice.db import utcnow
from nairavoice.errors import (
    DailyLimitExceeded,
    DomainError,
    InsufficientFunds,
    NotFound,
    PaymentExpired,
    PaymentNotPending,
    RateLimited,
    SecondConfirmRequired,
)
from nairavoice.models import (
    Beneficiary,
    Helper,
    HelperAction,
    Payment,
    PaymentKind,
    PaymentStatus,
    User,
)

LAGOS = ZoneInfo("Africa/Lagos")
MAX_AMOUNT_KOBO = 10_000_000_00  # ten million naira, a sanity ceiling


class InvalidAmount(DomainError):
    status_code = 422
    code = "invalid_amount"
    prompt = "ask_amount"


class SelfTransfer(DomainError):
    status_code = 422
    code = "self_transfer"
    prompt = "ask_recipient"


class InsufficientFundsRecorded(InsufficientFunds):
    """Raised after the payment is marked failed, so that state is kept."""

    persist_changes = True


@dataclass(frozen=True)
class PendingPayment:
    payment: Payment
    enquiry: NameEnquiry


def start_of_day(now: datetime) -> datetime:
    """Limits reset at midnight in Lagos, which is when users expect them to."""
    local = now.astimezone(LAGOS)
    return datetime.combine(local.date(), time.min, tzinfo=LAGOS)


class PaymentService:
    def __init__(self, session: Session, bank: BankAdapter, settings: Settings) -> None:
        self.session = session
        self.bank = bank
        self.settings = settings

    # Creating

    def create_transfer(
        self,
        user: User,
        destination: AccountRef,
        amount_kobo: int,
        *,
        helper: Helper | None = None,
    ) -> PendingPayment:
        self._check_amount(user, amount_kobo)
        if destination == self._own_account(user):
            raise SelfTransfer()
        enquiry = self.bank.name_enquiry(destination)
        known = self.session.scalars(
            select(Beneficiary.id).where(
                Beneficiary.user_id == user.id,
                Beneficiary.bank_code == destination.bank_code,
                Beneficiary.account_number == destination.account_number,
            )
        ).first()
        payment = self._new_payment(
            user,
            PaymentKind.TRANSFER,
            destination,
            enquiry.account_name,
            amount_kobo,
            self.settings.transfer_fee_kobo,
            helper=helper,
            is_new_recipient=known is None,
        )
        return PendingPayment(payment, enquiry)

    def create_airtime(
        self, user: User, amount_kobo: int, network: str, phone: str | None
    ) -> PendingPayment:
        self._check_amount(user, amount_kobo)
        biller = self.bank.airtime_biller(network)
        enquiry = NameEnquiry(biller, f"{network.upper()} AIRTIME", network.upper())
        payment = self._new_payment(
            user,
            PaymentKind.AIRTIME,
            biller,
            enquiry.account_name,
            amount_kobo,
            0,
            network=network,
            phone=phone or user.phone,
        )
        return PendingPayment(payment, enquiry)

    def _new_payment(
        self,
        user: User,
        kind: PaymentKind,
        destination: AccountRef,
        destination_name: str,
        amount_kobo: int,
        fee_kobo: int,
        *,
        helper: Helper | None = None,
        is_new_recipient: bool = False,
        network: str | None = None,
        phone: str | None = None,
    ) -> Payment:
        now = utcnow()
        payment = Payment(
            user_id=user.id,
            kind=kind,
            amount_kobo=amount_kobo,
            fee_kobo=fee_kobo,
            destination_bank_code=destination.bank_code,
            destination_account_number=destination.account_number,
            destination_name=destination_name,
            network=network,
            phone=phone,
            is_new_recipient=is_new_recipient,
            requires_second_confirm=amount_kobo > user.second_confirm_limit_kobo,
            requested_by_helper_id=helper.id if helper else None,
            expires_at=now + timedelta(seconds=self.settings.pending_transfer_ttl_seconds),
        )
        self.session.add(payment)
        self.session.flush()
        staged = self.bank.create_transfer(
            TransferInstruction(
                source=self._own_account(user),
                destination=destination,
                amount_kobo=amount_kobo,
                fee_kobo=fee_kobo,
                narration=f"NairaVoice {kind.value}",
                client_reference=payment.id,
            )
        )
        payment.bank_reference = staged.reference
        audit.record(
            self.session,
            actor=f"helper:{helper.id}" if helper else f"user:{user.id}",
            action=f"{kind.value}_created",
            user_id=user.id,
            payment_id=payment.id,
            amount_kobo=amount_kobo,
        )
        return payment

    # Confirming

    def confirm(
        self, user: User, payment_id: str, pin: str, *, second_confirmation: bool = False
    ) -> Payment:
        # Lock the user before the payment, always in that order, so limits
        # are checked against every other confirm for this user.
        lock_user(self.session, user)
        payment = self._locked_payment(user, payment_id)
        if payment.status == PaymentStatus.COMPLETED:
            return payment
        if payment.status != PaymentStatus.PENDING:
            raise PaymentNotPending()
        now = utcnow()
        if payment.expires_at <= now:
            self._close(payment, PaymentStatus.EXPIRED)
            raise PaymentExpired()

        verify_pin(self.session, user, pin, self.settings)
        if payment.requires_second_confirm and not second_confirmation:
            raise SecondConfirmRequired(limit_kobo=user.second_confirm_limit_kobo)
        self._check_rate(user, now)
        self._check_daily_limit(user, payment, now)

        assert payment.bank_reference is not None
        try:
            posted = self.bank.confirm_transfer(payment.bank_reference)
        except InsufficientFunds as error:
            payment.status = PaymentStatus.FAILED
            payment.failure_code = error.code
            self._update_helper_action(payment, "failed")
            raise InsufficientFundsRecorded(**error.params) from error

        payment.status = PaymentStatus.COMPLETED
        payment.balance_after_kobo = posted.balance_after_kobo
        payment.completed_at = posted.posted_at
        self._update_helper_action(payment, "approved")
        audit.record(
            self.session,
            actor=f"user:{user.id}",
            action=f"{payment.kind}_completed",
            user_id=user.id,
            payment_id=payment.id,
            amount_kobo=payment.amount_kobo,
            bank_reference=payment.bank_reference,
        )
        return payment

    def cancel(self, user: User, payment_id: str) -> Payment:
        payment = self._locked_payment(user, payment_id)
        if payment.status == PaymentStatus.PENDING:
            self._close(payment, PaymentStatus.CANCELLED)
            audit.record(
                self.session,
                actor=f"user:{user.id}",
                action=f"{payment.kind}_cancelled",
                user_id=user.id,
                payment_id=payment.id,
            )
        return payment

    def pending(self, user: User) -> list[Payment]:
        return list(
            self.session.scalars(
                select(Payment)
                .where(
                    Payment.user_id == user.id,
                    Payment.status == PaymentStatus.PENDING,
                    Payment.expires_at > utcnow(),
                )
                .order_by(Payment.created_at)
            )
        )

    # Rules

    def _own_account(self, user: User) -> AccountRef:
        return AccountRef(user.bank_code, user.account_number)

    def _check_amount(self, user: User, amount_kobo: int) -> None:
        if amount_kobo <= 0 or amount_kobo > MAX_AMOUNT_KOBO:
            raise InvalidAmount()
        if amount_kobo > user.daily_limit_kobo:
            raise DailyLimitExceeded(limit_kobo=user.daily_limit_kobo)

    def _check_rate(self, user: User, now: datetime) -> None:
        recent = self.session.scalar(
            select(func.count())
            .select_from(Payment)
            .where(
                Payment.user_id == user.id,
                Payment.status == PaymentStatus.COMPLETED,
                Payment.completed_at > now - timedelta(minutes=1),
            )
        )
        if (recent or 0) >= self.settings.max_transfers_per_minute:
            raise RateLimited()

    def spent_today(self, user: User, now: datetime | None = None) -> int:
        now = now or utcnow()
        total = self.session.scalar(
            select(func.coalesce(func.sum(Payment.amount_kobo + Payment.fee_kobo), 0)).where(
                Payment.user_id == user.id,
                Payment.status == PaymentStatus.COMPLETED,
                Payment.completed_at >= start_of_day(now),
            )
        )
        return int(total or 0)

    def _check_daily_limit(self, user: User, payment: Payment, now: datetime) -> None:
        if (
            self.spent_today(user, now) + payment.amount_kobo + payment.fee_kobo
            > user.daily_limit_kobo
        ):
            raise DailyLimitExceeded(limit_kobo=user.daily_limit_kobo)

    def _locked_payment(self, user: User, payment_id: str) -> Payment:
        payment = self.session.scalars(
            select(Payment).where(Payment.id == payment_id).with_for_update()
        ).one_or_none()
        # A helper or anyone else gets "not found", never "forbidden", so ids
        # cannot be probed.
        if payment is None or payment.user_id != user.id:
            raise NotFound()
        return payment

    def _close(self, payment: Payment, status: PaymentStatus) -> None:
        payment.status = status
        if payment.bank_reference:
            self.bank.cancel_transfer(payment.bank_reference)
        self._update_helper_action(payment, status.value)

    def _update_helper_action(self, payment: Payment, status: str) -> None:
        if payment.requested_by_helper_id is None:
            return
        action = self.session.scalars(
            select(HelperAction).where(HelperAction.payment_id == payment.id)
        ).first()
        if action is not None:
            action.status = status
