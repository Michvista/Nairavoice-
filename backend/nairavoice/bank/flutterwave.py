"""Flutterwave as the money rails behind NairaVoice wallets.

Flutterwave is a payment provider, not a bank, so it does not hold a balance
for each NairaVoice user. Each user has a wallet in our double entry ledger
(the same ledger SandboxBank keeps), and Flutterwave moves the real money:

* Paying another NairaVoice wallet is a ledger transfer, instant and free.
* Paying an outside bank account: the name is resolved with Flutterwave
  (POST /v3/accounts/resolve), the wallet is debited into a payout clearing
  account when the user confirms with their PIN, and Flutterwave is asked to
  send the transfer (POST /v3/transfers) under the same reference. If
  Flutterwave refuses, or later reports the transfer FAILED, the money goes
  back to the wallet automatically.
* Adding money: each user gets a Flutterwave virtual account number
  (POST /v3/virtual-account-numbers). A payment into it arrives as a
  charge.completed webhook; it is checked with GET /v3/transactions/{id}/verify
  and credited once.

Request and response fields follow Flutterwave's published v3 OpenAPI spec.
In test mode no real money moves: transfers stay PENDING unless the reference
ends in _PMCK (success) or _PMCK_ST_F (failure), so test payouts are sent
with the success suffix and settle after a minute (DU_1).
"""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from nairavoice.bank.base import (
    AccountRef,
    Bank,
    BankTransaction,
    NameEnquiry,
    PendingTransfer,
    PostedTransfer,
    TransferInstruction,
)
from nairavoice.bank.flutterwave_models import FlutterwaveDeposit, FlutterwavePayout, FundingAccount
from nairavoice.bank.sandbox import FEE_ACCOUNT, SandboxBank
from nairavoice.errors import AccountNotFound, ProviderUnavailable
from nairavoice.models import User

log = logging.getLogger("nairavoice.bank.flutterwave")

WALLET_BANK = Bank(code="NVW", name="NairaVoice Wallet")
PAYOUT_CLEARING = AccountRef("000", "0000000002")
SETTLEMENT = AccountRef("000", "0000000003")
_BANK_CACHE_SECONDS = 24 * 3600


