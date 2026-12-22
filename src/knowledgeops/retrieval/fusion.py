"""Reciprocal Rank Fusion (ADR-0003)."""

from collections import defaultdict


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Fuse multiple ranked lists using Reciprocal Rank Fusion.

    score = sum 1 / (k + rank), where rank is 1-indexed.
    Each item is counted at most once per ranked list.
    Results are sorted by score descending, with ties broken by id ascending.
    """
    if not rankings:
        return []

    scores: dict[str, float] = defaultdict(float)

    for ranking in rankings:
        seen_in_list: set[str] = set()
        rank = 1
        for doc_id in ranking:
            if doc_id not in seen_in_list:
                seen_in_list.add(doc_id)
                scores[doc_id] += 1.0 / (k + rank)
                rank += 1

    # Sort by (-score, doc_id)
    sorted_items = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return sorted_items
