"""Runtime configuration.

Every setting comes from the environment (prefix NV_) so the same image runs in
local development, CI and the hosted demo. No secrets live in the repository.
"""

import logging
from enum import StrEnum
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class SpeechProviderName(StrEnum):
    MOCK = "mock"
    YARNGPT = "yarngpt"
    SPITCH = "spitch"
    NAIJALINGO = "naijalingo"


class BankAdapterName(StrEnum):
    SANDBOX = "sandbox"
    FLUTTERWAVE = "flutterwave"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NV_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./nairavoice.db"

    speech_provider: SpeechProviderName = SpeechProviderName.MOCK
    speech_api_key: str | None = None
    speech_api_base_url: str | None = None
    # Voice per language code, as JSON: NV_SPEECH_VOICES='{"yo": "idera", "en": "umar"}'.
    # Omitted languages use the provider's default voice.
    speech_voices: dict[str, str] = Field(default_factory=dict)

    bank_adapter: BankAdapterName = BankAdapterName.SANDBOX
    seed_sandbox: bool = True

    # Flutterwave (NV_BANK_ADAPTER=flutterwave). Test keys start FLWSECK_TEST.
    flutterwave_secret_key: str | None = None
    flutterwave_base_url: str = "https://api.flutterwave.com"
    # The secret hash set in the Flutterwave dashboard under Webhooks.
    flutterwave_webhook_hash: str | None = None
    # BVN for permanent virtual accounts. Real users must give their own;
    # in test mode any test BVN Flutterwave accepts.
    flutterwave_bvn: str | None = None
    # Test credit given to new wallets so testers can try payments at once.
    # Set to 0 when real money is involved.
    wallet_opening_balance_kobo: int = 50_000_00

    # Sandbox sign in. When true the OTP is returned in the response so judges
    # and testers can sign in without a real SMS gateway. Never true in a pilot.
    expose_sandbox_otp: bool = True
    otp_ttl_seconds: int = 300
    session_ttl_hours: int = 24 * 7

    # Money rules (amounts in kobo).
    default_second_confirm_limit_kobo: int = 20_000_00
    default_daily_limit_kobo: int = 200_000_00
    transfer_fee_kobo: int = 10_00
    pending_transfer_ttl_seconds: int = 300
    max_transfers_per_minute: int = 3

    # PIN lockout.
    max_pin_attempts: int = 3
    pin_lockout_minutes: int = 10

    # Folder with the built web app (web/build). Served at / when set.
    web_dir: str | None = None

    # Naira Eye on the server, for the web app. The same file the Android app ships.
    note_model_path: str | None = None
    note_confidence_threshold: float = Field(default=0.86, ge=0, le=1)

    # Speak the unreviewed Yoruba, Hausa and Igbo drafts in prompts/drafts.
    # For demos only; every reply from a draft is marked draft: true.
    use_draft_prompts: bool = False

    intent_confidence_threshold: float = Field(default=0.7, ge=0, le=1)

    @field_validator("database_url")
    @classmethod
    def _use_psycopg(cls, value: str) -> str:
        """Hosts such as Render give postgres:// or postgresql:// URLs; use psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @model_validator(mode="after")
    def _fall_back_without_keys(self) -> "Settings":
        """Run with the built in options when a provider's key is missing.

        A deploy that turns on Flutterwave or a speech provider before the key
        is added still works: the sandbox bank and the phone's own voice take
        over, and the log says which key to add.
        """
        if self.bank_adapter is BankAdapterName.FLUTTERWAVE and not self.flutterwave_secret_key:
            logger.warning("NV_FLUTTERWAVE_SECRET_KEY is not set: using the sandbox bank instead")
            self.bank_adapter = BankAdapterName.SANDBOX
        if self.speech_provider is not SpeechProviderName.MOCK and not self.speech_api_key:
            logger.warning(
                "NV_SPEECH_API_KEY is not set: speech falls back to the phone's own voice"
            )
            self.speech_provider = SpeechProviderName.MOCK
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
