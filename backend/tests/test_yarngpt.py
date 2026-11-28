"""YarnGPT adapter against a fake server that follows the documented API."""

import json

import httpx
import pytest

from nairavoice.config import Settings, SpeechProviderName
from nairavoice.errors import ProviderUnavailable
from nairavoice.speech import build_speech_provider
from nairavoice.speech.yarngpt import YarnGptProvider

KEY = "sk_live_test.key"


def _provider(handler, **kwargs) -> YarnGptProvider:
    client = httpx.Client(base_url="https://api.yarngpt.ai", transport=httpx.MockTransport(handler))
    return YarnGptProvider(KEY, client=client, sleep=lambda _: None, **kwargs)


def test_transcribe_uploads_then_polls() -> None:
    seen = []
    polls = iter(["queued", "processing", "completed"])

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["Authorization"] == f"Bearer {KEY}"
        if request.method == "POST":
            assert request.url.path == "/api/v1/asr"
            assert request.headers["Idempotency-Key"]
            assert b'name="file"' in request.content
            return httpx.Response(202, json={"job_id": "job1", "status": "queued"})
        assert request.url.path == "/api/v1/asr/job1"
        status = next(polls)
        body = {"status": status}
        if status == "completed":
            body["transcript"] = "  Send two thousand to Bisi "
        return httpx.Response(200, json=body)

    result = _provider(handler).transcribe(b"OggS...", "yo", "audio/ogg")
    assert result.text == "Send two thousand to Bisi"
    assert result.provider == "yarngpt"
    assert result.language == "yo"
    assert len(seen) == 4


def test_failed_job_is_provider_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(202, json={"job_id": "j", "status": "queued"})
        return httpx.Response(200, json={"status": "failed", "error_code": "AUDIO_UNREADABLE"})

    with pytest.raises(ProviderUnavailable):
        _provider(handler).transcribe(b"x", "en", "audio/ogg")


def test_transcribe_times_out() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(202, json={"job_id": "j", "status": "queued"})
        return httpx.Response(200, json={"status": "processing"})

    with pytest.raises(ProviderUnavailable):
        _provider(handler, transcribe_timeout_seconds=0).transcribe(b"x", "en", "audio/ogg")


def test_synthesize_uses_streaming_route_and_language_voice() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/streaming/conversation"
        assert request.headers["Idempotency-Key"]
        body = json.loads(request.content)
        assert body == {"text": "Ẹ kú àárọ̀", "output_format": "mp3", "voice": "idera"}
        return httpx.Response(200, content=b"ID3audio", headers={"content-type": "audio/mpeg"})

    result = _provider(handler, voices={"yo": "idera"}).synthesize("Ẹ kú àárọ̀", "yo")
    assert result.audio == b"ID3audio"
    assert result.media_type == "audio/mpeg"


def test_empty_audio_is_an_outage() -> None:
    provider = _provider(lambda request: httpx.Response(200, content=b""))
    with pytest.raises(ProviderUnavailable):
        provider.synthesize("Hello", "en")


@pytest.mark.parametrize(
    "status,code", [(401, "INVALID_API_KEY"), (402, "QUOTA_EXCEEDED"), (429, "RATE_LIMITED")]
)
def test_api_errors_become_provider_unavailable(status: int, code: str) -> None:
    error = {"error": {"code": code, "message": "x", "trace_id": "t"}}
    provider = _provider(lambda request: httpx.Response(status, json=error))
    with pytest.raises(ProviderUnavailable, match=code):
        provider.synthesize("Hello", "en")


def test_network_failure_is_provider_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(ProviderUnavailable):
        _provider(handler).synthesize("Hello", "en")


def test_missing_key_never_calls_out() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("must not be called")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderUnavailable):
        YarnGptProvider(None, client=client).synthesize("Hello", "en")


def test_factory_builds_yarngpt_from_settings() -> None:
    settings = Settings(
        speech_provider=SpeechProviderName.YARNGPT,
        speech_api_key=KEY,
        speech_voices={"en": "umar"},
    )
    assert isinstance(build_speech_provider(settings), YarnGptProvider)


def test_voice_command_speaks_no_network_when_provider_is_down(client, demo) -> None:
    client.app.state.speech = YarnGptProvider(None)
    response = client.post(
        "/v1/voice/command", files={"audio": ("a.ogg", b"x", "audio/ogg")}, headers=demo
    )
    assert response.status_code == 503
    assert response.json()["speech"]["key"] == "no_network"
