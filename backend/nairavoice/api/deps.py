"""Request scoped dependencies: settings, the unit of work, adapters, the user."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from nairavoice.auth import service as auth
from nairavoice.bank import BankAdapter
from nairavoice.bank.flutterwave import FlutterwaveBank
from nairavoice.bank.sandbox import SandboxBank
from nairavoice.config import BankAdapterName, Settings
from nairavoice.db import Database
from nairavoice.errors import Unauthorised
from nairavoice.helper.service import HelperService
from nairavoice.models import User
from nairavoice.payments.service import PaymentService
from nairavoice.speech import SpeechProvider

_bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_session(db: Annotated[Database, Depends(get_db)]) -> Iterator[Session]:
    # scope="function" below makes the commit happen before the response is
    # sent, so a client never sees success for a transaction that failed.
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session, scope="function")]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_bank(request: Request, session: SessionDep, settings: SettingsDep) -> BankAdapter:
    match settings.bank_adapter:
        case BankAdapterName.SANDBOX:
            return SandboxBank(session)
        case BankAdapterName.FLUTTERWAVE:
            return FlutterwaveBank(
                session,
                request.app.state.flutterwave,
                opening_balance_kobo=settings.wallet_opening_balance_kobo,
                bvn=settings.flutterwave_bvn,
            )


BankDep = Annotated[BankAdapter, Depends(get_bank)]


def get_speech(request: Request) -> SpeechProvider:
    return request.app.state.speech


SpeechDep = Annotated[SpeechProvider, Depends(get_speech)]


def current_user(
    request: Request,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise Unauthorised()
    user = auth.user_for_token(session, credentials.credentials)
    request.state.language = user.language
    return user


UserDep = Annotated[User, Depends(current_user)]


def get_payments(session: SessionDep, bank: BankDep, settings: SettingsDep) -> PaymentService:
    return PaymentService(session, bank, settings)


def get_helpers(session: SessionDep, bank: BankDep, settings: SettingsDep) -> HelperService:
    return HelperService(session, bank, settings)


PaymentsDep = Annotated[PaymentService, Depends(get_payments)]
HelpersDep = Annotated[HelperService, Depends(get_helpers)]
