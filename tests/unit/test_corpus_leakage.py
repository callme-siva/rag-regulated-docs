"""Unit tests for corpus integrity and test leakage prevention."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_verbatim_dataset_questions_in_corpus() -> None:
    """Ensure no evaluation question (> 25 chars) appears verbatim in any corpus file."""
    corpus_files = list((ROOT / "corpus").rglob("*.md"))
    assert corpus_files, "Corpus markdown files must exist"

    dataset_files = list((ROOT / "evals" / "datasets").rglob("*.jsonl")) + list(
        (ROOT / "spec" / "datasets").rglob("*.jsonl")
    )
    assert dataset_files, "Dataset files must exist"

    questions: list[tuple[str, str, str]] = []
    for df in dataset_files:
        for line in df.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            q = row.get("question", "").strip().rstrip("?")
            if len(q) > 25:
                questions.append((df.name, row.get("id", "unknown"), q.lower()))

    leaks: list[str] = []
    for cf in corpus_files:
        text = cf.read_text(encoding="utf-8").lower()
        for df_name, qid, q in questions:
            if q in text:
                leaks.append(f"Question {qid} from {df_name} ('{q}') found in {cf.name}")

    assert not leaks, "Corpus leakage detected:\n" + "\n".join(leaks)
