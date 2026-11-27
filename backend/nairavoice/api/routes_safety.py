from fastapi import APIRouter, Request

from nairavoice.api.deps import BankDep, HelpersDep, SessionDep, UserDep
from nairavoice.api.presenters import helper_out, money, payment_out
from nairavoice.api.schemas import (
    HelperActionOut,
    HelperBalanceOut,
    HelperCreate,
    HelperOut,
    HelpingOut,
    MessageCheckOut,
    MessageCheckRequest,
    PaymentOut,
    PromptCatalogueOut,
    PromptOut,
    ScamReasonOut,
    SpeechOut,
    TransferCreate,
)
from nairavoice.bank import AccountRef
from nairavoice.errors import NotFound
from nairavoice.models import Helper, User
from nairavoice.prompts import catalogue, is_fixed, label, say
from nairavoice.scam import check_message

router = APIRouter()
SUPPORTED = ("en", "pcm", "yo", "ha", "ig")


def _lang(request: Request, user: User) -> str:
    return getattr(request.state, "language", user.language)


@router.post("/v1/messages/check", response_model=MessageCheckOut, tags=["scam guard"])
def check(request: Request, body: MessageCheckRequest, user: UserDep) -> MessageCheckOut:
    """Check a forwarded SMS or chat message. The text is not stored."""
    lang = _lang(request, user)
    verdict = check_message(body.text, body.sender)
    reasons = []
    for reason in verdict.reasons:
        params = {}
        if reason.subject:
            params["subject"] = label(lang, "secret_names", reason.subject)
        reasons.append(
            ScamReasonOut(
                code=reason.code, speech=SpeechOut.of(say(lang, f"scam_{reason.code}", **params))
            )
        )
    summary = reasons[0].speech if reasons else SpeechOut.of(say(lang, "scam_low"))
    return MessageCheckOut(risk=verdict.risk, reasons=reasons, speech=summary)


@router.post("/v1/helpers", response_model=HelperOut, status_code=201, tags=["helper"])
def add_helper(
    request: Request, body: HelperCreate, helpers: HelpersDep, user: UserDep
) -> HelperOut:
    helper = helpers.add(user, body.name, body.phone, body.daily_limit_kobo, body.scopes, body.pin)
    speech = say(
        _lang(request, user),
        "helper_added",
        name=helper.name,
        limit=money(helper.daily_limit_kobo),
    )
    return helper_out(helper, speech)


@router.get("/v1/helpers", response_model=list[HelperOut], tags=["helper"])
def list_helpers(helpers: HelpersDep, user: UserDep) -> list[HelperOut]:
    active = helpers.active_helper(user)
    return [helper_out(active)] if active else []


@router.delete("/v1/helpers/{helper_id}", response_model=HelperOut, tags=["helper"])
def remove_helper(
    request: Request, helper_id: str, helpers: HelpersDep, user: UserDep
) -> HelperOut:
    """Removing a helper never needs a PIN: taking access away must be instant."""
    helper = helpers.remove(user, helper_id)
    return helper_out(helper, say(_lang(request, user), "helper_removed"))


@router.get("/v1/helpers/log", response_model=list[HelperActionOut], tags=["helper"])
def helper_log(helpers: HelpersDep, user: UserDep) -> list[HelperActionOut]:
    return [
        HelperActionOut(
            id=a.id,
            action=a.action,
            amount_kobo=a.amount_kobo,
            status=a.status,
            created_at=a.created_at,
        )
        for a in helpers.history(user)
    ]


@router.get("/v1/helping", response_model=list[HelpingOut], tags=["helper"])
def helping(session: SessionDep, helpers: HelpersDep, user: UserDep) -> list[HelpingOut]:
    """People who chose the signed in user as their helper."""
    out = []
    for h in helpers.helping(user):
        owner = session.get(User, h.user_id)
        out.append(
            HelpingOut(
                helper_id=h.id,
                user_phone_last4=owner.phone[-4:] if owner else "",
                scopes=list(h.scopes),
                daily_limit_kobo=h.daily_limit_kobo,
            )
        )
    return out


@router.get("/v1/helping/{helper_id}/balance", response_model=HelperBalanceOut, tags=["helper"])
def helping_balance(helper_id: str, helpers: HelpersDep, user: UserDep) -> HelperBalanceOut:
    _, kobo = helpers.view_balance(user, helper_id)
    return HelperBalanceOut(balance_kobo=kobo)


@router.post(
    "/v1/helping/{helper_id}/transfers", response_model=PaymentOut, status_code=201, tags=["helper"]
)
def helping_transfer(
    helper_id: str,
    body: TransferCreate,
    session: SessionDep,
    bank: BankDep,
    helpers: HelpersDep,
    user: UserDep,
) -> PaymentOut:
    """A helper requests; only the owner's PIN approves (see /v1/transfers/pending)."""
    pending = helpers.request_transfer(
        user, helper_id, AccountRef(body.bank_code, body.account_number), body.amount_kobo
    )
    owner = session.get(User, pending.payment.user_id)
    assert owner is not None
    helper_name = session.get(Helper, helper_id).name
    return payment_out(
        owner.language, pending.payment, owner, pending.enquiry.bank_name, helper_name
    )


@router.get("/v1/prompts/{language}", response_model=PromptCatalogueOut, tags=["voice"])
def prompts(language: str) -> PromptCatalogueOut:
    """Every prompt for a language, so the app can cache fixed ones as audio."""
    if language not in SUPPORTED:
        raise NotFound()
    return PromptCatalogueOut(
        language=language,
        prompts={
            key: PromptOut(text=text, cacheable=is_fixed(language, key))
            for key, text in catalogue(language).items()
        },
    )
