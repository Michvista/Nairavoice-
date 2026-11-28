import io
from pathlib import Path

import pytest
from PIL import Image

from nairavoice.notes import NotePrediction, load_note_model

REPO = Path(__file__).resolve().parents[2]
SHIPPED_MODEL = REPO / "android/app/src/main/assets/naira_eye.tflite"


class FakeModel:
    def __init__(self, label: str, confidence: float) -> None:
        self.result = NotePrediction(label, confidence)

    def predict(self, image: bytes) -> NotePrediction:
        return self.result


def _jpeg(colour=(200, 180, 120)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), colour).save(buffer, "JPEG")
    return buffer.getvalue()


def _post(client, headers, data=None):
    return client.post(
        "/v1/notes/identify",
        files={"image": ("frame.jpg", data if data is not None else _jpeg(), "image/jpeg")},
        headers=headers,
    )


def test_confident_note_is_spoken(client, demo) -> None:
    client.app.state.notes = FakeModel("N500", 0.97)
    body = _post(client, demo).json()
    assert body["confident"] is True
    assert body["naira"] == 500
    assert body["speech"]["text"] == "Five hundred naira."


def test_low_confidence_says_not_sure(client, demo) -> None:
    client.app.state.notes = FakeModel("N1000", 0.6)
    body = _post(client, demo).json()
    assert body["confident"] is False
    assert body["speech"]["key"] == "note_unsure"


def test_no_note_in_frame(client, demo) -> None:
    client.app.state.notes = FakeModel("NOT_A_NOTE", 0.95)
    body = _post(client, demo).json()
    assert body["confident"] is False
    assert body["speech"]["key"] == "note_none"


def test_without_model_is_unavailable(client, demo) -> None:
    client.app.state.notes = None
    response = _post(client, demo)
    assert response.status_code == 503
    assert response.json()["code"] == "note_model_unavailable"


def test_needs_sign_in(client) -> None:
    assert _post(client, {}).status_code == 401


def test_missing_model_file_loads_nothing(tmp_path) -> None:
    assert load_note_model(str(tmp_path / "missing.tflite")) is None
    assert load_note_model(None) is None


@pytest.mark.skipif(not SHIPPED_MODEL.exists(), reason="note model not present")
def test_shipped_model_runs_and_rejects_garbage(client, demo) -> None:
    pytest.importorskip("ai_edge_litert")
    model = load_note_model(str(SHIPPED_MODEL))
    assert model is not None
    prediction = model.predict(_jpeg())
    assert 0.0 <= prediction.confidence <= 1.0
    client.app.state.notes = model
    assert _post(client, demo, b"not an image").status_code == 422


def test_health_reports_client_hints(client) -> None:
    body = client.get("/healthz").json()
    assert body["speech_provider"] == "mock"
    assert body["draft_prompts"] is False
    assert "note_model" in body


def test_serves_web_app_with_spa_fallback(settings, tmp_path) -> None:
    from fastapi.testclient import TestClient

    from nairavoice.main import create_app

    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    settings.web_dir = str(tmp_path)
    with TestClient(create_app(settings)) as web:
        assert web.get("/").text == "<html>app</html>"
        assert web.get("/some/client/route").text == "<html>app</html>"
        assert web.get("/favicon.svg").text == "<svg/>"
        assert web.get("/../../etc/passwd").text == "<html>app</html>"
        assert web.get("/v1/unknown").status_code == 404
        assert web.get("/healthz").json()["status"] == "ok"


def test_hosted_database_urls_use_psycopg() -> None:
    from nairavoice.config import Settings

    for url in ("postgres://u:p@h:5432/db", "postgresql://u:p@h:5432/db"):
        assert Settings(database_url=url).database_url == "postgresql+psycopg://u:p@h:5432/db"
    assert Settings(database_url="sqlite://").database_url == "sqlite://"
