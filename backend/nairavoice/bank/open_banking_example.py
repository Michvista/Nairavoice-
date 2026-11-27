"""Example adapter for a real bank or open banking API. Not wired up.

This file shows a bank engineer exactly where their integration plugs in.
Each method lists the call it maps to under the Nigerian open banking
framework and NIP style switches. Nothing here runs in the hackathon build.
"""

from __future__ import annotations

from nairavoice.bank.base import (
    AccountRef,
    Bank,
    BankTransaction,
    NameEnquiry,
    PendingTransfer,
    PostedTransfer,
    TransferInstruction,
)


class ExampleOpenBankingAdapter:
    """Implements ``BankAdapter`` against a partner bank's API.

    Configuration (base URL, client id, signing key) comes from environment
    variables read in ``__init__``. Secrets are never logged.
    """

    def __init__(self, base_url: str, client_id: str, signing_key: str) -> None:
        self.base_url = base_url
        self.client_id = client_id
        self._signing_key = signing_key

    def list_banks(self) -> list[Bank]:
        """GET the switch's institution list and cache it for a day."""
        raise NotImplementedError

    def resolve_customer_account(self, phone: str) -> AccountRef | None:
        """Start the bank's consent flow (customer approves in their bank app or by
        USSD) and return the consented account once approved. NairaVoice
        never holds bank login credentials."""
        raise NotImplementedError

    def airtime_biller(self, network: str) -> AccountRef:
        """Map a network to the bank's bill payment product code."""
        raise NotImplementedError

    def get_balance(self, account: AccountRef) -> int:
        """GET account balance with the consent token. Convert naira to kobo."""
        raise NotImplementedError

    def list_transactions(self, account: AccountRef, limit: int) -> list[BankTransaction]:
        """GET account transactions, newest first."""
        raise NotImplementedError

    def name_enquiry(self, account: AccountRef) -> NameEnquiry:
        """NIP name enquiry. Map 'account not found' responses to AccountNotFound."""
        raise NotImplementedError

    def create_transfer(self, instruction: TransferInstruction) -> PendingTransfer:
        """Initiate a payment with client_reference as the idempotency key.
        The bank returns its own reference; no money moves until confirm."""
        raise NotImplementedError

    def confirm_transfer(self, reference: str) -> PostedTransfer:
        """Authorise the staged payment. On a timeout, query status by
        reference before retrying, never send a second payment."""
        raise NotImplementedError

    def cancel_transfer(self, reference: str) -> None:
        """Void a staged payment that was never authorised."""
        raise NotImplementedError
