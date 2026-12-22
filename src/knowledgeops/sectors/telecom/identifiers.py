"""Exact identifiers and freshness for the telecom pack."""

import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

# Product codes look like PT-FIB-1000 or PT-MOB-20GB: two letter groups, then a code tail.
PRODUCT_CODE = re.compile(r"\b([A-Za-z]{2}-[A-Za-z]{3}-[A-Za-z0-9]+)\b")
# "Art. 105(3)", "Article 105(3)", "artikel 7.2ab lid 1", "art. 7.2ab(1)"
LEGAL_REF = re.compile(
    r"\b(?:art(?:icle|ikel)?\.?)\s*(\d+(?:\.\d+)?[a-z]*)\s*(?:\((\d+)\)|lid\s+(\d+))?",
    re.IGNORECASE,
)


def extract_identifiers(text: str) -> list[str]:
    """Product codes (upper-cased) and legal references (`art. <n>(<p>)`), first-seen order."""
    found: list[tuple[int, str]] = []
    for m in PRODUCT_CODE.finditer(text):
        found.append((m.start(), m.group(1).upper()))
    for m in LEGAL_REF.finditer(text):
        para = m.group(2) or m.group(3)
        ref = f"art. {m.group(1).lower()}" + (f"({para})" if para else "")
        found.append((m.start(), ref))
    out: list[str] = []
    for _, ident in sorted(found):
        if ident not in out:
            out.append(ident)
    return out


def latest_per_key[T: Mapping[str, Any]](
    items: Iterable[T], key: str, ts: str, as_of: datetime
) -> list[T]:
    """Per `key`, the item with the latest `ts` at or before `as_of`, sorted by key."""
    best: dict[Any, T] = {}
    for item in items:
        if item[ts] > as_of:
            continue
        current = best.get(item[key])
        if current is None or item[ts] > current[ts]:
            best[item[key]] = item
    return [best[k] for k in sorted(best)]
