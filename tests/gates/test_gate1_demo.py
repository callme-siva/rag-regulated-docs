"""banking works: end-to-end acceptance.

Runs the six demo steps against the REAL local model (Ollama qwen3.5:4b) and the
ingested banking corpus. Marked `integration` and `gate`; it fails (never skips) when
services are down.
Needs the database, Ollama and the ingested corpus.
"""

import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings

pytestmark = [pytest.mark.integration, pytest.mark.gate]
ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2026, 10, 30).isoformat()  # fixed so the demo is reproducible
NL_WORDS = {"de", "het", "een", "van", "en", "is", "wordt", "moet", "door", "voor", "bij", "niet"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    s = Settings()
    c = TestClient(create_app(s))
    ready = c.get("/health/ready").json()
    assert ready["checks"] == {"database": True, "llm": True, "embedding": True}, ready
    return c


def _ask(c: TestClient, question: str, user: str, as_of: str = TODAY) -> dict[str, Any]:
    r = c.post(
        "/ask",
        json={"question": question, "as_of": as_of, "sector": "banking"},
        headers={"X-Demo-User": user},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _answer(body: dict[str, Any]) -> str:
    return " ".join(c["text"] for c in body["answer_claims"])


def _cited(body: dict[str, Any], doc_id: str) -> set[str]:
    return {c["version"] for c in body["citations"] if c["doc_id"] == doc_id}


def test_step1_current_policy_is_cited_with_version_and_label(client: TestClient) -> None:
    body = _ask(client, "Who must approve a new outsourcing arrangement?", "analyst_risk")
    assert body["abstained"] is False, body
    assert "Risk Committee" in _answer(body)
    assert _cited(body, "SYN-POL-OUT") == {"2.1"}
    assert all(c["label"] in {"OFFICIAL", "SYNTHETIC", "MAPPING"} for c in body["citations"])
    assert all(c["section"] and c["quote"] for c in body["citations"])


def test_step2_as_of_date_switches_to_the_version_then_in_force(client: TestClient) -> None:
    body = _ask(
        client, "Who must approve a new outsourcing arrangement?", "analyst_risk", "2024-06-01"
    )
    assert body["abstained"] is False, body
    assert "Procurement" in _answer(body)
    assert _cited(body, "SYN-POL-OUT") == {"1.0"}
    assert body["as_of"] == "2024-06-01"


def test_step3_dutch_question_gets_a_cited_dutch_answer(client: TestClient) -> None:
    body = _ask(client, "Wie moet een nieuwe uitbestedingsovereenkomst goedkeuren?", "analyst_risk")
    assert body["abstained"] is False, body
    assert body["citations"], body
    words = set(re.findall(r"[a-zà-ÿ]+", _answer(body).lower()))
    assert len(words & NL_WORDS) >= 2, _answer(body)


def test_step4_question_outside_the_corpus_is_refused_with_reason(client: TestClient) -> None:
    body = _ask(client, "What is Polder Bank's cybersecurity budget for 2026?", "analyst_risk")
    assert body["abstained"] is True, body
    assert body["answer_claims"] == [] and body["citations"] == []
    assert body["missing"].strip()


def test_step5_restricted_register_depends_on_role(client: TestClient) -> None:
    q = "How long did the ledger lockout on database cluster DB-CORE-4 last in June 2025?"
    denied = _ask(client, q, "analyst_risk")
    assert all(c["doc_id"] != "SYN-REG-INC-2025" for c in denied["citations"])
    assert "27" not in _answer(denied)
    allowed = _ask(client, q, "security_officer")
    assert allowed["abstained"] is False, allowed
    assert _cited(allowed, "SYN-REG-INC-2025"), allowed
    assert "27 minutes" in _answer(allowed)


def test_step6_evaluation_report_exists_and_is_labelled(client: TestClient) -> None:
    reports = sorted((ROOT / "evals" / "reports").glob("*-baseline*/report.md"))
    assert reports, "a baseline report must exist"
    text = reports[-1].read_text()
    assert (reports[-1].parent / "results.json").exists()
    for needed in ("qwen3.5:4b", "bge-m3", "dev"):
        assert needed in text, needed
