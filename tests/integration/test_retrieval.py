"""Integration tests for hybrid retrieval, keyword search, and as-of filtering."""

from datetime import date

import pytest

from knowledgeops.config import Settings
from knowledgeops.db.health import database_ok
from knowledgeops.retrieval.retriever import retrieve

pytestmark = pytest.mark.integration
URL = Settings().database_url


def test_keyword_only_long_natural_question_returns_hits() -> None:
    """Ensure long natural question returns >= 1 keyword hit using OR-based full text search."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    query = (
        "Under GDPR, what is the deadline for notifying the supervisory authority "
        "of a personal data breach?"
    )
    chunks = retrieve(
        query=query,
        as_of=date(2026, 10, 29),
        user_roles=["employee"],
        sector="banking",
        top_k=5,
        mode="keyword_only",
    )
    assert len(chunks) >= 1, "Keyword-only retrieval must return >= 1 chunk for natural question"
    assert any(c.doc_id == "OFF-GDPR" for c in chunks), "Expected OFF-GDPR among keyword hits"


def test_dutch_keyword_retrieval_returns_hits() -> None:
    """Ensure Dutch natural question returns >= 1 keyword hit."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    query = "Aan wie moet een ernstig ICT-incident worden gemeld en binnen welke termijn?"
    chunks = retrieve(
        query=query,
        as_of=date(2026, 10, 29),
        user_roles=["employee"],
        sector="banking",
        top_k=5,
        mode="keyword_only",
    )
    assert len(chunks) >= 1, "Dutch keyword retrieval must return at least 1 chunk"


def test_retriever_modes() -> None:
    """Test mode parameter (hybrid, vector_only, keyword_only)."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    query = "Who must approve a new outsourcing arrangement?"
    as_of = date(2026, 10, 29)
    roles = ["employee"]

    kw_chunks = retrieve(query, as_of=as_of, user_roles=roles, mode="keyword_only")
    assert len(kw_chunks) >= 1

    vec_chunks = retrieve(query, as_of=as_of, user_roles=roles, mode="vector_only")
    assert len(vec_chunks) >= 1

    hybrid_chunks = retrieve(query, as_of=as_of, user_roles=roles, mode="hybrid")
    assert len(hybrid_chunks) >= 1


def test_dutch_keyword_terms_are_stemmed_once() -> None:
    """the OR query re-stemmed Dutch lexemes (klanttransactiegegeven -> ...gegev) and lost
    the one specific word; only 'Polder Bank' still matched."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")
    chunks = retrieve(
        query="Hoe lang moet Polder Bank klanttransactiegegevens bewaren?",
        as_of=date(2026, 10, 29),
        user_roles=["employee", "privacy"],
        sector="banking",
        top_k=5,
        mode="keyword_only",
    )
    assert chunks and chunks[0].chunk_id == "SYN-POL-DATA@1.0#0002"


def test_rare_term_outranks_the_bank_name() -> None:
    """a word found in one document outranks two words found in most internal documents."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")
    chunks = retrieve(
        query="Hoe lang moet Polder Bank klanttransactiegegevens bewaren?",
        as_of=date(2026, 10, 29),
        user_roles=["employee", "privacy"],
        sector="banking",
        top_k=5,
        mode="hybrid",
    )
    assert chunks[0].chunk_id == "SYN-POL-DATA@1.0#0002"
