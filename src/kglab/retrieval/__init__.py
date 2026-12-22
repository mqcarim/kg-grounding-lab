"""Retrieval for the ``vector`` arm (EVAL_DESIGN section 1): BM25 and dense, fused, then reranked.

* :mod:`kglab.retrieval.corpus` - every retrievable unit with a stable id: each local-use chunk (D-015), each
  open-text chunk (D-001 item 7) and one fact sheet per project, and the corpus manifest SHA over them;
* :mod:`kglab.retrieval.factsheet` - the fact sheet template, rendered from the normalised tables;
* :mod:`kglab.retrieval.bm25` - BM25 with a fixed tokeniser;
* :mod:`kglab.retrieval.models` - the pinned embedding model and reranker, their files checked by SHA-256;
* :mod:`kglab.retrieval.dense` - the dense index: built once, checkpointed by unit id, local only;
* :mod:`kglab.retrieval.config` - every setting that changes a ranking, in one hashed object;
* :mod:`kglab.retrieval.search` - reciprocal-rank fusion, the rerank, and the run files (D-001 item 3);
* :mod:`kglab.retrieval.commands` - ``kglab retrieval index`` and ``kglab retrieval search``.

Nothing here writes text or vectors of local-use documents anywhere git could track: the dense index lives in
a gitignored folder (``data/index``), and a run file holds unit ids and scores only (D-001 items 3 and 5).
"""

from __future__ import annotations


class RetrievalError(Exception):
    """Retrieval cannot go on (a corpus that does not match its index, a model whose files differ, an
    incomplete dense index): reported as one line by ``kglab retrieval``, never with any document text."""
