from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from nairavoice.bank.sandbox_models import SandboxLedgerEntry
from nairavoice.db import utcnow
from nairavoice.models import AuditEvent, Payment
from tests.conftest import BISI_ADEYEMI, sign_in


def _balance(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/v1/accounts/me/balance", headers=headers).json()["balance_kobo"]


def _create(client: TestClient, headers: dict[str, str], naira: int, to: dict | None = None):
    body = {**(to or BISI_ADEYEMI), "amount_kobo": naira * 100}
    return client.post("/v1/transfers", json=body, headers=headers)


def test_demo_journey(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    parsed = client.post(
        "/v1/intent/parse", json={"text": "Send two thousand to Bisi"}, headers=demo
    )
    result = parsed.json()
    assert result["intent"] == "send_money"
    assert len(result["recipient_matches"]) == 2
    assert result["speech"]["key"] == "recipient_choice"
    assert "Bisi Adeyemi, GTBank" in result["speech"]["text"]

    created = _create(client, demo, 2000)
    assert created.status_code == 201
    payment = created.json()
    assert payment["status"] == "pending"
    assert payment["speech"]["text"] == (
        "Send two thousand naira to BISI ADEYEMI at GTBank. Fee ten naira. Enter your PIN."
    )
    # Nothing moves before the PIN.
    assert _balance(client, demo) == 16_510_00

    done = client.post(
        f"/v1/transfers/{payment['id']}/confirm", json={"pin": demo_pin}, headers=demo
    )
    assert done.status_code == 200
    assert done.json()["speech"]["text"] == (
        "Done. Two thousand naira sent to BISI ADEYEMI. "
        "Your balance is fourteen thousand, five hundred naira."
    )
    assert _balance(client, demo) == 14_500_00


def test_confirm_is_idempotent(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    payment_id = _create(client, demo, 1000).json()["id"]
    for _ in range(3):
        response = client.post(
            f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo
        )
        assert response.status_code == 200
    assert _balance(client, demo) == 16_510_00 - 1_010_00


def test_ledger_is_balanced(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    payment_id = _create(client, demo, 3000).json()["id"]
    client.post(f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo)
    with client.app.state.db.session() as session:
        total = session.scalar(select(func.sum(SandboxLedgerEntry.amount_kobo)))
        assert total == 0
        audit = session.scalars(select(AuditEvent.action)).all()
        assert "transfer_completed" in audit


def test_new_recipient_reads_account_in_pairs(client: TestClient, demo: dict[str, str]) -> None:
    payment = _create(
        client, demo, 500, {"account_number": "2034567812", "bank_code": "033"}
    ).json()
    assert payment["is_new_recipient"] is False  # Mama Nkechi is a saved contact
    unknown = client.post(
        "/v1/transfers/enquiry",
        json={"account_number": "0698765432", "bank_code": "044"},
        headers=demo,
    )
    assert unknown.json()["account_name"] == "TUNDE BAKARE"
    fresh = _create(client, demo, 500, {"account_number": "0698765432", "bank_code": "044"}).json()
    assert fresh["is_new_recipient"] is True
    assert "06 98 76 54 32" in fresh["speech"]["text"]


def test_unknown_account(client: TestClient, demo: dict[str, str]) -> None:
    response = _create(client, demo, 500, {"account_number": "1111111111", "bank_code": "058"})
    assert response.status_code == 404
    assert response.json()["speech"]["key"] == "account_not_found"


def test_wrong_pin_then_lockout(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    payment_id = _create(client, demo, 1000).json()["id"]
    url = f"/v1/transfers/{payment_id}/confirm"
    first = client.post(url, json={"pin": "0000"}, headers=demo)
    assert first.status_code == 401
    assert first.json()["speech"]["text"] == "Wrong PIN. 2 tries left."
    client.post(url, json={"pin": "0000"}, headers=demo)
    locked = client.post(url, json={"pin": "0000"}, headers=demo)
    assert locked.status_code == 423
    assert "10 minutes" in locked.json()["speech"]["text"]
    # The right PIN is refused while locked.
    assert client.post(url, json={"pin": demo_pin}, headers=demo).status_code == 423
    assert _balance(client, demo) == 16_510_00


def test_second_confirm_above_limit(client: TestClient, demo_pin: str) -> None:
    headers = sign_in(client, "08055554444")  # new sandbox customer with 50,000 naira
    client.put("/v1/users/me/pin", json={"pin": demo_pin}, headers=headers)
    payment = _create(client, headers, 25_000).json()
    assert payment["requires_second_confirm"] is True
    assert "above your limit" in payment["second_confirm_speech"]["text"]
    url = f"/v1/transfers/{payment['id']}/confirm"
    assert client.post(url, json={"pin": demo_pin}, headers=headers).status_code == 409
    ok = client.post(url, json={"pin": demo_pin, "second_confirmation": True}, headers=headers)
    assert ok.status_code == 200


def test_insufficient_funds_fails_payment(
    client: TestClient, demo: dict[str, str], demo_pin: str
) -> None:
    payment_id = _create(client, demo, 16_510).json()["id"]  # fee makes it too much
    response = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo
    )
    assert response.status_code == 422
    assert response.json()["code"] == "insufficient_funds"
    with client.app.state.db.session() as session:
        assert session.get(Payment, payment_id).status == "failed"


def test_cancel_moves_nothing(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    payment_id = _create(client, demo, 1000).json()["id"]
    cancelled = client.post(f"/v1/transfers/{payment_id}/cancel", headers=demo).json()
    assert cancelled["speech"]["text"] == "Cancelled. No money moved."
    response = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo
    )
    assert response.status_code == 409
    assert _balance(client, demo) == 16_510_00


def test_expired_payment(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    payment_id = _create(client, demo, 1000).json()["id"]
    with client.app.state.db.session() as session:
        session.get(Payment, payment_id).expires_at = utcnow() - timedelta(seconds=1)
    response = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo
    )
    assert response.status_code == 410
    with client.app.state.db.session() as session:
        assert session.get(Payment, payment_id).status == "expired"


def test_rate_limit(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    statuses = []
    for _ in range(4):
        payment_id = _create(client, demo, 100).json()["id"]
        statuses.append(
            client.post(
                f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo
            ).status_code
        )
    assert statuses == [200, 200, 200, 429]


def test_other_users_cannot_see_or_confirm(
    client: TestClient, demo: dict[str, str], demo_pin: str
) -> None:
    payment_id = _create(client, demo, 1000).json()["id"]
    stranger = sign_in(client, "08066665555")
    client.put("/v1/users/me/pin", json={"pin": demo_pin}, headers=stranger)
    response = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=stranger
    )
    assert response.status_code == 404


def test_cannot_send_to_self(client: TestClient, demo: dict[str, str]) -> None:
    response = _create(client, demo, 100, {"account_number": "0123456789", "bank_code": "058"})
    assert response.status_code == 422


def test_airtime(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    created = client.post(
        "/v1/airtime", json={"amount_kobo": 500_00, "network": "mtn"}, headers=demo
    ).json()
    assert created["speech"]["text"].startswith("Buy five hundred naira MTN airtime")
    done = client.post(
        f"/v1/transfers/{created['id']}/confirm", json={"pin": demo_pin}, headers=demo
    ).json()
    assert done["speech"]["key"] == "airtime_done"
    assert _balance(client, demo) == 16_010_00


def test_transactions_are_spoken(client: TestClient, demo: dict[str, str], demo_pin: str) -> None:
    empty = client.get("/v1/accounts/me/transactions", headers=demo).json()
    assert empty["speech"]["key"] == "no_transactions"
    payment_id = _create(client, demo, 1200).json()["id"]
    client.post(f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=demo)
    items = client.get("/v1/accounts/me/transactions?limit=5", headers=demo).json()["items"]
    assert [i["amount_kobo"] for i in items] == [10_00, 1_200_00]
    assert items[1]["speech"]["text"].startswith(
        "One thousand, two hundred naira to Bisi Adeyemi, today"
    )


def test_save_beneficiary(client: TestClient, demo: dict[str, str]) -> None:
    saved = client.post(
        "/v1/beneficiaries",
        json={"nickname": "Tunde", "account_number": "0698765432", "bank_code": "044"},
        headers=demo,
    )
    assert saved.status_code == 201
    assert saved.json()["account_name"] == "TUNDE BAKARE"
    parsed = client.post("/v1/intent/parse", json={"text": "send 2k to tunde"}, headers=demo).json()
    assert [m["account_name"] for m in parsed["recipient_matches"]] == ["TUNDE BAKARE"]
    assert parsed["speech"] is None


def test_account_summary(client: TestClient, demo: dict[str, str]) -> None:
    body = client.get("/v1/accounts/me", headers=demo).json()
    assert body["account_name"] == "AMINA BELLO"
    assert body["bank_name"] == "GTBank"
    assert body["balance_kobo"] == 16_510_00
    assert body["provider"] == "sandbox"
    assert body["funding"] is None
