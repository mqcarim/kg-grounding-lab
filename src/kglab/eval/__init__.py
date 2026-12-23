"""The evaluation harness (EVAL_DESIGN sections 1 and 3; the pre-registration plan's step 3).

* :mod:`kglab.eval.models` - the pinned local models and the digest check;
* :mod:`kglab.eval.ollama` - a client that can only read the server's state and chat;
* :mod:`kglab.eval.cache` - the D-001 cache key and the write-time quote caps;
* :mod:`kglab.eval.guard` - the test-split guard and the run-once ledger;
* :mod:`kglab.eval.prompts` - the prompt templates and the one answer schema;
* :mod:`kglab.eval.arms` - the arm protocol (a sequence of cached model calls) and ``closed_book``;
* :mod:`kglab.eval.kg_sparql` - the ``kg_sparql`` arm: generate, at most one retry, verbalise;
* :mod:`kglab.eval.kg_schema`, :mod:`kglab.eval.fewshot`, :mod:`kglab.eval.sparql_check` and
  :mod:`kglab.eval.kg` - its schema text, few-shot examples, query validator and read-only graph;
* :mod:`kglab.eval.vector` - the ``vector`` arm: retrieval (:mod:`kglab.retrieval`), the sources, one call;
* :mod:`kglab.eval.hybrid_ppr` - the ``hybrid_ppr`` arm: entity linking, personalised PageRank over the graph,
  the graph's facts and the retrieved passages under one budget, one call;
* :mod:`kglab.eval.runner` - one resumable run of one arm and one model over one split;
* :mod:`kglab.eval.bench` - the dev benchmark: latency, tokens per second, the processor split, agreement.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical(value: Any) -> str:
    """Canonical JSON: sorted keys, no spaces, non-ASCII kept as it is (D-001 item 1)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class EvalError(Exception):
    """A run cannot go on: reported as one line by ``kglab eval``, never as a traceback."""
