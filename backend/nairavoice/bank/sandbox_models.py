"""Tables owned by the sandbox bank.

These model the bank side of the world: accounts, a double entry ledger and
staged transfers. The application tables never join to them; they only go
through ``SandboxBank``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from nairavoice.db import Base, UTCDateTime, utcnow


class SandboxBankRow(Base):
    __tablename__ = "sandbox_banks"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))


class SandboxAccount(Base):
    __tablename__ = "sandbox_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bank_code: Mapped[str] = mapped_column(ForeignKey("sandbox_banks.code"))
    account_number: Mapped[str] = mapped_column(String(10))
    account_name: Mapped[str] = mapped_column(String(128))
    owner_phone: Mapped[str | None] = mapped_column(String(16), index=True)
    balance_kobo: Mapped[int] = mapped_column(BigInteger, default=0)
    # Internal accounts (fees, airtime billers) may not go below zero either,
    # but are never offered to customers.
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    __table_args__ = (
        # Customer accounts can never go below zero. Internal settlement
        # accounts can: one that stands for money held at a payment provider
        # is negative by exactly what has been paid in through it.
        CheckConstraint("balance_kobo >= 0 OR is_internal", name="balance_not_negative"),
        # Unique per bank, as NUBAN numbers are.
        UniqueConstraint("bank_code", "account_number"),
    )


class SandboxLedgerEntry(Base):
    """Every posting is a pair of entries that sum to zero (double entry)."""

    __tablename__ = "sandbox_ledger_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("sandbox_accounts.id"), index=True)
    transfer_reference: Mapped[str] = mapped_column(String(64), index=True)
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    balance_after_kobo: Mapped[int] = mapped_column(BigInteger)
    counterparty: Mapped[str] = mapped_column(String(128))
    narration: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class SandboxTransfer(Base):
    __tablename__ = "sandbox_transfers"

    reference: Mapped[str] = mapped_column(String(64), primary_key=True)
    client_reference: Mapped[str] = mapped_column(String(64), unique=True)
    source_account_id: Mapped[int] = mapped_column(ForeignKey("sandbox_accounts.id"))
    destination_account_id: Mapped[int] = mapped_column(ForeignKey("sandbox_accounts.id"))
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    fee_kobo: Mapped[int] = mapped_column(BigInteger)
    narration: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), default="staged")
    balance_after_kobo: Mapped[int | None] = mapped_column(BigInteger)
    posted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
