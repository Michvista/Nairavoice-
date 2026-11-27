"""The speech provider port.

One class per provider. The provider is chosen in configuration
(NV_SPEECH_PROVIDER), never in code, so we can compare providers per
language and switch without touching the app.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    confidence: float
    provider: str


@dataclass(frozen=True)
class Synthesis:
    audio: bytes
    media_type: str
    provider: str


class SpeechProvider(Protocol):
    name: str

    def transcribe(self, audio: bytes, language: str, media_type: str) -> Transcript: ...

    def synthesize(self, text: str, language: str, voice: str | None = None) -> Synthesis: ...
