"""Retrieval and evaluation metrics."""

import math


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Recall at rank k."""
    if not relevant:
        return 0.0
    top_k = ranked[:k]
    hits = len(set(top_k) & relevant)
    return float(hits) / len(relevant)


def mrr(ranked: list[str], relevant: set[str]) -> float:
    """Mean Reciprocal Rank for a single query."""
    if not relevant:
        return 0.0
    for idx, doc_id in enumerate(ranked):
        if doc_id in relevant:
            return 1.0 / (idx + 1)
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Normalized Discounted Cumulative Gain at rank k (binary relevance)."""
    if not relevant:
        return 0.0

    top_k = ranked[:k]
    dcg = 0.0
    for idx, doc_id in enumerate(top_k):
        if doc_id in relevant:
            # 1-indexed rank is idx + 1; log2(rank + 1) is log2(idx + 2)
            dcg += 1.0 / math.log2(idx + 2)

    # Ideal DCG uses min(|relevant|, k) items at the top
    n_ideal = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(n_ideal))

    if idcg == 0.0:
        return 0.0

    return dcg / idcg


def cohens_kappa(a: list[int], b: list[int]) -> float:
    """Cohen's kappa coefficient between two raters.

    Returns 1.0 when expected agreement is 1.0 or observed agreement is perfect.
    """
    if len(a) != len(b) or not a:
        return 1.0

    n = len(a)
    # Observed agreement
    po = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n

    # Unique categories across both
    categories = sorted(set(a) | set(b))
    pe = 0.0
    for cat in categories:
        p_a = sum(1 for x in a if x == cat) / n
        p_b = sum(1 for y in b if y == cat) / n
        pe += p_a * p_b

    if math.isclose(pe, 1.0) or math.isclose(1.0 - pe, 0.0):
        return 1.0

    return (po - pe) / (1.0 - pe)
