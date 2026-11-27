"""Spoken and written amount parsing.

Amounts must be exactly right, so this package is deliberately small, pure and
heavily tested. It never guesses: when a phrase has two readings it returns
both and the caller must ask the user which one they meant.

All values are returned in kobo (1 naira = 100 kobo) so no float ever touches
money.
"""

from nairavoice.numbers.extract import AmountParse, extract_amount, extract_count
from nairavoice.numbers.words import kobo_to_words, naira_to_words

__all__ = ["AmountParse", "extract_amount", "extract_count", "kobo_to_words", "naira_to_words"]
