from typing import Annotated

from fastapi import APIRouter, Query, Request
from sqlalchemy import select

from nairavoice.api.deps import BankDep, PaymentsDep, SessionDep, SettingsDep, UserDep
from nairavoice.api.presenters import beneficiary_out, money, payment_out, transaction_out
from nairavoice.api.schemas import (
    AccountOut,
    AirtimeCreate,
    BalanceOut,
    BankOut,
    BeneficiaryCreate,
    BeneficiaryOut,
    ConfirmRequest,
    EnquiryOut,
    EnquiryRequest,
    FundingOut,
    PaymentOut,
    SpeechOut,
    TransactionsOut,
    TransferCreate,
)
from nairavoice.bank import AccountRef, BankAdapter
from nairavoice.db import utcnow
from nairavoice.demo import guard
from nairavoice.errors import NotFound
from nairavoice.models import Beneficiary, Helper, Payment, User
from nairavoice.prompts import say

router = APIRouter(tags=["money"])


def _lang(request: Request, user: User) -> str:
    return getattr(request.state, "language", user.language)


def _own(user: User) -> AccountRef:
    return AccountRef(user.bank_code, user.account_number)


def _bank_names(bank: BankAdapter) -> dict[str, str]:
    return {b.code: b.name for b in bank.list_banks()}


def _helper_name(session, payment: Payment) -> str | None:
    if payment.requested_by_helper_id is None:
        return None
    helper = session.get(Helper, payment.requested_by_helper_id)
    return helper.name if helper else None


@router.get("/v1/banks", response_model=list[BankOut])
def banks(bank: BankDep, user: UserDep) -> list[BankOut]:
    return [BankOut(code=b.code, name=b.name) for b in bank.list_banks()]


@router.get("/v1/accounts/me", response_model=AccountOut)
def account(bank: BankDep, settings: SettingsDep, user: UserDep) -> AccountOut:
    """Everything the Account screen shows, in one round trip."""
    ref = _own(user)
    enquiry = bank.name_enquiry(ref)
    funding = getattr(bank, "funding_account", None)
    details = funding(user) if funding else None
    return AccountOut(
        account_name=enquiry.account_name,
        account_number=ref.account_number,
        bank_code=ref.bank_code,
        bank_name=enquiry.bank_name,
        balance_kobo=bank.get_balance(ref),
        provider=settings.bank_adapter.value,
        funding=FundingOut(**details) if details else None,
    )


@router.get("/v1/accounts/me/balance", response_model=BalanceOut)
def balance(request: Request, bank: BankDep, user: UserDep) -> BalanceOut:
    """The app checks for earphones before speaking this (build doc 3.3)."""
    kobo = bank.get_balance(_own(user))
    return BalanceOut(
        balance_kobo=kobo,
        speech=SpeechOut.of(say(_lang(request, user), "balance", balance=money(kobo))),
    )


