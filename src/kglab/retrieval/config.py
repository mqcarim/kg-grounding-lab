"""Every setting that changes what the ``vector`` arm retrieves, in one object, hashed (D-033).

The defaults are the starting point for tuning on dev, each with its reason:

* ``bm25_k1 = 1.2``, ``bm25_b = 0.75``: the usual BM25 defaults (Robertson and Zaragoza 2009; Lucene's).
* ``bm25_top_k = dense_top_k = 100``: each first stage passes its best 100 to fusion; deep enough that a unit
  one retriever ranks low can still be lifted by the other.
* ``rrf_k = 60``: reciprocal-rank fusion's constant from Cormack, Clarke and Buettcher (2009), used unchanged
  by most hybrid systems; it needs no score calibration between BM25 and cosine.
* ``fused_top_k = 50``: the candidates the cross-encoder reads (about 1.7 s a question on this CPU).
* ``rerank_n = 10``: the units kept after the rerank; the shared context budget (chair's plan, step 5) is
  applied by the arm when it builds the prompt, and may keep fewer.
* ``lexical_first = 1``: the best BM25 unit is always kept, first, and the rerank fills the rest. Set on dev
  (EVAL_DESIGN section 1, "Tuning on dev"; as built, 0): the questions name a project by its identifier, which
  BM25 matches exactly (the named project's fact sheet was its best unit for 15 of the 21 dev questions that
  name one), while the dense model and the cross-encoder read identifiers poorly, and fusion and the rerank
  left that fact sheet out of the 10 kept for 9 of the 21. First, so that the context budget, which cuts from
  the end, keeps it.
* ``query_prefix``: bge-small's instruction for short queries against passages (its model card); the
  documents are embedded without one.
* ``unit_headers = True``: a chunk is indexed (BM25, dense, rerank) with a one-line header naming its
  document type, document id and project identifiers (open metadata, never the document's words), so a
  question that names a project or document can reach its chunks.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

from kglab.eval import canonical, sha256_text
from kglab.retrieval import models
from kglab.retrieval.bm25 import TOKENISER
from kglab.retrieval.corpus import HEADER_VERSION

ADDED_IN_TUNING = ("lexical_first", "factsheet_first")  # 0 is as built
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # as kglab.enrich.QUERY_PREFIX


@dataclass(frozen=True)
class RetrievalConfig:
    tokeniser: str = TOKENISER
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    bm25_top_k: int = 100
    dense_top_k: int = 100
    query_prefix: str = QUERY_PREFIX
    rrf_k: int = 60
    fused_top_k: int = 50
    rerank_n: int = 10
    lexical_first: int = 1
    factsheet_first: int = 0
    unit_headers: bool = True
    header_version: str = HEADER_VERSION
    embedding_model: str = models.EMBEDDING.name
    embedding_revision: str = models.EMBEDDING.revision
    reranker_model: str = models.RERANKER.name
    reranker_revision: str = models.RERANKER.revision

    def __post_init__(self) -> None:
        for name in ("bm25_top_k", "dense_top_k", "rrf_k", "fused_top_k", "rerank_n"):
            if getattr(self, name) < 1:
                msg = f"{name} must be at least 1"
                raise ValueError(msg)
        if not 0 <= self.lexical_first <= self.rerank_n:
            msg = "lexical_first must be between 0 and rerank_n (the units it keeps are among those kept)"
            raise ValueError(msg)
        if self.factsheet_first not in (0, 1) or self.lexical_first + self.factsheet_first > self.rerank_n:
            msg = "factsheet_first must be 0 or 1, and with lexical_first at most rerank_n"
            raise ValueError(msg)
        if self.rerank_n > self.fused_top_k:
            msg = "rerank_n cannot exceed fused_top_k (the reranker keeps some of what it reads)"
            raise ValueError(msg)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def sha256(self) -> str:
        """The SHA-256 of the canonical JSON of every setting; a setting added in dev tuning
        (:data:`ADDED_IN_TUNING`) only when it is not 0, so that the as-built config, which had no such
        setting, keeps the hash its committed run files record."""
        data = self.as_dict()
        for name in ADDED_IN_TUNING:
            if not data[name]:
                del data[name]
        return sha256_text(canonical(data))

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RetrievalConfig:
        """A config from a dict; a setting it leaves out keeps its default. A config recorded before a
        setting existed therefore reads with today's default: the as-built runs' ``retrieval.config`` has no
        ``lexical_first`` and reads as 1, with another hash, unless ``lexical_first: 0`` is added, which gives
        back the recorded ``config_sha256``."""
        return cls(**dict(data))
