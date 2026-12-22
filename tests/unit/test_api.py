from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings


def test_starts_without_api_key(mock_settings: Settings) -> None:
    assert mock_settings.anthropic_api_key is None
    client = TestClient(create_app(mock_settings))
    assert client.get("/health/live").json() == {"status": "ok"}


def test_ready_reports_degraded_when_database_down(mock_settings: Settings) -> None:
    resp = TestClient(create_app(mock_settings)).get("/health/ready")
    assert resp.status_code == 503
    body = resp.json()
    assert body["checks"] == {"database": False, "llm": True, "embedding": True}
    assert body["run_mode"] == "mock"
