"""The question set under the scenario in force (D-033 step 4): the committed dev files and their helpers."""

from __future__ import annotations

import json
from typing import Any

import pytest

from kglab import cli, questions
from kglab.feasibility import FEASIBILITY_DIR

FOLDER = questions.QUESTIONS_DIR
TABLE = json.loads((FEASIBILITY_DIR / "table.json").read_text(encoding="utf-8"))


def _rows(name: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (FOLDER / name).read_text(encoding="utf-8").splitlines()]


def test_bench_sample_spans_the_file_and_is_deterministic() -> None:
    text = "".join(f"{i}\n" for i in range(66))
    sample = questions.bench_sample(text)
    assert sample.splitlines() == [str(i * 66 // 20) for i in range(20)]
    assert questions.bench_sample(text) == sample


def test_bench_sample_refuses_a_short_file() -> None:
    with pytest.raises(questions.QuestionError):
        questions.bench_sample("a\nb\n")


def test_manifest_hashes_every_file() -> None:
    body = json.loads(questions.manifest("dev", {"x.jsonl": "a\n"}, {"a": 1}))
    assert body["files"] == {"x.jsonl": questions.sha256("a\n")}
    assert body["scenario"] == "S0"


def test_the_test_split_is_refused_before_dev_freeze(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["questions", "--split", "test"]) != 0
    assert "dev-freeze" in capsys.readouterr().err


def test_committed_dev_files_match_their_manifest() -> None:
    manifest = json.loads((FOLDER / "dev-manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["files"].items():
        assert questions.sha256((FOLDER / name).read_text(encoding="utf-8")) == digest, name
    assert set(manifest["files"]) == {"dev.jsonl", "dev-bench.jsonl"}


def test_dev_counts_are_the_tables_under_the_scenario() -> None:
    rows = _rows("dev.jsonl")
    for c in questions.CATEGORIES:
        assert sum(r["category"] == c for r in rows) == TABLE["categories"][c][questions.SCENARIO]["dev"], c
    assert {r["split"] for r in rows} == {"dev"}
    assert len({r["id"] for r in rows}) == len(rows)


def test_dev_gold_reads_no_verdict_and_has_a_value() -> None:
    for r in _rows("dev.jsonl"):
        assert set(r["tags"]) <= {"none", "registry-exact"}, r["id"]  # S0 (D-022 step 7)
        gold = r["gold"]
        assert isinstance(gold, dict)
        if r["category"] in ("a", "b", "c", "d"):
            assert gold["values"], r["id"]
            for value in gold["values"]:
                if gold["datatype"] in questions.ENTITY_DATATYPES and gold["type"] in ("value", "set"):
                    assert gold["labels"][value], (r["id"], value)
        elif r["category"] == "f":
            assert gold["type"] == "absent"
        else:
            assert gold["type"] == "narrative"


def test_bench_file_is_the_sample_of_dev() -> None:
    dev = (FOLDER / "dev.jsonl").read_text(encoding="utf-8")
    assert (FOLDER / "dev-bench.jsonl").read_text(encoding="utf-8") == questions.bench_sample(dev)
