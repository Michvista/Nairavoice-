from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from nairavoice.api.deps import SettingsDep, UserDep
from nairavoice.api.presenters import money
from nairavoice.api.schemas import SpeechOut
from nairavoice.errors import DomainError, ProviderUnavailable
from nairavoice.notes.model import NOT_A_NOTE, UnreadableImage
from nairavoice.prompts import say

router = APIRouter(tags=["naira eye"])
MAX_FRAME_BYTES = 2 * 1024 * 1024


class NoteUnavailable(ProviderUnavailable):
    code = "note_model_unavailable"
    prompt = "note_unavailable"


class BadFrame(DomainError):
    status_code = 422
    code = "unreadable_image"
    prompt = "note_none"


class NoteOut(BaseModel):
    label: str
    naira: int | None
    confidence: float
    # True only when the client may speak the value. Clients still require
    # several confident frames in a row to agree before speaking.
    confident: bool
    speech: SpeechOut


@router.post("/v1/notes/identify", response_model=NoteOut)
async def identify(
    request: Request,
    settings: SettingsDep,
    user: UserDep,
    image: Annotated[UploadFile, File(description="One JPEG or PNG camera frame")],
) -> NoteOut:
    """Classify one camera frame. The frame is never stored or logged."""
    model = request.app.state.notes
    if model is None:
        raise NoteUnavailable()
    data = await image.read(MAX_FRAME_BYTES + 1)
    if len(data) > MAX_FRAME_BYTES or not data:
        raise BadFrame()
    try:
        prediction = await run_in_threadpool(model.predict, data)
    except UnreadableImage as error:
        raise BadFrame() from error

    lang = getattr(request.state, "language", user.language)
    confident = prediction.confidence >= settings.note_confidence_threshold
    if prediction.label == NOT_A_NOTE and confident:
        speech = say(lang, "note_none")
    elif not confident:
        speech = say(lang, "note_unsure")
    else:
        speech = say(lang, "note_value", amount=money((prediction.naira or 0) * 100))
    return NoteOut(
        label=prediction.label,
        naira=prediction.naira,
        confidence=round(prediction.confidence, 4),
        confident=confident and prediction.label != NOT_A_NOTE,
        speech=SpeechOut.of(speech),
    )
