"""SandboxBank: a real double entry ledger in our own database.

It behaves like a bank switch from the outside (name enquiry, stage, post,
idempotent confirm) so the payment service cannot tell it apart from a real
adapter. It exists so judges and testers can use the whole product with no
real money and no bank partnership.
"""

from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from nairavoice.bank.base import (
    AccountRef,
    Bank,
    BankTransaction,
    Direction,
    NameEnquiry,
    PendingTransfer,
    PostedTransfer,
    TransferInstruction,
)
from nairavoice.bank.sandbox_models import (
    SandboxAccount,
    SandboxBankRow,
    SandboxLedgerEntry,
    SandboxTransfer,
)
from nairavoice.db import utcnow
from nairavoice.errors import AccountNotFound, DomainError, InsufficientFunds

INTERNAL_BANK = Bank(code="000", name="NairaVoice Sandbox")
FEE_ACCOUNT = AccountRef(INTERNAL_BANK.code, "0000000001")
AIRTIME_BILLERS: dict[str, AccountRef] = {
    "mtn": AccountRef(INTERNAL_BANK.code, "0000000101"),
    "airtel": AccountRef(INTERNAL_BANK.code, "0000000102"),
    "glo": AccountRef(INTERNAL_BANK.code, "0000000103"),
    "9mobile": AccountRef(INTERNAL_BANK.code, "0000000104"),
}
NEW_CUSTOMER_BANK = "058"
NEW_CUSTOMER_OPENING_BALANCE_KOBO = 50_000_00


class TransferCancelled(DomainError):
    status_code = 409
    code = "transfer_cancelled"
    prompt = "cancelled"


