"""The ``vector`` arm (EVAL_DESIGN section 1): retrieved passages, then one answer.

One question and repeat, in order:

1. **retrieve**: :class:`kglab.retrieval.search.Retriever` ranks the corpus's units (BM25 and dense, fused by
   reciprocal rank, reranked by the cross-encoder) and keeps ``rerank_n`` of them; every setting is
   :class:`~kglab.retrieval.config.RetrievalConfig`'s. The ranking is written as a run file (unit ids, scores
   and text hashes, never text; D-001 item 3) under ``<run>/retrieval/``, once per question: a repeat, or a
   resume after a crash, reuses the run file when its question, config and corpus are the same, since the
   ranking is a function of them.
2. **show**: the kept units, best first, each as one source block (format :data:`SOURCE_BLOCK`): its id in
   square brackets on a line of its own, then the unit's own text (without the header it is indexed with, so
   the text shown is exactly the text the key's hash names). The blocks are held to the shared context budget
   (:mod:`kglab.eval.context`): the longest prefix of them that fits in
   :data:`~kglab.eval.context.SOURCE_CHARS` characters, so no unit is cut, except a first one that alone is
   longer. The ids shown are the ids the model may cite.
3. **answer**: one call; the shared instruction (system), then ``vector.txt`` with the blocks and the
   question. The reply is held to the one answer schema, and it is the arm's answer.

The call's D-001 key holds the shown units' ``(unit id, text SHA-256)`` pairs in shown order and the corpus
manifest SHA, so a change to any shown unit's text, or to which units are shown, is another key.

The arm makes one call, but the runner writes it an item record (``multi_call``): a call's record has no place
for the retrieval it was built from, and the item does. It holds the run file's path and SHA-256, the reranked
units' ids, scores and text hashes, how many units the budget kept, the ids shown, and how many of the
answer's citations are among them; the retrieval's time apart, under ``timings``. Never a unit's text.

The arm loads its corpus (the local chunks, the open text slice and the fact sheets), the dense index and the
two pinned models once per run, on first use: the first use is the run's settings, so a refusal comes before
the run writes anything. A dense index that is missing or lacks a unit is refused, naming the command that
builds it; the arm never falls back to BM25 alone.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from kglab import paths
from kglab.eval import EvalError, canonical, context, prompts, sha256_text
from kglab.eval.arms import BASE_STATUSES, Chunks, Messages, Model, Outcome, Question
from kglab.retrieval import RetrievalError, dense, models, search
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import Corpus, load_corpus

if TYPE_CHECKING:
    from kglab.retrieval.dense import Vectors

NAME = "vector"
TEMPLATE = "vector"
TEMPLATES = (prompts.INSTRUCTION, TEMPLATE)
SOURCE_BLOCK = "src-1"  # raise when the way a unit is shown changes
JOINER = "\n\n"  # between two source blocks
NO_SOURCES = "(none)"  # what the prompt shows when retrieval found nothing
RUN_FOLDER = "retrieval"  # the run files' folder in the run's folder
INDEX_COMMAND = "kglab retrieval index"


def source_block(unit_id: str, text: str) -> str:
    """One unit as the model sees it: ``[<unit id>]`` on a line of its own, then the unit's text."""
    return f"[{unit_id}]\n{text}"


def fit_blocks(blocks: Sequence[str], budget: int = context.SOURCE_CHARS) -> tuple[str, ...]:
    """The blocks the shared budget keeps: whole blocks in rank order, joined by :data:`JOINER`
    (:func:`kglab.eval.context.fit`)."""
    return context.fit(blocks, budget=budget, joiner=JOINER)


def index_manifest_sha256(path: Path = dense.MANIFEST) -> str | None:
    """The SHA-256 of the dense index's build manifest, or None when there is none or it is not JSON."""
    try:
        data = path.read_bytes()
        json.loads(data)
    except (OSError, ValueError):
        return None
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Shown:
    """The units a prompt shows: their ids (the ids the model may cite), the key's chunks, the sources text,
    and whether the one unit shown was cut to the budget."""

    ids: tuple[str, ...]
    chunks: Chunks
    text: str
    cut: bool

    @property
    def chars(self) -> int:
        return len(self.text) if self.ids else 0


