"""Stable 80/20 train and test assignment for intent phrases.

A phrase's set depends only on its language and text, so adding phrases never
moves existing ones between sets.
"""

import hashlib


def assign(language: str, phrase: str, test_share: float = 0.2) -> str:
    digest = hashlib.sha256(f"{language}:{phrase.strip().lower()}".encode()).hexdigest()
    return "test" if int(digest[:8], 16) / 0xFFFFFFFF < test_share else "train"
