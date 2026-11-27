"""Deterministic sandbox data: 5 banks, 50 customer accounts, internal accounts
and a demo user whose numbers match the demo script in the build doc."""

from __future__ import annotations

import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from nairavoice.bank.sandbox import AIRTIME_BILLERS, FEE_ACCOUNT, INTERNAL_BANK
from nairavoice.bank.sandbox_models import SandboxAccount, SandboxBankRow

BANKS = (
    ("058", "GTBank"),
    ("044", "Access Bank"),
    ("011", "First Bank"),
    ("033", "UBA"),
    ("999992", "OPay"),
)

DEMO_USER_PHONE = "08030000001"
DEMO_HELPER_PHONE = "08030000002"

# (bank, account number, name, owner phone, balance in naira)
NAMED_ACCOUNTS = (
    ("058", "0123456789", "AMINA BELLO", DEMO_USER_PHONE, 16_510),
    ("058", "0234567891", "BISI ADEYEMI", None, 8_000),
    ("999992", "8123456789", "BISI OKAFOR", None, 3_500),
    ("033", "2034567812", "NKECHI EZE", None, 12_000),
    ("044", "0698765432", "TUNDE BAKARE", DEMO_HELPER_PHONE, 25_000),
)

# Demo contacts for the demo user: (nickname, bank, account number, name)
DEMO_BENEFICIARIES = (
    ("Bisi", "058", "0234567891", "BISI ADEYEMI"),
    ("Bisi", "999992", "8123456789", "BISI OKAFOR"),
    ("Mama Nkechi", "033", "2034567812", "NKECHI EZE"),
)

_FIRST = [
    "Chinedu",
    "Emeka",
    "Ngozi",
    "Funmilayo",
    "Yusuf",
    "Hauwa",
    "Ibrahim",
    "Kemi",
    "Segun",
    "Uche",
    "Zainab",
    "Musa",
    "Ifeoma",
    "Bolaji",
    "Halima",
    "Obinna",
    "Aisha",
    "Tope",
    "Chiamaka",
    "Sani",
    "Folake",
    "Kelechi",
    "Fatima",
    "Dayo",
]
_LAST = [
    "Okeke",
    "Adebayo",
    "Abubakar",
    "Nwosu",
    "Ogunleye",
    "Mohammed",
    "Eze",
    "Balogun",
    "Danjuma",
    "Okafor",
    "Adeleke",
    "Garba",
    "Obi",
    "Lawal",
    "Chukwu",
    "Usman",
    "Afolabi",
    "Nnamdi",
    "Ibrahim",
    "Olawale",
]
CUSTOMER_ACCOUNTS = 50


def seed_sandbox(session: Session) -> bool:
    """Insert sandbox data once. Returns False if it was already there."""
    if session.scalars(select(SandboxBankRow).limit(1)).first() is not None:
        return False

    session.add(SandboxBankRow(code=INTERNAL_BANK.code, name=INTERNAL_BANK.name))
    session.add_all(SandboxBankRow(code=code, name=name) for code, name in BANKS)
    session.flush()

    session.add(
        SandboxAccount(
            bank_code=FEE_ACCOUNT.bank_code,
            account_number=FEE_ACCOUNT.account_number,
            account_name="FEES",
            is_internal=True,
        )
    )
    for network, ref in AIRTIME_BILLERS.items():
        session.add(
            SandboxAccount(
                bank_code=ref.bank_code,
                account_number=ref.account_number,
                account_name=f"{network.upper()} AIRTIME",
                is_internal=True,
            )
        )

    used: set[tuple[str, str]] = set()
    for bank, number, name, phone, naira in NAMED_ACCOUNTS:
        used.add((bank, number))
        session.add(
            SandboxAccount(
                bank_code=bank,
                account_number=number,
                account_name=name,
                owner_phone=phone,
                balance_kobo=naira * 100,
            )
        )

    rng = random.Random(2026)
    while len(used) < CUSTOMER_ACCOUNTS:
        bank = rng.choice(BANKS)[0]
        number = "".join(rng.choice("0123456789") for _ in range(10))
        if (bank, number) in used:
            continue
        used.add((bank, number))
        name = f"{rng.choice(_FIRST)} {rng.choice(_LAST)}".upper()
        session.add(
            SandboxAccount(
                bank_code=bank,
                account_number=number,
                account_name=name,
                balance_kobo=rng.randrange(1_000, 200_000) * 100,
            )
        )
    session.flush()
    return True
