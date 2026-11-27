from fastapi import APIRouter, Request

from nairavoice.api.deps import BankDep, SessionDep, SettingsDep, UserDep
from nairavoice.api.presenters import user_out
from nairavoice.api.schemas import (
    OtpOut,
    OtpRequest,
    PinUpdate,
    SignedInOut,
    UserOut,
    UserUpdate,
    VerifyRequest,
)
from nairavoice.auth import service as auth
from nairavoice.auth.pin import set_pin

router = APIRouter(tags=["auth"])


@router.post("/v1/auth/otp", response_model=OtpOut)
def request_otp(body: OtpRequest, session: SessionDep, settings: SettingsDep) -> OtpOut:
    """Start sandbox sign in. In the sandbox the code is returned so testers
    need no SMS; on Android the SMS Retriever API reads it automatically."""
    issued = auth.request_otp(session, body.phone, settings)
    return OtpOut(
        phone=issued.phone,
        expires_in_seconds=issued.expires_in_seconds,
        sandbox_otp=issued.code if settings.expose_sandbox_otp else None,
    )


@router.post("/v1/auth/verify", response_model=SignedInOut)
def verify(body: VerifyRequest, session: SessionDep, bank: BankDep, settings: SettingsDep):
    signed_in = auth.verify_otp(session, body.phone, body.code, bank, settings)
    return SignedInOut(
        token=signed_in.token, is_new_user=signed_in.is_new_user, user=user_out(signed_in.user)
    )


@router.post("/v1/auth/logout", status_code=204)
def logout(request: Request, session: SessionDep, user: UserDep) -> None:
    token = request.headers["authorization"].split(" ", 1)[1]
    auth.revoke(session, token)


@router.get("/v1/users/me", response_model=UserOut, tags=["user"])
def me(user: UserDep) -> UserOut:
    return user_out(user)


@router.patch("/v1/users/me", response_model=UserOut, tags=["user"])
def update_me(body: UserUpdate, user: UserDep) -> UserOut:
    if body.language is not None:
        user.language = body.language
    if body.speak_amounts_without_earphones is not None:
        user.speak_amounts_without_earphones = body.speak_amounts_without_earphones
    return user_out(user)


@router.put("/v1/users/me/pin", status_code=204, tags=["user"])
def put_pin(body: PinUpdate, session: SessionDep, settings: SettingsDep, user: UserDep) -> None:
    """Set the app PIN (entered twice on the device before this call)."""
    set_pin(session, user, body.pin, settings, body.current_pin)
