"""BM25 over every unit, with a fixed tokeniser.

Implemented here (about sixty lines over numpy, which the dense index already needs) rather than taken from a
package: the scoring formula, the tokeniser and the tie rule are then all in this file, fixed and versioned,
and nothing changes under a dependency upgrade. ``bm25s`` or ``rank_bm25`` would add a dependency for the same
formula with their own tokenisers.

**Tokeniser** (:data:`TOKENISER`, ``tok-1``): Unicode NFKC, case folded, then every maximal run of letters
and digits is a token (``P116919``, ``wds``, ``13093989``, ``électricité``); everything else separates tokens.
No stemming and no stop words: the inverse document frequency already discounts common words, and an
identifier must match exactly.

**Score** (Lucene's BM25): for each distinct query term ``t`` in a unit ``d``,
``idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * |d| / avgdl))`` with
``idf(t) = ln(1 + (N - df + 0.5) / (df + 0.5))``, summed over the terms in sorted order (so the float sum is
the same every run). A unit with no query term scores nothing and is not ranked. Ties go to the unit that
comes first in the corpus (sorted by unit id).
"""

from __future__ import annotations

import re
import unicodedata
from array import array
from collections import Counter
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    import numpy.typing as npt

    Floats = npt.NDArray[np.float64]
    Ints = npt.NDArray[np.int64]
else:
    Floats = Ints = Any

TOKENISER = "tok-1"
_TOKEN = re.compile(r"[^\W_]+")


def tokens(text: str) -> list[str]:
    """The tokens of a text under ``tok-1``."""
    return _TOKEN.findall(unicodedata.normalize("NFKC", text).casefold())


class BM25:
    """An inverted index of the texts (in corpus order), its per-posting weights computed once."""

    def __init__(self, texts: Iterable[str], k1: float = 1.2, b: float = 0.75) -> None:
        vocab: dict[str, int] = {}
        term_ids, tfs, docs, lengths = array("q"), array("q"), array("q"), array("q")
        for i, text in enumerate(texts):
            counted = Counter(tokens(text))
            lengths.append(sum(counted.values()))
            for term, count in counted.items():
                term_ids.append(vocab.setdefault(term, len(vocab)))
                tfs.append(count)
                docs.append(i)
        self.vocab = vocab
        self.size = len(lengths)
        terms = np.frombuffer(term_ids, dtype=np.int64)
        order = np.argsort(terms, kind="stable")  # postings grouped by term, each group in corpus order
        self.docs: Ints = np.frombuffer(docs, dtype=np.int64)[order]
        tf = np.frombuffer(tfs, dtype=np.int64)[order].astype(np.float64)
        dl = np.frombuffer(lengths, dtype=np.int64).astype(np.float64)
        avgdl = float(dl.mean()) if self.size and dl.mean() > 0 else 1.0
        df = np.bincount(terms, minlength=len(vocab)).astype(np.int64)
        self.offsets: Ints = np.concatenate(([0], np.cumsum(df))).astype(np.int64)
        self.idf: Floats = np.log1p((self.size - df + 0.5) / (df + 0.5))
        norm = k1 * (1 - b + b * dl[self.docs] / avgdl)
        self.weights: Floats = tf * (k1 + 1) / (tf + norm)

    def scores(self, query: str) -> Floats:
        """Every unit's score for the query (zero where it holds no query term)."""
        out = np.zeros(self.size, dtype=np.float64)
        for term in sorted(set(tokens(query))):
            t = self.vocab.get(term)
            if t is None:
                continue
            lo, hi = self.offsets[t], self.offsets[t + 1]
            out[self.docs[lo:hi]] += self.idf[t] * self.weights[lo:hi]
        return out

    def top(self, query: str, k: int) -> list[tuple[int, float]]:
        """The ``k`` best units (corpus positions) with their scores, best first, ties by position."""
        return top_k(self.scores(query), k, positive_only=True)


def top_k(scores: Floats, k: int, *, positive_only: bool = False) -> list[tuple[int, float]]:
    """The ``k`` highest scores' positions and scores, best first; ties go to the lower position."""
    candidates = np.nonzero(scores > 0)[0] if positive_only else np.arange(len(scores))
    if len(candidates) > k:  # a partial sort first; the cut keeps every unit tied with the k-th
        kth = np.partition(scores[candidates], len(candidates) - k)[len(candidates) - k]
        candidates = candidates[scores[candidates] >= kth]
    order = np.lexsort((candidates, -scores[candidates]))[:k]
    return [(int(candidates[i]), float(scores[candidates[i]])) for i in order]
