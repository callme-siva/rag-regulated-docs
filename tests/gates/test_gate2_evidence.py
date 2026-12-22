"""banking is reliable: evidence checks.

File-based: runs without services. Each check verifies that an evaluation or operations result
exists, is complete and is traceable to its inputs. Passing is necessary, not
sufficient: the live demo tests and the security suite must pass too.
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "evals" / "datasets"
REPORTS = ROOT / "evals" / "reports"


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _one(pattern: str) -> Path:
    found = sorted(REPORTS.glob(pattern))
    assert found, f"no report matching {pattern}"
    return found[-1]


def _results(folder: Path) -> dict[str, Any]:
    return json.loads((folder / "results.json").read_text())


# ---------------------------------------------------------------- baseline
def test_baseline_covers_the_whole_dev_set_with_traceable_inputs() -> None:
    res = _results(_one("*-baseline*"))
    dev_files = sorted((DATASETS / "dev").glob("*.jsonl"))
    total = sum(len(_rows(f)) for f in dev_files)
    assert total >= 60
    assert res["summary"]["total_cases"] == total, "baseline must run every dev question"
    assert len(res["per_case_results"]) == total
    assert len(res["failures"]) == res["summary"]["failed_cases"]
    assert {f.name: _sha(f) for f in dev_files} == res["dataset_hashes"], "dataset hash mismatch"
    for key in ("llm_model", "embedder_model", "chunk_strategy", "retrieval"):
        assert res["config"][key], key


def test_judge_is_calibrated_on_every_pair_with_error_breakdown() -> None:
    res = _results(_one("*-baseline*"))
    cal = res["summary"]["judge_calibration"]
    pairs = _rows(DATASETS / "calibration" / "banking_calibration_v1.jsonl")
    assert cal["pairs_evaluated"] == len(pairs) == 60, (
        "kappa without evaluated pairs is meaningless"
    )
    assert -1.0 <= cal["cohens_kappa"] <= 1.0
    types = {p["negative_type"] for p in pairs if p["negative_type"]}
    assert set(cal["accuracy_by_negative_type"]) == types


def test_thresholds_are_written_from_the_baseline_and_not_tuned() -> None:
    path = ROOT / "evals" / "thresholds.yaml"
    first = path.read_text().splitlines()[0]
    m = re.match(r"# set from baseline (evals/reports/\S+/report\.md); not tuned", first)
    assert m, first
    assert (ROOT / m.group(1)).exists()
    values = yaml.safe_load(path.read_text())
    assert values and all(isinstance(v, int | float) for v in _flat(values))


def _flat(x: Any) -> list[Any]:
    if isinstance(x, dict):
        return [v for item in x.values() for v in _flat(item)]
    return [x]


def test_heldout_set_was_run_exactly_once_on_the_locked_file() -> None:
    found = sorted(REPORTS.glob("*-heldout*"))
    assert len(found) == 1, f"held-out must be run exactly once, found {len(found)}"
    res = _results(found[0])
    locked = (DATASETS / "heldout" / "SHA256SUMS").read_text().split()[0]
    assert res["dataset_hashes"] == {"banking_heldout_v1.jsonl": locked}
    assert res["summary"]["total_cases"] == 40


# ---------------------------------------------------------------- security evidence
def test_security_doc_reports_the_real_suite_result_and_gaps() -> None:
    doc = (ROOT / "docs" / "security-and-guardrails.md").read_text()
    n_tests = len(
        re.findall(
            r"^def test_", (ROOT / "tests/security/test_security_suite.py").read_text(), re.M
        )
    )
    m = re.search(r"passed (\d+)/(\d+) defined safety tests \(suite v1\)", doc)
    assert m and int(m.group(1)) == int(m.group(2)) == n_tests, "state the real N/N"
    assert re.search(r"^#+ .*known gaps", doc, re.I | re.M)
    flow = (ROOT / "docs" / "data-flow-and-storage.md").read_text().lower()
    for place in ("jobs", "chunks", "logs", "delet"):
        assert place in flow, place


# ---------------------------------------------------------------- operations
def test_operations_evidence_is_measured_and_named() -> None:
    res = (ROOT / "docs" / "ops" / "resource-report.md").read_text()
    assert "measured on the dev laptop" in res.lower()
    assert re.search(r"\bp50\b", res) and re.search(r"\bp95\b", res)
    assert re.search(r"`[^`]*(vm_stat|ps |psutil|time )[^`]*`", res), "name the measuring command"
    script = ROOT / "scripts" / "ops" / "network_off.sh"
    assert script.exists() and script.stat().st_mode & 0o111
    assert (ROOT / "scripts" / "ops" / "load_smoke.py").exists()


def test_documentation_set_is_complete() -> None:
    docs = ROOT / "docs"
    for name in ("runbook.md", "known-limitations.md", "architecture.md", "evaluation.md"):
        text = (docs / name).read_text()
        assert len(text.splitlines()) >= 20, f"{name} is a stub"
    assert "```mermaid" in (docs / "architecture.md").read_text()
    readme = (ROOT / "README.md").read_text()
    for section in ("How it works", "Run locally", "Results", "Limitations"):
        assert re.search(rf"^#+ {section}", readme, re.M), section
    for link in re.findall(r"\]\((?!https?://)([^)#]+)\)", readme):
        assert (ROOT / link).exists(), f"README links to missing {link}"
