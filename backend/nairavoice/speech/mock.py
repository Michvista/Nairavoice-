"""Mock provider for development, CI and judges without an API key.

``transcribe`` treats the uploaded bytes as UTF 8 text, so the whole voice
flow can be driven from a text box or a curl command. ``synthesize`` returns a
short silent WAV; the app falls back to Android system speech for the text.
"""

import io
import struct
import wave

from nairavoice.speech.base import Synthesis, Transcript

SAMPLE_RATE = 16_000


def _silence(seconds: float) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        frames = int(SAMPLE_RATE * seconds)
        wav.writeframes(struct.pack(f"<{frames}h", *([0] * frames)))
    return buffer.getvalue()


class MockSpeechProvider:
    name = "mock"

    def transcribe(self, audio: bytes, language: str, media_type: str) -> Transcript:
        text = audio.decode("utf-8", errors="replace").strip()
        return Transcript(text=text, language=language, confidence=1.0, provider=self.name)

    def synthesize(self, text: str, language: str, voice: str | None = None) -> Synthesis:
        return Synthesis(audio=_silence(0.2), media_type="audio/wav", provider=self.name)
