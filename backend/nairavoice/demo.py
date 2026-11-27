"""Demo account for judges and testers (sandbox only).

Phone 08030000001, PIN 1357. Three saved contacts reproduce the send money
journey in the build doc, including the two people called Bisi.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from nairavoice.bank.seed import DEMO_BENEFICIARIES, DEMO_USER_PHONE, NAMED_ACCOUNTS
from nairavoice.config import Settings
from nairavoice.models import Beneficiary, User
from nairavoice.security import hash_secret

DEMO_PIN = "1357"


def seed_demo_user(session: Session, settings: Settings) -> bool:
    if session.scalars(select(User).where(User.phone == DEMO_USER_PHONE)).first() is not None:
        return False
    bank_code, account_number = next(
        (bank, number) for bank, number, _, phone, _ in NAMED_ACCOUNTS if phone == DEMO_USER_PHONE
    )
    user = User(
        phone=DEMO_USER_PHONE,
        bank_code=bank_code,
        account_number=account_number,
        pin_hash=hash_secret(DEMO_PIN),
        second_confirm_limit_kobo=settings.default_second_confirm_limit_kobo,
        daily_limit_kobo=settings.default_daily_limit_kobo,
    )
    session.add(user)
    session.flush()
    session.add_all(
        Beneficiary(
            user_id=user.id,
            nickname=nickname,
            bank_code=bank,
            account_number=number,
            account_name=name,
        )
        for nickname, bank, number, name in DEMO_BENEFICIARIES
    )
    return True
