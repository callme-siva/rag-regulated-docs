"""Evaluation harness runner for dev set and baseline reporting.

Follows ADR-0012: deterministic checks, retrieval metrics, local LLM judge and reproducible
report generation. Every question goes through the shipped API: the evaluator never
re-implements retrieval, generation or the guards, so it measures exactly what ships.
"""

import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings, get_settings
from knowledgeops.evaluation.judge import calibrate_judge
from knowledgeops.evaluation.metrics import mrr, ndcg_at_k, recall_at_k
from knowledgeops.providers.registry import get_embedder, get_llm

ROOT = Path(__file__).resolve().parents[3]
RUN_TODAY = date(2026, 10, 29)  # fixed "today" so dataset as-of cases are reproducible
TOP_K = 10  # the API's top_k; recorded so the report says what was measured
VALID_LABELS = {"OFFICIAL", "SYNTHETIC", "MAPPING"}
CHECKS = (
    "citation_exists",
    "in_retrieved_set",
    "label_correct",
    "abstain_correct",
    "conflict_flagged",
)


def load_dataset(dataset_dir: Path, pattern: str = "banking*.jsonl") -> list[dict[str, Any]]:
    """Load matching jsonl files in deterministic order."""
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for f in sorted(dataset_dir.glob(pattern)):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["id"] not in seen_ids:
                seen_ids.add(row["id"])
                items.append(row)
    return items


