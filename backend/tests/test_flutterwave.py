"""NairaVoice wallets with Flutterwave rails, against a fake Flutterwave that
returns the shapes in Flutterwave's v3 OpenAPI spec."""

from __future__ import annotations

import json
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from nairavoice.bank.flutterwave import FlutterwaveClient
from nairavoice.config import BankAdapterName, Settings
from nairavoice.main import create_app
from tests.conftest import DEMO_PHONE, TEST_DATABASE_URL, sign_in

HASH = "s3cret-hash"
ACCESS_TEST = {"account_number": "0690000031", "bank_code": "044"}


def ok(data: object, message: str = "ok") -> httpx.Response:
    return httpx.Response(200, json={"status": "success", "message": message, "data": data})


class FakeFlutterwave:
    def __init__(self) -> None:
        self.requests: list[tuple[str, str, dict]] = []
        self.refuse_transfers = False
        self.transfer_status = "SUCCESSFUL"
        self.charges: dict[int, dict] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        self.requests.append((request.method, request.url.path, body))
        path = request.url.path
        if path == "/v3/banks/NG":
            return ok(
                [
                    {"id": 1, "code": "044", "name": "Access Bank"},
                    {"id": 2, "code": "057", "name": "Zenith Bank"},
                ]
            )
        if path == "/v3/accounts/resolve":
            if body["account_number"] == "0690000031":
                return ok({"account_name": "Forrest Green", "account_number": "0690000031"})
            return httpx.Response(
                400,
                json={
                    "status": "error",
                    "message": "Sorry, recipient account could not be validated",
                    "data": None,
                },
            )
        if path == "/v3/transfers" and request.method == "POST":
            if self.refuse_transfers:
                return httpx.Response(
                    400, json={"status": "error", "message": "Insufficient balance", "data": None}
                )
            return ok(
                {
                    "id": 621922,
                    "status": "NEW",
                    "reference": body["reference"],
                    "amount": body["amount"],
                    "complete_message": "",
                }
            )
        if path == "/v3/transfers/621922":
            return ok({"id": 621922, "status": self.transfer_status, "complete_message": "Done"})
        if path == "/v3/virtual-account-numbers":
            return ok(
                {
                    "response_code": "02",
                    "order_ref": "URF_1",
                    "account_number": "0067100155",
                    "bank_name": "Mock Bank",
                    "flw_ref": "MockFLWRef",
                }
            )
        if path.startswith("/v3/transactions/") and path.endswith("/verify"):
            charge = self.charges.get(int(path.split("/")[3]))
            if charge is None:
                return httpx.Response(
                    400,
                    json={
                        "status": "error",
                        "message": "No transaction was found for this id",
                        "data": None,
                    },
                )
            return ok(charge)
        return httpx.Response(404, json={"status": "error", "message": "not mocked"})

    def calls(self, path: str) -> list[dict]:
        return [body for _, p, body in self.requests if p == path]


@pytest.fixture
def fake() -> FakeFlutterwave:
    return FakeFlutterwave()


@pytest.fixture
def client(fake: FakeFlutterwave) -> Iterator[TestClient]:
    settings = Settings(
        database_url=TEST_DATABASE_URL,
        bank_adapter=BankAdapterName.FLUTTERWAVE,
        flutterwave_secret_key="FLWSECK_TEST-abc-X",
        flutterwave_webhook_hash=HASH,
        flutterwave_bvn="12345678901",
    )
    if not TEST_DATABASE_URL.startswith("sqlite"):
        from nairavoice.db import Base, Database

        database = Database(TEST_DATABASE_URL)
        Base.metadata.drop_all(database.engine)
        database.create_all()
        database.engine.dispose()
    with TestClient(create_app(settings)) as test_client:
        transport = httpx.Client(
            base_url="https://api.flutterwave.com", transport=httpx.MockTransport(fake)
        )
        test_client.app.state.flutterwave = FlutterwaveClient(
            "FLWSECK_TEST-abc-X", client=transport
        )
        yield test_client