@router.get("/v1/accounts/me/transactions", response_model=TransactionsOut)
def transactions(
    request: Request,
    bank: BankDep,
    user: UserDep,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> TransactionsOut:
    lang = _lang(request, user)
    now = utcnow()
    items = [transaction_out(lang, tx, now) for tx in bank.list_transactions(_own(user), limit)]
    intro = (
        say(lang, "transactions_intro", count=len(items)) if items else say(lang, "no_transactions")
    )
    return TransactionsOut(items=items, speech=SpeechOut.of(intro))


@router.get("/v1/beneficiaries", response_model=list[BeneficiaryOut])
def list_beneficiaries(session: SessionDep, bank: BankDep, user: UserDep) -> list[BeneficiaryOut]:
    names = _bank_names(bank)
    rows = session.scalars(
        select(Beneficiary).where(Beneficiary.user_id == user.id).order_by(Beneficiary.nickname)
    )
    return [beneficiary_out(r, names.get(r.bank_code, r.bank_code)) for r in rows]


@router.post("/v1/beneficiaries", response_model=BeneficiaryOut, status_code=201)
def save_beneficiary(
    body: BeneficiaryCreate, session: SessionDep, bank: BankDep, user: UserDep
) -> BeneficiaryOut:
    """Answer to "Save as Bisi?" after a transfer to a new account."""
    ref = AccountRef(body.bank_code, body.account_number)
    enquiry = bank.name_enquiry(ref)
    row = session.scalars(
        select(Beneficiary).where(
            Beneficiary.user_id == user.id,
            Beneficiary.bank_code == ref.bank_code,
            Beneficiary.account_number == ref.account_number,
        )
    ).one_or_none()
    if row is None:
        row = Beneficiary(
            user_id=user.id,
            account_number=ref.account_number,
            bank_code=ref.bank_code,
            nickname=body.nickname.strip(),
            account_name=enquiry.account_name,
        )
        session.add(row)
    else:
        row.nickname = body.nickname.strip()
    session.flush()
    return beneficiary_out(row, enquiry.bank_name)


@router.delete("/v1/beneficiaries/{beneficiary_id}", status_code=204)
def delete_beneficiary(beneficiary_id: str, session: SessionDep, user: UserDep) -> None:
    row = session.get(Beneficiary, beneficiary_id)
    if row is None or row.user_id != user.id:
        raise NotFound()
    guard(user)
    session.delete(row)


@router.post("/v1/transfers/enquiry", response_model=EnquiryOut)
def name_enquiry(body: EnquiryRequest, bank: BankDep, user: UserDep) -> EnquiryOut:
    """Name enquiry: the account name exactly as the bank holds it."""
    result = bank.name_enquiry(AccountRef(body.bank_code, body.account_number))
    return EnquiryOut(
        account_number=body.account_number,
        bank_code=body.bank_code,
        account_name=result.account_name,
        bank_name=result.bank_name,
    )


@router.post("/v1/transfers", response_model=PaymentOut, status_code=201)
def create_transfer(
    request: Request, body: TransferCreate, payments: PaymentsDep, user: UserDep
) -> PaymentOut:
    """Stage a transfer and return the read back. No money moves until confirm."""
    pending = payments.create_transfer(
        user, AccountRef(body.bank_code, body.account_number), body.amount_kobo
    )
    return payment_out(_lang(request, user), pending.payment, user, pending.enquiry.bank_name)


@router.post("/v1/airtime", response_model=PaymentOut, status_code=201)
def create_airtime(
    request: Request, body: AirtimeCreate, payments: PaymentsDep, user: UserDep
) -> PaymentOut:
    pending = payments.create_airtime(user, body.amount_kobo, body.network, body.phone)
    return payment_out(_lang(request, user), pending.payment, user, pending.enquiry.bank_name)


@router.get("/v1/transfers/pending", response_model=list[PaymentOut])
def pending(
    request: Request, session: SessionDep, bank: BankDep, payments: PaymentsDep, user: UserDep
) -> list[PaymentOut]:
    """Pending payments, including requests from a helper waiting for the PIN."""
    names = _bank_names(bank)
    lang = _lang(request, user)
    return [
        payment_out(
            lang,
            p,
            user,
            names.get(p.destination_bank_code, p.destination_bank_code),
            _helper_name(session, p),
        )
        for p in payments.pending(user)
    ]


@router.post("/v1/transfers/{payment_id}/confirm", response_model=PaymentOut)
def confirm(
    request: Request,
    payment_id: str,
    body: ConfirmRequest,
    bank: BankDep,
    payments: PaymentsDep,
    user: UserDep,
) -> PaymentOut:
    """Check the PIN and post. Idempotent: confirming twice moves money once."""
    payment = payments.confirm(
        user, payment_id, body.pin, second_confirmation=body.second_confirmation
    )
    names = _bank_names(bank)
    return payment_out(
        _lang(request, user),
        payment,
        user,
        names.get(payment.destination_bank_code, payment.destination_bank_code),
    )


@router.post("/v1/transfers/{payment_id}/cancel", response_model=PaymentOut)
def cancel(
    request: Request, payment_id: str, bank: BankDep, payments: PaymentsDep, user: UserDep
) -> PaymentOut:
    payment = payments.cancel(user, payment_id)
    names = _bank_names(bank)
    return payment_out(
        _lang(request, user),
        payment,
        user,
        names.get(payment.destination_bank_code, payment.destination_bank_code),
    )
