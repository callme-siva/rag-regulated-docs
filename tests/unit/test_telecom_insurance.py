"""Telecom and insurance unit checks: clause tags, wording, conflicts, sector locks."""

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from knowledgeops.guards.conflicts import detect_conflicts
from knowledgeops.ingestion.clauses import parse_clause_tags
from knowledgeops.sectors.insurance.coverage import CoverageResult, coverage_sentence
from knowledgeops.sectors.insurance.precedence import Decision
from tests.acceptance.test_report_numbers import CELL_NUMBER, _leaves, _matches
from tests.unit.test_conflicts import _chunk

ROOT = Path(__file__).resolve().parents[2]


def test_clause_tags_parse_in_english_and_dutch() -> None:
    text = (
        "Flood is not covered. [clause HC-BASE-7.3, topic: flood, effect: excluded]\n"
        "Brand is gedekt. [clausule HC-BASE-4.1, topic: fire, effect: covered]"
    )
    assert parse_clause_tags(text) == [
        ("HC-BASE-7.3", "flood", "excluded"),
        ("HC-BASE-4.1", "fire", "covered"),
    ]


def test_a_clause_tagged_twice_with_different_effect_fails() -> None:
    text = (
        "[clause HC-E-12, topic: flood, effect: covered] "
        "[clause HC-E-12, topic: flood, effect: excluded]"
    )
    with pytest.raises(ValueError, match="HC-E-12"):
        parse_clause_tags(text)


def test_a_mention_without_tag_is_not_a_clause() -> None:
    assert parse_clause_tags("as described in clause HC-BASE-7.3 is covered") == []


def _result(effect: str, by: str, over: list[str]) -> CoverageResult:
    return CoverageResult("flood", Decision(effect, by, over), needs_area=False)


def test_coverage_sentence_names_deciding_and_overridden_clauses() -> None:
    en = coverage_sentence(
        _result("covered", "HC-E-12", ["HC-BASE-7.3"]), "en", date(2026, 5, 10), "1011"
    )
    assert en == (
        "Flood damage is covered on 2026-05-10 for postcode area 1011 under clause HC-E-12, "
        "which overrides HC-BASE-7.3."
    )
    nl = coverage_sentence(_result("excluded", "HC-BASE-7.3", []), "nl", date(2026, 3, 1), "1011")
    assert nl == (
        "Schade door overstroming is op 2026-03-01 voor postcodegebied 1011 niet gedekt "
        "volgens clausule HC-BASE-7.3."
    )


def test_dutch_and_word_numbers_compare_within_one_unit_family() -> None:
    law = _chunk("OFF-TW@1#1", "OFFICIAL", "met een opzegtermijn van ten hoogste een maand")
    eecc = _chunk("OFF-EECC@1#1", "OFFICIAL", "a maximum one-month notice period")
    policy = _chunk("SYN-TEL-KLANT@1#1", "SYNTHETIC", "met een opzegtermijn van drie maanden.")
    got = {(c["official_chunk_id"], c["official_value"], c["synthetic_value"], c["unit"])
           for c in detect_conflicts([law, eecc, policy])}  # fmt: skip
    assert got == {
        ("OFF-TW@1#1", "1", "3", "months"),
        ("OFF-EECC@1#1", "1", "3", "months"),
    }
    # the same notice as the law is not weaker, so no conflict
    strict = _chunk("SYN-X@1#1", "SYNTHETIC", "opzeggen met een opzegtermijn van een maand")
    assert detect_conflicts([law, strict]) == []


@pytest.mark.parametrize("sector", ["telecom", "insurance"])
def test_telecom_insurance_heldout_sets_are_hash_locked(sector: str) -> None:
    held = ROOT / "evals" / "datasets" / sector / "heldout"
    files = sorted(held.glob("*.jsonl"))
    assert files
    lock = (held / "SHA256SUMS").read_text()
    for f in files:
        assert f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}" in lock


@pytest.mark.parametrize("sector", ["telecom", "insurance"])
def test_telecom_insurance_report_numbers_come_from_results_json(sector: str) -> None:
    problems = []
    for report in sorted((ROOT / "evals" / "reports" / sector).glob("*/report.md")):
        results = report.parent / "results.json"
        assert results.exists(), report
        leaves = _leaves(json.loads(results.read_text()))
        for line in report.read_text().splitlines():
            if line.lstrip().startswith("|"):
                for shown, pct in CELL_NUMBER.findall(line):
                    if not _matches(shown, pct == "%", leaves):
                        problems.append(f"{report.parent.name}: {shown}{pct}")
    assert problems == []


def test_cover_is_decided_only_for_a_topic_the_question_names() -> None:
    from knowledgeops.sectors.insurance.coverage import topic_named

    assert topic_named("flood", "Is overstromingsschade gedekt onder polis HC-2026?")
    assert topic_named("flood", "Is flood damage covered?")
    assert not topic_named("fire", "What are the main exclusions of HC-2026?")
