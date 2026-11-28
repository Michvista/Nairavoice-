from string import Formatter

import pytest
from fastapi.testclient import TestClient

from nairavoice.config import Settings
from nairavoice.main import create_app
from nairavoice.prompts import _read, say, use_drafts

DRAFTS = ("yo", "ha", "ig")


@pytest.fixture(autouse=True)
def _reset():
    yield
    use_drafts(False)


def _fields(template: str) -> set[str]:
    return {f for _, f, _, _ in Formatter().parse(template) if f}


@pytest.mark.parametrize("lang", DRAFTS)
def test_drafts_use_the_same_placeholders_as_english(lang: str) -> None:
    english = _read("en.yaml")
    for key, text in _read(f"drafts/{lang}.yaml").items():
        assert key in english, key
        assert _fields(text) == _fields(english[key]), (lang, key)


def test_drafts_are_off_by_default() -> None:
    speech = say("yo", "cancelled")
    assert speech.fallback and not speech.draft
    assert speech.text == "Cancelled. No money moved."


def test_drafts_when_enabled_are_marked() -> None:
    use_drafts(True)
    speech = say("yo", "cancelled")
    assert speech.draft and not speech.fallback
    assert speech.language == "yo"
    assert "owó" in speech.text


def test_reviewed_text_always_wins_over_a_draft() -> None:
    use_drafts(True)
    assert not say("pcm", "cancelled").draft


def test_api_marks_draft_speech(settings: Settings) -> None:
    settings.use_draft_prompts = True
    with TestClient(create_app(settings)) as client:
        from tests.conftest import sign_in

        headers = sign_in(client, "08030000001")
        client.patch("/v1/users/me", json={"language": "ha"}, headers=headers)
        speech = client.get("/v1/accounts/me/balance", headers=headers).json()["speech"]
        assert speech["draft"] is True
        assert speech["text"].startswith("Kuɗin da ke asusunka")
