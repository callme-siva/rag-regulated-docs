"""Unit test for retrieval experiment findings."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_retrieval_findings_names_highest_mrr_mode() -> None:
    report_dir = sorted((ROOT / "evals" / "reports").glob("*-retrieval"))[-1]
    results_path = report_dir / "results.json"
    report_path = report_dir / "report.md"

    assert results_path.exists(), "retrieval results.json must exist"
    assert report_path.exists(), "retrieval report.md must exist"

    data = json.loads(results_path.read_text(encoding="utf-8"))
    res_by_mode = data["results_by_mode"]
    findings = data.get("findings", [])
    report_text = report_path.read_text(encoding="utf-8")

    # Determine highest MRR mode among retrieval strategies
    valid_modes = [m for m in res_by_mode if m != "no_as_of"]
    best_mode = max(valid_modes, key=lambda m: res_by_mode[m]["mrr"])
    mode_names = {
        "keyword_only": "Keyword Only",
        "vector_only": "Vector Only",
        "hybrid_rrf": "Hybrid RRF",
    }
    expected_name = mode_names.get(best_mode, best_mode)

    # Finding 2 must name the mode with highest MRR
    finding_2 = next((f for f in findings if "Mode Comparison" in f or "R8" in f), "")
    assert finding_2, "Finding 2 must be present in findings"
    assert expected_name in finding_2, f"Finding 2 must name the best MRR mode ({expected_name})"
    assert expected_name in report_text, f"Report text must name {expected_name}"
    # the hybrid-vs-vector sentence is derived from the numbers, so check it against them
    h, v = res_by_mode["hybrid_rrf"]["mrr"], res_by_mode["vector_only"]["mrr"]
    rel = "equal to" if abs(h - v) < 1e-9 else ("above" if h > v else "below")
    assert f"MRR {h:.4f} ({rel} vector-only {v:.4f})" in finding_2
