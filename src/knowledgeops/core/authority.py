"""Source authority ordering (OFFICIAL > SYNTHETIC > MAPPING)."""

from collections.abc import Callable

AUTHORITY_PRIORITY = {
    "OFFICIAL": 0,
    "SYNTHETIC": 1,
    "MAPPING": 2,
}


def sort_by_authority[T](items: list[T], label: Callable[[T], str]) -> list[T]:
    """Stable sort items by authority: OFFICIAL < SYNTHETIC < MAPPING."""
    return sorted(items, key=lambda item: AUTHORITY_PRIORITY.get(label(item).upper(), 99))
