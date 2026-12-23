"""The arms of EVAL_DESIGN section 1: ``closed_book``, ``kg_sparql``, ``vector`` and ``hybrid_ppr``.

An arm answers a question through a sequence of model calls. The runner hands it a :class:`Model`: each
call names its messages, the JSON schema the reply is held to, the hash of the templates the messages were
built from, the chunks they hold (as ``(chunk_id, chunk_text_sha256)``) and, for an arm that makes more than
one call, its ``stage`` (``generate``, ``retry``, ``verbalise``) and any other identifier the messages depend
on. The runner turns that into a D-001 key, returns the cached record when there is one, and calls the model
only when there is not. The arm returns an :class:`Outcome`: the final status and answer, and the record of
its non-model steps (hashes, checks, counts; never prompt text).

``closed_book`` makes one call with no ``stage``, so its keys are the keys it had when it was the only arm.
An arm's ``config`` holds every setting that changes what it sends; its hash is recorded in the run manifest
and, at ``dev-freeze``, in ``acceptance.yaml`` (D-033).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from kglab.eval import EvalError, canonical, prompts, sha256_text
from kglab.eval.cache import Record

Chunks = tuple[tuple[str, str], ...]
Messages = list[Mapping[str, str]]
Parse = Callable[[str], dict[str, Any]]
BASE_STATUSES = ("ok", "malformed", "refused")


@dataclass(frozen=True)
class Question:
    """One question as the runner reads it from a questions file (extra fields are ignored)."""

    id: str
    split: str
    category: str
    family: str
    template: str
    question: str


class Model(Protocol):
    """One model call through the cache (the runner's; a call whose record exists is never repeated)."""

    def __call__(  # noqa: PLR0913 - keyword-only; each argument is part of the key or of the call
        self,
        messages: Messages,
        *,
        schema: Mapping[str, Any],
        template_sha: str,
        parse: Parse = prompts.parse_answer,
        stage: str | None = None,
        chunks: Chunks = (),
        extra: Mapping[str, Any] | None = None,
        local: str = "",
    ) -> Record: ...


@dataclass(frozen=True)
class Outcome:
    """How an arm answered one question and repeat.

    ``status`` is ``ok``, ``malformed`` or ``refused`` (the final call's), or ``invalid`` (a ``kg_sparql``
    query that failed its checks after the retry: a pipeline failure, scored 0). ``steps`` records the
    non-model steps and the calls in order; ``validity`` is the ``kg_sparql`` validity of the final query;
    ``timings`` holds the non-model steps' times, kept apart so a replay that differs only in time changes
    nothing."""

    status: str
    answer: Mapping[str, Any] | None
    steps: tuple[Mapping[str, Any], ...] = ()
    validity: Mapping[str, Any] | None = None
    timings: Mapping[str, Any] = field(default_factory=dict)


class Arm(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def config(self) -> Mapping[str, Any]: ...

    @property
    def corpus_manifest_sha(self) -> str | None: ...

    @property
    def multi_call(self) -> bool:
        """True for an arm whose answer can take more than one call: the runner writes an item record."""
        ...

    @property
    def statuses(self) -> tuple[str, ...]:
        """Every :attr:`Outcome.status` the arm can return (the manifest counts each)."""
        ...

    def template_shas(self) -> Mapping[str, str]:
        """Each prompt template the arm uses, by name, to the SHA-256 of its file."""
        ...

    def answer(self, question: Question, model: Model) -> Outcome:
        """Answer ``question`` through ``model``'s calls."""
        ...


def config_sha(arm: Arm) -> str:
    """The SHA-256 of the canonical JSON of the arm's name and config."""
    return sha256_text(canonical({"arm": arm.name, "config": dict(arm.config)}))


@dataclass(frozen=True)
class ClosedBook:
    """No retrieval: the instruction, then the question (EVAL_DESIGN section 1). One call."""

    folder: Path | None = None  # the templates' folder; eval/prompts by default
    name: str = "closed_book"
    corpus_manifest_sha: str | None = None  # it reads no corpus
    templates: tuple[str, ...] = (prompts.INSTRUCTION, "closed_book")
    config: Mapping[str, Any] = field(default_factory=dict)
    multi_call: bool = False
    statuses: tuple[str, ...] = BASE_STATUSES

    def prompt(self, question: Question) -> tuple[Messages, Chunks, str]:
        """The messages for ``question``, the chunks they hold, and the prompt template hash."""
        system = prompts.template_text(prompts.INSTRUCTION, self.folder)
        user = prompts.fill(prompts.template_text("closed_book", self.folder), question.question)
        return prompts.messages(system, user), (), prompts.combined_sha(self.templates, self.folder)

    def answer(self, question: Question, model: Model) -> Outcome:
        messages, chunks, template_sha = self.prompt(question)
        record = model(messages, schema=prompts.ANSWER_SCHEMA, template_sha=template_sha, chunks=chunks)
        return Outcome(record.status, record.answer)

    def template_shas(self) -> Mapping[str, str]:
        return {name: prompts.template_sha(name, self.folder) for name in self.templates}


ARMS = ("closed_book", "kg_sparql", "vector", "hybrid_ppr")


def get(name: str) -> Arm:
    if name == "closed_book":
        return ClosedBook()
    if name == "kg_sparql":
        from kglab.eval import kg_sparql  # noqa: PLC0415 - it reads the ontology and the few-shot pool

        return kg_sparql.KgSparql.build()
    if name == "vector":
        try:
            from kglab.eval import vector  # noqa: PLC0415 - it needs numpy (the enrich group)
        except ModuleNotFoundError as exc:
            msg = f"the vector arm needs the enrich dependency group ({exc.name} is missing)"
            raise EvalError(msg) from exc
        return vector.Vector.build()
    if name == "hybrid_ppr":
        try:
            from kglab.eval import hybrid_ppr  # noqa: PLC0415 - it opens the graph and the retrieval corpus
        except ModuleNotFoundError as exc:
            msg = f"the hybrid_ppr arm needs the enrich dependency group ({exc.name} is missing)"
            raise EvalError(msg) from exc
        return hybrid_ppr.HybridPpr.build()
    msg = f"unknown arm {name!r}; built so far: {', '.join(ARMS)}"
    raise EvalError(msg)