class SandboxBank:
    def __init__(
        self,
        session: Session,
        *,
        open_accounts_on_demand: bool = True,
        new_account_bank: str = NEW_CUSTOMER_BANK,
        new_account_name: str = "SANDBOX CUSTOMER",
        opening_balance_kobo: int = NEW_CUSTOMER_OPENING_BALANCE_KOBO,
    ) -> None:
        self._session = session
        self._open_on_demand = open_accounts_on_demand
        self._new_bank = new_account_bank
        self._new_name = new_account_name
        self._opening = opening_balance_kobo

    # Lookups

    def list_banks(self) -> list[Bank]:
        rows = self._session.scalars(
            select(SandboxBankRow).where(SandboxBankRow.code != INTERNAL_BANK.code)
        )
        return [Bank(r.code, r.name) for r in rows]

    def _bank_name(self, code: str) -> str:
        row = self._session.get(SandboxBankRow, code)
        return row.name if row else code

    def _account(self, ref: AccountRef, *, lock: bool = False) -> SandboxAccount:
        query = select(SandboxAccount).where(
            SandboxAccount.bank_code == ref.bank_code,
            SandboxAccount.account_number == ref.account_number,
        )
        if lock:
            query = query.with_for_update()
        account = self._session.scalars(query).one_or_none()
        if account is None:
            raise AccountNotFound(account=ref.account_number)
        return account

    def resolve_customer_account(self, phone: str) -> AccountRef | None:
        account = self._session.scalars(
            select(SandboxAccount)
            .where(SandboxAccount.owner_phone == phone, SandboxAccount.is_internal.is_(False))
            .order_by(SandboxAccount.id)
        ).first()
        if account is not None:
            return AccountRef(account.bank_code, account.account_number)
        if not self._open_on_demand:
            return None
        return self._open_account(phone)

    def _open_account(self, phone: str) -> AccountRef:
        while True:
            number = "9" + "".join(secrets.choice("0123456789") for _ in range(9))
            exists = self._session.scalars(
                select(SandboxAccount.id).where(
                    SandboxAccount.bank_code == self._new_bank,
                    SandboxAccount.account_number == number,
                )
            ).first()
            if exists is None:
                break
        self._session.add(
            SandboxAccount(
                bank_code=self._new_bank,
                account_number=number,
                account_name=f"{self._new_name} {phone[-4:]}",
                owner_phone=phone,
                balance_kobo=self._opening,
            )
        )
        self._session.flush()
        return AccountRef(self._new_bank, number)

    def has_account(self, ref: AccountRef) -> bool:
        return (
            self._session.scalars(
                select(SandboxAccount.id).where(
                    SandboxAccount.bank_code == ref.bank_code,
                    SandboxAccount.account_number == ref.account_number,
                    SandboxAccount.is_internal.is_(False),
                )
            ).first()
            is not None
        )

    def ensure_internal(self, ref: AccountRef, name: str) -> None:
        """Create an internal account (clearing, settlement) if it is missing."""
        if self._session.scalars(
            select(SandboxAccount.id).where(
                SandboxAccount.bank_code == ref.bank_code,
                SandboxAccount.account_number == ref.account_number,
            )
        ).first():
            return
        if self._session.get(SandboxBankRow, ref.bank_code) is None:
            self._session.add(SandboxBankRow(code=ref.bank_code, name=INTERNAL_BANK.name))
        self._session.add(
            SandboxAccount(
                bank_code=ref.bank_code,
                account_number=ref.account_number,
                account_name=name,
                is_internal=True,
            )
        )
        self._session.flush()

    def ensure_bank(self, bank: Bank) -> None:
        if self._session.get(SandboxBankRow, bank.code) is None:
            self._session.add(SandboxBankRow(code=bank.code, name=bank.name))
            self._session.flush()

    def move(
        self,
        source: AccountRef,
        destination: AccountRef,
        amount_kobo: int,
        *,
        reference: str,
        narration: str,
        source_label: str | None = None,
        destination_label: str | None = None,
    ) -> int:
        """Post one balanced pair of entries straight away. Returns the destination balance.

        Used for deposits (settlement to wallet) and reversals of failed
        payouts (clearing to wallet). Locks in a fixed order like transfers do.
        """
        if amount_kobo <= 0:
            raise ValueError("amount must be positive")
        src, dst = self._account(source), self._account(destination)
        locked = {
            a.id: a
            for a in self._session.scalars(
                select(SandboxAccount)
                .where(SandboxAccount.id.in_(sorted({src.id, dst.id})))
                .order_by(SandboxAccount.id)
                .with_for_update()
            )
        }
        src, dst = locked[src.id], locked[dst.id]
        if not src.is_internal and src.balance_kobo < amount_kobo:
            raise InsufficientFunds(balance_kobo=src.balance_kobo)
        now = utcnow()
        src.balance_kobo -= amount_kobo
        self._entry(
            src, reference, -amount_kobo, destination_label or dst.account_name, narration, now
        )
        dst.balance_kobo += amount_kobo
        self._entry(dst, reference, amount_kobo, source_label or src.account_name, narration, now)
        self._session.flush()
        return dst.balance_kobo

    def transfer_parties(self, reference: str) -> tuple[AccountRef, AccountRef, int, int]:
        """Source, destination, amount and fee of a staged or posted transfer."""
        transfer = self._session.get(SandboxTransfer, reference)
        if transfer is None:
            raise AccountNotFound(account=reference)
        source = self._session.get(SandboxAccount, transfer.source_account_id)
        destination = self._session.get(SandboxAccount, transfer.destination_account_id)
        assert source is not None and destination is not None
        return (
            AccountRef(source.bank_code, source.account_number),
            AccountRef(destination.bank_code, destination.account_number),
            transfer.amount_kobo,
            transfer.fee_kobo,
        )

    def airtime_biller(self, network: str) -> AccountRef:
        try:
            return AIRTIME_BILLERS[network]
        except KeyError as exc:
            raise AccountNotFound(account=network) from exc

    def get_balance(self, account: AccountRef) -> int:
        return self._account(account).balance_kobo

    def list_transactions(self, account: AccountRef, limit: int) -> list[BankTransaction]:
        row = self._account(account)
        entries = self._session.scalars(
            select(SandboxLedgerEntry)
            .where(SandboxLedgerEntry.account_id == row.id)
            .order_by(SandboxLedgerEntry.id.desc())
            .limit(limit)
        )
        return [
            BankTransaction(
                reference=e.transfer_reference,
                direction=Direction.CREDIT if e.amount_kobo > 0 else Direction.DEBIT,
                amount_kobo=abs(e.amount_kobo),
                counterparty=e.counterparty,
                narration=e.narration,
                balance_after_kobo=e.balance_after_kobo,
                posted_at=e.created_at,
            )
            for e in entries
        ]

    def name_enquiry(self, account: AccountRef) -> NameEnquiry:
        row = self._account(account)
        if row.is_internal:
            raise AccountNotFound(account=account.account_number)
        return NameEnquiry(account, row.account_name, self._bank_name(row.bank_code))

    # Transfers

    def create_transfer(self, instruction: TransferInstruction) -> PendingTransfer:
        existing = self._session.scalars(
            select(SandboxTransfer).where(
                SandboxTransfer.client_reference == instruction.client_reference
            )
        ).one_or_none()
        if existing is not None:
            return PendingTransfer(existing.reference)
        source = self._account(instruction.source)
        destination = self._account(instruction.destination)
        reference = "SBX" + secrets.token_hex(10).upper()
        self._session.add(
            SandboxTransfer(
                reference=reference,
                client_reference=instruction.client_reference,
                source_account_id=source.id,
                destination_account_id=destination.id,
                amount_kobo=instruction.amount_kobo,
                fee_kobo=instruction.fee_kobo,
                narration=instruction.narration[:128],
            )
        )
        self._session.flush()
        return PendingTransfer(reference)

    def confirm_transfer(self, reference: str) -> PostedTransfer:
        transfer = self._session.scalars(
            select(SandboxTransfer).where(SandboxTransfer.reference == reference).with_for_update()
        ).one()
        if transfer.status == "posted":
            assert transfer.balance_after_kobo is not None and transfer.posted_at is not None
            return PostedTransfer(reference, transfer.balance_after_kobo, transfer.posted_at)
        if transfer.status == "cancelled":
            raise TransferCancelled()

        fee_account = self._account(FEE_ACCOUNT)
        # Lock in a fixed order (by id) so two transfers can never deadlock.
        ids = sorted({transfer.source_account_id, transfer.destination_account_id, fee_account.id})
        locked = {
            a.id: a
            for a in self._session.scalars(
                select(SandboxAccount)
                .where(SandboxAccount.id.in_(ids))
                .order_by(SandboxAccount.id)
                .with_for_update()
            )
        }
        source = locked[transfer.source_account_id]
        destination = locked[transfer.destination_account_id]
        fee = locked[fee_account.id]

        total = transfer.amount_kobo + transfer.fee_kobo
        if source.balance_kobo < total:
            raise InsufficientFunds(balance_kobo=source.balance_kobo)

        now = utcnow()
        source.balance_kobo -= transfer.amount_kobo
        self._entry(
            source,
            reference,
            -transfer.amount_kobo,
            destination.account_name,
            transfer.narration,
            now,
        )
        destination.balance_kobo += transfer.amount_kobo
        self._entry(
            destination,
            reference,
            transfer.amount_kobo,
            source.account_name,
            transfer.narration,
            now,
        )
        if transfer.fee_kobo:
            source.balance_kobo -= transfer.fee_kobo
            self._entry(source, reference, -transfer.fee_kobo, "Transfer fee", "Fee", now)
            fee.balance_kobo += transfer.fee_kobo
            self._entry(fee, reference, transfer.fee_kobo, source.account_name, "Fee", now)

        transfer.status = "posted"
        transfer.balance_after_kobo = source.balance_kobo
        transfer.posted_at = now
        self._session.flush()
        return PostedTransfer(reference, source.balance_kobo, now)

    def cancel_transfer(self, reference: str) -> None:
        transfer = self._session.get(SandboxTransfer, reference)
        if transfer is not None and transfer.status == "staged":
            transfer.status = "cancelled"

    def _entry(
        self,
        account: SandboxAccount,
        reference: str,
        amount: int,
        counterparty: str,
        narration: str,
        when: object,
    ) -> None:
        self._session.add(
            SandboxLedgerEntry(
                account_id=account.id,
                transfer_reference=reference,
                amount_kobo=amount,
                balance_after_kobo=account.balance_kobo,
                counterparty=counterparty,
                narration=narration,
                created_at=when,
            )
        )