@dataclass
class Vector:
    """The arm. :meth:`build` reads this machine's corpus, index and models; tests pass their own."""

    open_corpus: Callable[[], Corpus]
    open_vectors: Callable[[Corpus, bool], Vectors]  # (corpus, unit headers) -> one vector per unit
    open_models: Callable[[], tuple[models.Embed, models.Rerank]]
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    dense_manifest_sha256: str | None = None
    folder: Path | None = None  # the templates' folder; eval/prompts by default
    run_dir: Path | None = None  # set by the runner (begin_run): where the run files go
    name: str = NAME
    multi_call: bool = True  # one call, but an item record (see the module docstring)
    statuses: tuple[str, ...] = BASE_STATUSES
    _retriever: search.Retriever | None = field(default=None, repr=False)
    _runs: dict[Path, dict[str, Any]] = field(default_factory=dict, repr=False)

    @classmethod
    def build(cls, retrieval: RetrievalConfig | None = None) -> Vector:
        cache = paths.model_cache()

        def open_models() -> tuple[models.Embed, models.Rerank]:  # pragma: no cover - the pinned models
            return models.embedder(cache), models.reranker(cache)

        def open_vectors(corpus: Corpus, headers: bool) -> Vectors:  # pragma: no cover - the local index
            return dense.load(corpus, dense.INDEX_DIR, headers=headers)

        return cls(
            open_corpus=load_corpus,
            open_vectors=open_vectors,
            open_models=open_models,
            retrieval=retrieval or RetrievalConfig(),
            dense_manifest_sha256=index_manifest_sha256(dense.MANIFEST),
        )

    def begin_run(self, run_dir: Path) -> None:
        """Called by the runner before the run's first question: the run files go under ``run_dir``."""
        self.run_dir = run_dir

    # ------------------------------------------------------------------------------------------- loading

    @property
    def retriever(self) -> search.Retriever:
        """The corpus, the dense index and the models, loaded on first use (once per run)."""
        if self._retriever is None:
            try:
                corpus = self.open_corpus()
            except RetrievalError as exc:
                msg = f"the vector arm cannot read its corpus: {exc}"
                raise EvalError(msg) from exc
            try:
                vectors = self.open_vectors(corpus, self.retrieval.unit_headers)
            except RetrievalError as exc:
                msg = f"the vector arm cannot load its dense index: {exc}"
                if INDEX_COMMAND not in msg:
                    msg += f"; build it with `{INDEX_COMMAND}`"
                raise EvalError(msg) from exc
            try:
                embed, rerank = self.open_models()
            except RetrievalError as exc:
                msg = f"the vector arm cannot load its models: {exc}"
                raise EvalError(msg) from exc
            except ImportError as exc:
                msg = f"the vector arm's models need the enrich dependency group ({exc.name} is missing)"
                raise EvalError(msg) from exc
            try:
                self._retriever = search.Retriever(corpus, self.retrieval, vectors, embed, rerank)
            except RetrievalError as exc:
                msg = f"the vector arm cannot use its dense index: {exc}; rebuild it with `{INDEX_COMMAND}`"
                raise EvalError(msg) from exc
        return self._retriever

    @property
    def corpus(self) -> Corpus:
        return self.retriever.corpus

    @property
    def corpus_manifest_sha(self) -> str:
        return self.corpus.manifest_sha256

    def template_shas(self) -> Mapping[str, str]:
        return {name: prompts.template_sha(name, self.folder) for name in TEMPLATES}

    @property
    def config(self) -> Mapping[str, Any]:
        return {
            "retrieval": {"config": self.retrieval.as_dict(), "config_sha256": self.retrieval.sha256},
            "corpus_manifest_sha256": self.corpus_manifest_sha,
            "units": self.corpus.counts(),
            "dense_index_manifest_sha256": self.dense_manifest_sha256,
            "source_chars": context.SOURCE_CHARS,
            "source_block": {
                "version": SOURCE_BLOCK,
                "joiner": JOINER,
                "shows": "[unit id] on its own line, then the unit's own text, without its index header",
            },
            "templates": dict(self.template_shas()),
        }

    # ----------------------------------------------------------------------------------------- retrieval

    def run_path(self, question: Question) -> Path:
        if self.run_dir is None:
            msg = "the vector arm writes its retrieval run files in the run's folder: call begin_run first"
            raise EvalError(msg)
        return search.run_path(self.run_dir / RUN_FOLDER, question.id)

    def _same(self, body: Mapping[str, Any], question: Question) -> bool:
        """A run file of this question's text, with this config, over this corpus."""
        return (
            body.get("format") == search.RUN_FORMAT
            and body.get("question_id") == question.id
            and body.get("question_sha256") == sha256_text(question.question)
            and body.get("config_sha256") == self.retrieval.sha256
            and body.get("corpus_manifest_sha256") == self.corpus_manifest_sha
        )

    def ranking(self, question: Question) -> tuple[Path, dict[str, Any], int | None]:
        """The question's run file: its path, its body, and the time the retrieval took (None when an earlier
        run file of the same question, config and corpus was reused)."""
        path = self.run_path(question)
        body = self._runs.get(path)
        if body is None and path.is_file():
            try:
                body = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                body = None
        if isinstance(body, dict) and self._same(body, question):
            self._runs[path] = body
            return path, body, None
        retriever = self.retriever
        began = time.perf_counter_ns()
        try:
            fresh = retriever.run(question.id, question.question)
        except RetrievalError as exc:
            msg = f"{question.id}: retrieval failed: {exc}"
            raise EvalError(msg) from exc
        elapsed = time.perf_counter_ns() - began
        search.write_run(path, fresh)
        self._runs[path] = fresh
        return path, fresh, elapsed

    # -------------------------------------------------------------------------------------------- prompt

    def show(self, ids: Sequence[str], budget: int = context.SOURCE_CHARS) -> Shown:
        """The units of ``ids`` (best first) that the budget keeps, as source blocks."""
        corpus = self.corpus
        try:
            positions = [corpus.positions[i] for i in ids]
        except KeyError as exc:
            msg = f"the run file names a unit the corpus does not hold: {exc.args[0]}"
            raise EvalError(msg) from None
        blocks = [source_block(corpus.units[p].id, corpus.texts[p]) for p in positions]
        kept = fit_blocks(blocks, budget)
        shown = positions[: len(kept)]
        return Shown(
            ids=tuple(corpus.units[p].id for p in shown),
            chunks=tuple((corpus.units[p].id, corpus.units[p].text_sha256) for p in shown),
            text=JOINER.join(kept) if kept else NO_SOURCES,
            cut=bool(kept) and kept[0] != blocks[0],
        )

    def template_sha(self) -> str:
        """The call's template hash: the two templates, the source-block format and the budget."""
        return sha256_text(
            canonical(
                {
                    "templates": [[n, prompts.template_sha(n, self.folder)] for n in TEMPLATES],
                    "source_block": SOURCE_BLOCK,
                    "source_chars": context.SOURCE_CHARS,
                }
            )
        )

    def messages(self, question: Question, shown: Shown) -> Messages:
        user = prompts.fill_slots(
            prompts.template_text(TEMPLATE, self.folder),
            {"sources": shown.text, "question": question.question},
        )
        return prompts.messages(prompts.template_text(prompts.INSTRUCTION, self.folder), user)

    def prompt(self, question: Question) -> tuple[Messages, Chunks, str, Shown]:
        """The messages for ``question``, the chunks they hold, the template hash, and what they show."""
        _, body, _ = self.ranking(question)
        shown = self.show([str(e["id"]) for e in body["stages"]["reranked"]])
        return self.messages(question, shown), shown.chunks, self.template_sha(), shown

    # -------------------------------------------------------------------------------------------- answer

    def answer(self, question: Question, model: Model) -> Outcome:
        path, body, elapsed = self.ranking(question)
        reranked = [dict(e) for e in body["stages"]["reranked"]]
        shown = self.show([str(e["id"]) for e in reranked])
        record = model(
            self.messages(question, shown),
            schema=prompts.ANSWER_SCHEMA,
            template_sha=self.template_sha(),
            chunks=shown.chunks,
        )
        cited = [] if record.answer is None else [str(c) for c in record.answer["citations"]]
        allowed = set(shown.ids)
        steps = (
            {
                "stage": "retrieve",
                "run_file": f"{RUN_FOLDER}/{path.name}",
                "run_sha256": sha256_text(canonical(body)),
                "reranked": reranked,
                "kept": len(shown.ids),
                "cut": shown.cut,
                "shown": list(shown.ids),
                "source_chars": shown.chars,
            },
            {
                "stage": "answer",
                "address": record.key,
                "status": record.status,
                "citations": {
                    "shown": sum(1 for c in cited if c in allowed),
                    "other": sum(1 for c in cited if c not in allowed),
                },
            },
        )
        return Outcome(record.status, record.answer, steps, None, {"retrieval_ns": elapsed})
