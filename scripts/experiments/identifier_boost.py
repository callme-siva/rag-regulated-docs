"""Identifier boost on/off on the telecom dev set.

Retrieval only (no model): the same retriever the API uses, with and without the third ranked
list of exact identifiers. Writes evals/reports/telecom/<date>-identifier-boost/.
Usage: uv run python scripts/experiments/identifier_boost.py
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

from knowledgeops.api.app import load_user_roles
from knowledgeops.config import get_settings
from knowledgeops.core.as_of import resolve_as_of
from knowledgeops.evaluation.metrics import mrr, ndcg_at_k, recall_at_k
from knowledgeops.providers.registry import get_embedder
from knowledgeops.retrieval.retriever import retrieve
from knowledgeops.sectors.telecom.identifiers import extract_identifiers

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / "evals" / "datasets" / "telecom" / "dev" / "telecom_dev_v1.jsonl"
RUN_TODAY = date(2026, 10, 29)  # same fixed "today" as the evaluation runner


def _codes(question: str) -> list[str]:
    return [i for i in extract_identifiers(question) if not i.startswith("art.")]


def main() -> None:
    settings = get_settings()
    embedder = get_embedder(settings)
    rows = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines()]
    modes: dict[str, dict[str, list[float]]] = {"off": {}, "on": {}}
    per_case: list[dict[str, Any]] = []
    for r in rows:
        expected = set(r.get("expected_doc_ids") or [])
        if not expected:
            continue
        as_of_in = date.fromisoformat(r["as_of"]) if r.get("as_of") else None
        as_of, _ = resolve_as_of(as_of_in, r["question"], RUN_TODAY)
        roles = load_user_roles(r["user"], settings) or []
        case: dict[str, Any] = {"id": r["id"], "identifiers": _codes(r["question"])}
        for mode, ids in (("off", None), ("on", _codes(r["question"]) or None)):
            chunks = retrieve(
                r["question"],
                as_of=as_of,
                user_roles=roles,
                sector="telecom",
                top_k=10,
                candidate_k=20,
                embedder=embedder,
                settings=settings,
                identifiers=ids,
            )
            docs: list[str] = []
            for c in chunks:
                if c.doc_id not in docs:
                    docs.append(c.doc_id)
            m = modes[mode]
            m.setdefault("recall@5", []).append(recall_at_k(docs, expected, 5))
            m.setdefault("mrr", []).append(mrr(docs, expected))
            m.setdefault("ndcg@10", []).append(ndcg_at_k(docs, expected, 10))
            case[f"docs_{mode}"] = docs[:5]
            codes = _codes(r["question"])
            if codes:  # does the top chunk contain the exact code the question names?
                hit = bool(chunks) and all(code in chunks[0].content.upper() for code in codes)
                m.setdefault("code_chunk@1", []).append(float(hit))
        per_case.append(case)

    summary = {mode: {k: sum(v) / len(v) for k, v in m.items()} for mode, m in modes.items()}
    with_ids = [c for c in per_case if c["identifiers"]]
    changed = [c["id"] for c in with_ids if c["docs_on"] != c["docs_off"]]
    run_date = date.today().isoformat()
    out = ROOT / "evals" / "reports" / "telecom" / f"{run_date}-identifier-boost"
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_date": run_date,
        "dataset": str(DEV.relative_to(ROOT)),
        "cases": len(per_case),
        "cases_with_identifiers": len(with_ids),
        "summary": summary,
        "top5_changed": changed,
        "per_case": per_case,
    }
    (out / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def verdict(key: str) -> str:
        on, off = summary["on"][key], summary["off"][key]
        if abs(on - off) < 1e-9:
            return f"unchanged ({on:.4f})"
        return f"{'higher' if on > off else 'lower'} ({off:.4f} → {on:.4f})"

    lines = [
        f"# Telecom identifier boost on/off · {run_date}",
        "",
        f"- Dataset: `{payload['dataset']}`, {len(per_case)} questions with expected documents, "
        f"{len(with_ids)} of them name a product code",
        "- Retrieval only, hybrid RRF k=60, top_k 10; the same `retrieve()` the API calls",
        "",
        "| Metric | Boost off | Boost on |",
        "|---|---|---|",
        *(
            f"| {name} | {summary['off'][k]:.4f} | {summary['on'][k]:.4f} |"
            for k, name in (
                ("recall@5", "Recall@5"),
                ("mrr", "MRR"),
                ("ndcg@10", "nDCG@10"),
                ("code_chunk@1", "Top chunk contains the named code (code questions only)"),
            )
        ),
        "",
        "## Finding",
        "",
        f"With the boost, document MRR is {verdict('mrr')}, Recall@5 is {verdict('recall@5')}, "
        f"and the share of code questions whose top chunk contains the code is "
        f"{verdict('code_chunk@1')}. The top 5 documents changed for {len(changed)} of "
        f"{len(with_ids)} questions with a product code"
        + (f" ({', '.join(changed)})." if changed else "."),
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
