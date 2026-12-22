"""Clause tags in insurance documents."""

import re

CLAUSE_TAG = re.compile(
    r"\[(?:clause|clausule)\s+([A-Z0-9][A-Z0-9.\-]*),\s*topic:\s*([a-z_]+),\s*"
    r"effect:\s*(covered|excluded)\]"
)


def parse_clause_tags(text: str) -> list[tuple[str, str, str]]:
    """(clause_id, topic, effect) for every tag, in order. A repeated id must agree."""
    seen: dict[str, tuple[str, str]] = {}
    out: list[tuple[str, str, str]] = []
    for clause_id, topic, effect in CLAUSE_TAG.findall(text):
        if clause_id in seen:
            if seen[clause_id] != (topic, effect):
                raise ValueError(f"clause {clause_id} tagged twice with different topic/effect")
            continue
        seen[clause_id] = (topic, effect)
        out.append((clause_id, topic, effect))
    return out
