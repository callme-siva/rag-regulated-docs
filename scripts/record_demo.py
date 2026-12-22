"""Record the demo answers for replay mode. Needs Ollama and the ingested corpus.

Usage: uv run python scripts/record_demo.py   then   RUN_MODE=replay uv run uvicorn ...
Replay only matches a question asked with the same sector, user, as-of date and context as
here (every demo question names its date, so the recording does not depend on today).
"""

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings
from knowledgeops.providers.registry import get_llm
from knowledgeops.providers.replay import RecordingLLM

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 10, 30)
HC = {"policy_id": "HC-2026"}
DEMO = [
    (
        "banking",
        "analyst_risk",
        "Who must approve a new outsourcing arrangement?",
        "2026-10-30",
        None,
    ),
    ("telecom", "noc_engineer", "What does PT-FIB-1000 cost per month?", "2026-03-01", None),
    (
        "telecom",
        "noc_engineer",
        "Welke opzegtermijn hanteert Polder Telecom na stilzwijgende verlenging, en is dat toegestaan?",
        "2026-10-30",
        None,
    ),
    ("telecom", "noc_engineer", "What is the status of incident INC-77?", "2026-10-30", None),
    (
        "insurance",
        "claims_handler",
        "Is flood damage covered under policy HC-2026?",
        "2026-05-10",
        HC | {"postcode_area": "1011"},
    ),
    (
        "insurance",
        "claims_handler",
        "Is flood damage covered under policy HC-2026?",
        "2026-10-01",
        HC | {"postcode_area": "1012"},
    ),
]


def main() -> None:
    settings = Settings()
    out = ROOT / settings.replay_file
    llm = RecordingLLM(get_llm(settings), out)
    client = TestClient(create_app(settings, llm=llm, today=TODAY))
    for sector, user, question, as_of, context in DEMO:
        body: dict[str, object] = {"question": question, "sector": sector}
        if as_of:
            body["as_of"] = as_of
        if context:
            body["context"] = context
        r = client.post("/ask", json=body, headers={"X-Demo-User": user})
        r.raise_for_status()
        print(f"{sector:9} {question[:60]:60} abstained={r.json()['abstained']}")
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
