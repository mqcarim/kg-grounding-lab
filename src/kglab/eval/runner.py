"""One run: one arm and one pinned model over the questions of one split, resumable after a crash.

The order is fixed. The guard first (:func:`kglab.eval.guard.allow`: dev always, test only under the tag,
the seal and the run-once ledger). Then the questions file: every row must be of the split asked for. Then
the server's digest of the model must be the pinned one. Then, for each question and each repeat index
``0..repeat-1`` (part of the key's ``params``, so repeats have keys of their own), an item already in the
cache is skipped; any other is sent to the model, its answer parsed against the one schema, and its record
written. An answer that does not parse is cached as a ``malformed`` record and an answer over a quote cap as
a ``refused`` one (its answer withheld): both score 0 and neither is retried. A failure of the server or the
network stops the run with an error and writes nothing for that item, so running the same command again
resumes it.

``<root>/<run_id>/manifest.json`` records the commit, the model and its digest, the arm and its config hash,
the prompt template hashes, the split, the questions file's hash, the counts and the times. It holds no
question or prompt text. A resume with other settings than the manifest's is refused.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kglab.eval import EvalError, arms, guard, models, prompts, sha256_text
from kglab.eval.cache import Cache, KeyFields, QuoteCapError, Record, check_run_id, write_atomic
from kglab.eval.ollama import ChatOptions, ChatResult, Client

QUESTION_FIELDS = ("id", "split", "category", "family", "template", "question")


@dataclass(frozen=True)
class RunSpec:
    run_id: str
    split: str
    arm: str
    model: str
    questions: Path
    root: Path
    options: ChatOptions
    repeat: int = 1
    limit: int | None = None


@dataclass(frozen=True)
class Item:
    question_id: str
    repeat: int
    key: str


@dataclass(frozen=True)
class RunResult:
    run_dir: Path
    manifest: dict[str, Any]
    items: tuple[Item, ...]
    called: int  # sent to the model in this session
    cached: int  # found in the cache in this session (written before a crash)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_questions(path: Path, split: str) -> list[arms.Question]:
    """The questions of a JSONL file, in file order. A row of another split, a row without one of the six
    fields, or an id given twice is refused, naming its line."""
    found: list[arms.Question] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            msg = f"{path.name} line {number}: not JSON ({exc.msg})"
            raise EvalError(msg) from None
        if not isinstance(row, dict):
            msg = f"{path.name} line {number}: not a JSON object"
            raise EvalError(msg)
        if bad := [f for f in QUESTION_FIELDS if not isinstance(row.get(f), str) or not row[f]]:
            msg = f"{path.name} line {number}: missing or not a string: {', '.join(bad)}"
            raise EvalError(msg)
        if row["split"] != split:
            msg = f"{path.name} line {number}: question {row['id']} is {row['split']}, not {split}; refused"
            raise EvalError(msg)
        if row["id"] in seen:
            msg = f"{path.name} line {number}: question {row['id']} is given twice"
            raise EvalError(msg)
        seen.add(row["id"])
        found.append(arms.Question(**{f: row[f] for f in QUESTION_FIELDS}))
    if not found:
        msg = f"{path.name} holds no questions"
        raise EvalError(msg)
    return found


def params(options: ChatOptions, repeat: int) -> dict[str, Any]:
    """The key's ``params``: the sampling options, thinking off, the answer schema's hash and the repeat."""
    return {**options.as_dict(), "think": False, "format_sha256": prompts.SCHEMA_SHA, "repeat": repeat}


def make_record(fields: KeyFields, result: ChatResult, wall_ns: int) -> Record:
    """The record of one call: ``ok`` with the parsed answer, or ``malformed`` with the reason."""
    try:
        answer: dict[str, Any] | None = prompts.parse_answer(result.content)
        status, error = "ok", None
    except prompts.MalformedAnswerError as exc:
        answer, status, error = None, "malformed", str(exc)
    return Record(
        fields=fields,
        status=status,
        answer=answer,
        error=error,
        output_sha256=sha256_text(result.content),
        output_chars=len(result.content),
        done_reason=result.done_reason,
        usage={"prompt_eval_count": result.prompt_eval_count, "eval_count": result.eval_count},
        timings={
            "total_duration": result.total_duration,
            "load_duration": result.load_duration,
            "prompt_eval_duration": result.prompt_eval_duration,
            "eval_duration": result.eval_duration,
            "wall_ns": wall_ns,
        },
    )


def store(cache: Cache, record: Record) -> Record:
    """Write ``record``; one over a quote cap is written as ``refused``, with its answer withheld."""
    try:
        cache.put(record)
    except QuoteCapError as exc:
        record = replace(record, status="refused", answer=None, error=str(exc))
        cache.put(record)
    return record


def _settings(spec: RunSpec, arm: arms.Arm, pin: models.PinnedModel) -> dict[str, Any]:
    """The part of the manifest a resume must match."""
    return {
        "run_id": spec.run_id,
        "split": spec.split,
        "arm": {"name": arm.name, "config": dict(arm.config), "config_sha256": arms.config_sha(arm)},
        "model": {"name": pin.name, "digest": pin.digest},
        "prompt_templates": dict(arm.template_shas()),
        "answer_schema_sha256": prompts.SCHEMA_SHA,
        "questions": {"file": spec.questions.name, "sha256": guard.file_sha256(spec.questions)},
        "options": spec.options.as_dict(),
        "repeat": spec.repeat,
        "limit": spec.limit,
    }


def _write_manifest(path: Path, manifest: Mapping[str, Any]) -> None:
    write_atomic(path, json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _open_manifest(path: Path, settings: dict[str, Any], start: dict[str, Any]) -> dict[str, Any]:
    """A new manifest, or the one of a crashed run with the same settings (a resume)."""
    if not path.is_file():
        return {**settings, **start, "status": "running", "resumes": [], "finished": None, "counts": None}
    old: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if diff := sorted(k for k in settings if old.get(k) != settings[k]):
        msg = f"run {settings['run_id']} exists with other settings ({', '.join(diff)}); use a new run id"
        raise EvalError(msg)
    return {**old, "status": "running", "resumes": [*old.get("resumes", []), start]}


def run(  # noqa: PLR0913 - keyword-only; tests replace the server, arm, pins and clock
    spec: RunSpec,
    *,
    client: Client,
    repo_root: Path,
    arm: arms.Arm | None = None,
    pins: models.Pins | None = None,
    after_call: Callable[[], None] | None = None,
    clock: Callable[[], int] = time.perf_counter_ns,
) -> RunResult:
    """Run ``spec`` to the end, or resume it. See the module docstring for the order of the checks."""
    check_run_id(spec.run_id)
    if spec.repeat < 1 or (spec.limit is not None and spec.limit < 1):
        msg = "repeat and limit must be at least 1"
        raise EvalError(msg)
    if spec.split == "test" and spec.limit is not None:
        msg = "a test run reads the whole sealed file: --limit is for dev only"
        raise EvalError(msg)
    arm = arm or arms.get(spec.arm)
    pins = pins or models.load()
    pin = pins.get(spec.model)
    guard.allow(
        spec.split,
        repo_root=repo_root,
        run_id=spec.run_id,
        arm=arm.name,
        model=pin.name,
        questions=spec.questions,
    )
    questions = read_questions(spec.questions, spec.split)[: spec.limit]
    models.check(client.tags(), names=[pin.name], pins=pins)

    run_dir = spec.root / spec.run_id
    manifest_path = run_dir / "manifest.json"
    start = {
        "started": _now(),
        "git": {"commit": guard.git_head(repo_root), "dirty": guard.git_dirty(repo_root)},
        "server_version": client.version(),
    }
    manifest = _open_manifest(manifest_path, _settings(spec, arm, pin), start)
    _write_manifest(manifest_path, manifest)

    cache = Cache(spec.root, spec.run_id)
    items: list[Item] = []
    called = cached = 0
    statuses: dict[str, int] = {"ok": 0, "malformed": 0, "refused": 0}
    for question in questions:
        messages, chunks, template_sha = arm.prompt(question)
        for r in range(spec.repeat):
            fields = KeyFields(
                arm=arm.name,
                question_id=question.id,
                model=pin.ref,
                params=params(spec.options, r),
                prompt_template_sha=template_sha,
                chunks=chunks,
                corpus_manifest_sha=arm.corpus_manifest_sha,
            )
            items.append(Item(question.id, r, fields.key))
            record = cache.get(fields.key)
            if record is not None:
                cached += 1
            else:
                began = clock()
                result = client.chat(pin.name, messages, options=spec.options, schema=prompts.ANSWER_SCHEMA)
                record = store(cache, make_record(fields, result, clock() - began))
                called += 1
                if after_call is not None:
                    after_call()
            statuses[record.status] += 1

    manifest.update(
        status="complete",
        finished=_now(),
        counts={
            "questions": len(questions),
            "items": len(items),
            "cached": cached,
            "called": called,
            **statuses,
        },
    )
    _write_manifest(manifest_path, manifest)
    guard.complete(spec.split, repo_root=repo_root, run_id=spec.run_id, arm=arm.name, model=pin.name)
    return RunResult(run_dir=run_dir, manifest=manifest, items=tuple(items), called=called, cached=cached)
