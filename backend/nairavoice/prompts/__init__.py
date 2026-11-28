"""Voice prompts per language, loaded from YAML resource files.

No user facing sentence is hard coded anywhere else in the backend. Every
response that speaks carries the prompt key as well as the text, so the app
can play a cached recording for fixed prompts and spend no data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from string import Formatter
from typing import Any

import yaml

FALLBACK_LANGUAGE = "en"
_SENTENCE_START = re.compile(r"(^|[.?!]\s+)([a-z])")


@dataclass(frozen=True)
class Speech:
    key: str
    text: str
    language: str
    # True when the text came from the English fallback.
    fallback: bool = False
    # True when the text came from an unreviewed machine draft.
    draft: bool = False


_use_drafts = False


def use_drafts(enabled: bool) -> None:
    """Load the unreviewed drafts in prompts/drafts (NV_USE_DRAFT_PROMPTS)."""
    global _use_drafts
    _use_drafts = enabled


@lru_cache
def _read(relative: str) -> dict[str, Any]:
    path = resources.files("nairavoice.prompts").joinpath(relative)
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("prompts") or {}


def _reviewed(lang: str) -> dict[str, Any]:
    return _read(f"{lang}.yaml")


def _draft(lang: str) -> dict[str, Any]:
    return _read(f"drafts/{lang}.yaml") if _use_drafts else {}


def _load(lang: str) -> dict[str, Any]:
    """Reviewed prompts win; drafts fill gaps only when enabled."""
    return {**_draft(lang), **_reviewed(lang)}


def catalogue(lang: str) -> dict[str, str]:
    """Every fixed prompt for ``lang`` with English filling the gaps."""
    merged = {k: v for k, v in _load(FALLBACK_LANGUAGE).items() if isinstance(v, str)}
    merged.update({k: v for k, v in _load(lang).items() if isinstance(v, str)})
    return merged


def label(lang: str, group: str, key: str) -> str:
    for code in (lang, FALLBACK_LANGUAGE):
        value = (_load(code).get(group) or {}).get(key)
        if value:
            return str(value)
    return key


def is_fixed(lang: str, key: str) -> bool:
    """A fixed prompt has no placeholders and can be cached as audio."""
    template = catalogue(lang).get(key, "")
    return not any(field for _, field, _, _ in Formatter().parse(template) if field)


def say(lang: str, key: str, **params: Any) -> Speech:
    own = _load(lang).get(key)
    is_draft = isinstance(own, str) and not isinstance(_reviewed(lang).get(key), str)
    template = own if isinstance(own, str) else _load(FALLBACK_LANGUAGE).get(key)
    if not isinstance(template, str):
        raise KeyError(f"no prompt named {key!r}")
    return Speech(
        key=key,
        text=_SENTENCE_START.sub(
            lambda m: m.group(1) + m.group(2).upper(), template.format(**params)
        ),
        language=lang if own else FALLBACK_LANGUAGE,
        fallback=not isinstance(own, str),
        draft=is_draft,
    )
