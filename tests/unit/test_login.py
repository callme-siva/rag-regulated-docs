"""Who may call the API, in demo mode and behind a login gateway."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import knowledgeops.api.app as api
from knowledgeops.api.app import create_app
from knowledgeops.config import AuthMode, RunMode, Settings

SECRET = "test-only-" + "x" * 32
DB = "postgresql://x:x@127.0.0.1:1/none"


def gateway_client(**headers: str) -> TestClient:
    settings = Settings(
        run_mode=RunMode.MOCK, database_url=DB, auth_mode=AuthMode.GATEWAY, gateway_secret=SECRET
    )
    return TestClient(create_app(settings), headers=headers, raise_server_exceptions=False)


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_gateway_mode_does_not_start_without_a_strong_secret(secret: str | None) -> None:
    with pytest.raises(ValidationError, match="GATEWAY_SECRET") as error:
        Settings(auth_mode=AuthMode.GATEWAY, gateway_secret=secret)
    assert "too-short" not in str(error.value)


@pytest.mark.parametrize("secret", [None, "wrong", SECRET + "x", "é"])
def test_requests_that_skip_the_gateway_are_refused(secret: str | None) -> None:
    client = gateway_client(**{"X-Forwarded-User": "analyst_risk"})
    headers = {"X-Gateway-Secret": secret.encode()} if secret else {}
    for path in ("/users", "/sectors", "/health/ready", "/docs", "/openapi.json"):
        assert client.get(path, headers=headers).status_code == 401, path
    assert client.post("/ask", json={"question": "x"}, headers=headers).status_code == 401
    assert client.get("/health/live", headers=headers).status_code == 200


def test_behind_the_gateway_a_demo_name_gives_no_access() -> None:
    client = gateway_client(**{"X-Gateway-Secret": SECRET, "X-Demo-User": "auditor"})
    r = client.post("/ask", json={"question": "x", "user": "auditor"})
    assert r.status_code == 403 and r.json()["detail"] == "forbidden_unknown_user"
    assert client.get("/users").json() == {"users": []}


def test_the_answer_uses_the_roles_of_the_person_who_logged_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[list[str]] = []

    def fake_retrieve(**kwargs: object) -> list[object]:
        seen.append(kwargs["user_roles"])  # type: ignore[arg-type]
        return []

    monkeypatch.setattr(api, "retrieve", fake_retrieve)
    client = gateway_client(
        **{"X-Gateway-Secret": SECRET, "X-Forwarded-User": "analyst_risk", "X-Demo-User": "auditor"}
    )
    r = client.post("/ask", json={"question": "Who approves?", "user": "auditor"})
    assert r.status_code == 200
    assert seen == [["employee", "risk"]]
    assert [u["id"] for u in client.get("/users").json()["users"]] == ["analyst_risk"]


@pytest.mark.parametrize("user", [None, "nobody", "analyst_risk"])
@pytest.mark.parametrize("gateway", [False, True])
def test_only_a_document_manager_can_change_documents(
    mock_settings: Settings, user: str | None, gateway: bool
) -> None:
    client = (
        gateway_client(**{"X-Gateway-Secret": SECRET})
        if gateway
        else TestClient(create_app(mock_settings))
    )
    name = "X-Forwarded-User" if gateway else "X-Demo-User"
    headers = {name: user} if user else {}
    files = {"file": ("a.md", b"# A", "text/markdown")}
    upload = client.post("/documents", files=files, data={"metadata": "{}"}, headers=headers)
    assert upload.status_code == 403
    assert client.delete("/documents/X", headers=headers).status_code == 403
    assert client.get("/jobs/1", headers=headers).status_code == 403


def test_a_document_manager_gets_past_the_check(mock_settings: Settings) -> None:
    client = TestClient(create_app(mock_settings), headers={"X-Demo-User": "document_manager"})
    files = {"file": ("a.md", b"# A", "text/markdown")}
    assert client.post("/documents", files=files, data={"metadata": "{}"}).status_code == 422


def test_the_users_file_holds_no_passwords() -> None:
    text = Path(api.USERS_FILE).read_text(encoding="utf-8").lower()
    assert "password:" not in text and "secret:" not in text
