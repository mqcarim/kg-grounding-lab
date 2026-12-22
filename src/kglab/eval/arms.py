"""The arms of EVAL_DESIGN section 1. Only ``closed_book`` is built so far; the others come later.

An arm turns a question into the messages sent to the model, the chunks those messages hold (as
``(chunk_id, chunk_text_sha256)``, for the cache key) and the hash of the templates used. Its ``config`` holds
every setting that changes what it sends; its hash is recorded in the run manifest and, at ``dev-freeze``,
in ``acceptance.yaml`` (D-033).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from kglab.eval import EvalError, canonical, prompts, sha256_text

Chunks = tuple[tuple[str, str], ...]
Messages = list[Mapping[str, str]]


@dataclass(frozen=True)
class Question:
    """One question as the runner reads it from a questions file (extra fields are ignored)."""

    id: str
    split: str
    category: str
    family: str
    template: str
    question: str


class Arm(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def config(self) -> Mapping[str, Any]: ...

    @property
    def corpus_manifest_sha(self) -> str | None: ...

    def template_shas(self) -> Mapping[str, str]:
        """Each prompt template the arm uses, by name, to the SHA-256 of its file."""
        ...

    def prompt(self, question: Question) -> tuple[Messages, Chunks, str]:
        """The messages for ``question``, the chunks they hold, and the prompt template hash."""
        ...


def config_sha(arm: Arm) -> str:
    """The SHA-256 of the canonical JSON of the arm's name and config."""
    return sha256_text(canonical({"arm": arm.name, "config": dict(arm.config)}))


@dataclass(frozen=True)
class ClosedBook:
    """No retrieval: the instruction, then the question (EVAL_DESIGN section 1)."""

    folder: Path | None = None  # the templates' folder; eval/prompts by default
    name: str = "closed_book"
    corpus_manifest_sha: str | None = None  # it reads no corpus
    templates: tuple[str, ...] = (prompts.INSTRUCTION, "closed_book")
    config: Mapping[str, Any] = field(default_factory=dict)

    def prompt(self, question: Question) -> tuple[Messages, Chunks, str]:
        system = prompts.template_text(prompts.INSTRUCTION, self.folder)
        user = prompts.fill(prompts.template_text("closed_book", self.folder), question.question)
        return prompts.messages(system, user), (), prompts.combined_sha(self.templates, self.folder)

    def template_shas(self) -> Mapping[str, str]:
        return {name: prompts.template_sha(name, self.folder) for name in self.templates}


ARMS = ("closed_book",)


def get(name: str) -> Arm:
    if name == "closed_book":
        return ClosedBook()
    msg = f"unknown arm {name!r}; built so far: {', '.join(ARMS)}"
    raise EvalError(msg)
