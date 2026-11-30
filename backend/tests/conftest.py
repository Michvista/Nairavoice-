from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nairavoice.config import Settings
from nairavoice.db import Base, Database
from nairavoice.demo import DEMO_PIN
from nairavoice.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"

DEMO_PHONE = "08030000001"
HELPER_PHONE = "08030000002"
BISI_ADEYEMI = {"account_number": "0234567891", "bank_code": "058"}


# Set NV_TEST_DATABASE_URL to run the suite against PostgreSQL (CI does).
TEST_DATABASE_URL = os.environ.get("NV_TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def settings() -> Settings:
    return Settings(database_url=TEST_DATABASE_URL, seed_sandbox=True, expose_sandbox_otp=True)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    if not TEST_DATABASE_URL.startswith("sqlite"):
        database = Database(TEST_DATABASE_URL)
        Base.metadata.drop_all(database.engine)
        database.create_all()
        database.engine.dispose()
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def sign_in(client: TestClient, phone: str) -> dict[str, str]:
    otp = client.post("/v1/auth/otp", json={"phone": phone}).json()["sandbox_otp"]
    token = client.post("/v1/auth/verify", json={"phone": phone, "code": otp}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def demo(client: TestClient) -> dict[str, str]:
    return sign_in(client, DEMO_PHONE)


@pytest.fixture
def demo_pin() -> str:
    return DEMO_PIN


OWNER_PHONE = "08055550001"


@pytest.fixture
def owner(client: TestClient) -> dict[str, str]:
    """A tester's own account (not the shared demo): ₦50,000 and PIN 1357."""
    headers = sign_in(client, OWNER_PHONE)
    client.put("/v1/users/me/pin", json={"pin": DEMO_PIN}, headers=headers)
    return headers
