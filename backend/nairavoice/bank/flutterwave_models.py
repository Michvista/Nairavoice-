"""Records of money moving through Flutterwave, kept so every movement is
traceable, idempotent and reversible."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from nairavoice.db import Base, UTCDateTime, utcnow


class FlutterwavePayout(Base):
    """A transfer from a wallet to an outside bank account."""

    __tablename__ = "flutterwave_payouts"

    # Our ledger transfer reference, also sent to Flutterwave as the
    # transfer reference (with the test suffix in test mode).
    reference: Mapped[str] = mapped_column(String(64), primary_key=True)
    flutterwave_reference: Mapped[str] = mapped_column(String(80), unique=True)
    flutterwave_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    account_number: Mapped[str] = mapped_column(String(10))
    bank_code: Mapped[str] = mapped_column(String(10))
    account_name: Mapped[str] = mapped_column(String(128))
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    # staged, sent, successful, failed, reversed
    status: Mapped[str] = mapped_column(String(16), default="staged")
    message: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class FlutterwaveDeposit(Base):
    """A verified payment into a user's virtual account, credited once."""

    __tablename__ = "flutterwave_deposits"

    flutterwave_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    tx_ref: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class FundingAccount(Base):
    """The virtual account number a user pays into to top up their wallet."""

    __tablename__ = "funding_accounts"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    tx_ref: Mapped[str] = mapped_column(String(80), unique=True)
    account_number: Mapped[str] = mapped_column(String(20))
    bank_name: Mapped[str] = mapped_column(String(80))
    order_ref: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
