"""YarnGPT: Nigerian speech to text and text to speech.

Built from the public API reference at yarngpt.ai/api-docs (read 28 Nov 2026):

* Speech to text is a job. POST /api/v1/asr uploads the file with a fresh
  Idempotency-Key and returns a job_id; GET /api/v1/asr/{job_id} is polled
  until status is completed and the transcript is read. The service detects
  the language itself; there is no language parameter.
* Text to speech uses POST /api/v1/streaming/conversation, which returns raw
  audio in the response with no job to poll. That keeps the spoken reply as
  close to the 2.5 second target as the service allows.

Checked live on 30 Nov 2026: speech returns audio in about 2 seconds and
speech to text finishes in about 2 seconds. Three things the docs do not
say: the conversation route rejects a request without a voice (422), so a
voice is always sent; it refuses text under 20 characters, so short replies
are padded with pauses; and the transcript writes numbers as digits and can drop
words, for example "fourteen thousand, five hundred naira" came back as
"145 naira". The read back before every PIN exists for exactly this.

The key is read from configuration (NV_SPEECH_API_KEY) and only ever sent to
the YarnGPT host. It is never logged.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable

import httpx

from nairavoice.errors import ProviderUnavailable
from nairavoice.speech.base import Synthesis, Transcript

log = logging.getLogger("nairavoice.speech.yarngpt")

DEFAULT_BASE_URL = "https://api.yarngpt.ai"
# Used only if the voice list cannot be read. It is the service's own default.
FALLBACK_VOICE = "idera"
_EXTENSIONS = {
    "webm": "webm",
    "ogg": "ogg",
    "mp4": "m4a",
    "mpeg": "mp3",
    "wav": "wav",
    "flac": "flac",
}
MAX_TTS_CHARS = 5_000
# The service refuses text under 20 characters, not counting spaces (checked
# live, not in the docs). Short replies such as "Five hundred naira." are
# padded with spoken pauses, which keeps the words unchanged.
MIN_TTS_CHARS = 20


def pad_short(text: str) -> str:
    padded = text.strip()
    while len(padded.replace(" ", "")) < MIN_TTS_CHARS:
        padded += " ."
    return padded


_AUDIO_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav"}


class YarnGptProvider:
    name = "yarngpt"

    def __init__(
        self,
        api_key: str | None,
        base_url: str | None = None,
        *,
        voices: dict[str, str] | None = None,
        output_format: str = "mp3",
        transcribe_timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if output_format not in _AUDIO_TYPES:
            raise ValueError(f"output_format must be one of {sorted(_AUDIO_TYPES)}")
        self._key = api_key
        self._voices = voices or {}
        self._format = output_format
        self._timeout = transcribe_timeout_seconds
        self._sleep = sleep
        self._default_voice: str | None = None
        self._http = client or httpx.Client(
            base_url=(base_url or DEFAULT_BASE_URL).rstrip("/"),
            timeout=httpx.Timeout(15.0, connect=5.0),
        )

    # Plumbing

    def _headers(self, idempotent: bool = False) -> dict[str, str]:
        if not self._key:
            raise ProviderUnavailable("YarnGPT key is not configured")
        headers = {"Authorization": f"Bearer {self._key}"}
        if idempotent:
            headers["Idempotency-Key"] = uuid.uuid4().hex
        return headers

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise ProviderUnavailable("YarnGPT could not be reached") from error
        if response.is_success:
            return response
        try:
            code = response.json()["error"]["code"]
        except (ValueError, KeyError, TypeError):
            code = f"http_{response.status_code}"
        log.warning(
            "yarngpt %s %s failed: %s %s (trace %s)",
            method,
            path,
            response.status_code,
            code,
            response.headers.get("x-request-id", "none"),
        )
        # Every failure means the same thing to the user: speech is not
        # available right now, and the app falls back to its menu and to
        # on device speech. The code is kept for logs.
        raise ProviderUnavailable(f"YarnGPT error {code}")

    # Speech to text

    def transcribe(self, audio: bytes, language: str, media_type: str) -> Transcript:
        if not audio:
            return Transcript(text="", language=language, confidence=0.0, provider=self.name)
        subtype = (media_type or "").split("/")[-1].split(";")[0]
        filename = f"command.{_EXTENSIONS.get(subtype, 'webm')}"
        upload = self._send(
            "POST",
            "/api/v1/asr",
            headers=self._headers(idempotent=True),
            files={"file": (filename, audio, media_type or "application/octet-stream")},
        )
        job_id = upload.json()["job_id"]
        deadline = time.monotonic() + self._timeout
        delay = 0.4
        while True:
            job = self._send("GET", f"/api/v1/asr/{job_id}", headers=self._headers()).json()
            status = job.get("status")
            if status == "completed":
                return Transcript(
                    text=(job.get("transcript") or "").strip(),
                    language=language,
                    confidence=1.0,
                    provider=self.name,
                )
            if status == "failed":
                raise ProviderUnavailable(f"YarnGPT transcription failed: {job.get('error_code')}")
            if time.monotonic() >= deadline:
                raise ProviderUnavailable("YarnGPT transcription timed out")
            self._sleep(delay)
            delay = min(delay * 1.5, 2.0)

    # Text to speech

    def default_voice(self) -> str:
        """The voice marked default by the service, read once and cached."""
        if self._default_voice is None:
            try:
                voices = self._send("GET", "/api/v1/voices", headers=self._headers()).json()
                marked = [v["name"] for v in voices if v.get("default")]
                self._default_voice = marked[0] if marked else FALLBACK_VOICE
            except (ProviderUnavailable, ValueError, KeyError, TypeError):
                return FALLBACK_VOICE
        return self._default_voice

    def synthesize(self, text: str, language: str, voice: str | None = None) -> Synthesis:
        # The service requires a voice on this route even though its docs call it optional.
        chosen = voice or self._voices.get(language) or self.default_voice()
        body = {
            "text": pad_short(text[:MAX_TTS_CHARS]),
            "voice": chosen,
            "output_format": self._format,
        }
        response = self._send(
            "POST",
            "/api/v1/streaming/conversation",
            headers=self._headers(idempotent=True),
            json=body,
        )
        # The docs warn that a total provider outage can return 200 with no bytes.
        if not response.content:
            raise ProviderUnavailable("YarnGPT returned no audio")
        return Synthesis(
            audio=response.content, media_type=_AUDIO_TYPES[self._format], provider=self.name
        )