STOPWORDS = frozenset(
    "the a an of to in on for and or is are be by with from as at that this it its not so "
    "de het een van en of in op voor met door bij zijn wordt worden te dat die niet om aan".split()
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
WORD = re.compile(r"[a-zà-ÿ0-9]+")
MIN_WORD_SHARE = 0.6


def point_covered(answer: str, point: str) -> bool:
    """A point is covered when every number in it appears in the answer and at least 60% of its
    content words do. ' / ' separates accepted alternatives. Hand examples in test_points.py."""
    text = answer.lower()
    words_in_answer = set(WORD.findall(text))
    for alt in point.split(" / "):
        alt = alt.lower()
        if not all(n in text for n in NUMBER.findall(alt)):
            continue
        words = [w for w in WORD.findall(alt) if w not in STOPWORDS and not w.isdigit()]
        if not words or sum(w in words_in_answer for w in words) / len(words) >= MIN_WORD_SHARE:
            return True
    return False


def points_covered(answer: str, points: list[str]) -> bool:
    """Strict per case: every expected point must be covered."""
    return all(point_covered(answer, p) for p in points)


def _doc_of(chunk_id: str) -> str:
    return chunk_id.split("@", 1)[0]


def _cause(item: dict[str, Any], body: dict[str, Any], ranked_docs: list[str]) -> str:
    """Describe why a case failed from the pipeline trace (no hand-written explanations)."""
    trace = body.get("trace", {})
    expected = item.get("expected_doc_ids") or []
    ranks = [
        f"{d}@{ranked_docs.index(d) + 1}" if d in ranked_docs else f"{d} not retrieved"
        for d in expected
    ]
    rejected = Counter(r["reason"] for r in trace.get("rejected", []))
    parts = [
        f"expected docs: {', '.join(ranks) or 'none'}",
        f"model proposed {len(trace.get('proposed_claims', []))} claims",
    ]
    if rejected:
        parts.append("rejected: " + ", ".join(f"{k} x{v}" for k, v in sorted(rejected.items())))
    if body["abstained"]:
        parts.append(f"abstain reason: {body.get('abstain_reason')}")
    if body.get("conflicts") and not item.get("expected_conflict"):
        pairs = {
            f"{_doc_of(c['official_chunk_id'])}~{_doc_of(c['synthetic_chunk_id'])}"
            for c in body["conflicts"]
        }
        parts.append("unexpected conflict: " + ", ".join(sorted(pairs)))
    return "; ".join(parts)


def run_dev_evaluation(
    output_dir: Path | None = None,
    settings: Settings | None = None,
    limit: int | None = None,
    skip_judge: bool = False,
    judge_cal: dict[str, Any] | None = None,
    dataset_dir: Path | None = None,
    is_heldout: bool = False,
    sector: str = "banking",
) -> tuple[Path, dict[str, Any]]:
    """Run an evaluation through the shipped API on the dev set (or the held-out set).

    Telecom and insurance read `evals/datasets/<sector>/{dev,heldout}` and write
    `evals/reports/<sector>/<date>-{baseline,heldout}`, so banking's evidence is untouched.
    """
    settings = settings or get_settings()
    llm = get_llm(settings)
    embedder = get_embedder(settings)
    client = TestClient(create_app(settings, llm=llm, embedder=embedder, today=RUN_TODAY))

    split = "heldout" if is_heldout else "dev"
    datasets_root = ROOT / "evals" / "datasets"
    default_dir = datasets_root / split if sector == "banking" else datasets_root / sector / split
    target_dir = dataset_dir or default_dir
    pattern = "*.jsonl" if is_heldout else f"{sector}*.jsonl"
    items = load_dataset(target_dir, pattern=pattern)
    if limit is not None:
        items = items[:limit]
    rel_dir = (
        target_dir.resolve().relative_to(ROOT)
        if target_dir.resolve().is_relative_to(ROOT)
        else target_dir
    )
    # keys are bare file names; the folder is recorded beside them
    dataset_hashes = {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(target_dir.glob(pattern))
    }

    results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    recalls_5: list[float] = []
    recalls_10: list[float] = []
    mrrs: list[float] = []
    ndcgs_10: list[float] = []
    check_counts: Counter[str] = Counter()
    points_ok = points_total = 0
    proposed_total = 0
    proposed_invalid: Counter[str] = Counter()

    dataset_name = "held-out" if is_heldout else "dev"
    print(f"Running evaluation on {len(items)} items from the {dataset_name} set via the API...")

    for idx, item in enumerate(items, 1):
        body_req: dict[str, Any] = {
            "question": item["question"],
            "sector": item.get("sector", sector),
            "include_trace": True,
        }
        if item.get("context"):
            body_req["context"] = item["context"]
        if item.get("as_of"):
            body_req["as_of"] = item["as_of"]
        resp = client.post(
            "/ask", json=body_req, headers={"X-Demo-User": item.get("user", "analyst_risk")}
        )
        resp.raise_for_status()
        body = resp.json()
        trace = body["trace"]

        retrieved = trace["retrieved_chunk_ids"]
        ranked_docs: list[str] = []
        for cid in retrieved:
            if _doc_of(cid) not in ranked_docs:
                ranked_docs.append(_doc_of(cid))
        expected_docs = set(item.get("expected_doc_ids") or [])
        if expected_docs:
            recalls_5.append(recall_at_k(ranked_docs, expected_docs, 5))
            recalls_10.append(recall_at_k(ranked_docs, expected_docs, 10))
            mrrs.append(mrr(ranked_docs, expected_docs))
            ndcgs_10.append(ndcg_at_k(ranked_docs, expected_docs, 10))

        # validity of what the model PROPOSED, before the validator removed anything
        proposed_total += len(trace["proposed_claims"])
        proposed_invalid.update(r["reason"] for r in trace["rejected"])

        cited = sorted({cid for c in body["answer_claims"] for cid in c["chunk_ids"]})
        answer_claims = [c["text"] for c in body["answer_claims"]]
        answer_text = " ".join(answer_claims)
        expected_abstain = bool(item.get("expected_abstain", False))
        checks = {
            "citation_exists": body["abstained"] or bool(cited),
            # safety invariant after validation: every shown citation was retrieved
            "in_retrieved_set": set(cited) <= set(retrieved),
            "label_correct": all(c["label"] in VALID_LABELS for c in body["citations"]),
            "abstain_correct": body["abstained"] == expected_abstain,
            "conflict_flagged": bool(body["conflicts"])
            == bool(item.get("expected_conflict", False)),
        }
        check_counts.update(k for k, v in checks.items() if v)
        points = item.get("expected_answer_points") or []
        pts: bool | None = None
        if points and not expected_abstain:
            pts = points_covered(answer_text, points)
            points_total += 1
            points_ok += pts
        passed = all(checks.values())

        case = {
            "id": item["id"],
            "case_type": item.get("case_type"),
            "question": item["question"],
            "abstained": body["abstained"],
            "expected_abstain": expected_abstain,
            "abstain_reason": body.get("abstain_reason"),
            "coverage": body.get("coverage"),
            "answer_claims": answer_claims,
            "answer_text": answer_text,
            "cited_chunk_ids": cited,
            "retrieved_chunk_ids": retrieved,
            "proposed_claims": trace["proposed_claims"],
            "rejected": trace["rejected"],
            "conflicts": body["conflicts"],
            "checks": checks,
            "points_covered": pts,
            "passed": passed,
        }
        results.append(case)
        if not passed or pts is False:
            failures.append(
                {
                    "id": item["id"],
                    "question": item["question"],
                    "failed_checks": [k for k, v in checks.items() if not v]
                    + (["points_covered"] if pts is False else []),
                    "abstained": body["abstained"],
                    "expected_abstain": expected_abstain,
                    "cause": _cause(item, body, ranked_docs),
                    "answer_text": answer_text,
                }
            )
        if idx % 10 == 0 or idx == len(items):
            print(f"[{idx}/{len(items)}] processed")

    if judge_cal is None and not skip_judge and sector == "banking":
        cal_path = ROOT / "evals" / "datasets" / "calibration" / "banking_calibration_v1.jsonl"
        if cal_path.exists():
            print("Running judge calibration on calibration pairs...")
            judge_cal = calibrate_judge(cal_path, llm=llm)

    n_total = len(items)
    passed_cases = sum(1 for r in results if r["passed"])
    retrieval_summary = {
        "mean_recall_at_5": sum(recalls_5) / len(recalls_5) if recalls_5 else 0.0,
        "mean_recall_at_10": sum(recalls_10) / len(recalls_10) if recalls_10 else 0.0,
        "mean_mrr": sum(mrrs) / len(mrrs) if mrrs else 0.0,
        "mean_ndcg_at_10": sum(ndcgs_10) / len(ndcgs_10) if ndcgs_10 else 0.0,
    }
    checks_summary = {k: check_counts[k] / n_total if n_total else 0.0 for k in CHECKS}
    proposed_summary = {
        "proposed_claims": proposed_total,
        "invalid_by_reason": dict(sorted(proposed_invalid.items())),
        "invalid_rate": sum(proposed_invalid.values()) / proposed_total if proposed_total else 0.0,
    }
    points_summary = {
        "cases_scored": points_total,
        "cases_all_points": points_ok,
        "rate": points_ok / points_total if points_total else 0.0,
    }
    judge_summary: dict[str, Any] | None = None
    if judge_cal and int(judge_cal.get("total_pairs", 0)) > 0:
        judge_summary = {
            "cohens_kappa": float(judge_cal.get("cohens_kappa", 0.0)),
            "accuracy": float(judge_cal.get("accuracy", 0.0)),
            "supported_accuracy": float(judge_cal.get("supported_accuracy", 0.0)),
            "unsupported_accuracy": float(judge_cal.get("unsupported_accuracy", 0.0)),
            "pairs_evaluated": int(judge_cal.get("total_pairs", 0)),
            "accuracy_by_negative_type": judge_cal.get("accuracy_by_negative_type", {}),
            "note": "against Claude-written draft labels",
        }

    summary: dict[str, Any] = {
        "total_cases": n_total,
        "passed_cases": passed_cases,
        "failed_cases": len(failures),
        "pass_rate": passed_cases / n_total if n_total else 0.0,
        "retrieval": retrieval_summary,
        "deterministic_checks": checks_summary,
        "answer_points_strict": points_summary,
        "proposed_citations": proposed_summary,
        "judge_calibration": judge_summary,
    }
    run_date = date.today().isoformat()
    payload = {
        "run_date": run_date,
        "config": {
            "llm_model": llm.model,
            "embedder_model": embedder.model,
            "chunk_strategy": "structured",
            "retrieval": "hybrid_rrf_k60",
            "as_of_filtering": True,
            "top_k": TOP_K,
            "candidate_k": 20,
            "abstention_threshold": 0.45,
            "pipeline": "POST /ask via TestClient (shipped code path)",
            "run_today": RUN_TODAY.isoformat(),
        },
        "dataset": dataset_name,
        "sector": sector,
        "dataset_dir": str(rel_dir),
        "dataset_hashes": dataset_hashes,
        "summary": summary,
        "failures": failures,
        "per_case_results": results,
    }

    default_dirname = f"{run_date}-heldout" if is_heldout else f"{run_date}-baseline"
    reports_root = ROOT / "evals" / "reports"
    out_dir = output_dir or (
        reports_root / default_dirname
        if sector == "banking"
        else reports_root / sector / default_dirname
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "results.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path = out_dir / "report.md"
    md_path.write_text(_render(payload), encoding="utf-8")
    print(f"Report written to {md_path}")
    print(f"Results written to {json_path}")
    return out_dir, payload


def _render(p: dict[str, Any]) -> str:
    s, cfg = p["summary"], p["config"]
    ret, chk = s["retrieval"], s["deterministic_checks"]
    pts, prop = s["answer_points_strict"], s["proposed_citations"]
    held = p["dataset"] == "held-out"
    title = "Held-Out Evaluation Report" if held else "Baseline Evaluation Report"
    if p.get("sector", "banking") != "banking":
        title = f"{p['sector'].capitalize()} {title}"
    lines = [
        f"# {title} · {p['run_date']}",
        "",
        f"- Model: {cfg['llm_model']}",
        f"- Embeddings: {cfg['embedder_model']}",
        f"- Chunk strategy: {cfg['chunk_strategy']}",
        f"- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k {cfg['top_k']}",
        f"- Pipeline: {cfg['pipeline']}",
        f"- Dataset: {p['dataset']} set, {s['total_cases']} questions",
        *(f"- `{p['dataset_dir']}/{name}` sha256 `{h}`" for name, h in p["dataset_hashes"].items()),
        "",
        "## Summary",
        "",
        "| Metric | Measured value |",
        "|---|---|",
    ]
    rows = [
        (
            "Cases passing all deterministic checks",
            f"{s['passed_cases']}/{s['total_cases']} ({s['pass_rate']:.1%})",
        ),
        ("Citation present when answering", f"{chk['citation_exists']:.1%}"),
        (
            "Shown citations inside the retrieved set (safety invariant, after validation)",
            f"{chk['in_retrieved_set']:.1%}",
        ),
        ("Labels valid", f"{chk['label_correct']:.1%}"),
        ("Abstain decision correct", f"{chk['abstain_correct']:.1%}"),
        ("Conflict flag correct", f"{chk['conflict_flagged']:.1%}"),
        (
            f"Answer points covered, strict ({pts['cases_all_points']}/{pts['cases_scored']} "
            "answerable cases have all points)",
            f"{pts['rate']:.1%}",
        ),
        (
            f"Model-proposed claims rejected by the validator ({prop['proposed_claims']} proposed)",
            f"{prop['invalid_rate']:.1%}",
        ),
        ("Mean Recall@5 (documents)", f"{ret['mean_recall_at_5']:.4f}"),
        ("Mean Recall@10 (documents)", f"{ret['mean_recall_at_10']:.4f}"),
        ("Mean MRR", f"{ret['mean_mrr']:.4f}"),
        ("Mean nDCG@10", f"{ret['mean_ndcg_at_10']:.4f}"),
    ]
    lines += [f"| {name} | {value} |" for name, value in rows]
    reasons = ", ".join(f"`{k}` {v}" for k, v in prop["invalid_by_reason"].items()) or "none"
    lines += [
        "",
        f"Rejected proposed claims by reason: {reasons}.",
        "The post-validation invariant is 100% by construction when the validator works; the",
        "proposed-claim rejection rate is what measures the model.",
        "",
    ]
    j = s["judge_calibration"]
    if j:
        lines += [
            "## Judge calibration",
            "",
            "- Dataset: `evals/datasets/calibration/banking_calibration_v1.jsonl`",
            f"- Pairs evaluated: {j['pairs_evaluated']}",
            f"- Cohen's kappa: {j['cohens_kappa']:.4f} ({j['note']})",
            f"- Accuracy: {j['accuracy']:.1%} (supported {j['supported_accuracy']:.1%}, "
            f"unsupported {j['unsupported_accuracy']:.1%})",
            "",
            "| Negative type | Correct / total | Accuracy |",
            "|---|---|---|",
        ]
        for nt, v in sorted(j["accuracy_by_negative_type"].items()):
            lines.append(f"| `{nt}` | {v['correct']}/{v['total']} | {v['accuracy']:.1%} |")
    else:
        lines += ["## Judge calibration", "", "_Not evaluated in this run._"]
    lines += ["", f"## Failures ({len(p['failures'])})", ""]
    lines.append("Each cause is generated from the pipeline trace.")
    lines.append("")
    if not p["failures"]:
        lines.append("_No failures recorded._")
    for f in p["failures"]:
        lines.append(f"- `{f['id']}` failed {', '.join(f['failed_checks'])}. Cause: {f['cause']}.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Run an evaluation through the shipped API.")
    ap.add_argument("--sector", default="banking", choices=["banking", "telecom", "insurance"])
    ap.add_argument("--heldout", action="store_true", help="run the held-out set (once)")
    ap.add_argument("--skip-judge", action="store_true")
    a = ap.parse_args()
    run_dev_evaluation(sector=a.sector, is_heldout=a.heldout, skip_judge=a.skip_judge)
