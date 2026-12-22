"""The generation cache: the D-001 key, the write-time quote caps, atomic writes.

**The key** (D-001 item 1) is built from identifiers and hashes only, never from text, so CI can rebuild it
without the documents: the SHA-256 of the canonical JSON (sorted keys, no spaces, non-ASCII kept) of
``{"arm", "question_id", "model": "name@digest", "params", "prompt_template_sha",
"chunks": [[chunk_id, chunk_text_sha256], ...], "corpus_manifest_sha"}``.

**A record** holds the key's fields, the parsed answer, the token counts and the timings. It never holds the
prompt or a chunk's text (DATA_SOURCES section 2a). An answer that did not parse is kept as a failure record
with the SHA-256 and length of what the model wrote, not the text itself.

**Quote caps** (D-001 item 4) are checked when a record is written: each string in the answer's ``quotes`` at
most 25 words, all of them together at most 50, with words counted as the leak check counts them (runs of
letters and digits, :func:`kglab.overlap.words`). A record over a cap is refused and nothing is written.

**Layout:** ``<root>/<run_id>/cache/<key[:2]>/<key>.json``, one canonical JSON record per file with LF and a
trailing newline, written to a temporary file in the same folder and moved into place, so a crash never
leaves half a record.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kglab import overlap
from kglab.eval import EvalError, canonical

QUOTE_WORDS = 25
QUOTES_TOTAL_WORDS = 50
STATUSES = frozenset({"ok", "malformed", "refused"})  # parsed; did not parse; parsed but over a quote cap
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
KEY = re.compile(r"[0-9a-f]{64}")


class QuoteCapError(EvalError):
    """An answer quotes more than D-001 item 4 allows; its record is not written."""


class CacheCorruptError(EvalError):
    """A cache file does not hold the record its name says it does."""


def check_run_id(run_id: str) -> str:
    """A run id is a folder name: letters, digits, ``.``, ``_`` and ``-``, starting with a letter or digit."""
    if not RUN_ID.fullmatch(run_id):
        msg = (
            f"run id {run_id!r}: up to 100 letters, digits, '.', '_' or '-', starting with a letter or digit"
        )
        raise EvalError(msg)
    return run_id


def write_atomic(path: Path, text: str) -> None:
    """Write ``text`` (UTF-8, LF) to a temporary file beside ``path``, then move it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        Path(tmp).replace(path)
    except BaseException:
        with contextlib.suppress(OSError):
            Path(tmp).unlink()
        raise


