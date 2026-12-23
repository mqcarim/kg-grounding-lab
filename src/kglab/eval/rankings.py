"""The retrieval run files of a run, shared by the arms that retrieve (``vector`` and ``hybrid_ppr``).

A run file (:mod:`kglab.retrieval.search`, D-001 item 3) holds one question's ranking at every stage:
unit ids, scores and text hashes, never text. An arm that retrieves writes one per question under
``<run>/retrieval/``, and a repeat, or a resume after a crash, reuses it when its question text, retrieval
config and corpus are the ones in use. So the units an item shows never depend on whether its ranking was
computed again: dense and reranker scores are floating point, and a near tie could flip between two
computations, which would change the call's chunks, hence its key, and send a second call for the same item.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kglab.eval import EvalError, sha256_text
from kglab.eval.arms import Question
from kglab.retrieval import RetrievalError, dense, search

RUN_FOLDER = "retrieval"  # the run files' folder in the run's folder


def index_manifest_sha256(path: Path = dense.MANIFEST) -> str | None:
    """The dense index's identity (:func:`kglab.retrieval.dense.identity_sha256`: its build manifest without
    the timings and the runtime), or None when there is no manifest or it is not a JSON object. Runs made
    before step 5's second review recorded the SHA-256 of the whole file, timings included."""
    try:
        body = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    return dense.identity_sha256(body) if isinstance(body, dict) else None


@dataclass
class RunFiles:
    """One run's run files. The runner calls the arm's ``begin_run``, which calls :meth:`begin`."""

    folder: Path | None = None
    _memo: dict[Path, dict[str, Any]] = field(default_factory=dict, repr=False)

    def begin(self, run_dir: Path) -> None:
        self.folder = run_dir / RUN_FOLDER

    def path(self, question: Question) -> Path:
        if self.folder is None:
            msg = "an arm that retrieves writes its run files in the run's folder: call begin_run first"
            raise EvalError(msg)
        return search.run_path(self.folder, question.id)

    @staticmethod
    def same(body: Mapping[str, Any], question: Question, config_sha: str, corpus_sha: str) -> bool:
        """A run file of this question's text, with this config, over this corpus."""
        return (
            body.get("format") == search.RUN_FORMAT
            and body.get("question_id") == question.id
            and body.get("question_sha256") == sha256_text(question.question)
            and body.get("config_sha256") == config_sha
            and body.get("corpus_manifest_sha256") == corpus_sha
        )

    def ranking(
        self,
        question: Question,
        retriever: Callable[[], search.Retriever],
        *,
        config_sha: str,
        corpus_sha: str,
    ) -> tuple[Path, dict[str, Any], int | None]:
        """The question's run file: its path, its body, and the time the retrieval took (None when an earlier
        run file of the same question, config and corpus was reused)."""
        path = self.path(question)
        body = self._memo.get(path)
        if body is None and path.is_file():
            try:
                body = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                body = None
        if isinstance(body, dict) and self.same(body, question, config_sha, corpus_sha):
            self._memo[path] = body
            return path, body, None
        began = time.perf_counter_ns()
        try:
            fresh = retriever().run(question.id, question.question)
        except RetrievalError as exc:
            msg = f"{question.id}: retrieval failed: {exc}"
            raise EvalError(msg) from exc
        elapsed = time.perf_counter_ns() - began
        search.write_run(path, fresh)
        self._memo[path] = fresh
        return path, fresh, elapsed


def reranked_ids(body: Mapping[str, Any]) -> list[str]:
    """The reranked unit ids of a run file, best first."""
    return [str(e["id"]) for e in body["stages"]["reranked"]]
