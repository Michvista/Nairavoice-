"""The bank adapter port.

NairaVoice never talks to a bank directly. Every bank, switch or open banking
API is wrapped in one class that implements ``BankAdapter``. The payment
service holds the user facing rules (PIN, limits, read back) and calls only
these methods, so swapping the sandbox for a real bank touches one class and
one setting.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol


@dataclass(frozen=True)
class AccountRef:
    bank_code: str
    account_number: str


@dataclass(frozen=True)
class Bank:
    code: str
    name: str


@dataclass(frozen=True)
class NameEnquiry:
    account: AccountRef
    account_name: str
    bank_name: str


class Direction(StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


@dataclass(frozen=True)
class BankTransaction:
    reference: str
    direction: Direction
    amount_kobo: int
    counterparty: str
    narration: str
    balance_after_kobo: int
    posted_at: datetime


@dataclass(frozen=True)
class TransferInstruction:
    source: AccountRef
    destination: AccountRef
    amount_kobo: int
    fee_kobo: int
    narration: str
    # Our payment id. Adapters must treat it as an idempotency key.
    client_reference: str


@dataclass(frozen=True)
class PendingTransfer:
    reference: str


@dataclass(frozen=True)
class PostedTransfer:
    reference: str
    balance_after_kobo: int
    posted_at: datetime


class BankAdapter(Protocol):
    def list_banks(self) -> list[Bank]: ...

    def resolve_customer_account(self, phone: str) -> AccountRef | None:
        """Find the account a verified phone number may operate."""
        ...

    def airtime_biller(self, network: str) -> AccountRef:
        """The account that receives airtime purchases for ``network``."""
        ...

    def get_balance(self, account: AccountRef) -> int: ...

    def list_transactions(self, account: AccountRef, limit: int) -> list[BankTransaction]: ...

    def name_enquiry(self, account: AccountRef) -> NameEnquiry:
        """Raise ``AccountNotFound`` when the account does not exist."""
        ...

    def create_transfer(self, instruction: TransferInstruction) -> PendingTransfer:
        """Validate and stage a transfer. No money moves yet."""
        ...

    def confirm_transfer(self, reference: str) -> PostedTransfer:
        """Post a staged transfer. Calling it twice returns the same result."""
        ...

    def cancel_transfer(self, reference: str) -> None: ...