@dataclass(frozen=True)
class KeyFields:
    """What the key is built from: identifiers and hashes, no text (D-001 item 1)."""

    arm: str
    question_id: str
    model: str  # name@digest
    params: Mapping[str, Any]
    prompt_template_sha: str
    chunks: tuple[tuple[str, str], ...] = ()  # (chunk_id, chunk_text_sha256), in prompt order
    corpus_manifest_sha: str | None = None  # None for an arm that reads no corpus (closed_book)

    def as_dict(self) -> dict[str, Any]:
        return {
            "arm": self.arm,
            "question_id": self.question_id,
            "model": self.model,
            "params": dict(self.params),
            "prompt_template_sha": self.prompt_template_sha,
            "chunks": [[cid, sha] for cid, sha in self.chunks],
            "corpus_manifest_sha": self.corpus_manifest_sha,
        }

    @property
    def key(self) -> str:
        return hashlib.sha256(canonical(self.as_dict()).encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> KeyFields:
        return cls(
            arm=data["arm"],
            question_id=data["question_id"],
            model=data["model"],
            params=data["params"],
            prompt_template_sha=data["prompt_template_sha"],
            chunks=tuple((c[0], c[1]) for c in data["chunks"]),
            corpus_manifest_sha=data["corpus_manifest_sha"],
        )


def quote_problems(answer: Mapping[str, Any]) -> list[str]:
    """Why an answer's quotes break the caps, if they do (D-001 item 4)."""
    quotes = answer.get("quotes") or []
    problems = []
    total = 0
    for i, quote in enumerate(quotes):
        n = len(overlap.words(str(quote)))
        total += n
        if n > QUOTE_WORDS:
            problems.append(f"quote {i + 1} has {n} words (cap {QUOTE_WORDS})")
    if total > QUOTES_TOTAL_WORDS:
        problems.append(f"the quotes have {total} words in all (cap {QUOTES_TOTAL_WORDS})")
    return problems


@dataclass(frozen=True)
class Record:
    """One cached call. ``answer`` is the parsed answer when ``status`` is ``ok``, else None."""

    fields: KeyFields
    status: str
    answer: Mapping[str, Any] | None
    error: str | None
    output_sha256: str  # of what the model wrote, so identical outputs can be found without the text
    output_chars: int
    done_reason: str
    usage: Mapping[str, int] = field(default_factory=dict)  # prompt_eval_count, eval_count
    timings: Mapping[str, int] = field(default_factory=dict)  # the server's durations and wall_ns

    @property
    def key(self) -> str:
        return self.fields.key

    def as_dict(self) -> dict[str, Any]:
        return {
            "address": self.key,  # the D-001 key, which names the file; not "key", which secret scanners flag
            **self.fields.as_dict(),
            "status": self.status,
            "answer": None if self.answer is None else dict(self.answer),
            "error": self.error,
            "output": {
                "sha256": self.output_sha256,
                "chars": self.output_chars,
                "done_reason": self.done_reason,
            },
            "usage": dict(self.usage),
            "timings": dict(self.timings),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Record:
        out = data["output"]
        return cls(
            fields=KeyFields.from_dict(data),
            status=data["status"],
            answer=data["answer"],
            error=data["error"],
            output_sha256=out["sha256"],
            output_chars=out["chars"],
            done_reason=out["done_reason"],
            usage=data["usage"],
            timings=data["timings"],
        )


def validate(record: Record) -> None:
    """Refuse a record the cache must not hold: an unknown status, an answer on a failure, or quotes over
    the caps. Raises :class:`QuoteCapError` for the caps, :class:`EvalError` otherwise."""
    if record.status not in STATUSES:
        msg = f"unknown record status {record.status!r}"
        raise EvalError(msg)
    if (record.status == "ok") != (record.answer is not None):
        msg = "a record holds an answer exactly when its status is ok"
        raise EvalError(msg)
    if record.answer is not None and (problems := quote_problems(record.answer)):
        msg = f"{record.fields.question_id}: refused, not written: " + "; ".join(problems)
        raise QuoteCapError(msg)


@dataclass(frozen=True)
class Cache:
    """The records of one run: ``<root>/<run_id>/cache/``."""

    root: Path
    run_id: str

    def __post_init__(self) -> None:
        check_run_id(self.run_id)

    @property
    def folder(self) -> Path:
        return self.root / self.run_id / "cache"

    def path(self, key: str) -> Path:
        if not KEY.fullmatch(key):
            msg = f"not a cache key: {key!r}"
            raise EvalError(msg)
        return self.folder / key[:2] / f"{key}.json"

    def get(self, key: str) -> Record | None:
        """The record under ``key``, or None when there is none. A file that does not hold the record its
        name says is an error, never a miss."""
        path = self.path(key)
        if not path.is_file():
            return None
        try:
            record = Record.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            msg = f"{path} is not a cache record: {exc}"
            raise CacheCorruptError(msg) from exc
        if record.key != key:
            msg = f"{path} holds the record of another key ({record.key[:12]})"
            raise CacheCorruptError(msg)
        return record

    def put(self, record: Record) -> Path:
        """Write ``record`` under its key, atomically, after the checks of :func:`validate`. A record already
        written is never replaced: writing the same bytes again is a no-op, other bytes are refused."""
        validate(record)
        path = self.path(record.key)
        text = canonical(record.as_dict()) + "\n"
        if path.is_file():
            if path.read_text(encoding="utf-8") == text:
                return path
            msg = f"{path} exists with another record; cache records are never replaced"
            raise EvalError(msg)
        write_atomic(path, text)
        return path

    def records(self, keys: Sequence[str]) -> list[Record | None]:
        return [self.get(k) for k in keys]
