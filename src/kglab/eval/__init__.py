"""The evaluation harness (EVAL_DESIGN sections 1 and 3; the pre-registration plan's step 3).

* :mod:`kglab.eval.models` - the pinned local models and the digest check;
* :mod:`kglab.eval.ollama` - a client that can only read the server's state and chat;
* :mod:`kglab.eval.cache` - the D-001 cache key and the write-time quote caps;
* :mod:`kglab.eval.guard` - the test-split guard and the run-once ledger;
* :mod:`kglab.eval.prompts` - the prompt templates and the one answer schema;
* :mod:`kglab.eval.arms` - the arms (``closed_book`` so far);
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
