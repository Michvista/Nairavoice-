from fastapi.testclient import TestClient

from tests.conftest import BISI_ADEYEMI, HELPER_PHONE, sign_in


def test_message_check(client: TestClient, demo: dict[str, str]) -> None:
    body = {"text": "Your BVN is blocked. Reply with your BVN to unblock", "sender": "08012345678"}
    result = client.post("/v1/messages/check", json=body, headers=demo).json()
    assert result["risk"] == "high"
    assert result["speech"]["text"].startswith("Careful. This message asks for your BVN.")
    safe = client.post(
        "/v1/messages/check", json={"text": "Credit Alert NGN5,000"}, headers=demo
    ).json()
    assert safe["risk"] == "low"
    assert safe["speech"]["key"] == "scam_low"


def _add_helper(client: TestClient, demo: dict[str, str], pin: str, scopes: list[str]):
    return client.post(
        "/v1/helpers",
        json={
            "name": "Tunde",
            "phone": HELPER_PHONE,
            "daily_limit_kobo": 5_000_00,
            "scopes": scopes,
            "pin": pin,
        },
        headers=demo,
    )


def test_helper_requests_and_only_user_approves(
    client: TestClient, owner: dict[str, str], demo_pin: str
) -> None:
    added = _add_helper(client, owner, demo_pin, ["request_transfer", "view_balance"])
    assert added.status_code == 201
    helper_id = added.json()["id"]

    tunde = sign_in(client, HELPER_PHONE)
    helping = client.get("/v1/helping", headers=tunde).json()
    assert helping[0]["helper_id"] == helper_id
    assert (
        client.get(f"/v1/helping/{helper_id}/balance", headers=tunde).json()["balance_kobo"]
        == 50_000_00
    )

    request = client.post(
        f"/v1/helping/{helper_id}/transfers",
        json={**BISI_ADEYEMI, "amount_kobo": 2_000_00},
        headers=tunde,
    )
    assert request.status_code == 201
    payment_id = request.json()["id"]
    assert request.json()["requested_by_helper"] is True

    # The helper can never approve, even with the right PIN.
    client.put("/v1/users/me/pin", json={"pin": demo_pin}, headers=tunde)
    denied = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=tunde
    )
    assert denied.status_code == 404

    pending = client.get("/v1/transfers/pending", headers=owner).json()
    assert pending[0]["speech"]["text"].startswith(
        "Tunde wants to send two thousand naira to BISI ADEYEMI"
    )
    approved = client.post(
        f"/v1/transfers/{payment_id}/confirm", json={"pin": demo_pin}, headers=owner
    )
    assert approved.status_code == 200

    log = client.get("/v1/helpers/log", headers=owner).json()
    assert {(a["action"], a["status"]) for a in log} == {
        ("view_balance", "done"),
        ("request_transfer", "approved"),
    }


def test_helper_limit_and_scope(client: TestClient, owner: dict[str, str], demo_pin: str) -> None:
    helper_id = _add_helper(client, owner, demo_pin, ["request_transfer"]).json()["id"]
    tunde = sign_in(client, HELPER_PHONE)
    assert client.get(f"/v1/helping/{helper_id}/balance", headers=tunde).status_code == 403
    too_much = client.post(
        f"/v1/helping/{helper_id}/transfers",
        json={**BISI_ADEYEMI, "amount_kobo": 6_000_00},
        headers=tunde,
    )
    assert too_much.status_code == 422


def test_remove_helper_needs_no_pin_and_takes_effect(
    client: TestClient, owner: dict[str, str], demo_pin: str
) -> None:
    helper_id = _add_helper(client, owner, demo_pin, ["view_balance"]).json()["id"]
    removed = client.delete(f"/v1/helpers/{helper_id}", headers=owner)
    assert removed.json()["speech"]["text"] == "Your helper has been removed."
    tunde = sign_in(client, HELPER_PHONE)
    assert client.get(f"/v1/helping/{helper_id}/balance", headers=tunde).status_code == 404


def test_adding_helper_needs_pin(client: TestClient, owner: dict[str, str]) -> None:
    assert _add_helper(client, owner, "9999", ["view_balance"]).status_code == 401


def test_only_one_helper(client: TestClient, owner: dict[str, str], demo_pin: str) -> None:
    assert _add_helper(client, owner, demo_pin, ["view_balance"]).status_code == 201
    assert _add_helper(client, owner, demo_pin, ["view_balance"]).status_code == 409


def test_voice_command_with_mock_provider(client: TestClient, demo: dict[str, str]) -> None:
    response = client.post(
        "/v1/voice/command",
        files={"audio": ("cmd.txt", b"What is my balance?", "text/plain")},
        data={"language": "en"},
        headers=demo,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["transcript"]["text"] == "What is my balance?"
    assert body["result"]["intent"] == "check_balance"
    assert set(body["timings_ms"]) == {"transcribe", "parse"}


def test_synthesize_returns_audio(client: TestClient, demo: dict[str, str]) -> None:
    response = client.post("/v1/speech/synthesize", json={"text": "Hello"}, headers=demo)
    assert response.headers["content-type"] == "audio/wav"
    assert response.content[:4] == b"RIFF"


def test_prompt_catalogue_marks_cacheable(client: TestClient) -> None:
    prompts = client.get("/v1/prompts/en").json()["prompts"]
    assert prompts["cancelled"]["cacheable"] is True
    assert prompts["balance"]["cacheable"] is False
    yoruba = client.get("/v1/prompts/yo").json()["prompts"]
    assert yoruba["cancelled"]["text"] == "Cancelled. No money moved."
    assert client.get("/v1/prompts/fr").status_code == 404
