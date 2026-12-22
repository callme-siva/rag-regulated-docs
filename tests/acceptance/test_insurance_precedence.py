"""Insurance signature: endorsement and exclusion hierarchy."""

from datetime import date

import pytest
from knowledgeops.sectors.insurance.precedence import Clause, resolve_coverage

BASE_FLOOD = Clause("HC-BASE-7.3", "base", 0, "flood", "excluded", date(2025, 1, 1), None, None)
E12 = Clause(
    "HC-E-12",
    "endorsement",
    10,
    "flood",
    "covered",
    date(2026, 4, 1),
    None,
    frozenset({"1011", "1012"}),
)
E15 = Clause(
    "HC-E-15",
    "endorsement",
    10,
    "flood",
    "excluded",
    date(2026, 9, 1),
    date(2027, 1, 1),
    frozenset({"1012"}),
)
BASE_FIRE = Clause("HC-BASE-4.1", "base", 0, "fire", "covered", date(2025, 1, 1), None, None)
CLAUSES = [BASE_FLOOD, E12, E15, BASE_FIRE]


@pytest.mark.parametrize(
    ("as_of", "area", "effect", "decided_by", "overridden"),
    [
        (date(2026, 3, 1), "1011", "excluded", "HC-BASE-7.3", []),  # before E-12
        (date(2026, 5, 10), "1011", "covered", "HC-E-12", ["HC-BASE-7.3"]),
        (date(2026, 4, 1), "1011", "covered", "HC-E-12", ["HC-BASE-7.3"]),  # start inclusive
        (date(2026, 5, 10), "2000", "excluded", "HC-BASE-7.3", []),  # outside E-12 scope
        # same precedence: the later-starting endorsement wins
        (date(2026, 10, 1), "1012", "excluded", "HC-E-15", ["HC-E-12", "HC-BASE-7.3"]),
        (date(2027, 1, 1), "1012", "covered", "HC-E-12", ["HC-BASE-7.3"]),  # E-15 ended
    ],
)
def test_flood_cover_by_date_and_scope(
    as_of: date, area: str, effect: str, decided_by: str, overridden: list[str]
) -> None:
    d = resolve_coverage(CLAUSES, "flood", as_of, area)
    assert (d.effect, d.decided_by, d.overridden) == (effect, decided_by, overridden)


def test_other_topics_unaffected_and_unknown_topic() -> None:
    assert resolve_coverage(CLAUSES, "fire", date(2026, 5, 10), "1011").effect == "covered"
    unknown = resolve_coverage(CLAUSES, "earthquake", date(2026, 5, 10), "1011")
    assert (unknown.effect, unknown.decided_by, unknown.overridden) == ("unknown", None, [])


def test_input_order_does_not_matter() -> None:
    a = resolve_coverage(CLAUSES, "flood", date(2026, 10, 1), "1012")
    b = resolve_coverage(list(reversed(CLAUSES)), "flood", date(2026, 10, 1), "1012")
    assert a == b


def test_higher_precedence_beats_a_later_base_version() -> None:
    later_base = Clause(
        "HC-BASE-7.3b", "base", 0, "flood", "excluded", date(2026, 6, 1), None, None
    )
    d = resolve_coverage([BASE_FLOOD, E12, later_base], "flood", date(2026, 7, 1), "1011")
    assert (d.effect, d.decided_by) == ("covered", "HC-E-12")
