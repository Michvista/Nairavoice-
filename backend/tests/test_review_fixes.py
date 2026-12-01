"""Fixes from the November code review: concurrency, lockouts, helper limits
and upload handling."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from nairavoice.db import utcnow
from nairavoice.models import Payment, User
from tests.conftest import BISI_ADEYEMI, DEMO_PHONE, HELPER_PHONE, TEST_DATABASE_URL, sign_in

POSTGRES_ONLY = pytest.mark.skipif(
    TEST_DATABASE_URL.startswith("sqlite"), reason="row locks need PostgreSQL (CI runs this)"
)


def _confirm(client: TestClient, headers: dict[str, str], payment_id: str, pin: str = "1357"):
    return client.post(f"/v1/transfers/{payment_id}/confirm", json={"pin": pin}, headers=headers)


def _stage(client: TestClient, headers: dict[str, str], naira: int) -> str:
    return client.post(
        "/v1/transfers", json={**BISI_ADEYEMI, "amount_kobo": naira * 100}, headers=headers
    ).json()["id"]


def _set(client: TestClient, phone: str, **fields) -> None:
    with client.app.state.db.session() as session:
        user = session.query(User).filter_by(phone=phone).one()
        for key, value in fields.items():
            setattr(user, key, value)


def test_lockouts_get_longer_then_sign_out(client: TestClient, demo: dict[str, str]) -> None:
    payment = _stage(client, demo, 100)
    minutes = []
    for lockout in range(3):
        for _ in range(3):
            response = _confirm(client, demo, payment, pin="0000")
        minutes.append(response.json()["speech"]["text"])
        if lockout < 2:
            assert response.status_code == 423
            _set(client, DEMO_PHONE, locked_until=utcnow() - timedelta(seconds=1))
    assert "10 minutes" in minutes[0] and "30 minutes" in minutes[1]
    assert response.json()["code"] == "pin_locked_sign_in"
    # Every session is signed out: a new code by text message is needed.
    assert client.get("/v1/users/me", headers=demo).status_code == 401


def test_a_right_pin_resets_the_lockout_ladder(client: TestClient, demo: dict[str, str]) -> None:
    payment = _stage(client, demo, 100)
    for _ in range(3):
        _confirm(client, demo, payment, pin="0000")
    _set(client, DEMO_PHONE, locked_until=utcnow() - timedelta(seconds=1))
    assert _confirm(client, demo, payment).status_code == 200
    with client.app.state.db.session() as session:
        assert session.query(User).filter_by(phone=DEMO_PHONE).one().pin_lockouts == 0


def test_expired_helper_requests_free_the_limit(client: TestClient, owner: dict[str, str]) -> None:
    helper_id = client.post(
        "/v1/helpers",
        json={
            "name": "Tunde",
            "phone": HELPER_PHONE,
            "daily_limit_kobo": 5_000_00,
            "scopes": ["request_transfer"],
            "pin": "1357",
        },
        headers=owner,
    ).json()["id"]
    tunde = sign_in(client, HELPER_PHONE)
    url = f"/v1/helping/{helper_id}/transfers"
    first = client.post(url, json={**BISI_ADEYEMI, "amount_kobo": 4_000_00}, headers=tunde)
    assert first.status_code == 201
    assert (
        client.post(url, json={**BISI_ADEYEMI, "amount_kobo": 4_000_00}, headers=tunde).status_code
        == 422
    )
    with client.app.state.db.session() as session:
        session.get(Payment, first.json()["id"]).expires_at = utcnow() - timedelta(seconds=1)
    assert (
        client.post(url, json={**BISI_ADEYEMI, "amount_kobo": 4_000_00}, headers=tunde).status_code
        == 201
    )


def test_oversized_audio_is_refused_not_cut(client: TestClient, demo: dict[str, str]) -> None:
    big = b"x" * (2 * 1024 * 1024 + 1)
    response = client.post(
        "/v1/voice/command", files={"audio": ("a.wav", big, "audio/wav")}, headers=demo
    )
    assert response.status_code == 413
    assert response.json()["speech"]["key"] == "audio_too_long"


def test_voice_commands_are_rate_limited(client: TestClient, demo: dict[str, str]) -> None:
    from nairavoice.api import routes_voice

    routes_voice._listen_limit = routes_voice.RateLimiter(limit=2)
    codes = [
        client.post(
            "/v1/voice/command",
            files={"audio": ("a.txt", b"What is my balance?", "text/plain")},
            headers=demo,
        ).status_code
        for _ in range(3)
    ]
    routes_voice._listen_limit = routes_voice.RateLimiter(limit=30)
    assert codes == [200, 200, 429]


@POSTGRES_ONLY
def test_parallel_confirms_cannot_pass_the_daily_limit(
    client: TestClient, demo: dict[str, str]
) -> None:
    _set(client, DEMO_PHONE, daily_limit_kobo=3_000_00)
    first, second = _stage(client, demo, 2000), _stage(client, demo, 2000)
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda pid: _confirm(client, demo, pid).status_code, [first, second])
        )
    assert sorted(results) == [200, 422]


@POSTGRES_ONLY
def test_parallel_wrong_pins_are_all_counted(client: TestClient, demo: dict[str, str]) -> None:
    payments = [_stage(client, demo, 100) for _ in range(6)]
    with ThreadPoolExecutor(6) as pool:
        codes = list(
            pool.map(lambda pid: _confirm(client, demo, pid, pin="0000").status_code, payments)
        )
    # Exactly three wrong tries are allowed before the lock, however they arrive.
    assert codes.count(401) == 2
    assert codes.count(423) == 4


def test_demo_account_cannot_be_spoiled(client: TestClient, demo: dict[str, str]) -> None:
    assert (
        client.put(
            "/v1/users/me/pin", json={"pin": "4826", "current_pin": "1357"}, headers=demo
        ).json()["code"]
        == "demo_locked"
    )
    contact = client.get("/v1/beneficiaries", headers=demo).json()[0]
    assert client.delete(f"/v1/beneficiaries/{contact['id']}", headers=demo).status_code == 403
    helper = {
        "name": "X",
        "phone": HELPER_PHONE,
        "daily_limit_kobo": 100_00,
        "scopes": ["view_balance"],
        "pin": "1357",
    }
    assert client.post("/v1/helpers", json=helper, headers=demo).status_code == 403


def test_demo_account_resets(client: TestClient, demo: dict[str, str], settings) -> None:
    from nairavoice.demo import reset_demo

    _confirm(client, demo, _stage(client, demo, 5000))
    client.post(
        "/v1/beneficiaries",
        json={"nickname": "Stranger", "account_number": "0698765432", "bank_code": "044"},
        headers=demo,
    )
    assert client.get("/v1/accounts/me/balance", headers=demo).json()["balance_kobo"] == 11_500_00
    with client.app.state.db.session() as session:
        reset_demo(session, settings)
    assert client.get("/v1/accounts/me/balance", headers=demo).json()["balance_kobo"] == 16_510_00
    assert sorted(c["nickname"] for c in client.get("/v1/beneficiaries", headers=demo).json()) == [
        "Bisi",
        "Bisi",
        "Mama Nkechi",
    ]
    with client.app.state.db.session() as session:
        from sqlalchemy import func, select

        from nairavoice.bank.sandbox_models import SandboxLedgerEntry

        assert session.scalar(select(func.sum(SandboxLedgerEntry.amount_kobo))) == 0


def test_stale_demo_resets_at_sign_in(client: TestClient, demo: dict[str, str]) -> None:
    from nairavoice.models import AuditEvent

    _confirm(client, demo, _stage(client, demo, 1000))
    with client.app.state.db.session() as session:
        for event in session.query(AuditEvent).filter_by(action="demo_reset"):
            event.created_at = utcnow() - timedelta(hours=7)
    again = sign_in(client, DEMO_PHONE)
    assert client.get("/v1/accounts/me/balance", headers=again).json()["balance_kobo"] == 16_510_00


def test_every_new_tester_gets_their_own_copy(client: TestClient) -> None:
    mine = sign_in(client, "08077778888")
    names = sorted(c["nickname"] for c in client.get("/v1/beneficiaries", headers=mine).json())
    assert names == ["Bisi", "Bisi", "Mama Nkechi"]
    assert client.get("/v1/accounts/me/balance", headers=mine).json()["balance_kobo"] == 50_000_00


def test_missing_keys_fall_back_to_the_built_in_options() -> None:
    from nairavoice.config import BankAdapterName, Settings, SpeechProviderName

    settings = Settings(
        bank_adapter=BankAdapterName.FLUTTERWAVE,
        flutterwave_secret_key=None,
        speech_provider=SpeechProviderName.YARNGPT,
        speech_api_key=None,
    )
    assert settings.bank_adapter is BankAdapterName.SANDBOX
    assert settings.speech_provider is SpeechProviderName.MOCK

    keyed = Settings(
        bank_adapter=BankAdapterName.FLUTTERWAVE,
        flutterwave_secret_key="FLWSECK_TEST-x",
        speech_provider=SpeechProviderName.YARNGPT,
        speech_api_key="sk_test",
    )
    assert keyed.bank_adapter is BankAdapterName.FLUTTERWAVE
    assert keyed.speech_provider is SpeechProviderName.YARNGPT
