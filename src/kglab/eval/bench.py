"""The dev benchmark (EVAL_DESIGN section 8; the pre-registration plan, step 3).

``kglab eval bench`` runs the runner (each question ``repeat`` times), then writes
``<root>/<run_id>/bench.json``:

* per item: the latency (the server's total duration), the load time, the prompt and output token counts and
  the tokens per second of each;
* the processor split of the model while it ran, from ``GET /api/ps`` after each call (``100% GPU``, or the
  CPU/GPU shares when the model does not fit in VRAM);
* agreement between repeats: the share of questions whose repeats gave the same answer (``answer`` and
  ``abstain`` equal, every repeat parsed), and the share whose repeats wrote the same bytes;
* totals: items, statuses, latency mean and median, tokens and throughput.

Times come from the records, so a resumed benchmark reports each item's own call, not the resume.
"""

from __future__ import annotations

import json
import statistics
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from kglab.eval import EvalError, arms, models
from kglab.eval.cache import Cache, Record, write_atomic
from kglab.eval.ollama import Client, LoadedModel
from kglab.eval.runner import Item, RunResult, RunSpec, run

NS = 1_000_000_000


def _rate(tokens: int, duration_ns: int) -> float | None:
    return round(tokens / (duration_ns / NS), 2) if duration_ns > 0 else None


def _seconds(ns: int) -> float:
    return round(ns / NS, 3)


def item_row(item: Item, record: Record) -> dict[str, Any]:
    t, u = record.timings, record.usage
    return {
        "question_id": item.question_id,
        "repeat": item.repeat,
        "status": record.status,
        "latency_s": _seconds(t["total_duration"]),
        "wall_s": _seconds(t["wall_ns"]),
        "load_s": _seconds(t["load_duration"]),
        "prompt_eval_count": u["prompt_eval_count"],
        "eval_count": u["eval_count"],
        "prompt_tokens_per_s": _rate(u["prompt_eval_count"], t["prompt_eval_duration"]),
        "eval_tokens_per_s": _rate(u["eval_count"], t["eval_duration"]),
    }


def _answer(record: Record) -> tuple[tuple[str, ...], bool] | None:
    if record.answer is None:
        return None
    return tuple(record.answer["answer"]), bool(record.answer["abstain"])


def agreement(items: Sequence[Item], records: Sequence[Record]) -> dict[str, Any]:
    """The share of questions whose repeats agree: same answer (all parsed), and same output bytes."""
    by_question: dict[str, list[Record]] = {}
    for item, record in zip(items, records, strict=True):
        by_question.setdefault(item.question_id, []).append(record)
    repeated = [rs for rs in by_question.values() if len(rs) > 1]
    if not repeated:
        return {
            "questions": 0,
            "same_answer": None,
            "same_answer_share": None,
            "same_output": None,
            "same_output_share": None,
        }
    same_answer = sum(1 for rs in repeated if None not in (a := {_answer(r) for r in rs}) and len(a) == 1)
    same_output = sum(1 for rs in repeated if len({r.output_sha256 for r in rs}) == 1)
    return {
        "questions": len(repeated),
        "same_answer": same_answer,
        "same_answer_share": round(same_answer / len(repeated), 4),
        "same_output": same_output,
        "same_output_share": round(same_output / len(repeated), 4),
    }


def totals(rows: Sequence[dict[str, Any]], records: Sequence[Record]) -> dict[str, Any]:
    latencies = [r["latency_s"] for r in rows]
    statuses = {s: sum(1 for r in rows if r["status"] == s) for s in ("ok", "malformed", "refused")}
    prompt_tokens = sum(r.usage["prompt_eval_count"] for r in records)
    eval_tokens = sum(r.usage["eval_count"] for r in records)
    return {
        "items": len(rows),
        **statuses,
        "latency_s_sum": round(sum(latencies), 3),
        "latency_s_mean": round(statistics.fmean(latencies), 3),
        "latency_s_median": round(statistics.median(latencies), 3),
        "latency_s_max": round(max(latencies), 3),
        "load_s_sum": round(sum(r["load_s"] for r in rows), 3),
        "prompt_eval_count": prompt_tokens,
        "eval_count": eval_tokens,
        "prompt_tokens_per_s": _rate(prompt_tokens, sum(r.timings["prompt_eval_duration"] for r in records)),
        "eval_tokens_per_s": _rate(eval_tokens, sum(r.timings["eval_duration"] for r in records)),
    }


def processor(loaded: Sequence[LoadedModel]) -> list[dict[str, Any]]:
    """Each distinct state of the model seen in ``/api/ps`` during the run, in the order first seen."""
    seen: dict[tuple[str, int, int], dict[str, Any]] = {}
    for m in loaded:
        seen.setdefault(
            (m.name, m.size, m.size_vram),
            {"name": m.name, "size": m.size, "size_vram": m.size_vram, "processor": m.processor},
        )
    return list(seen.values())


def report(result: RunResult, records: Sequence[Record], loaded: Sequence[LoadedModel]) -> dict[str, Any]:
    """The content of ``bench.json``."""
    rows = [item_row(i, r) for i, r in zip(result.items, records, strict=True)]
    m = result.manifest
    return {
        "run_id": m["run_id"],
        "split": m["split"],
        "arm": m["arm"]["name"],
        "model": m["model"],
        "server_version": m["server_version"],
        "options": m["options"],
        "repeat": m["repeat"],
        "git": m["git"],
        "items": rows,
        "processor": processor(loaded),
        "agreement": agreement(result.items, records),
        "totals": totals(rows, records),
    }


def bench(  # noqa: PLR0913 - keyword-only, as the runner's
    spec: RunSpec,
    *,
    client: Client,
    repo_root: Path,
    arm: arms.Arm | None = None,
    pins: models.Pins | None = None,
    clock: Callable[[], int] = time.perf_counter_ns,
) -> tuple[Path, dict[str, Any]]:
    """Run ``spec`` with the model's processor split sampled after each call; write and return bench.json."""
    loaded: list[LoadedModel] = []

    def sample() -> None:
        loaded.extend(m for m in client.ps() if m.name == spec.model)

    result = run(spec, client=client, repo_root=repo_root, arm=arm, pins=pins, after_call=sample, clock=clock)
    if not loaded:  # every item came from the cache: the state now is the best there is
        sample()
    cache = Cache(spec.root, spec.run_id)
    records = []
    for item in result.items:
        record = cache.get(item.key)
        if record is None:  # the runner wrote every item; a gap means the cache changed under it
            msg = f"item {item.question_id} repeat {item.repeat} has no record"
            raise EvalError(msg)
        records.append(record)
    body = report(result, records, loaded)
    path = result.run_dir / "bench.json"
    write_atomic(path, json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return path, body
