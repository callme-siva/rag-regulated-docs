"""Hand-computed examples."""

import math

import pytest
from knowledgeops.evaluation.metrics import cohens_kappa, mrr, ndcg_at_k, recall_at_k
from knowledgeops.retrieval.fusion import rrf_fuse


def test_rrf_hand_example() -> None:
    # k=60: a = 1/61 + 1/62 ; b = 1/62 + 1/61 ; c = 1/63 ; d = 1/63
    fused = rrf_fuse([["a", "b", "c"], ["b", "a", "d"]], k=60)
    ids = [i for i, _ in fused]
    assert ids == ["a", "b", "c", "d"]  # ties broken by id ascending
    scores = dict(fused)
    assert math.isclose(scores["a"], 1 / 61 + 1 / 62)
    assert math.isclose(scores["c"], 1 / 63)


def test_rrf_single_list_keeps_order_and_ignores_duplicates() -> None:
    fused = rrf_fuse([["x", "y", "x"]])
    assert [i for i, _ in fused] == ["x", "y"]
    assert math.isclose(dict(fused)["x"], 1 / 61)  # a repeated id counts once per list
    assert rrf_fuse([]) == []


def test_rrf_tie_broken_by_id() -> None:
    assert [i for i, _ in rrf_fuse([["b2"], ["a9"]])] == ["a9", "b2"]


def test_recall_mrr_ndcg() -> None:
    ranked = ["d1", "d2", "d3", "d4", "d5", "d6"]
    relevant = {"d2", "d5", "d9"}
    assert recall_at_k(ranked, relevant, 5) == pytest.approx(2 / 3)
    assert recall_at_k(ranked, relevant, 1) == 0.0
    assert mrr(ranked, relevant) == pytest.approx(1 / 2)
    assert mrr(ranked, {"zz"}) == 0.0
    dcg = 1 / math.log2(3) + 1 / math.log2(6)
    idcg = 1 + 1 / math.log2(3) + 1 / math.log2(4)
    assert ndcg_at_k(ranked, relevant, 5) == pytest.approx(dcg / idcg)
    assert recall_at_k(ranked, set(), 5) == 0.0
    # ideal DCG uses at most k relevant items
    assert ndcg_at_k(["d2", "d1"], relevant, 1) == pytest.approx(1.0)


def test_cohens_kappa_hand_example() -> None:
    a = [1, 1, 0, 0, 1, 0, 1, 1, 0, 1]
    b = [1, 0, 0, 0, 1, 0, 1, 1, 1, 1]
    # po = 0.8 ; pe = 0.6*0.6 + 0.4*0.4 = 0.52 ; kappa = 0.28/0.48
    assert cohens_kappa(a, b) == pytest.approx(0.28 / 0.48)
    assert cohens_kappa([1, 1], [1, 1]) == 1.0
