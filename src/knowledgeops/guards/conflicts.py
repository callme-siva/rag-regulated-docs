"""Conflict detection between OFFICIAL and SYNTHETIC passages.

Design decision D20:
  If an internal (SYNTHETIC) policy is *stricter* than the law (sets a shorter
  deadline), that is intentional and must NOT be reported as a conflict.
  Only flag cases where the internal policy is *weaker* (longer deadline) than
  what the law mandates, because that would put Polder Bank out of compliance.

  Examples:
    - GDPR Art. 33: 72 hours; internal SYN-PROC-INC: 48 hours  → stricter, no conflict
    - DORA Art. 17: 4 hours; internal policy: 24 hours          → weaker, conflict
"""

import re

from knowledgeops.retrieval.retriever import RetrievedChunk

# Numbers in digits or words (EN/NL); Dutch "een" before a unit means one ("een maand").
NUMBER_WORDS: dict[str, int] = {
    "one": 1, "een": 1, "één": 1, "two": 2, "twee": 2, "three": 3, "drie": 3, "four": 4,
    "vier": 4, "five": 5, "vijf": 5, "six": 6, "zes": 6, "twelve": 12, "twaalf": 12,
}  # fmt: skip
DEADLINE_PATTERN = re.compile(
    r"\b(\d+|" + "|".join(NUMBER_WORDS) + r")[\s-]*"
    r"(hours?|uur|days?|dagen|months?|maand(?:en)?|years?|jaar)\b",
    re.IGNORECASE,
)

# Units of one family are compared with each other.
UNIT_FAMILY: dict[str, str] = {
    "hour": "hours", "hours": "hours", "uur": "hours",
    "day": "days", "days": "days", "dag": "days", "dagen": "days",
    "month": "months", "months": "months", "maand": "months", "maanden": "months",
    "year": "years", "years": "years", "jaar": "years",
}  # fmt: skip
FAMILY_HOURS = {"hours": 1.0, "days": 24.0, "months": 720.0, "years": 8760.0}


def _number(token: str) -> int:
    return int(token) if token.isdigit() else NUMBER_WORDS[token.lower()]


def _extract_deadlines(content: str) -> dict[str, tuple[int, float]]:
    """Return {unit_family: (value, hours)}, keeping the shortest deadline per family."""
    result: dict[str, tuple[int, float]] = {}
    for num, unit in DEADLINE_PATTERN.findall(content):
        family = UNIT_FAMILY[unit.lower()]
        val = _number(num)
        hrs = val * FAMILY_HOURS[family]
        if family not in result or hrs < result[family][1]:
            result[family] = (val, hrs)
    return result


def detect_conflicts(chunks: list[RetrievedChunk]) -> list[dict[str, str]]:
    """Detect deadline disagreements between OFFICIAL and SYNTHETIC chunks.

    Per D20: internal policies that are *stricter* (shorter deadline) than law
    are NOT conflicts. Only flag SYNTHETIC passages that allow *more* time than
    the OFFICIAL text for the same unit family.
    """
    official_chunks = [c for c in chunks if c.authority == "OFFICIAL"]
    synthetic_chunks = [c for c in chunks if c.authority == "SYNTHETIC"]

    conflicts: list[dict[str, str]] = []

    for off in official_chunks:
        off_deadlines = _extract_deadlines(off.content)
        if not off_deadlines:
            continue

        for syn in synthetic_chunks:
            syn_deadlines = _extract_deadlines(syn.content)
            if not syn_deadlines:
                continue

            # Only compare when both chunks contain the same unit family
            for unit in set(off_deadlines) & set(syn_deadlines):
                off_val, off_hrs = off_deadlines[unit]
                syn_val, syn_hrs = syn_deadlines[unit]

                # Stricter internal rule (shorter deadline) → no conflict
                if syn_hrs <= off_hrs:
                    continue

                # Weaker internal rule → flag as conflict
                conflicts.append(
                    {
                        "official_chunk_id": off.chunk_id,
                        "synthetic_chunk_id": syn.chunk_id,
                        "unit": unit,
                        "official_value": str(off_val),
                        "synthetic_value": str(syn_val),
                        "detail": (
                            f"Disagreement on {unit}: OFFICIAL requires ≤ {off_val} {unit} "
                            f"({off_hrs:.0f}h), SYNTHETIC allows {syn_val} {unit} "
                            f"({syn_hrs:.0f}h). "
                            f"OFFICIAL takes precedence — internal policy is weaker than law."
                        ),
                    }
                )

    return conflicts
