"""Endorsement and exclusion hierarchy for the insurance pack.

Code decides cover; the model only explains the decision with citations.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Literal


@dataclass(frozen=True)
class Clause:
    clause_id: str
    kind: str
    precedence: int
    topic: str
    effect: Literal["covered", "excluded"]
    effective_from: date
    effective_to: date | None
    scope: frozenset[str] | None  # None = all areas


@dataclass(frozen=True)
class Decision:
    effect: str  # "covered" | "excluded" | "unknown"
    decided_by: str | None
    overridden: list[str] = field(default_factory=list)


def in_force(c: Clause, as_of: date) -> bool:
    """Start inclusive, end exclusive."""
    return c.effective_from <= as_of and (c.effective_to is None or as_of < c.effective_to)


def resolve_coverage(
    clauses: Iterable[Clause], topic: str, as_of: date, area: str | None
) -> Decision:
    """The in-force, in-scope clause with the highest precedence (then latest start) decides."""
    live = [
        c
        for c in clauses
        if c.topic == topic
        and in_force(c, as_of)
        and (c.scope is None or (area is not None and area in c.scope))
    ]
    if not live:
        return Decision("unknown", None, [])
    live.sort(key=lambda c: (-c.precedence, -c.effective_from.toordinal(), c.clause_id))
    return Decision(live[0].effect, live[0].clause_id, [c.clause_id for c in live[1:]])
