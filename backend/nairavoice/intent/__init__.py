"""Turn a transcript into an intent with slots and a confidence score."""

from nairavoice.intent.model import Intent, ParsedIntent, Slots
from nairavoice.intent.parser import SUPPORTED_LANGUAGES, parse

__all__ = ["Intent", "ParsedIntent", "SUPPORTED_LANGUAGES", "Slots", "parse"]
