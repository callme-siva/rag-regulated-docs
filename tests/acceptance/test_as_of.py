"""Version selection by date (ADR-0010)."""

from dataclasses import dataclass
from datetime import date

import pytest
from knowledgeops.core.as_of import in_force, resolve_as_of

TODAY = date(2026, 10, 29)


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What applied on 1 March 2025?", date(2025, 3, 1)),
        ("Wat gold er op 1 maart 2025?", date(2025, 3, 1)),
        ("Status as of 2024-06-15 please", date(2024, 6, 15)),
        ("Wat was de regel per 15-06-2024?", date(2024, 6, 15)),
        ("What does DORA Article 28 require?", TODAY),
    ],
)
def test_date_found_in_question(question: str, expected: date) -> None:
    resolved, source = resolve_as_of(None, question, TODAY)
    assert resolved == expected
    assert source == ("today" if expected == TODAY else "question")


def test_explicit_field_wins_over_question() -> None:
    assert resolve_as_of(date(2023, 1, 1), "on 1 March 2025?", TODAY) == (
        date(2023, 1, 1),
        "explicit",
    )


@dataclass
class V:
    label: str
    effective_from: date
    effective_to: date | None


VERSIONS = [V("1.0", date(2022, 3, 1), date(2025, 1, 1)), V("2.1", date(2025, 1, 1), None)]


@pytest.mark.parametrize(
    ("as_of", "label"),
    [
        (date(2022, 3, 1), "1.0"),
        (date(2024, 12, 31), "1.0"),
        (date(2025, 1, 1), "2.1"),  # end date is exclusive
        (TODAY, "2.1"),
    ],
)
def test_in_force_exactly_one(as_of: date, label: str) -> None:
    assert [v.label for v in in_force(VERSIONS, as_of)] == [label]


def test_nothing_in_force_before_first_version() -> None:
    assert in_force(VERSIONS, date(2020, 1, 1)) == []
