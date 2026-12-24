"""The ``dev-freeze`` record: written only from complete, clean final runs the code still reproduces, and a
check that names every recorded value the code no longer gives."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from kglab import paths
from kglab.eval import EvalError, arms, freeze, models, runner
from kglab.eval.screen import Screen

SCREEN = Screen()
MODEL = {"name": "qwen3:8b", "digest": models.load().get("qwen3:8b").digest}
OPTIONS = {"num_ctx": 8192, "num_predict": 512, "seed": 42, "temperature": 0}
FOUR = {name: f"{name}-1" for name in arms.ARMS}


def _as_closed_book(_: str) -> arms.Arm:
    return arms.get("closed_book")


def _run(root: Path, run_id: str, **changes: Any) -> None:
    code = freeze.from_code(arms.get("closed_book"), SCREEN)
    manifest: dict[str, Any] = {
        "arm": {"name": "closed_book", "config": {}, "config_sha256": code["arm_config_sha256"]},
        "prompt_templates": code["prompt_templates"],
        "answer_schema_sha256": code["answer_schema_sha256"],
        "screen": code["screen"],
        "model": MODEL,
        "options": OPTIONS,
        "split": "dev",
        "limit": None,
        "repeat": 3,
        "questions": {"file": "dev.jsonl", "sha256": "1" * 64},
        "status": "complete",
        "git": {"commit": "a" * 40, "dirty": False},
        "server_version": "0.40.25",
    }
    manifest.update(changes)
    (root / run_id).mkdir(parents=True)
    (root / run_id / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _sources(root: Path) -> Path:
    (root / "src/kglab/eval").mkdir(parents=True)
    (root / "src/kglab/eval/arm.py").write_bytes(b"x = 1\r\n")
    (root / "src/kglab/eval/freeze.py").write_bytes(b"not hashed\n")
    return root


def _four(tmp_path: Path) -> dict[str, Any]:
    runs = tmp_path / "runs"
    for run_id in FOUR.values():
        _run(runs, run_id)
    root = _sources(tmp_path / "repo")
    return freeze.record(runs, FOUR, get_arm=_as_closed_book, screen=SCREEN, root=root)


def _check(body: dict[str, Any], tmp_path: Path, **kw: Any) -> list[str]:
    given: dict[str, Any] = {
        "get_arm": _as_closed_book,
        "screen": SCREEN,
        "root": tmp_path / "repo",
        "final_runs": FOUR,
    }
    return freeze.check(body, **(given | kw))


def test_the_record_names_each_final_run_and_the_code_still_gives_it(tmp_path: Path) -> None:
    body = _four(tmp_path)
    entry = body["arms"]["closed_book"]
    assert body["format"] == freeze.FORMAT
    assert (entry["run"], entry["commit"], entry["server_version"]) == ("closed_book-1", "a" * 40, "0.40.25")
    assert (entry["model"], entry["options"]) == (MODEL, OPTIONS)
    assert body["test"]["repeat"] == 1
    assert body["test"]["call_params"]["think"] is False
    assert body["test"]["call_params"]["repeat"] == 1
    assert list(body["sources"]) == ["src/kglab/eval/arm.py"]  # the checker itself is left out
    assert _check(body, tmp_path, options=OPTIONS) == []


def test_the_test_settings_hash_is_the_manifests_at_one_repeat(tmp_path: Path) -> None:
    body = _four(tmp_path)
    manifest = json.loads((tmp_path / "runs/closed_book-1/manifest.json").read_text(encoding="utf-8"))
    entry = body["arms"]["closed_book"]
    assert entry["test_frozen_sha256"] == runner.frozen_sha256({**manifest, "repeat": 1})
    assert entry["test_frozen_sha256"] != runner.frozen_sha256(manifest)


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"status": "running"}, "is running, not complete"),
        ({"git": {"commit": "a" * 40, "dirty": True}}, "ran from a tree with changes"),
        ({"limit": 5}, "is not a run of the whole dev file"),
        ({"split": "test"}, "is not a run of the whole dev file"),
        ({"answer_schema_sha256": "f" * 64}, "the code no longer gives cb-1's answer_schema_sha256"),
        ({"arm": {"config_sha256": "f" * 64}}, "arm_config_sha256"),
    ],
)
def test_the_record_refuses_a_run_it_cannot_freeze(
    tmp_path: Path, changes: dict[str, Any], says: str
) -> None:
    _run(tmp_path, "cb-1", **changes)
    with pytest.raises(EvalError, match=says):
        freeze.record(tmp_path, {"closed_book": "cb-1"}, screen=SCREEN, root=tmp_path)


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"options": {**OPTIONS, "seed": 7}}, "differ in their model or options"),
        ({"questions": {"file": "dev.jsonl", "sha256": "2" * 64}}, "differ in their questions file"),
        ({"repeat": 1}, "differ in their repeat count"),
        ({"server_version": "0.40.26"}, "differ in their server version"),
    ],
)
def test_the_record_refuses_final_runs_that_share_less_than_they_must(
    tmp_path: Path, changes: dict[str, Any], says: str
) -> None:
    _run(tmp_path, "cb-1")
    _run(tmp_path, "cb-2", **changes)
    with pytest.raises(EvalError, match=says):
        freeze.record(
            tmp_path,
            {"closed_book": "cb-1", "vector": "cb-2"},
            get_arm=_as_closed_book,
            screen=SCREEN,
            root=tmp_path,
        )


def test_the_record_refuses_a_missing_run(tmp_path: Path) -> None:
    with pytest.raises(EvalError, match="cb-9 has no manifest"):
        freeze.record(tmp_path, {"closed_book": "cb-9"}, screen=SCREEN, root=tmp_path)


def test_the_check_names_an_arms_value_the_code_no_longer_gives(tmp_path: Path) -> None:
    body = _four(tmp_path)
    body["arms"]["vector"]["prompt_templates"] = {"instruction": "0" * 64}
    assert _check(body, tmp_path) == ["vector: prompt_templates differ from dev-freeze (vector-1)"]
    assert _check(body, tmp_path, screen=Screen(frozenset({"a b"})))[-1] == (
        "vector: prompt_templates, screen differ from dev-freeze (vector-1)"
    )


def test_the_check_names_a_source_file_changed_or_gone_and_not_one_added(tmp_path: Path) -> None:
    body = _four(tmp_path)
    repo = tmp_path / "repo"
    (repo / "src/kglab/eval/arm.py").write_bytes(b"x = 1\n")  # the same text in LF: unchanged
    (repo / "src/kglab/eval/new.py").write_bytes(b"added\n")
    (repo / "src/kglab/eval/freeze.py").write_bytes(b"changed, not hashed\n")
    assert _check(body, tmp_path) == []
    (repo / "src/kglab/eval/arm.py").write_bytes(b"x = 2\n")
    assert _check(body, tmp_path) == ["src/kglab/eval/arm.py: changed since dev-freeze"]
    (repo / "src/kglab/eval/arm.py").unlink()
    assert _check(body, tmp_path) == ["src/kglab/eval/arm.py: gone since dev-freeze"]


def test_the_check_names_a_missing_arm_and_a_run_that_is_not_the_final_one(tmp_path: Path) -> None:
    body = _four(tmp_path)
    del body["arms"]["hybrid_ppr"]
    assert _check(body, tmp_path) == [
        "the record's arms ['closed_book', 'kg_sparql', 'vector'] are not "
        "['closed_book', 'hybrid_ppr', 'kg_sparql', 'vector']"
    ]
    assert _check(body, tmp_path, final_runs={**FOUR, "vector": "vector-2"})[-1] == (
        "vector: the record's run vector-1 is not the final run vector-2"
    )


def test_the_check_names_the_pin_the_options_and_the_call_parameters(tmp_path: Path) -> None:
    body = _four(tmp_path)
    body["arms"]["kg_sparql"]["model"] = {**MODEL, "digest": "9" * 64}
    assert _check(body, tmp_path) == [
        "kg_sparql: eval/models.json no longer pins qwen3:8b at the recorded digest"
    ]
    body = _four(tmp_path / "again")
    assert _check(body, tmp_path / "again", options={**OPTIONS, "num_ctx": 4096})[0] == (
        "closed_book: the run command's default options differ from dev-freeze"
    )
    body["test"]["call_params"]["think"] = True
    assert "closed_book: a call's parameters differ from dev-freeze" in _check(body, tmp_path / "again")


def test_the_file_round_trips_and_a_missing_or_foreign_one_is_refused(tmp_path: Path) -> None:
    body = _four(tmp_path)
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


def test_the_committed_record_is_the_committed_final_runs() -> None:
    """Files only (no index, store or server): each entry of ``eval/dev-freeze.json`` is its final run's
    manifest, and the record names the final runs and the test's call parameters."""
    body = freeze.load()
    assert {name: entry["run"] for name, entry in body["arms"].items()} == freeze.FINAL_RUNS
    for entry in body["arms"].values():
        path = paths.runs_root() / entry["run"] / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert entry == {
            "run": entry["run"],
            "commit": manifest["git"]["commit"],
            "server_version": manifest["server_version"],
            **freeze.from_manifest(manifest),
        }
        assert body["test"]["call_params"] == freeze.call_params(manifest["options"])
    assert body["test"]["repeat"] == freeze.TEST_REPEAT == 1
    tracked = subprocess.run(
        ["git", "ls-files", "--", *(f":(glob){p}" for p in freeze.SOURCES)],
        cwd=paths.REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert sorted(body["sources"]) == sorted(set(tracked) - set(freeze.NOT_HASHED))
    assert any(name.startswith("eval/templates/a/") for name in body["sources"])
