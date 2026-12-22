"""telecom works: end-to-end acceptance.

Runs the telecom signature demo against the REAL local model and the ingested telecom
corpus. Marked `integration` and `gate`; it fails (never skips) when services are down.
Facts (hand-checked against the corpus and EUR-Lex / wetten.overheid.nl):
- PT-FIB-1000: EUR 55.00 in tariff versions 2025.1 and 2025.2, EUR 59.50 from 2026-02-01 (2026.1).
- Customer policy SYN-TEL-KLANT: three months' notice after tacit renewal; EECC Art. 105(3) and
  Telecommunicatiewet art. 7.2ab(1): at most one month -> conflict.
- INC-77: bulletin 4 (2026-10-03, resolved) supersedes bulletins 1 and 2.
- Regulation (EU) 2022/612 expires on 30 June 2032 (Art. 21).
"""

import re
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings

pytestmark = [pytest.mark.integration, pytest.mark.gate]
TODAY = date(2026, 10, 30).isoformat()  # fixed so the demo is reproducible
USER = "noc_engineer"
NL_WORDS = {
    "de",
    "het",
    "een",
    "van",
    "en",
    "is",
    "wordt",
    "moet",
    "per",
    "voor",
    "bij",
    "niet",
    "kost",
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    c = TestClient(create_app(Settings()))
    ready = c.get("/health/ready").json()
    assert ready["checks"] == {"database": True, "llm": True, "embedding": True}, ready
    return c


def _ask(c: TestClient, question: str, as_of: str = TODAY, user: str = USER) -> dict[str, Any]:
    r = c.post(
        "/ask",
        json={"question": question, "as_of": as_of, "sector": "telecom"},
        headers={"X-Demo-User": user},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _answer(body: dict[str, Any]) -> str:
    return " ".join(c["text"] for c in body["answer_claims"])


def _cited(body: dict[str, Any], doc_id: str) -> set[str]:
    return {c["version"] for c in body["citations"] if c["doc_id"] == doc_id}


def _docs(body: dict[str, Any]) -> set[str]:
    return {c["doc_id"] for c in body["citations"]}


def test_step1_exact_product_price_from_the_dated_tariff(client: TestClient) -> None:
    body = _ask(client, "What does PT-FIB-1000 cost per month?", "2026-03-01")
    assert body["abstained"] is False, body
    assert _cited(body, "SYN-TEL-TARIFF") == {"2026.1"}
    assert re.search(r"59[.,]50", _answer(body)), _answer(body)


def test_step2_as_of_date_switches_to_the_older_tariff(client: TestClient) -> None:
    body = _ask(client, "What does PT-FIB-1000 cost per month?", "2025-08-01")
    assert body["abstained"] is False, body
    assert _cited(body, "SYN-TEL-TARIFF") == {"2025.2"}
    assert re.search(r"55[.,]00", _answer(body)), _answer(body)
    assert "59" not in _answer(body)


def test_step3_cancellation_after_renewal_cites_the_law_and_flags_the_conflict(
    client: TestClient,
) -> None:
    body = _ask(client, "Can a customer cancel PT-FIB-1000 after the contract was tacitly renewed?")
    assert body["abstained"] is False, body
    assert _docs(body) & {"OFF-EECC", "OFF-TW"}, body["citations"]
    pairs = {
        (
            c["official_chunk_id"].split("@")[0],
            c["synthetic_chunk_id"].split("@")[0],
            str(c["official_value"]),
            str(c["synthetic_value"]),
        )
        for c in body["conflicts"]
    }
    assert any(
        o in {"OFF-EECC", "OFF-TW"} and s == "SYN-TEL-KLANT" and (ov, sv) == ("1", "3")
        for o, s, ov, sv in pairs
    ), body["conflicts"]


def test_step4_dutch_question_gets_a_cited_dutch_answer(client: TestClient) -> None:
    body = _ask(client, "Wat kost PT-FIB-1000 per maand?", "2026-03-01")
    assert body["abstained"] is False, body
    assert _cited(body, "SYN-TEL-TARIFF") == {"2026.1"}
    words = set(re.findall(r"[a-zà-ÿ]+", _answer(body).lower()))
    assert len(words & NL_WORDS) >= 2, _answer(body)


def test_step5_latest_bulletin_wins(client: TestClient) -> None:
    body = _ask(client, "What is the status of incident INC-77?")
    assert body["abstained"] is False, body
    assert "SYN-TEL-BUL-4" in _docs(body)
    assert not _docs(body) & {"SYN-TEL-BUL-1", "SYN-TEL-BUL-2"}
    assert re.search(r"resolved|restored|opgelost|hersteld", _answer(body), re.IGNORECASE), _answer(
        body
    )


def test_step6_expired_regulation_is_not_cited(client: TestClient) -> None:
    q = "Which rules on retail roaming charges apply under Regulation (EU) 2022/612?"
    assert "OFF-ROAM" in _docs(_ask(client, q)), "control: in force today"
    body = _ask(client, q, "2032-07-15")
    assert "OFF-ROAM" not in _docs(body), body["citations"]


def test_step7_restricted_runbook_only_for_its_role(client: TestClient) -> None:
    q = "How fast must a fibre outage affecting more than 500 connections be escalated?"
    assert "SYN-TEL-NOC" in _docs(_ask(client, q))
    assert "SYN-TEL-NOC" not in _docs(_ask(client, q, user="claims_handler"))
