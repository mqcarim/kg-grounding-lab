"""``kglab eval check | run | bench`` against a fake server."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab import cli, paths
from kglab.eval.ollama import Client
from tests._eval_fake import FakeOllama, write_questions


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeOllama:
    """The fake server, and a scratch folder as the project root, so no run touches this repository."""
    server = FakeOllama()
    monkeypatch.setattr(paths, "REPO", tmp_path)
    monkeypatch.setattr(
        cli, "Client", lambda timeout=900.0: Client(base="http://fake.invalid", transport=server)
    )
    return server


def _args(tmp_path: Path, command: str, *extra: str) -> list[str]:
    questions = write_questions(tmp_path / "q.jsonl", 3)
    return [
        "eval",
        command,
        "--arm",
        "closed_book",
        "--split",
        "dev",
        "--questions",
        str(questions),
        "--model",
        "qwen3:8b",
        "--run-id",
        "cli-1",
        "--root",
        str(tmp_path / "runs"),
        *extra,
    ]


def test_check_prints_the_digests_and_the_version(
    fake: FakeOllama, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["eval", "check"]) == 0
    out = capsys.readouterr().out
    assert "qwen3:8b: digest 500a1f067a9f as pinned" in out
    assert "ollama 0.40.22, as pinned" in out
    assert [p for _, p, _ in fake.requests] == ["/api/version", "/api/tags"]


def test_check_notes_another_server_version(fake: FakeOllama, capsys: pytest.CaptureFixture[str]) -> None:
    fake.version = "0.41.0"
    assert cli.main(["eval", "check"]) == 0
    assert "note: ollama 0.41.0 is running; models.json recorded 0.40.22" in capsys.readouterr().out


def test_check_fails_on_a_digest_mismatch(fake: FakeOllama, capsys: pytest.CaptureFixture[str]) -> None:
    fake.digests = {"qwen3:8b": "1" * 64}
    assert cli.main(["eval", "check"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error: qwen3:8b has digest 111111111111")
    assert "qwen2.5:3b is not on the server" in err


def test_run_then_bench(fake: FakeOllama, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(_args(tmp_path, "run", "--limit", "2")) == 0
    out = capsys.readouterr().out
    assert "run cli-1: 2 item(s), 2 called, 0 from the cache; ok 2, malformed 0, refused 0" in out
    assert cli.main(_args(tmp_path, "bench", "--run-id", "cli-2", "--limit", "2", "--repeat", "2")) == 0
    out = capsys.readouterr().out
    assert "4 item(s): latency mean 2.0 s" in out
    assert "processor: 100% GPU" in out
    assert "repeats agree on 2 of 2 question(s)" in out
    body = json.loads((tmp_path / "runs" / "cli-2" / "bench.json").read_text(encoding="utf-8"))
    assert body["options"] == {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 512}


def test_a_refused_test_run_is_one_error_line(
    fake: FakeOllama, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = _args(tmp_path, "run")
    args[args.index("dev")] = "test"
    assert cli.main(args) == 1
    assert capsys.readouterr().err.startswith("error: the test split is refused:")
    assert fake.requests == []


def test_an_unbuilt_arm_is_a_usage_error(tmp_path: Path) -> None:
    args = _args(tmp_path, "run")
    args[args.index("--arm") + 1] = "no_such_arm"
    with pytest.raises(SystemExit) as info:
        cli.main(args)
    assert info.value.code == 2


def test_an_unpinned_model_is_refused_before_any_call(
    fake: FakeOllama, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = _args(tmp_path, "run")
    args[args.index("--model") + 1] = "qwen2.5-coder:7b"
    assert cli.main(args) == 1
    assert capsys.readouterr().err.startswith("error: qwen2.5-coder:7b is not pinned in eval/models.json")
    assert fake.requests == []


def test_the_runs_root_is_data_runs() -> None:
    assert paths.runs_root() == paths.REPO / "data" / "runs"
