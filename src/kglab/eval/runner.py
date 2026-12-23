"""One run: one arm and one pinned model over the questions of one split, resumable after a crash.

The order is fixed. The guard first (:func:`kglab.eval.guard.allow`: dev always, test only under the tag,
the seal and the run-once ledger). Then the questions file: every row must be of the split asked for. Then
the server's digest of the model must be the pinned one. Then, for each question and each repeat index
``0..repeat-1`` (part of the key's ``params``, so repeats have keys of their own), the arm answers through
its sequence of model calls (:class:`kglab.eval.arms.Model`): a call whose record is in the cache is not
sent again; any other is sent to the model, its reply parsed against the call's schema, and its record
written. A reply that does not parse is cached as a ``malformed`` record, and an answer over a quote cap or
one that breaks a rule of the write-time screen (:mod:`kglab.eval.screen`: a long string, words copied from a
source shown, a person's name) as a ``refused`` one, its answer withheld; an item that ends so scores 0 and
is never retried. A
failure of the server or the network stops the run with an error and writes nothing for that call, so
running the same command again resumes it from the next call not yet cached.

An arm that can make more than one call (``kg_sparql``) also gets an item record per question and repeat,
``<root>/<run_id>/items/<key[:2]>/<key>.json``: the final status and answer, the addresses of its calls, its
non-model steps (query hashes, failed checks, row counts) and, apart, their times. Items are recomputed on a
resume (the non-model steps are deterministic and cheap); a file whose content differs only in its times is
left as it is. ``closed_book``'s item is its one call's record, as before. ``vector`` makes one call but also
gets an item record (its retrieval); an arm with a ``begin_run(run_dir)`` method is told the run's folder
before the first question, so it can write files of its own there (``vector``'s retrieval run files).

``<root>/<run_id>/manifest.json`` records the commit, the model and its digest, the arm and its config hash,
the corpus hash (for an arm that reads one), the prompt template hashes, the split, the questions file's
hash, the counts and the times, and for ``kg_sparql`` the ``validity`` summary that the SPARQL floor
(EVAL_DESIGN section 5) is computed from. It holds no question or prompt text. A resume with other settings
than the manifest's is refused. ``<root>/<run_id>/prompts/`` keeps a copy of each prompt template the run
used (instructions only, never a source), so a committed run replays after the templates change.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kglab.eval import EvalError, arms, canonical, guard, models, prompts, sha256_text
from kglab.eval.cache import Cache, KeyFields, QuoteCapError, Record, check_run_id, write_atomic
from kglab.eval.ollama import ChatOptions, ChatResult, Client, RepeatLimitError
from kglab.eval.screen import Screen

PROMPTS_FOLDER = "prompts"  # in a run folder: a copy of each template the run used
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
    """One question and repeat. ``key`` is the record of the item: the one call's for a single-call arm,
    the item record's (under ``items/``) for a multi-call arm. ``calls`` are the call records, in order."""

    question_id: str
    repeat: int
    key: str
    calls: tuple[str, ...] = ()
    status: str = ""
    answer: Mapping[str, Any] | None = None
    category: str = ""


