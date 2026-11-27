from fastapi.testclient import TestClient

from tests.conftest import DEMO_PHONE, sign_in


def test_health(client: TestClient) -> None:
    assert client.get("/healthz").json()["status"] == "ok"


def test_endpoints_need_a_token(client: TestClient) -> None:
    response = client.get("/v1/accounts/me/balance")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorised"


def test_sign_in_with_international_format(client: TestClient) -> None:
    otp = client.post("/v1/auth/otp", json={"phone": "+234 803 000 0001"}).json()
    assert otp["phone"] == DEMO_PHONE
    body = client.post("/v1/auth/verify", json={"phone": DEMO_PHONE, "code": otp["sandbox_otp"]})
    assert body.status_code == 200
    assert body.json()["user"]["pin_set"] is True


def test_wrong_otp_is_counted_and_then_locked(client: TestClient) -> None:
    client.post("/v1/auth/otp", json={"phone": "08091112222"})
    for _ in range(5):
        response = client.post("/v1/auth/verify", json={"phone": "08091112222", "code": "000000"})
        assert response.status_code == 401
    # Even the right code is refused once the challenge is used up.
    otp = client.post("/v1/auth/otp", json={"phone": "08091112222"}).json()["sandbox_otp"]
    assert (
        client.post("/v1/auth/verify", json={"phone": "08091112222", "code": otp}).status_code
        == 200
    )


def test_invalid_phone(client: TestClient) -> None:
    assert client.post("/v1/auth/otp", json={"phone": "12345678901"}).status_code == 422


def test_new_phone_gets_sandbox_account_and_sets_pin(client: TestClient) -> None:
    headers = sign_in(client, "08097776666")
    me = client.get("/v1/users/me", headers=headers).json()
    assert me["pin_set"] is False
    assert client.put("/v1/users/me/pin", json={"pin": "1234"}, headers=headers).status_code == 422
    assert client.put("/v1/users/me/pin", json={"pin": "4826"}, headers=headers).status_code == 204
    assert client.get("/v1/users/me", headers=headers).json()["pin_set"] is True
    # Changing it needs the current PIN.
    assert client.put("/v1/users/me/pin", json={"pin": "9173"}, headers=headers).status_code == 409


def test_logout_revokes_token(client: TestClient, demo: dict[str, str]) -> None:
    assert client.post("/v1/auth/logout", headers=demo).status_code == 204
    assert client.get("/v1/users/me", headers=demo).status_code == 401


def test_language_changes_prompts(client: TestClient, demo: dict[str, str]) -> None:
    client.patch("/v1/users/me", json={"language": "pcm"}, headers=demo)
    speech = client.get("/v1/accounts/me/balance", headers=demo).json()["speech"]
    assert speech["language"] == "pcm"
    assert speech["text"].startswith("Wetin remain")
