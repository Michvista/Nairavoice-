import logging
import time
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from nairavoice.api.deps import BankDep, SessionDep, SettingsDep, SpeechDep, UserDep
from nairavoice.api.presenters import beneficiary_out, money
from nairavoice.api.schemas import (
    IntentOut,
    IntentRequest,
    Language,
    SlotsOut,
    SpeechOut,
    SynthesizeRequest,
    TranscriptOut,
    VoiceCommandOut,
)
from nairavoice.auth import service as auth
from nairavoice.bank import BankAdapter
from nairavoice.config import Settings
from nairavoice.errors import DomainError, RateLimited
from nairavoice.intent import Intent, ParsedIntent, parse
from nairavoice.models import Beneficiary, User
from nairavoice.numbers.text import normalise
from nairavoice.prompts import Speech, label, say
from nairavoice.speech.cache import RateLimiter, SynthesisCache

router = APIRouter(tags=["voice"])
_bearer = HTTPBearer(auto_error=False)
log = logging.getLogger("nairavoice.voice")

# About a minute of 16 kHz WAV (the web app's format), far more for Opus.
MAX_AUDIO_BYTES = 2 * 1024 * 1024
_listen_limit = RateLimiter(limit=30)


class AudioTooLong(DomainError):
    status_code = 413
    code = "audio_too_long"
    prompt = "audio_too_long"


async def _read_audio(audio: UploadFile, user: User) -> bytes:
    """Whole recordings only: an oversized one is refused, never cut."""
    if not _listen_limit.allow(f"user:{user.id}"):
        raise RateLimited()
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise AudioTooLong()
    return data


def _matches(session, user: User, name: str) -> list[Beneficiary]:
    """Contacts whose nickname, or failing that whose bank name, matches."""
    wanted = set(normalise(name).split())
    rows = list(session.scalars(select(Beneficiary).where(Beneficiary.user_id == user.id)))
    by_nickname = [r for r in rows if wanted <= set(normalise(r.nickname).split())]
    if by_nickname:
        return by_nickname
    return [r for r in rows if wanted & set(normalise(r.account_name).split())]


def _follow_up_speech(lang: str, parsed: ParsedIntent, matches: list[Beneficiary], names: dict):
    slots = parsed.slots
    if parsed.follow_up == "ask_amount_several":
        options = ", or ".join(money(v) for v in slots.amount_candidates_kobo[:3])
        return say(lang, "ask_amount_several", options=options)
    if parsed.follow_up == "ask_amount_ambiguous":
        a, b = slots.amount_candidates_kobo[:2]
        return say(lang, "ask_amount_ambiguous", option_a=money(a), option_b=money(b))
    if parsed.follow_up == "confirm_intent":
        return say(
            lang, "confirm_intent", intent_label=label(lang, "intent_labels", parsed.intent.value)
        )
    if parsed.follow_up:
        return say(lang, parsed.follow_up)
    if parsed.intent == Intent.SEND_MONEY and slots.recipient and slots.account_number is None:
        if not matches:
            return say(lang, "recipient_not_found", name=slots.recipient.title())
        if len(matches) > 1:
            options = ", and ".join(
                f"{m.account_name.title()}, {names.get(m.bank_code, m.bank_code)}" for m in matches
            )
            return say(
                lang,
                "recipient_choice",
                count=len(matches),
                name=slots.recipient.title(),
                options=options,
            )
    return None


def interpret(
    session, bank: BankAdapter, settings: Settings, user: User, text: str, lang: str
) -> IntentOut:
    parsed = parse(text, lang, settings.intent_confidence_threshold)
    names = {b.code: b.name for b in bank.list_banks()}
    matches: list[Beneficiary] = []
    if parsed.intent == Intent.SEND_MONEY and parsed.slots.recipient:
        matches = _matches(session, user, parsed.slots.recipient)
    speech: Speech | None = _follow_up_speech(lang, parsed, matches, names)
    s = parsed.slots
    return IntentOut(
        intent=parsed.intent.value,
        confidence=parsed.confidence,
        slots=SlotsOut(
            amount_kobo=s.amount_kobo,
            amount_candidates_kobo=s.amount_candidates_kobo,
            recipient=s.recipient,
            account_number=s.account_number,
            bank_code=s.bank_code,
            network=s.network,
            phone=s.phone,
            count=s.count,
        ),
        missing_slots=parsed.missing_slots,
        needs_pin=parsed.needs_pin,
        recipient_matches=[
            beneficiary_out(m, names.get(m.bank_code, m.bank_code)) for m in matches
        ],
        speech=SpeechOut.of(speech) if speech else None,
    )


@router.post("/v1/speech/transcribe", response_model=TranscriptOut)
async def transcribe(
    speech: SpeechDep,
    user: UserDep,
    audio: Annotated[UploadFile, File(description="16 kHz mono Opus or WAV")],
    language: Annotated[Language | None, Form()] = None,
) -> TranscriptOut:
    data = await _read_audio(audio, user)
    lang = language or user.language
    # Providers block while they poll, so they run off the event loop.
    result = await run_in_threadpool(speech.transcribe, data, lang, audio.content_type or "")
    return TranscriptOut(**result.__dict__)


_cache = SynthesisCache()
_signed_out_limit = RateLimiter(limit=20)
_signed_in_limit = RateLimiter(limit=60)


@router.post("/v1/speech/synthesize", response_class=Response)
def synthesize(
    body: SynthesizeRequest,
    request: Request,
    session: SessionDep,
    speech: SpeechDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Response:
    """Text to speech. Open before sign in so onboarding is spoken; cached and rate limited."""
    key = (body.text, body.language, body.voice)
    result = _cache.get(key)
    if result is None:
        client = request.client.host if request.client else "unknown"
        if credentials is not None:
            user = auth.user_for_token(session, credentials.credentials)
            allowed = _signed_in_limit.allow(f"user:{user.id}")
        else:
            allowed = _signed_out_limit.allow(f"ip:{client}")
        if not allowed:
            raise RateLimited()
        result = speech.synthesize(body.text, body.language, body.voice)
        _cache.put(key, result)
    return Response(
        content=result.audio,
        media_type=result.media_type,
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/v1/intent/parse", response_model=IntentOut)
def parse_intent(
    body: IntentRequest, session: SessionDep, bank: BankDep, settings: SettingsDep, user: UserDep
) -> IntentOut:
    return interpret(session, bank, settings, user, body.text, body.language or user.language)


@router.post("/v1/voice/command", response_model=VoiceCommandOut)
async def voice_command(
    session: SessionDep,
    bank: BankDep,
    settings: SettingsDep,
    speech: SpeechDep,
    user: UserDep,
    audio: Annotated[UploadFile, File()],
    language: Annotated[Language | None, Form()] = None,
) -> VoiceCommandOut:
    """Transcribe and parse in one round trip, which matters on 3G.

    Every step is timed and logged against the 2.5 second target.
    """
    lang = language or user.language
    started = time.perf_counter()
    data = await _read_audio(audio, user)
    transcript = await run_in_threadpool(speech.transcribe, data, lang, audio.content_type or "")
    heard = time.perf_counter()
    result = interpret(session, bank, settings, user, transcript.text, lang)
    done = time.perf_counter()
    timings = {
        "transcribe": round((heard - started) * 1000, 1),
        "parse": round((done - heard) * 1000, 1),
    }
    log.info("voice_command provider=%s lang=%s timings=%s", transcript.provider, lang, timings)
    return VoiceCommandOut(
        transcript=TranscriptOut(**transcript.__dict__), result=result, timings_ms=timings
    )
