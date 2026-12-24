"""Every setting that changes what the ``vector`` arm retrieves, in one object, hashed (D-033).

The defaults are the settings dev tuning chose, each with its reason. Five were tuned by the declared grid
(:mod:`kglab.retrieval.grid`: settings measured on the dev questions without a model and chosen by a fixed
rule; ``data/runs/dev-grid-retrieval-01``, 32 settings under fact sheet template 3, and
``data/runs/dev-grid-retrieval-02``, 48 under template 4, which chose the same); the others are as built:

* ``bm25_k1 = 1.2``: the usual BM25 default (Robertson and Zaragoza 2009; Lucene's).
* ``bm25_b = 0.1`` (grid; 0.75 as built, the usual default): BM25's length penalty, nearly off. A fact sheet
  is long, and at 0.75 a short chunk that names the same identifier outranked it.
* ``bm25_top_k = dense_top_k = 100``: each first stage passes its best 100 to fusion; deep enough that a unit
  one retriever ranks low can still be lifted by the other.
* ``rrf_k = 60``: reciprocal-rank fusion's constant from Cormack, Clarke and Buettcher (2009), used unchanged
  by most hybrid systems; it needs no score calibration between BM25 and cosine.
* ``fused_top_k = 50``: the candidates the cross-encoder reads (about 1.7 s a question on this CPU).
* ``rerank_n = 10`` (grid: at the chosen setting 20 tied with 10 on both of the grid's measures, and the tie
  rule takes the first; under it all 10 units fit the shared budget on 50 of the 66 dev questions).
* ``lexical_first = 0`` (grid; 0 as built, 1 in tuning rounds 2 and 3): the best BM25 units kept first. The
  questions name a project by its identifier, which BM25 matches exactly, while the dense model and the
  cross-encoder read identifiers poorly: as built, fusion and the rerank left the named project's fact sheet
  out of the 10 kept for 9 of the 21 dev questions that name one. With ``factsheet_first`` on, keeping BM25's
  best unit as well added nothing, so the rule chose 0.
* ``factsheet_first = 1`` (grid; 0 as built): BM25's best fact sheet is kept, first, and the rerank fills the
  rest. First, so that the context budget, which cuts from the end, keeps it.
* ``factsheet_all = 0`` (added in tuning round 5, before the second grid): with 1, that fact sheet is the best
  of all the fact sheets by BM25, not only of BM25's ``bm25_top_k``. A question that names a document and
  asks about its project matches the project's fact sheet by the document id alone, and long chunks that
  share the question's rarer words outranked it (rank 473 for one dev question, measured once by hand; the
  run files keep BM25's top 100 only). At ``bm25_b`` 0.1 it tied with 0 and the tie rule took 0.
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

ADDED_IN_TUNING = ("lexical_first", "factsheet_first", "factsheet_all")  # 0 is as built
# the as-built values of the settings dev tuning changed
AS_BUILT: dict[str, Any] = {"bm25_b": 0.75, "lexical_first": 0, "factsheet_first": 0, "factsheet_all": 0}
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # as kglab.enrich.QUERY_PREFIX


@dataclass(frozen=True)
class RetrievalConfig:
    tokeniser: str = TOKENISER
    bm25_k1: float = 1.2
    bm25_b: float = 0.1
    bm25_top_k: int = 100
    dense_top_k: int = 100
    query_prefix: str = QUERY_PREFIX
    rrf_k: int = 60
    fused_top_k: int = 50
    rerank_n: int = 10
    lexical_first: int = 0
    factsheet_first: int = 1
    factsheet_all: int = 0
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
        if self.factsheet_all not in (0, 1) or self.factsheet_all > self.factsheet_first:
            msg = "factsheet_all must be 0 or 1, and 1 only with factsheet_first"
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
        ``factsheet_first`` and reads as 1, with another hash, unless :data:`AS_BUILT`'s values are added,
        which gives back the recorded ``config_sha256``."""
        return cls(**dict(data))
