"""BM25 over the units, with the fixed tokeniser ``tok-1`` (kglab.retrieval.bm25)."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from kglab.retrieval.bm25 import BM25, TOKENISER, tokens, top_k


def test_the_tokeniser_is_fixed_and_keeps_identifiers_whole() -> None:
    assert TOKENISER == "tok-1"
    assert tokens("Project P116919: wds-13093989, Électricité_grid!") == [
        "project",
        "p116919",
        "wds",
        "13093989",
        "électricité",
        "grid",
    ]
    assert tokens("\uff26\uff35\uff2c\uff2c width") == [
        "full",
        "width",
    ]  # full-width letters: NFKC, then case folded
    assert tokens("  ...  ") == []


def _reference(texts: list[str], query: str, k1: float = 1.2, b: float = 0.75) -> list[float]:
    """BM25 written out term by term, the formula of the module docstring."""
    docs = [Counter(tokens(t)) for t in texts]
    n = len(docs)
    avgdl = sum(sum(d.values()) for d in docs) / n
    out = []
    for d in docs:
        dl = sum(d.values())
        score = 0.0
        for term in sorted(set(tokens(query))):
            df = sum(1 for x in docs if term in x)
            if not df or term not in d:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            tf = d[term]
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avgdl))
        out.append(score)
    return out


WORDS = st.sampled_from(["grid", "pump", "dam", "road", "rail", "solar", "canal", "meter"])


@given(
    st.lists(st.lists(WORDS, min_size=1, max_size=12).map(" ".join), min_size=1, max_size=8),
    st.lists(WORDS, min_size=1, max_size=4).map(" ".join),
)
def test_scores_match_the_formula_written_out(texts: list[str], query: str) -> None:
    got = BM25(texts).scores(query)
    assert np.allclose(got, _reference(texts, query), rtol=1e-12, atol=1e-12)


def test_top_ranks_best_first_ties_by_corpus_order_and_drops_units_without_a_query_term() -> None:
    index = BM25(["grid pump", "dam", "grid pump", "grid grid grid pump", "rail"])
    ranked = index.top("grid pump", 10)
    assert [p for p, _ in ranked] == [3, 0, 2]  # 0 and 2 tie: the earlier first; 1 and 4 hold no query term
    assert ranked[1][1] == ranked[2][1]
    assert [p for p, _ in index.top("grid", 1)] == [3]
    assert index.top("unknownword", 5) == []
    assert index.top("Grid PUMP pump", 3) == ranked  # a repeated query term counts once; case does not matter


def test_an_empty_corpus_and_a_corpus_of_empty_texts_rank_nothing() -> None:
    assert BM25([]).top("grid", 3) == []
    assert BM25(["", "..."]).top("grid", 3) == []


def test_top_k_keeps_every_unit_tied_with_the_cut_until_the_tie_rule_orders_them() -> None:
    scores = np.array([0.5, 0.9, 0.5, 0.1, 0.5, 0.0])
    assert top_k(scores, 3) == [(1, 0.9), (0, 0.5), (2, 0.5)]
    assert top_k(scores, 10, positive_only=True) == [(1, 0.9), (0, 0.5), (2, 0.5), (4, 0.5), (3, 0.1)]
    assert top_k(scores, 10)[-1] == (5, 0.0)
