"""Banks and mobile networks the parser recognises by name.

Bank codes are the CBN codes used by the sandbox ledger. Real adapters map
these to whatever their switch expects.
"""

BANK_ALIASES: dict[str, tuple[str, ...]] = {
    "058": ("gtbank", "gtb", "guaranty trust", "gt bank"),
    "044": ("access", "access bank"),
    "011": ("first bank", "firstbank"),
    "033": ("uba", "united bank for africa"),
    "999992": ("opay", "o pay"),
}

NETWORK_ALIASES: dict[str, tuple[str, ...]] = {
    "mtn": ("mtn",),
    "airtel": ("airtel",),
    "glo": ("glo", "globacom"),
    "9mobile": ("9mobile", "9 mobile", "nine mobile", "etisalat"),
}

# Words that introduce the person receiving money, per language.
RECIPIENT_MARKERS: dict[str, frozenset[str]] = {
    "en": frozenset({"to", "for"}),
    "pcm": frozenset({"give", "to", "for"}),
    "yo": frozenset({"si", "fun"}),
    "ha": frozenset({"wa", "ga"}),
    "ig": frozenset({"nye", "na"}),
}

# Words that are never part of a recipient name.
NAME_STOPWORDS = frozenset(
    {
        "naira",
        "kobo",
        "please",
        "abeg",
        "now",
        "today",
        "my",
        "me",
        "i",
        "account",
        "bank",
        "at",
        "in",
        "on",
        "the",
        "a",
        "and",
        "with",
        "from",
        "money",
        "biko",
        "jare",
        "o",
        "oo",
        "sir",
        "ma",
    }
)
