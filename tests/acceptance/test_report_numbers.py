"""Report honesty.

Every decimal number in a Markdown table of an evaluation report must come from that report's
results.json (same value at the shown precision; a percentage may be a fraction x 100).
"""

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CELL_NUMBER = re.compile(r"(?<![\w.])(\d+\.\d+)(%?)")


def _leaves(x: Any) -> list[float]:
    if isinstance(x, bool):
        return []
    if isinstance(x, int | float):
        return [float(x)]
    if isinstance(x, dict):
        return [v for item in x.values() for v in _leaves(item)]
    if isinstance(x, list):
        return [v for item in x for v in _leaves(item)]
    return []


def _matches(shown: str, pct: bool, leaves: list[float]) -> bool:
    places = len(shown.split(".")[1])
    target = float(shown)
    for v in leaves:
        for candidate in [v * 100, v] if pct else [v]:
            if round(candidate, places) == target:
                return True
    return False


def test_report_table_numbers_come_from_results_json() -> None:
    reports = sorted((ROOT / "evals" / "reports").glob("*/report.md"))
    assert reports, "no evaluation reports found; this test must not pass vacuously"
    problems = []
    for report in reports:
        results = report.parent / "results.json"
        assert results.exists(), f"{report} has no results.json next to it"
        leaves = _leaves(json.loads(results.read_text()))
        for line in report.read_text().splitlines():
            if not line.lstrip().startswith("|"):
                continue
            for shown, pct in CELL_NUMBER.findall(line):
                if not _matches(shown, pct == "%", leaves):
                    problems.append(f"{report.parent.name}: {shown}{pct} not in results.json")
    assert problems == []
