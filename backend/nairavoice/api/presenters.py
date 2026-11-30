"""Turn domain objects into response bodies and spoken text.

Read back rules from the build doc: the name exactly as the bank has it, the
amount in words, the fee, and for a first transfer to a new account the full
account number in pairs.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from nairavoice.api.schemas import (
    BeneficiaryOut,
    HelperOut,
    PaymentOut,
    SpeechOut,
    TransactionOut,
    UserOut,
)
from nairavoice.bank import BankTransaction, Direction, NameEnquiry
from nairavoice.models import Beneficiary, Helper, Payment, PaymentKind, PaymentStatus, User
from nairavoice.numbers import kobo_to_words
from nairavoice.prompts import say

LAGOS = ZoneInfo("Africa/Lagos")


def money(kobo: int) -> str:
    return kobo_to_words(kobo)


def in_pairs(account_number: str) -> str:
    return " ".join(account_number[i : i + 2] for i in range(0, len(account_number), 2))


def spoken_time(when: datetime, now: datetime) -> str:
    local, today = when.astimezone(LAGOS), now.astimezone(LAGOS)
    clock = local.strftime("%I:%M %p").lstrip("0").lower()
    if local.date() == today.date():
        return f"today {clock}"
    return f"{local.day} {local.strftime('%B')}, {clock}"


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        phone=user.phone,
        bank_code=user.bank_code,
        account_number=user.account_number,
        language=user.language,
        speak_amounts_without_earphones=user.speak_amounts_without_earphones,
        pin_set=user.pin_hash is not None,
        second_confirm_limit_kobo=user.second_confirm_limit_kobo,
        daily_limit_kobo=user.daily_limit_kobo,
    )


def beneficiary_out(row: Beneficiary, bank_name: str) -> BeneficiaryOut:
    return BeneficiaryOut(
        id=row.id,
        nickname=row.nickname,
        account_number=row.account_number,
        bank_code=row.bank_code,
        bank_name=bank_name,
        account_name=row.account_name,
    )


def payment_speech(lang: str, payment: Payment, bank_name: str, helper_name: str | None = None):
    amount = money(payment.amount_kobo)
    if payment.status == PaymentStatus.COMPLETED:
        balance = money(payment.balance_after_kobo or 0)
        if payment.kind == PaymentKind.AIRTIME:
            return say(lang, "airtime_done", amount=amount, balance=balance)
        return say(
            lang,
            "transfer_done",
            amount=amount,
            account_name=payment.destination_name,
            balance=balance,
        )
    if payment.status in (PaymentStatus.CANCELLED, PaymentStatus.FAILED):
        return say(lang, "cancelled")
    if payment.status == PaymentStatus.EXPIRED:
        return say(lang, "expired")
    if payment.kind == PaymentKind.AIRTIME:
        return say(
            lang,
            "airtime_readback",
            amount=amount,
            network=(payment.network or "").upper(),
            phone=in_pairs(payment.phone or ""),
        )
    if helper_name is not None:
        return say(
            lang,
            "helper_request",
            helper=helper_name,
            amount=amount,
            account_name=payment.destination_name,
        )
    if payment.is_new_recipient:
        return say(
            lang,
            "transfer_readback_new",
            account_number_pairs=in_pairs(payment.destination_account_number),
            account_name=payment.destination_name,
            bank_name=bank_name,
            amount=amount,
            fee=money(payment.fee_kobo),
        )
    return say(
        lang,
        "transfer_readback",
        amount=amount,
        account_name=payment.destination_name,
        bank_name=bank_name,
        fee=money(payment.fee_kobo),
    )


def payment_out(
    lang: str,
    payment: Payment,
    user: User,
    bank_name: str,
    helper_name: str | None = None,
) -> PaymentOut:
    second = None
    if payment.status == PaymentStatus.PENDING and payment.requires_second_confirm:
        second = SpeechOut.of(
            say(lang, "second_confirm", limit=money(user.second_confirm_limit_kobo))
        )
    return PaymentOut(
        id=payment.id,
        kind=payment.kind,
        status=payment.status,
        amount_kobo=payment.amount_kobo,
        fee_kobo=payment.fee_kobo,
        destination_name=payment.destination_name,
        destination_bank_code=payment.destination_bank_code,
        destination_bank_name=bank_name,
        destination_account_number=payment.destination_account_number,
        is_new_recipient=payment.is_new_recipient,
        requires_second_confirm=payment.requires_second_confirm,
        requested_by_helper=payment.requested_by_helper_id is not None,
        balance_after_kobo=payment.balance_after_kobo,
        expires_at=payment.expires_at,
        speech=SpeechOut.of(payment_speech(lang, payment, bank_name, helper_name)),
        second_confirm_speech=second,
    )


def transaction_out(lang: str, tx: BankTransaction, now: datetime) -> TransactionOut:
    key = "transaction_credit" if tx.direction == Direction.CREDIT else "transaction_debit"
    speech = say(
        lang,
        key,
        amount=money(tx.amount_kobo),
        counterparty=tx.counterparty.title(),
        when=spoken_time(tx.posted_at, now),
    )
    return TransactionOut(
        reference=tx.reference,
        direction=tx.direction,
        amount_kobo=tx.amount_kobo,
        counterparty=tx.counterparty,
        balance_after_kobo=tx.balance_after_kobo,
        posted_at=tx.posted_at,
        speech=SpeechOut.of(speech),
    )


def helper_out(helper: Helper, speech=None) -> HelperOut:
    return HelperOut(
        id=helper.id,
        name=helper.name,
        phone=helper.phone,
        daily_limit_kobo=helper.daily_limit_kobo,
        scopes=list(helper.scopes),
        created_at=helper.created_at,
        revoked_at=helper.revoked_at,
        speech=SpeechOut.of(speech) if speech else None,
    )


def enquiry_bank_name(enquiry: NameEnquiry) -> str:
    return enquiry.bank_name
