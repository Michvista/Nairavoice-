from nairavoice.config import Settings, SpeechProviderName
from nairavoice.speech.base import SpeechProvider
from nairavoice.speech.mock import MockSpeechProvider
from nairavoice.speech.remote import NaijaLingoProvider, SpitchProvider


def build_speech_provider(settings: Settings) -> SpeechProvider:
    match settings.speech_provider:
        case SpeechProviderName.MOCK:
            return MockSpeechProvider()
        case SpeechProviderName.SPITCH:
            return SpitchProvider(settings.speech_api_key, settings.speech_api_base_url)
        case SpeechProviderName.NAIJALINGO:
            return NaijaLingoProvider(settings.speech_api_key, settings.speech_api_base_url)