@dataclass(frozen=True)
class RunResult:
    run_dir: Path
    manifest: dict[str, Any]
    items: tuple[Item, ...]
    called: int  # sent to the model in this session
    cached: int  # found in the cache in this session (written before a crash)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def asked_sha256(path: Path) -> str:
    """The SHA-256 of what a run reads of each question, in file order: the canonical JSON of each row's
    :data:`QUESTION_FIELDS`. The gold is not part of it, so a questions file whose gold gains a label still
    has the run's ``asked_sha256``, and scoring (:mod:`kglab.eval.score`) can tell that it asked the same."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return sha256_text(canonical([[row.get(f) for f in QUESTION_FIELDS] for row in rows]))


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


def params(options: ChatOptions, repeat: int, format_sha256: str = prompts.SCHEMA_SHA) -> dict[str, Any]:
    """The key's ``params``: the sampling options, thinking off, the reply schema's hash and the repeat. A
    call of a multi-call arm adds its ``stage`` and what else its messages depend on."""
    return {**options.as_dict(), "think": False, "format_sha256": format_sha256, "repeat": repeat}


def make_record(
    fields: KeyFields, result: ChatResult, wall_ns: int, parse: arms.Parse = prompts.parse_answer
) -> Record:
    """The record of one call: ``ok`` with the parsed answer, or ``malformed`` with the reason."""
    try:
        answer: dict[str, Any] | None = parse(result.content)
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


REPEAT_STOP = "repeat-limit"  # the done_reason of a reply the server stopped for repeating itself


def repeat_record(fields: KeyFields, wall_ns: int) -> Record:
    """The record of a call whose reply the server stopped because it kept repeating itself: ``malformed``,
    with no output. The server gives no reply or usage then, so none is kept; the same call would meet it
    again, so it is cached like any other outcome and a resume does not send it again."""
    return Record(
        fields=fields,
        status="malformed",
        answer=None,
        error="the server stopped the reply: it kept repeating itself (the token repeat limit)",
        output_sha256=sha256_text(""),
        output_chars=0,
        done_reason=REPEAT_STOP,
        timings={"wall_ns": wall_ns},
    )


def store(
    cache: Cache,
    record: Record,
    screen: Screen | None = None,
    *,
    local: str = "",
    shown: str = "",
) -> Record:
    """Write ``record``. One whose answer breaks a quote cap or a rule of ``screen``
    (:mod:`kglab.eval.screen`) is written as ``refused``, with its answer withheld and the reasons, which
    quote no text, as its error."""
    problems = (
        []
        if record.answer is None or screen is None
        else screen.problems(record.answer, local=local, shown=shown)
    )
    if problems:
        reason = f"{record.fields.question_id}: withheld: " + "; ".join(problems)
        record = replace(record, status="refused", answer=None, error=reason)
    try:
        cache.put(record)
    except QuoteCapError as exc:
        record = replace(record, status="refused", answer=None, error=str(exc))
        cache.put(record)
    return record


FROZEN_SETTINGS = (
    "arm",
    "model",
    "prompt_templates",
    "answer_schema_sha256",
    "options",
    "repeat",
    "screen",
    "corpus_manifest_sha",
)  # what a test run must share with the pre-registration (``acceptance.yaml``, guard check e)


def frozen_sha256(settings: Mapping[str, Any]) -> str:
    """The SHA-256 of the settings a test run freezes: all but its id, split, questions file and limit."""
    return sha256_text(canonical({k: settings.get(k) for k in FROZEN_SETTINGS}))


def frozen_for(spec: RunSpec, arm: arms.Arm, pin: models.PinnedModel, screen: Screen) -> str:
    """The frozen settings hash a run of ``spec`` would have: the value ``acceptance.yaml`` freezes."""
    return frozen_sha256(_settings(spec, arm, pin, screen))


def _settings(spec: RunSpec, arm: arms.Arm, pin: models.PinnedModel, screen: Screen) -> dict[str, Any]:
    """The part of the manifest a resume must match."""
    return {
        "run_id": spec.run_id,
        "split": spec.split,
        "arm": {"name": arm.name, "config": dict(arm.config), "config_sha256": arms.config_sha(arm)},
        "model": {"name": pin.name, "digest": pin.digest},
        "prompt_templates": dict(arm.template_shas()),
        "answer_schema_sha256": prompts.SCHEMA_SHA,
        "questions": {
            "file": spec.questions.name,
            "sha256": guard.file_sha256(spec.questions),
            "asked_sha256": asked_sha256(spec.questions),
        },
        "options": spec.options.as_dict(),
        "repeat": spec.repeat,
        "limit": spec.limit,
        "screen": screen.settings,
    } | ({"corpus_manifest_sha": arm.corpus_manifest_sha} if arm.corpus_manifest_sha is not None else {})


@dataclass
class Calls:
    """The :class:`kglab.eval.arms.Model` the runner hands an arm for one question and repeat: each call
    goes through the cache, and a call whose record exists is never sent again."""

    cache: Cache
    client: Client
    pin: models.PinnedModel
    options: ChatOptions
    arm: arms.Arm
    question_id: str
    repeat: int
    after_call: Callable[[], None] | None = None
    screen: Screen | None = None
    clock: Callable[[], int] = time.perf_counter_ns
    keys: list[str] = field(default_factory=list)
    called: int = 0
    cached: int = 0

    def __call__(  # noqa: PLR0913 - the Model protocol
        self,
        messages: arms.Messages,
        *,
        schema: Mapping[str, Any],
        template_sha: str,
        parse: arms.Parse = prompts.parse_answer,
        stage: str | None = None,
        chunks: arms.Chunks = (),
        extra: Mapping[str, Any] | None = None,
        local: str = "",
    ) -> Record:
        p = params(self.options, self.repeat, sha256_text(canonical(dict(schema))))
        if stage is not None:
            p["stage"] = stage
        if clash := sorted(set(p) & set(extra or {})):
            msg = f"a call's extra params may not replace {', '.join(clash)}"
            raise EvalError(msg)
        p.update(extra or {})
        fields = KeyFields(
            arm=self.arm.name,
            question_id=self.question_id,
            model=self.pin.ref,
            params=p,
            prompt_template_sha=template_sha,
            chunks=chunks,
            corpus_manifest_sha=self.arm.corpus_manifest_sha,
        )
        self.keys.append(fields.key)
        record = self.cache.get(fields.key)
        if record is not None:
            self.cached += 1
            return record
        began = self.clock()
        try:
            result = self.client.chat(self.pin.name, messages, options=self.options, schema=schema)
        except RepeatLimitError:
            record = store(self.cache, repeat_record(fields, self.clock() - began))
        else:
            record = store(
                self.cache,
                make_record(fields, result, self.clock() - began, parse),
                self.screen,
                local=local,
                shown="\n".join(m["content"] for m in messages),
            )
        self.called += 1
        if self.after_call is not None:
            self.after_call()
        return record


def item_key(arm: arms.Arm, question_id: str, repeat: int, model: str) -> str:
    """The address of a multi-call arm's item record: its arm, config, corpus, question, repeat and model."""
    return sha256_text(
        canonical(
            {
                "arm": arm.name,
                "config_sha256": arms.config_sha(arm),
                "corpus_manifest_sha": arm.corpus_manifest_sha,
                "question_id": question_id,
                "repeat": repeat,
                "model": model,
            }
        )
    )


