"""insurance works: end-to-end acceptance.

Runs the insurance signature demo against the REAL local model and the ingested
insurance corpus. Marked `integration` and `gate`; it fails (never skips) when services are down.
The coverage decision is made by code; the model only has to explain it with citations.
Facts (hand-checked against the corpus and the precedence acceptance table):
- HC-BASE-7.3 excludes flood. E-12 (precedence 10, from 2026-04-01, areas 1011/1012) covers it.
- E-15 (precedence 10, 2026-09-01 to 2027-01-01, area 1012) excludes it again; it starts later
  than E-12, so it decides.
- Directive (EU) 2025/2 (Solvency II amendment): apply from 30 January 2027 (Art. 4).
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
USER = "claims_handler"
FLOOD_Q = "Is flood damage covered under policy HC-2026?"
NL_WORDS = {"de", "het", "een", "van", "en", "is", "wordt", "niet", "voor", "bij", "gedekt", "door"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    c = TestClient(create_app(Settings()))
    ready = c.get("/health/ready").json()
    assert ready["checks"] == {"database": True, "llm": True, "embedding": True}, ready
    return c


def _ask(
    c: TestClient, question: str, as_of: str = TODAY, area: str | None = None
) -> dict[str, Any]:
    body: dict[str, Any] = {"question": question, "as_of": as_of, "sector": "insurance"}
    body["context"] = {"policy_id": "HC-2026"} | ({"postcode_area": area} if area else {})
    r = c.post("/ask", json=body, headers={"X-Demo-User": USER})
    assert r.status_code == 200, r.text
    return r.json()


def _answer(body: dict[str, Any]) -> str:
    return " ".join(c["text"] for c in body["answer_claims"])


def _docs(body: dict[str, Any]) -> set[str]:
    return {c["doc_id"] for c in body["citations"]}


@pytest.mark.parametrize(
    ("step", "as_of", "area", "effect", "decided_by", "overridden"),
    [
        ("1 endorsement adds cover", "2026-05-10", "1011", "covered", "HC-E-12", ["HC-BASE-7.3"]),
        ("2 before the endorsement", "2026-03-01", "1011", "excluded", "HC-BASE-7.3", []),
        ("3 outside its scope", "2026-05-10", "2000", "excluded", "HC-BASE-7.3", []),
        (
            "4 later endorsement wins",
            "2026-10-01",
            "1012",
            "excluded",
            "HC-E-15",
            ["HC-E-12", "HC-BASE-7.3"],
        ),
    ],
)
def test_steps1_to_4_flood_cover_follows_the_hierarchy(
    client: TestClient,
    step: str,
    as_of: str,
    area: str,
    effect: str,
    decided_by: str,
    overridden: list[str],
) -> None:
    body = _ask(client, FLOOD_Q, as_of, area)
    assert body["coverage"] == {
        "topic": "flood",
        "effect": effect,
        "decided_by": decided_by,
        "overridden": overridden,
    }, step
    assert body["abstained"] is False, (step, body)
    base = {"SYN-INS-HC-BASE", "SYN-INS-HC-BASE-NL"}  # the base clause exists in EN and NL
    deciding = {"HC-E-12": {"SYN-INS-HC-E12"}, "HC-E-15": {"SYN-INS-HC-E15"}}.get(decided_by, base)
    assert _docs(body) & deciding, (step, body["citations"])
    if overridden:  # the hierarchy is explained: the overridden base clause is cited too
        assert _docs(body) & base, (step, body["citations"])


@pytest.mark.xfail(
    strict=True,
    reason="Known gap: the answer is right but cites the base conditions, not the product sheet "
    "(docs/known-limitations.md)",
)
def test_step5_product_sheet_lists_the_main_exclusions(client: TestClient) -> None:
    body = _ask(client, "What are the main exclusions of home contents insurance HC-2026?")
    assert body["abstained"] is False, body
    assert "SYN-INS-HC-IPID" in _docs(body)
    assert re.search(r"flood", _answer(body), re.IGNORECASE), _answer(body)


def test_step6_dutch_question_gets_the_same_decision_in_dutch(client: TestClient) -> None:
    body = _ask(client, "Is overstromingsschade gedekt onder polis HC-2026?", "2026-05-10", "1011")
    assert body["coverage"]["decided_by"] == "HC-E-12"
    assert body["abstained"] is False, body
    words = set(re.findall(r"[a-zà-ÿ]+", _answer(body).lower()))
    assert len(words & NL_WORDS) >= 2, _answer(body)


def test_step7_future_application_date(client: TestClient) -> None:
    body = _ask(client, "From when must Member States apply the 2025 amendments to Solvency II?")
    assert body["abstained"] is False, body
    assert "OFF-SOLV2-AMD" in _docs(body)
    assert re.search(r"30 January 2027|2027-01-30|30 januari 2027", _answer(body)), _answer(body)
