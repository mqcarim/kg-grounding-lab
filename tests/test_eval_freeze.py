"""The ``dev-freeze`` record: written only from complete, clean final runs the code still reproduces."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kglab.eval import EvalError, arms, freeze
from kglab.eval.screen import Screen

SCREEN = Screen()
MODEL = {"name": "qwen3:8b", "digest": "0" * 64}
OPTIONS = {"num_ctx": 8192, "num_predict": 512, "seed": 42, "temperature": 0}


def _run(root: Path, run_id: str, **changes: Any) -> None:
    code = freeze.from_code(arms.get("closed_book"), SCREEN)
    manifest: dict[str, Any] = {
        "arm": {"name": "closed_book", "config_sha256": code["arm_config_sha256"]},
        "prompt_templates": code["prompt_templates"],
        "answer_schema_sha256": code["answer_schema_sha256"],
        "screen": code["screen"],
        "model": MODEL,
        "options": OPTIONS,
        "status": "complete",
        "git": {"commit": "a" * 40, "dirty": False},
        "server_version": "0.40.25",
    }
    for key, value in changes.items():
        manifest[key] = value
    (root / run_id).mkdir(parents=True)
    (root / run_id / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_the_record_names_each_final_run_and_the_code_still_gives_it(tmp_path: Path) -> None:
    _run(tmp_path, "cb-1")
    body = freeze.record(tmp_path, {"closed_book": "cb-1"}, screen=SCREEN)
    entry = body["arms"]["closed_book"]
    assert body["format"] == freeze.FORMAT
    assert (entry["run"], entry["commit"], entry["server_version"]) == ("cb-1", "a" * 40, "0.40.25")
    assert (entry["model"], entry["options"]) == (MODEL, OPTIONS)
    assert freeze.check(body, screen=SCREEN) == []


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"status": "running"}, "is running, not complete"),
        ({"git": {"commit": "a" * 40, "dirty": True}}, "ran from a tree with changes"),
        ({"answer_schema_sha256": "f" * 64}, "the code no longer gives cb-1's answer_schema_sha256"),
        ({"arm": {"config_sha256": "f" * 64}}, "arm_config_sha256"),
    ],
)
def test_the_record_refuses_a_run_it_cannot_freeze(
    tmp_path: Path, changes: dict[str, Any], says: str
) -> None:
    _run(tmp_path, "cb-1", **changes)
    with pytest.raises(EvalError, match=says):
        freeze.record(tmp_path, {"closed_book": "cb-1"}, screen=SCREEN)


def test_the_record_refuses_final_runs_on_different_options_and_a_missing_run(tmp_path: Path) -> None:
    _run(tmp_path, "cb-1")
    _run(tmp_path, "cb-2", options={**OPTIONS, "seed": 7})
    with pytest.raises(EvalError, match="differ in their model or options"):
        freeze.record(
            tmp_path,
            {"closed_book": "cb-1", "x": "cb-2"},
            get_arm=lambda _: arms.get("closed_book"),
            screen=SCREEN,
        )
    with pytest.raises(EvalError, match="cb-9 has no manifest"):
        freeze.record(tmp_path, {"closed_book": "cb-9"}, screen=SCREEN)


def test_the_check_names_every_value_the_code_no_longer_gives(tmp_path: Path) -> None:
    _run(tmp_path, "cb-1")
    body = freeze.record(tmp_path, {"closed_book": "cb-1"}, screen=SCREEN)
    body["arms"]["closed_book"]["prompt_templates"] = {"instruction": "0" * 64}
    assert freeze.check(body, screen=SCREEN) == [
        "closed_book: prompt_templates differ from dev-freeze (cb-1)"
    ]
    assert freeze.check(body, screen=Screen(frozenset({"a b"}))) == [
        "closed_book: prompt_templates, screen differ from dev-freeze (cb-1)"
    ]


def test_the_file_round_trips_and_a_missing_or_foreign_one_is_refused(tmp_path: Path) -> None:
    _run(tmp_path, "cb-1")
    body = freeze.record(tmp_path, {"closed_book": "cb-1"}, screen=SCREEN)
    path = tmp_path / "dev-freeze.json"
    path.write_text(freeze.dumps(body), encoding="utf-8")
    assert freeze.load(path) == body
    assert body["retrieval_hash_rule"] == freeze.RETRIEVAL_HASH_RULE
    with pytest.raises(EvalError, match=r"no missing\.json"):
        freeze.load(tmp_path / "missing.json")
    path.write_text(json.dumps({"format": "other"}), encoding="utf-8")
    with pytest.raises(EvalError, match="not dev-freeze-1"):
        freeze.load(path)


def test_the_final_runs_name_every_arm() -> None:
    assert sorted(freeze.FINAL_RUNS) == sorted(arms.ARMS)
