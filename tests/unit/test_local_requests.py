"""The demo API has no real login, so web pages must not be able to call it."""

import pytest
from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),
        ({"Origin": "http://localhost:8501"}, 200),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),
        ({"Host": "evil.example"}, 403),
    ],
)
def test_only_local_requests_are_served(
    mock_settings: Settings, headers: dict[str, str], status: int
) -> None:
    client = TestClient(create_app(mock_settings))
    assert client.get("/health/live", headers=headers).status_code == status
