"""Speech providers behind one interface, chosen by configuration."""

from nairavoice.speech.base import SpeechProvider, Synthesis, Transcript
from nairavoice.speech.factory import build_speech_provider

__all__ = ["SpeechProvider", "Synthesis", "Transcript", "build_speech_provider"]
