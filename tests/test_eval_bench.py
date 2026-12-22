"""The dev benchmark's bench.json: per item, the processor split, agreement between repeats, totals."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab.eval import bench
from kglab.eval.runner import RunSpec
from tests._eval_fake import GOOD, OPTIONS, FakeOllama, write_questions


def _spec(tmp_path: Path, n: int = 3, repeat: int = 2) -> RunSpec:
    return RunSpec(
        run_id="bench-1",
        split="dev",
        arm="closed_book",
        model="qwen3:8b",
        questions=write_questions(tmp_path / "q.jsonl", n),
        root=tmp_path / "runs",
        options=OPTIONS,
        repeat=repeat,
        limit=20,
    )


def test_bench_json_has_items_processor_agreement_and_totals(tmp_path: Path) -> None:
    calls = {"n": 0}

    def answer(_model: str, messages: list[dict[str, str]]) -> str:
        calls["n"] += 1
        if "P000002" in messages[1]["content"] and calls["n"] % 2 == 0:  # q002's two repeats disagree
            return json.dumps(GOOD | {"answer": ["Kenya"]})
        return json.dumps(GOOD)

    fake = FakeOllama(answer=answer, size=10_000, size_vram=4_800)
    spec = _spec(tmp_path)
    path, body = bench.bench(spec, client=fake.client(), repo_root=tmp_path)
    assert path == tmp_path / "runs" / "bench-1" / "bench.json"
    assert json.loads(path.read_text(encoding="utf-8")) == body
    assert path.read_text(encoding="utf-8").endswith("}\n")

    assert set(body) == {
        "run_id",
        "split",
        "arm",
        "model",
        "server_version",
        "options",
        "repeat",
        "git",
        "items",
        "processor",
        "agreement",
        "totals",
    }
    assert len(body["items"]) == 6
    first = body["items"][0]
    assert first == {
        "question_id": "q000",
        "repeat": 0,
        "status": "ok",
        "latency_s": 2.0,
        "wall_s": first["wall_s"],
        "load_s": 0.1,
        "prompt_eval_count": 120,
        "eval_count": 30,
        "prompt_tokens_per_s": 300.0,
        "eval_tokens_per_s": 20.0,
    }
    assert body["processor"] == [
        {"name": "qwen3:8b", "size": 10_000, "size_vram": 4_800, "processor": "52%/48% CPU/GPU"}
    ]
    assert sum(1 for _, p, _ in fake.requests if p == "/api/ps") == 6  # once after each call
    assert body["agreement"] == {
        "questions": 3,
        "same_answer": 2,
        "same_answer_share": 0.6667,
        "same_output": 2,
        "same_output_share": 0.6667,
    }
    totals = body["totals"]
    assert totals["items"] == 6
    assert (totals["ok"], totals["malformed"], totals["refused"]) == (6, 0, 0)
    assert totals["prompt_eval_count"] == 720
    assert totals["eval_count"] == 180
    assert totals["eval_tokens_per_s"] == 20.0
    assert totals["latency_s_median"] == 2.0
    assert totals["load_s_sum"] == 0.6
    assert body["model"]["name"] == "qwen3:8b"
    assert body["repeat"] == 2


def test_a_malformed_repeat_is_not_agreement(tmp_path: Path) -> None:
    fake = FakeOllama(answer=lambda *_: "not json")
    _, body = bench.bench(_spec(tmp_path, n=1), client=fake.client(), repo_root=tmp_path)
    assert body["agreement"]["same_answer"] == 0
    assert body["agreement"]["same_output"] == 1  # the same bytes, both malformed
    assert body["totals"]["malformed"] == 2


def test_a_single_repeat_has_no_agreement(tmp_path: Path) -> None:
    _, body = bench.bench(_spec(tmp_path, n=2, repeat=1), client=FakeOllama().client(), repo_root=tmp_path)
    assert body["agreement"]["questions"] == 0
    assert body["agreement"]["same_answer_share"] is None


def test_a_resumed_bench_reports_every_item_and_samples_the_processor(tmp_path: Path) -> None:
    spec = _spec(tmp_path, n=2)
    bench.bench(spec, client=FakeOllama().client(), repo_root=tmp_path)
    fake = FakeOllama(size=5, size_vram=5)
    _, body = bench.bench(spec, client=fake.client(), repo_root=tmp_path)
    assert fake.chats == []
    assert len(body["items"]) == 4
    assert body["processor"] == [{"name": "qwen3:8b", "size": 5, "size_vram": 5, "processor": "100% GPU"}]


def test_tokens_per_second_needs_a_duration() -> None:
    assert bench._rate(10, 0) is None
    assert bench._rate(10, 2_000_000_000) == pytest.approx(5.0)
