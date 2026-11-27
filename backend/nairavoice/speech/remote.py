"""Hosted Nigerian language speech providers.

Both providers are reached only from the backend so API keys never ship in
the app. The request shapes are filled in during week 1 once trial keys are
issued and each provider's documentation has been checked; until then these
adapters report themselves unavailable instead of guessing at an API.
"""

from nairavoice.errors import ProviderUnavailable
from nairavoice.speech.base import Synthesis, Transcript


class _UnconfiguredRemoteProvider:
    name = "remote"

    def __init__(self, api_key: str | None, base_url: str | None) -> None:
        self._api_key = api_key
        self.base_url = base_url

    def _unavailable(self) -> ProviderUnavailable:
        return ProviderUnavailable(f"{self.name} adapter is not wired up yet")

    def transcribe(self, audio: bytes, language: str, media_type: str) -> Transcript:
        raise self._unavailable()

    def synthesize(self, text: str, language: str, voice: str | None = None) -> Synthesis:
        raise self._unavailable()


class SpitchProvider(_UnconfiguredRemoteProvider):
    """Spitch: English, Yoruba, Hausa and Igbo speech to text and text to speech."""

    name = "spitch"


class NaijaLingoProvider(_UnconfiguredRemoteProvider):
    """9jaLingo: Nigerian English, Pidgin, Yoruba, Igbo and Hausa, including Pidgin voices."""

    name = "naijalingo"
