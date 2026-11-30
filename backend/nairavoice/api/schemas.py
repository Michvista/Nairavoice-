"""Request and response bodies. Money is always whole kobo (``*_kobo``)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from nairavoice.models import HelperScope
from nairavoice.prompts import Speech

Language = Literal["en", "pcm", "yo", "ha", "ig"]
AccountNumber = Field(pattern=r"^\d{10}$")
Kobo = Field(gt=0, le=10_000_000_00)


class SpeechOut(BaseModel):
    key: str
    text: str
    language: str
    fallback: bool
    # True when the text is an unreviewed machine draft (NV_USE_DRAFT_PROMPTS).
    draft: bool = False

    @classmethod
    def of(cls, speech: Speech) -> SpeechOut:
        return cls(
            key=speech.key,
            text=speech.text,
            language=speech.language,
            fallback=speech.fallback,
            draft=speech.draft,
        )


class ErrorOut(BaseModel):
    code: str
    speech: SpeechOut


# Auth and user


class OtpRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=20)


class OtpOut(BaseModel):
    phone: str
    expires_in_seconds: int
    sandbox_otp: str | None = None


class VerifyRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=20)
    code: str = Field(pattern=r"^\d{6}$")


class UserOut(BaseModel):
    id: str
    phone: str
    bank_code: str
    account_number: str
    language: str
    speak_amounts_without_earphones: bool
    pin_set: bool
    second_confirm_limit_kobo: int
    daily_limit_kobo: int


class SignedInOut(BaseModel):
    token: str
    is_new_user: bool
    user: UserOut


class UserUpdate(BaseModel):
    language: Language | None = None
    speak_amounts_without_earphones: bool | None = None


class PinUpdate(BaseModel):
    pin: str = Field(pattern=r"^\d{4}$")
    current_pin: str | None = Field(default=None, pattern=r"^\d{4}$")


# Speech and intent


class TranscriptOut(BaseModel):
    text: str
    language: str
    confidence: float
    provider: str


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    language: Language = "en"
    voice: str | None = None


class IntentRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    language: Language | None = None


class SlotsOut(BaseModel):
    amount_kobo: int | None
    amount_candidates_kobo: list[int]
    recipient: str | None
    account_number: str | None
    bank_code: str | None
    network: str | None
    phone: str | None
    count: int | None


class BeneficiaryOut(BaseModel):
    id: str
    nickname: str
    account_number: str
    bank_code: str
    bank_name: str
    account_name: str


class IntentOut(BaseModel):
    intent: str
    confidence: float
    slots: SlotsOut
    missing_slots: list[str]
    needs_pin: bool
    recipient_matches: list[BeneficiaryOut] = []
    speech: SpeechOut | None


class VoiceCommandOut(BaseModel):
    transcript: TranscriptOut
    result: IntentOut
    timings_ms: dict[str, float]


# Accounts


class BalanceOut(BaseModel):
    balance_kobo: int
    speech: SpeechOut


class TransactionOut(BaseModel):
    reference: str
    direction: str
    amount_kobo: int
    counterparty: str
    balance_after_kobo: int
    posted_at: datetime
    speech: SpeechOut


class TransactionsOut(BaseModel):
    items: list[TransactionOut]
    speech: SpeechOut


class FundingOut(BaseModel):
    """Where to send money to top up this account, when the provider gives one."""

    account_number: str
    bank_name: str
    account_name: str | None = None
    note: str | None = None


class AccountOut(BaseModel):
    account_name: str
    account_number: str
    bank_code: str
    bank_name: str
    balance_kobo: int
    provider: str
    funding: FundingOut | None = None


class BankOut(BaseModel):
    code: str
    name: str


class BeneficiaryCreate(BaseModel):
    nickname: str = Field(min_length=1, max_length=64)
    account_number: str = AccountNumber
    bank_code: str = Field(min_length=3, max_length=10)


# Payments


class EnquiryRequest(BaseModel):
    account_number: str = AccountNumber
    bank_code: str = Field(min_length=3, max_length=10)


class EnquiryOut(BaseModel):
    account_number: str
    bank_code: str
    account_name: str
    bank_name: str


class TransferCreate(BaseModel):
    account_number: str = AccountNumber
    bank_code: str = Field(min_length=3, max_length=10)
    amount_kobo: int = Kobo


class AirtimeCreate(BaseModel):
    amount_kobo: int = Field(ge=50_00, le=50_000_00)
    network: Literal["mtn", "airtel", "glo", "9mobile"]
    phone: str | None = None


class ConfirmRequest(BaseModel):
    pin: str = Field(pattern=r"^\d{4}$")
    second_confirmation: bool = False


class PaymentOut(BaseModel):
    id: str
    kind: str
    status: str
    amount_kobo: int
    fee_kobo: int
    destination_name: str
    destination_bank_code: str
    destination_bank_name: str
    destination_account_number: str
    is_new_recipient: bool
    requires_second_confirm: bool
    requested_by_helper: bool
    balance_after_kobo: int | None
    expires_at: datetime
    speech: SpeechOut
    second_confirm_speech: SpeechOut | None = None


# Messages


class MessageCheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    sender: str | None = Field(default=None, max_length=32)


class ScamReasonOut(BaseModel):
    code: str
    speech: SpeechOut


class MessageCheckOut(BaseModel):
    risk: str
    reasons: list[ScamReasonOut]
    speech: SpeechOut


# Helpers


class HelperCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    phone: str = Field(min_length=10, max_length=20)
    daily_limit_kobo: int = Kobo
    scopes: list[HelperScope] = Field(min_length=1)
    pin: str = Field(pattern=r"^\d{4}$")


class HelperOut(BaseModel):
    id: str
    name: str
    phone: str
    daily_limit_kobo: int
    scopes: list[str]
    created_at: datetime
    revoked_at: datetime | None
    speech: SpeechOut | None = None


class HelperActionOut(BaseModel):
    id: str
    action: str
    amount_kobo: int | None
    status: str
    created_at: datetime


class HelpingOut(BaseModel):
    helper_id: str
    user_phone_last4: str
    scopes: list[str]
    daily_limit_kobo: int


class HelperBalanceOut(BaseModel):
    balance_kobo: int


class PromptOut(BaseModel):
    text: str
    cacheable: bool


class PromptCatalogueOut(BaseModel):
    language: str
    prompts: dict[str, PromptOut]
