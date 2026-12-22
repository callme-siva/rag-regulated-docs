"""Runs only when real services are up: `uv run pytest -m integration`."""

import pytest

from knowledgeops.config import Settings
from knowledgeops.db.health import database_ok
from knowledgeops.providers.ollama import OllamaEmbedder

pytestmark = pytest.mark.integration
S = Settings()


def test_database_has_pgvector() -> None:
    if not database_ok(S.database_url):
        pytest.skip("Postgres not running")
    assert database_ok(S.database_url)


def test_ollama_bge_m3_dimension() -> None:
    emb = OllamaEmbedder(S.embedding_model, S.ollama_host, S.embedding_dim)
    if not emb.health():
        pytest.skip("Ollama not running")
    assert len(emb.embed(["hallo"])[0]) == 1024