def _balance(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/v1/accounts/me/balance", headers=headers).json()["balance_kobo"]


def _pay_outside(client: TestClient, headers: dict[str, str], naira: int = 2000):
    payment = client.post(
        "/v1/transfers", json={**ACCESS_TEST, "amount_kobo": naira * 100}, headers=headers
    ).json()
    return (
        client.post(
            f"/v1/transfers/{payment['id']}/confirm", json={"pin": "1357"}, headers=headers
        ),
        payment,
    )


def _webhook(client: TestClient, event: str, data: dict, secret: str = HASH):
    return client.post(
        "/v1/webhooks/flutterwave",
        json={"event": event, "data": data},
        headers={"verif-hash": secret},
    )


def test_new_users_get_a_nairavoice_wallet(client: TestClient) -> None:
    headers = sign_in(client, "08061112222")
    account = client.get("/v1/accounts/me", headers=headers).json()
    assert account["bank_code"] == "NVW"
    assert account["bank_name"] == "NairaVoice Wallet"
    assert account["provider"] == "flutterwave"
    assert account["balance_kobo"] == 50_000_00
    assert account["funding"]["account_number"] == "0067100155"
    assert account["funding"]["note"] == "Test mode: no real money moves."


def test_bank_list_and_real_name_check(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, DEMO_PHONE)
    names = [b["name"] for b in client.get("/v1/banks", headers=headers).json()]
    assert names == ["NairaVoice Wallet", "Access Bank", "Zenith Bank"]
    found = client.post("/v1/transfers/enquiry", json=ACCESS_TEST, headers=headers).json()
    assert found["account_name"] == "FORREST GREEN"
    assert found["bank_name"] == "Access Bank"
    missing = client.post(
        "/v1/transfers/enquiry",
        json={"account_number": "0690000099", "bank_code": "044"},
        headers=headers,
    )
    assert missing.status_code == 404


def test_outside_transfer_goes_through_flutterwave(
    client: TestClient, fake: FakeFlutterwave
) -> None:
    headers = sign_in(client, DEMO_PHONE)
    before = _balance(client, headers)
    done, payment = _pay_outside(client, headers)
    assert done.status_code == 200
    assert payment["speech"]["text"].startswith(
        "New account 06 90 00 00 31. Name FORREST GREEN, Access Bank."
    )
    sent = fake.calls("/v3/transfers")
    assert len(sent) == 1
    assert (
        sent[0]["account_bank"] == "044"
        and sent[0]["amount"] == 2000.0
        and sent[0]["currency"] == "NGN"
    )
    assert sent[0]["reference"].endswith("_PMCKDU_1")  # test mode: settles as a success
    assert _balance(client, headers) == before - 2_010_00
    # Confirming again never sends a second transfer.
    client.post(f"/v1/transfers/{payment['id']}/confirm", json={"pin": "1357"}, headers=headers)
    assert len(fake.calls("/v3/transfers")) == 1


def test_refused_transfer_gives_the_money_back(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, DEMO_PHONE)
    before = _balance(client, headers)
    fake.refuse_transfers = True
    done, _ = _pay_outside(client, headers)
    assert done.status_code == 503
    assert done.json()["speech"]["key"] == "no_network"
    assert _balance(client, headers) == before


def test_failed_transfer_webhook_reverses_once(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, DEMO_PHONE)
    before = _balance(client, headers)
    _pay_outside(client, headers)
    reference = fake.calls("/v3/transfers")[0]["reference"]
    fake.transfer_status = "FAILED"
    event = {"id": 621922, "reference": reference, "status": "FAILED"}
    assert _webhook(client, "transfer.completed", event).status_code == 200
    assert _balance(client, headers) == before  # amount and fee returned
    _webhook(client, "transfer.completed", event)
    assert _balance(client, headers) == before  # a repeated webhook changes nothing
    history = client.get("/v1/accounts/me/transactions?limit=10", headers=headers).json()["items"]
    assert [i["counterparty"] for i in history[:2]] == [
        "Transfer fee returned",
        "Returned: FORREST GREEN",
    ]


def test_webhook_body_is_not_trusted(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, DEMO_PHONE)
    before = _balance(client, headers)
    _pay_outside(client, headers)
    reference = fake.calls("/v3/transfers")[0]["reference"]
    # The body claims failure but Flutterwave's API says it succeeded.
    _webhook(
        client, "transfer.completed", {"id": 621922, "reference": reference, "status": "FAILED"}
    )
    assert _balance(client, headers) == before - 2_010_00


def test_webhook_needs_the_secret_hash(client: TestClient) -> None:
    assert _webhook(client, "charge.completed", {"id": 1}, secret="wrong").status_code == 403
    response = client.post(
        "/v1/webhooks/flutterwave", json={"event": "charge.completed", "data": {"id": 1}}
    )
    assert response.status_code == 403


def test_wallet_to_wallet_needs_no_flutterwave(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, DEMO_PHONE)
    payment = client.post(
        "/v1/transfers",
        json={"account_number": "0234567891", "bank_code": "058", "amount_kobo": 500_00},
        headers=headers,
    ).json()
    done = client.post(
        f"/v1/transfers/{payment['id']}/confirm", json={"pin": "1357"}, headers=headers
    )
    assert done.status_code == 200
    assert fake.calls("/v3/transfers") == []
    assert fake.calls("/v3/accounts/resolve") == []


def test_deposit_is_verified_and_credited_once(client: TestClient, fake: FakeFlutterwave) -> None:
    headers = sign_in(client, "08061113333")
    account = client.get("/v1/accounts/me", headers=headers).json()
    me = client.get("/v1/users/me", headers=headers).json()
    tx_ref = f"nvw-{me['id']}"
    fake.charges[777] = {
        "id": 777,
        "status": "successful",
        "currency": "NGN",
        "amount": 1500,
        "amount_settled": 1500,
        "tx_ref": tx_ref,
    }
    fake.charges[778] = {
        "id": 778,
        "status": "failed",
        "currency": "NGN",
        "amount": 9000,
        "tx_ref": tx_ref,
    }
    # The body claims a huge amount; only the verified amount counts.
    _webhook(client, "charge.completed", {"id": 777, "amount": 999999, "status": "successful"})
    _webhook(client, "charge.completed", {"id": 777})
    _webhook(client, "charge.completed", {"id": 778, "status": "successful"})
    _webhook(client, "charge.completed", {"id": 999})
    assert _balance(client, headers) == account["balance_kobo"] + 1_500_00
    history = client.get("/v1/accounts/me/transactions?limit=1", headers=headers).json()["items"]
    assert history[0]["counterparty"] == "Money added by bank transfer"
    assert history[0]["direction"] == "credit"


def test_without_a_key_everything_inside_still_works(client: TestClient) -> None:
    client.app.state.flutterwave = FlutterwaveClient(None)
    headers = sign_in(client, DEMO_PHONE)
    assert client.get("/v1/accounts/me", headers=headers).json()["funding"] is None
    assert [b["name"] for b in client.get("/v1/banks", headers=headers).json()] == [
        "NairaVoice Wallet"
    ]
    response = client.post(
        "/v1/transfers", json={**ACCESS_TEST, "amount_kobo": 100_00}, headers=headers
    )
    assert response.status_code == 503