def item_path(run_dir: Path, key: str) -> Path:
    return run_dir / "items" / key[:2] / f"{key}.json"


def write_item(run_dir: Path, key: str, body: Mapping[str, Any]) -> Path:
    """Write an item record. A record already there (a resume, or a repeat of the run) is kept when it
    differs from ``body`` in its ``timings`` alone, and refused otherwise: the item's calls replay from the
    cache, so a different record means a step outside the cache (a SPARQL query, a retrieval) gave another
    result, and the run would no longer be one run."""
    path = item_path(run_dir, key)
    text = canonical(dict(body)) + "\n"
    if path.is_file():
        old, new = json.loads(path.read_text(encoding="utf-8")), json.loads(text)
        if {k: v for k, v in old.items() if k != "timings"} == {
            k: v for k, v in new.items() if k != "timings"
        }:
            return path
        changed = sorted(k for k in old.keys() | new.keys() if k != "timings" and old.get(k) != new.get(k))
        msg = (
            f"item {key} of this run was recorded with other contents ({', '.join(changed)}): not overwritten"
        )
        raise EvalError(msg)
    write_atomic(path, text)
    return path


def _share(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


FLOOR_CATEGORIES = ("a", "b", "c", "d")  # the floor is measured on the KG-answerable dev questions


def validity_summary(items: Sequence[tuple[Item, Mapping[str, Any]]]) -> dict[str, Any]:
    """The ``kg_sparql`` validity of a run (EVAL_DESIGN section 5): valid or not after at most one retry, the
    failed checks of the final and of the first query, the retries, the valid and empty results, per category
    and over the floor's categories (a) to (d). Counted per item (question and repeat)."""

    def count(rows: Sequence[tuple[Item, Mapping[str, Any]]]) -> dict[str, Any]:
        valid = sum(1 for _, v in rows if v["valid"])
        return {
            "items": len(rows),
            "valid": valid,
            "invalid": len(rows) - valid,
            "rate": _share(valid, len(rows)),
        }

    failed: dict[str, int] = {}
    first: dict[str, int] = {}
    for _, v in items:
        for check in v["failed"]:
            failed[check] = failed.get(check, 0) + 1
        for check in v["first_failed"]:
            first[check] = first.get(check, 0) + 1
    retried = [v for _, v in items if v["retried"]]
    categories = sorted({i.category for i, _ in items})
    return {
        **count(items),
        "retried": len(retried),
        "valid_first_try": sum(1 for _, v in items if v["valid"] and not v["retried"]),
        "valid_after_retry": sum(1 for v in retried if v["valid"]),
        "valid_and_empty": sum(1 for _, v in items if v["valid"] and v["empty"]),
        "failed_checks": dict(sorted(failed.items())),
        "first_failed_checks": dict(sorted(first.items())),
        "by_category": {c: count([x for x in items if x[0].category == c]) for c in categories},
        "floor": {"categories": list(FLOOR_CATEGORIES)}
        | count([x for x in items if x[0].category in FLOOR_CATEGORIES]),
    }


def _keep_templates(folder: Path, arm: arms.Arm) -> None:
    """Copy each prompt template the arm uses into the run's ``prompts/`` folder, so a committed run holds
    the exact templates it was made with and replays after the templates in ``eval/prompts`` change
    (``ClosedBook(folder=<run>/prompts)``). A template already there must be the same bytes: a resume has
    the same template hashes, or :func:`_open_manifest` has refused it."""
    source = getattr(arm, "folder", None)
    for name in sorted(arm.template_shas()):
        data = prompts.template_bytes(name, source)
        path = prompts.template_path(name, folder)
        if path.is_file():
            if path.read_bytes() != data:
                msg = f"the run's copy of template {name} differs from the template in use; use a new run id"
                raise EvalError(msg)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def context_summary(folder: Path, options: ChatOptions) -> dict[str, Any]:
    """How close the run's calls came to the model's context: the largest prompt in tokens (the server's
    ``prompt_eval_count``), how many calls left less room than ``num_predict`` for the reply, how many
    replies stopped at ``num_predict`` (``length_stops``), and how many the server stopped for repeating
    themselves (``repeat_stops``). Ollama cuts a prompt that does not fit without saying so, and the shared
    budget (:mod:`kglab.eval.context`) is in characters, not tokens, so this is how a run shows that every
    prompt was read whole (``over`` is 0) and every reply ended on its own (the two stops are 0)."""
    prompts_: list[int] = []
    stops: dict[str, int] = {"length": 0, REPEAT_STOP: 0}
    for path in sorted(folder.glob("*/*.json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        prompts_.append(int((body.get("usage") or {}).get("prompt_eval_count") or 0))
        reason = (body.get("output") or {}).get("done_reason")
        if reason in stops:
            stops[reason] += 1
    room = options.num_ctx - options.num_predict
    return {
        "num_ctx": options.num_ctx,
        "num_predict": options.num_predict,
        "calls": len(prompts_),
        "max_prompt_tokens": max(prompts_, default=0),
        "over": sum(1 for n in prompts_ if n > room),
        "length_stops": stops["length"],
        "repeat_stops": stops[REPEAT_STOP],
    }


def _write_manifest(path: Path, manifest: Mapping[str, Any]) -> None:
    write_atomic(path, json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _open_manifest(path: Path, settings: dict[str, Any], start: dict[str, Any]) -> dict[str, Any]:
    """A new manifest, or the one of a crashed run with the same settings, at the same commit (a resume)."""
    if not path.is_file():
        return {**settings, **start, "status": "running", "resumes": [], "finished": None, "counts": None}
    old: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if diff := sorted(k for k in settings if old.get(k) != settings[k]):
        msg = f"run {settings['run_id']} exists with other settings ({', '.join(diff)}); use a new run id"
        raise EvalError(msg)
    was, now = (old.get("git") or {}).get("commit"), start["git"]["commit"]
    if was != now:
        msg = (
            f"run {settings['run_id']} was started at commit {str(was)[:12]}, and this checkout is at"
            f" {str(now)[:12]}: the code may differ, so use a new run id"
        )
        raise EvalError(msg)
    return {**old, "status": "running", "resumes": [*old.get("resumes", []), start]}


def _item_body(  # noqa: PLR0913 - one item's parts
    *,
    arm: arms.Arm,
    question: arms.Question,
    repeat: int,
    pin: models.PinnedModel,
    key: str,
    calls: Sequence[str],
    outcome: arms.Outcome,
) -> dict[str, Any]:
    return {
        "address": key,
        "arm": arm.name,
        "config_sha256": arms.config_sha(arm),
        "corpus_manifest_sha": arm.corpus_manifest_sha,
        "question_id": question.id,
        "category": question.category,
        "repeat": repeat,
        "model": pin.ref,
        "status": outcome.status,
        "answer": None if outcome.answer is None else dict(outcome.answer),
        "calls": list(calls),
        "steps": [dict(s) for s in outcome.steps],
        "validity": None if outcome.validity is None else dict(outcome.validity),
        "timings": dict(outcome.timings),
    }


def _check_spec(spec: RunSpec) -> None:
    check_run_id(spec.run_id)
    if spec.repeat < 1 or (spec.limit is not None and spec.limit < 1):
        msg = "repeat and limit must be at least 1"
        raise EvalError(msg)
    if spec.split == "test" and spec.limit is not None:
        msg = "a test run reads the whole sealed file: --limit is for dev only"
        raise EvalError(msg)


def run(  # noqa: PLR0913 - keyword-only; tests replace the server, arm, pins and clock
    spec: RunSpec,
    *,
    client: Client,
    repo_root: Path,
    arm: arms.Arm | None = None,
    pins: models.Pins | None = None,
    after_call: Callable[[], None] | None = None,
    clock: Callable[[], int] = time.perf_counter_ns,
    screen: Screen | None = None,
) -> RunResult:
    """Run ``spec`` to the end, or resume it. See the module docstring for the order of the checks. The
    answers are screened by ``screen``, by default the rules with the contact list of the local raw files."""
    _check_spec(spec)
    arm = arm or arms.get(spec.arm)
    pins = pins or models.load()
    pin = pins.get(spec.model)
    screen = screen or Screen.load()
    settings = _settings(spec, arm, pin, screen)
    guard.allow(
        spec.split,
        repo_root=repo_root,
        run_id=spec.run_id,
        arm=arm.name,
        model=pin.name,
        questions=spec.questions,
        settings_sha256=frozen_sha256(settings),
    )
    questions = read_questions(spec.questions, spec.split)[: spec.limit]
    models.check(client.tags(), names=[pin.name], pins=pins)

    run_dir = spec.root / spec.run_id
    if (begin := getattr(arm, "begin_run", None)) is not None:
        begin(run_dir)  # an arm that writes files of its own (vector's retrieval run files) learns where
    manifest_path = run_dir / "manifest.json"
    start = {
        "started": _now(),
        "git": {"commit": guard.git_head(repo_root), "dirty": guard.git_dirty(repo_root)},
        "server_version": client.version(),
    }
    manifest = _open_manifest(manifest_path, settings, start)
    _keep_templates(run_dir / PROMPTS_FOLDER, arm)
    _write_manifest(manifest_path, manifest)

    cache = Cache(spec.root, spec.run_id)
    items: list[Item] = []
    validities: list[tuple[Item, Mapping[str, Any]]] = []
    called = cached = 0
    statuses: dict[str, int] = dict.fromkeys(arm.statuses, 0)
    for question in questions:
        for r in range(spec.repeat):
            calls = Calls(
                cache, client, pin, spec.options, arm, question.id, r, after_call, screen=screen, clock=clock
            )
            outcome = arm.answer(question, calls)
            called, cached = called + calls.called, cached + calls.cached
            if arm.multi_call:
                key = item_key(arm, question.id, r, pin.ref)
                write_item(
                    run_dir,
                    key,
                    _item_body(
                        arm=arm,
                        question=question,
                        repeat=r,
                        pin=pin,
                        key=key,
                        calls=calls.keys,
                        outcome=outcome,
                    ),
                )
            elif len(calls.keys) == 1:
                key = calls.keys[0]
            else:
                msg = f"arm {arm.name} is single-call but made {len(calls.keys)} calls"
                raise EvalError(msg)
            item = Item(
                question.id, r, key, tuple(calls.keys), outcome.status, outcome.answer, question.category
            )
            items.append(item)
            statuses[outcome.status] += 1
            if outcome.validity is not None:
                validities.append((item, outcome.validity))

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
    if validities:
        manifest["validity"] = validity_summary(validities)
    manifest["context"] = context_summary(cache.folder, spec.options)
    _write_manifest(manifest_path, manifest)
    guard.complete(spec.split, repo_root=repo_root, run_id=spec.run_id, arm=arm.name, model=pin.name)
    return RunResult(run_dir=run_dir, manifest=manifest, items=tuple(items), called=called, cached=cached)
