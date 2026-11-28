"""Text normalisation shared by the number and intent parsers."""

import re
import unicodedata

_COMBINING = re.compile(r"[\u0300-\u036f]")
# Hausa hooked letters are letters of their own, not accented ones, so
# Unicode decomposition leaves them alone. Speech output may use either form.
_HOOKED = str.maketrans(
    {"ɗ": "d", "Ɗ": "D", "ƙ": "k", "Ƙ": "K", "ɓ": "b", "Ɓ": "B", "ƴ": "y", "Ƴ": "Y"}
)
_DIGIT_GROUP = re.compile(r"(?<=\d),(?=\d{3}\b)")
_NAIRA_PREFIX = re.compile(r"(?:₦|\bn(?=\d))")
_SPLIT_SUFFIX = re.compile(r"(\d(?:\.\d+)?)(k|m)\b")
_NON_WORD = re.compile(r"[^a-z0-9.\s]")


def strip_diacritics(value: str) -> str:
    """Remove tone marks and under dots so ASR output with or without them matches.

    Yoruba and Igbo speech providers are inconsistent about diacritics, so all
    matching happens on the bare letters.
    """
    decomposed = unicodedata.normalize("NFD", value.translate(_HOOKED))
    return unicodedata.normalize("NFC", _COMBINING.sub("", decomposed))


def normalise(value: str) -> str:
    """Lower case, strip diacritics, unify currency marks and digit groups."""
    text = strip_diacritics(value.lower())
    text = text.replace("'", "").replace("’", "")
    text = _DIGIT_GROUP.sub("", text)
    text = _NAIRA_PREFIX.sub(" ", text)
    text = _SPLIT_SUFFIX.sub(r"\1 \2", text)
    text = text.replace("-", " ")
    text = _NON_WORD.sub(" ", text)
    # A full stop that is not a decimal point is just punctuation.
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    return " ".join(text.split())


def tokens(value: str) -> list[str]:
    return normalise(value).split()