class FlutterwaveClient:
    """Thin client for the v3 endpoints NairaVoice uses. Shared across requests."""

    def __init__(
        self,
        secret_key: str | None,
        base_url: str = "https://api.flutterwave.com",
        client: httpx.Client | None = None,
    ) -> None:
        self._key = secret_key
        self._http = client or httpx.Client(
            base_url=base_url, timeout=httpx.Timeout(20.0, connect=5.0)
        )
        self._banks: tuple[float, list[Bank]] | None = None

    @property
    def test_mode(self) -> bool:
        return bool(self._key) and "_TEST" in (self._key or "")

    def _call(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        if not self._key:
            raise ProviderUnavailable("Flutterwave key is not configured")
        try:
            response = self._http.request(
                method, path, headers={"Authorization": f"Bearer {self._key}"}, **kwargs
            )
        except httpx.HTTPError as error:
            raise ProviderUnavailable("Flutterwave could not be reached") from error
        try:
            body = response.json()
        except ValueError:
            body = {}
        if response.is_success and body.get("status") == "success":
            return body.get("data") or {}
        log.warning(
            "flutterwave %s %s failed: %s %s",
            method,
            path,
            response.status_code,
            body.get("message"),
        )
        if response.status_code == 400 and path == "/v3/accounts/resolve":
            raise AccountNotFound()
        raise ProviderUnavailable(f"Flutterwave error: {body.get('message', response.status_code)}")

    def banks(self) -> list[Bank]:
        if self._banks and time.monotonic() - self._banks[0] < _BANK_CACHE_SECONDS:
            return self._banks[1]
        data = self._call("GET", "/v3/banks/NG")
        banks = sorted((Bank(str(b["code"]), b["name"]) for b in data), key=lambda b: b.name)
        self._banks = (time.monotonic(), banks)
        return banks

    def resolve(self, account_number: str, bank_code: str) -> str:
        data = self._call(
            "POST",
            "/v3/accounts/resolve",
            json={"account_number": account_number, "account_bank": bank_code},
        )
        return str(data["account_name"])

    def transfer(
        self,
        *,
        account_number: str,
        bank_code: str,
        amount_naira: float,
        narration: str,
        reference: str,
    ) -> dict[str, Any]:
        return self._call(
            "POST",
            "/v3/transfers",
            json={
                "account_bank": bank_code,
                "account_number": account_number,
                "amount": amount_naira,
                "narration": narration[:100],
                "currency": "NGN",
                "reference": reference,
                "debit_currency": "NGN",
            },
        )

    def get_transfer(self, transfer_id: int) -> dict[str, Any]:
        return self._call("GET", f"/v3/transfers/{transfer_id}")

    def verify_transaction(self, transaction_id: int) -> dict[str, Any]:
        return self._call("GET", f"/v3/transactions/{transaction_id}/verify")

    def virtual_account(
        self, *, email: str, tx_ref: str, phone: str, name: str, bvn: str | None
    ) -> dict[str, Any]:
        first, _, last = name.partition(" ")
        body: dict[str, Any] = {
            "email": email,
            "tx_ref": tx_ref,
            "phonenumber": phone,
            "firstname": first or "NairaVoice",
            "lastname": last or "Customer",
            "narration": f"NairaVoice {name}"[:50],
            "is_permanent": True,
        }
        if bvn:
            body["bvn"] = bvn
        return self._call("POST", "/v3/virtual-account-numbers", json=body)


class FlutterwaveBank:
    """``BankAdapter`` for NairaVoice wallets with Flutterwave payouts and top ups."""

    def __init__(
        self,
        session: Session,
        client: FlutterwaveClient,
        *,
        opening_balance_kobo: int,
        bvn: str | None,
    ) -> None:
        self._session = session
        self._client = client
        self._bvn = bvn
        self._ledger = SandboxBank(
            session,
            new_account_bank=WALLET_BANK.code,
            new_account_name="NAIRAVOICE WALLET",
            opening_balance_kobo=opening_balance_kobo,
        )
        self._ledger.ensure_bank(WALLET_BANK)
        self._ledger.ensure_internal(PAYOUT_CLEARING, "FLUTTERWAVE PAYOUTS")
        self._ledger.ensure_internal(SETTLEMENT, "FLUTTERWAVE SETTLEMENT")

    # Lookups

    def list_banks(self) -> list[Bank]:
        try:
            outside = self._client.banks()
        except ProviderUnavailable:
            outside = []
        return [WALLET_BANK, *outside]

    def resolve_customer_account(self, phone: str) -> AccountRef | None:
        return self._ledger.resolve_customer_account(phone)

    def airtime_biller(self, network: str) -> AccountRef:
        # Airtime stays inside the ledger for now; Flutterwave bill payments
        # are the next step (docs/payments.md).
        return self._ledger.airtime_biller(network)

    def get_balance(self, account: AccountRef) -> int:
        return self._ledger.get_balance(account)

    def list_transactions(self, account: AccountRef, limit: int) -> list[BankTransaction]:
        return self._ledger.list_transactions(account, limit)

    def name_enquiry(self, account: AccountRef) -> NameEnquiry:
        if self._ledger.has_account(account):
            return self._ledger.name_enquiry(account)
        name = self._client.resolve(account.account_number, account.bank_code)
        bank = next(
            (b.name for b in self.list_banks() if b.code == account.bank_code), account.bank_code
        )
        return NameEnquiry(account, name.upper(), bank)

    # Transfers

    def create_transfer(self, instruction: TransferInstruction) -> PendingTransfer:
        if self._ledger.has_account(instruction.destination):
            return self._ledger.create_transfer(instruction)
        # Outside bank: stage a ledger transfer into payout clearing and
        # remember where it is really going.
        enquiry = self.name_enquiry(instruction.destination)
        staged = self._ledger.create_transfer(
            TransferInstruction(
                source=instruction.source,
                destination=PAYOUT_CLEARING,
                amount_kobo=instruction.amount_kobo,
                fee_kobo=instruction.fee_kobo,
                narration=instruction.narration,
                client_reference=instruction.client_reference,
            )
        )
        if self._session.get(FlutterwavePayout, staged.reference) is None:
            suffix = "_PMCKDU_1" if self._client.test_mode else ""
            self._session.add(
                FlutterwavePayout(
                    reference=staged.reference,
                    flutterwave_reference=f"{staged.reference}{suffix}",
                    account_number=instruction.destination.account_number,
                    bank_code=instruction.destination.bank_code,
                    account_name=enquiry.account_name,
                    amount_kobo=instruction.amount_kobo,
                )
            )
            self._session.flush()
        return staged

    def confirm_transfer(self, reference: str) -> PostedTransfer:
        posted = self._ledger.confirm_transfer(reference)
        payout = self._session.get(FlutterwavePayout, reference)
        if payout is None or payout.status != "staged":
            return posted  # wallet to wallet, or already sent (idempotent retry)
        try:
            result = self._client.transfer(
                account_number=payout.account_number,
                bank_code=payout.bank_code,
                amount_naira=payout.amount_kobo / 100,
                narration="NairaVoice transfer",
                reference=payout.flutterwave_reference,
            )
        except ProviderUnavailable as error:
            # Nothing left the wallet for real: put the money back and say so.
            self._reverse(payout, str(error))
            raise
        payout.flutterwave_id = result.get("id")
        payout.status = "sent"
        payout.message = result.get("complete_message") or result.get("status")
        return posted

    def cancel_transfer(self, reference: str) -> None:
        self._ledger.cancel_transfer(reference)

    # Webhooks

    def transfer_completed(self, data: dict[str, Any]) -> str:
        """Apply a transfer.completed event. Returns what happened, for logs."""
        reference = str(data.get("reference", ""))
        payout = self._session.scalars(
            select(FlutterwavePayout).where(FlutterwavePayout.flutterwave_reference == reference)
        ).first()
        if payout is None:
            return "unknown transfer"
        # Never trust the webhook body for the outcome; ask Flutterwave.
        transfer_id = int(data.get("id") or payout.flutterwave_id or 0)
        status = (
            str(self._client.get_transfer(transfer_id).get("status", "")).upper()
            if transfer_id
            else ""
        )
        if status == "SUCCESSFUL" and payout.status == "sent":
            payout.status = "successful"
            return "successful"
        if status == "FAILED" and payout.status == "sent":
            self._reverse(payout, str(data.get("complete_message") or "failed"))
            return "reversed"
        return f"no change ({payout.status}, {status or 'unknown'})"

    def charge_completed(self, data: dict[str, Any]) -> str:
        """Credit a verified payment into a user's virtual account, once."""
        transaction_id = int(data.get("id") or 0)
        if not transaction_id:
            return "no id"
        if self._session.get(FlutterwaveDeposit, transaction_id) is not None:
            return "already credited"
        verified = self._client.verify_transaction(transaction_id)
        if verified.get("status") != "successful" or verified.get("currency") != "NGN":
            return "not successful"
        funding = self._session.scalars(
            select(FundingAccount).where(FundingAccount.tx_ref == verified.get("tx_ref"))
        ).first()
        if funding is None:
            return "unknown tx_ref"
        user = self._session.get(User, funding.user_id)
        assert user is not None
        amount_kobo = round(float(verified.get("amount_settled") or verified["amount"]) * 100)
        self._session.add(
            FlutterwaveDeposit(
                flutterwave_id=transaction_id,
                user_id=user.id,
                amount_kobo=amount_kobo,
                tx_ref=str(verified.get("tx_ref")),
            )
        )
        self._ledger.move(
            SETTLEMENT,
            AccountRef(user.bank_code, user.account_number),
            amount_kobo,
            reference=f"FLWDEP{transaction_id}",
            narration="Money added",
            source_label="Money added by bank transfer",
        )
        return "credited"

    # Top up details

    def funding_account(self, user: User) -> dict[str, str] | None:
        """The user's virtual account number, created with Flutterwave on first use."""
        existing = self._session.get(FundingAccount, user.id)
        if existing is None:
            tx_ref = f"nvw-{user.id}"
            try:
                data = self._client.virtual_account(
                    email=f"{user.phone}@wallet.nairavoice.app",
                    tx_ref=tx_ref,
                    phone=user.phone,
                    name=self.name_enquiry(
                        AccountRef(user.bank_code, user.account_number)
                    ).account_name.title(),
                    bvn=self._bvn,
                )
            except ProviderUnavailable:
                return None
            existing = FundingAccount(
                user_id=user.id,
                tx_ref=tx_ref,
                account_number=str(data["account_number"]),
                bank_name=str(data.get("bank_name") or "Flutterwave"),
                order_ref=data.get("order_ref"),
            )
            self._session.add(existing)
            self._session.flush()
        note = "Test mode: no real money moves." if self._client.test_mode else None
        return {
            "account_number": existing.account_number,
            "bank_name": existing.bank_name,
            "account_name": None,
            "note": note,
        }

    def _reverse(self, payout: FlutterwavePayout, message: str) -> None:
        """Give the user back the amount and our fee for a transfer that did not go through."""
        source, _, amount, fee = self._ledger.transfer_parties(payout.reference)
        self._ledger.move(
            PAYOUT_CLEARING,
            source,
            amount,
            reference=f"{payout.reference}R",
            narration="Transfer returned",
            source_label=f"Returned: {payout.account_name}",
        )
        if fee:
            self._ledger.move(
                FEE_ACCOUNT,
                source,
                fee,
                reference=f"{payout.reference}RF",
                narration="Fee returned",
                source_label="Transfer fee returned",
            )
        payout.status = "reversed"
        payout.message = message[:255]
