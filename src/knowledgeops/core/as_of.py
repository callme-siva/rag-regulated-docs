"""Date resolution and in-force version selection (ADR-0010)."""

import re
from datetime import date
from typing import Any, Literal

MONTHS_EN = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

MONTHS_NL = {
    "januari": 1,
    "februari": 2,
    "maart": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "augustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "december": 12,
}

ALL_MONTHS = {**MONTHS_EN, **MONTHS_NL}

# YYYY-MM-DD
ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

# DD-MM-YYYY
DMY_DATE_RE = re.compile(r"\b(\d{1,2})-(\d{1,2})-(\d{4})\b")

# D <month> YYYY (e.g. 1 March 2025 or 1 maart 2025)
MONTH_NAME_RE = re.compile(
    r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b",
    re.IGNORECASE,
)


def extract_date_from_text(text: str) -> date | None:
    # 1. ISO date YYYY-MM-DD
    m_iso = ISO_DATE_RE.search(text)
    if m_iso:
        try:
            return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            pass

    # 2. DD-MM-YYYY
    m_dmy = DMY_DATE_RE.search(text)
    if m_dmy:
        try:
            return date(int(m_dmy.group(3)), int(m_dmy.group(2)), int(m_dmy.group(1)))
        except ValueError:
            pass

    # 3. D <month> YYYY
    for m in MONTH_NAME_RE.finditer(text):
        day_str, month_str, year_str = m.group(1), m.group(2).lower(), m.group(3)
        if month_str in ALL_MONTHS:
            try:
                return date(int(year_str), ALL_MONTHS[month_str], int(day_str))
            except ValueError:
                pass

    return None


def resolve_as_of(
    explicit: date | None, question: str, today: date
) -> tuple[date, Literal["explicit", "question", "today"]]:
    """Resolve the effective date for version filtering."""
    if explicit is not None:
        return explicit, "explicit"

    found = extract_date_from_text(question)
    if found is not None:
        return found, "question"

    return today, "today"


def in_force(versions: list[Any], as_of: date) -> list[Any]:
    """Filter versions in force at as_of date. effective_to is exclusive."""
    return [
        v
        for v in versions
        if v.effective_from <= as_of and (v.effective_to is None or v.effective_to > as_of)
    ]
