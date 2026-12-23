"""The test-split guard: dev always; test only under prereg-v1, the seal and the run-once ledger."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab.eval import guard
from kglab.eval.guard import GuardRefusalError
from tests._eval_fake import FROZEN, commit, git, sealed_repo

ARM, MODEL = "closed_book", "qwen3:8b"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A checkout where every check passes: tagged, sealed, no ledger."""
    return sealed_repo(tmp_path / "repo", '{"id": "t1", "split": "test"}\n')


def _allow(repo: Path, run_id: str = "test-1", questions: Path | None = None) -> guard.Permit:
    q = questions if questions is not None else repo / "test-questions.jsonl"
    return guard.allow(
        "test", repo_root=repo, run_id=run_id, arm=ARM, model=MODEL, questions=q, settings_sha256=FROZEN
    )


def _ledger(repo: Path) -> list[dict[str, object]]:
    runs: list[dict[str, object]] = json.loads((repo / guard.LEDGER).read_text(encoding="utf-8"))["runs"]
    return runs


def test_dev_is_always_allowed_and_touches_nothing(tmp_path: Path) -> None:
    permit = guard.allow("dev", repo_root=tmp_path, run_id="dev-1")
    assert permit == guard.Permit("dev", resumed=False)
    assert list(tmp_path.iterdir()) == []


def test_an_unknown_split_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GuardRefusalError, match="unknown split 'train'"):
        guard.allow("train", repo_root=tmp_path, run_id="x")


def test_test_is_allowed_when_every_check_passes_and_the_ledger_records_it(repo: Path) -> None:
    assert _allow(repo) == guard.Permit("test", resumed=False)
    (entry,) = _ledger(repo)
    assert entry["status"] == "running"
    assert (entry["run_id"], entry["arm"], entry["model"]) == ("test-1", ARM, MODEL)
    assert entry["commit"] == git(repo, "rev-parse", "HEAD")


def test_without_the_tag_test_is_refused(repo: Path) -> None:
    git(repo, "tag", "-d", guard.TAG)
    with pytest.raises(GuardRefusalError, match="the tag prereg-v1 does not exist"):
        _allow(repo)
    assert not (repo / guard.LEDGER).exists()


def test_a_tag_that_is_not_an_ancestor_of_head_is_refused(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "side", "HEAD~1")
    commit(repo, "elsewhere.md")
    git(repo, "tag", "-f", guard.TAG)
    git(repo, "checkout", "-q", "main")
    with pytest.raises(GuardRefusalError, match="not an ancestor of HEAD"):
        _allow(repo)


def test_a_folder_that_is_not_the_top_of_a_checkout_is_refused(repo: Path) -> None:
    inner = repo / "sub"
    inner.mkdir()
    with pytest.raises(GuardRefusalError, match="not the top of a git checkout"):
        guard.allow("test", repo_root=inner, run_id="t", arm=ARM, model=MODEL, questions=None)


def test_without_acceptance_yaml_test_is_refused(repo: Path) -> None:
    (repo / "acceptance.yaml").unlink()
    with pytest.raises(GuardRefusalError, match=r"acceptance\.yaml is missing"):
        _allow(repo)


def test_acceptance_yaml_must_name_the_seal(repo: Path) -> None:
    (repo / "acceptance.yaml").write_text("sealed:\n  test_gold_sha256: abc\n", encoding="utf-8")
    with pytest.raises(GuardRefusalError, match=r"does not give sealed.test_questions or sealed.test_q"):
        _allow(repo)


def test_a_changed_sealed_file_is_refused(repo: Path) -> None:
    with (repo / "test-questions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write('{"id": "t2", "split": "test"}\n')
    with pytest.raises(GuardRefusalError, match=r"has SHA-256 \w+, not the sealed one"):
        _allow(repo)


def test_a_missing_sealed_file_is_refused(repo: Path) -> None:
    (repo / "test-questions.jsonl").unlink()
    with pytest.raises(GuardRefusalError, match=r"sealed questions file test-questions\.jsonl is missing"):
        _allow(repo, questions=repo / "other.jsonl")


def test_the_run_must_read_the_sealed_file(repo: Path, tmp_path: Path) -> None:
    other = tmp_path / "mine.jsonl"
    other.write_text('{"id": "t9", "split": "test"}\n', encoding="utf-8")
    with pytest.raises(GuardRefusalError, match=r"the questions file mine\.jsonl is not the sealed file"):
        _allow(repo, questions=other)
    with pytest.raises(GuardRefusalError, match="no questions file was named"):
        guard.allow("test", repo_root=repo, run_id="t", arm=ARM, model=MODEL)


def test_a_running_entry_of_this_run_is_a_resume(repo: Path) -> None:
    _allow(repo)
    before = (repo / guard.LEDGER).read_bytes()
    assert _allow(repo) == guard.Permit("test", resumed=True)
    assert (repo / guard.LEDGER).read_bytes() == before


def test_a_running_entry_of_another_run_is_refused(repo: Path) -> None:
    _allow(repo, run_id="test-1")
    with pytest.raises(GuardRefusalError, match="test run test-1 of closed_book with qwen3:8b is running"):
        _allow(repo, run_id="test-2")


def test_a_complete_ledger_refuses_every_later_run(repo: Path) -> None:
    _allow(repo)
    guard.complete("test", repo_root=repo, run_id="test-1", arm=ARM, model=MODEL)
    (entry,) = _ledger(repo)
    assert entry["status"] == "complete"
    assert "finished" in entry
    for run_id in ("test-1", "test-2"):
        with pytest.raises(
            GuardRefusalError, match=r"was run once for closed_book with qwen3:8b \(run test-1"
        ):
            _allow(repo, run_id=run_id)


def test_another_arm_or_model_has_its_own_entry(repo: Path) -> None:
    _allow(repo)
    guard.complete("test", repo_root=repo, run_id="test-1", arm=ARM, model=MODEL)
    guard.allow(
        "test",
        repo_root=repo,
        run_id="test-2",
        arm=ARM,
        model="qwen2.5:3b",
        questions=repo / "test-questions.jsonl",
        settings_sha256=FROZEN,
    )
    assert [e["status"] for e in _ledger(repo)] == ["complete", "running"]


def test_a_run_id_belongs_to_one_arm_and_model(repo: Path) -> None:
    _allow(repo, run_id="test-1")
    with pytest.raises(GuardRefusalError, match="run id test-1 is the test run of closed_book with qwen3:8b"):
        guard.allow(
            "test",
            repo_root=repo,
            run_id="test-1",
            arm=ARM,
            model="qwen2.5:3b",
            questions=repo / "test-questions.jsonl",
            settings_sha256=FROZEN,
        )


def test_an_unreadable_ledger_is_refused_and_kept(repo: Path) -> None:
    path = repo / guard.LEDGER
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(GuardRefusalError, match="cannot be read"):
        _allow(repo)
    assert path.read_text(encoding="utf-8") == "{not json"


def test_every_failing_check_is_named(repo: Path) -> None:
    git(repo, "tag", "-d", guard.TAG)
    (repo / "acceptance.yaml").unlink()
    with pytest.raises(GuardRefusalError) as info:
        _allow(repo)
    assert "does not exist" in str(info.value)
    assert "acceptance.yaml is missing" in str(info.value)


def test_a_test_run_must_name_its_arm_and_model(repo: Path) -> None:
    with pytest.raises(GuardRefusalError, match="must name its arm and model"):
        guard.allow("test", repo_root=repo, run_id="t")


def test_complete_needs_the_running_entry(repo: Path) -> None:
    guard.complete("dev", repo_root=repo, run_id="d", arm=ARM, model=MODEL)  # nothing for dev
    with pytest.raises(GuardRefusalError, match="no running test run"):
        guard.complete("test", repo_root=repo, run_id="test-1", arm=ARM, model=MODEL)


def test_the_yaml_reader_takes_nested_scalars_and_skips_lists_and_blocks() -> None:
    text = (
        "a: 1\n"
        "b:\n"
        "  c: 'two' # note\n"
        "  d:\n"
        "    e: three # comment\n"
        "list:\n"
        "- f: no\n"
        "  g: no\n"
        "block: >\n"
        "  h: no\n"
        "after: yes\n"
    )
    assert guard.flat_keys(text) == {"a": "1", "b.c": "two", "b.d.e": "three", "after": "yes"}
    with pytest.raises(GuardRefusalError, match="given twice"):
        guard.flat_keys("a:\n  b: 1\na:\n  b: 2\n")
    with pytest.raises(GuardRefusalError, match="not a 'key: value' line"):
        guard.flat_keys("just words\n")


def test_a_changed_or_untracked_file_outside_the_runs_is_refused(repo: Path) -> None:
    (repo / "runner.py").write_text("changed", encoding="utf-8")
    with pytest.raises(GuardRefusalError, match=r"working tree has 1 uncommitted or untracked file\(s\)"):
        _allow(repo)
    git(repo, "checkout", "--", "runner.py")
    (repo / "helper.py").write_text("new", encoding="utf-8")
    with pytest.raises(GuardRefusalError, match="working tree has 1 uncommitted"):
        _allow(repo)
    (repo / "helper.py").unlink()
    (repo / guard.RUNS_FOLDER / "test-1").mkdir(parents=True)
    (repo / guard.RUNS_FOLDER / "test-1" / "manifest.json").write_text("{}", encoding="utf-8")
    assert _allow(repo) == guard.Permit("test", resumed=False)  # what runs write is not code


def test_settings_other_than_the_frozen_ones_are_refused(repo: Path) -> None:
    q = repo / "test-questions.jsonl"
    with pytest.raises(GuardRefusalError, match=r"settings have SHA-256 eeeeeeeeeeee, not the frozen"):
        guard.allow(
            "test", repo_root=repo, run_id="t", arm=ARM, model=MODEL, questions=q, settings_sha256="e" * 64
        )
    with pytest.raises(GuardRefusalError, match="settings were not given"):
        guard.allow("test", repo_root=repo, run_id="t", arm=ARM, model=MODEL, questions=q)
    with pytest.raises(GuardRefusalError, match=r"does not give frozen\.vector\.qwen3-8b"):
        guard.allow(
            "test", repo_root=repo, run_id="t", arm="vector", model=MODEL, questions=q, settings_sha256=FROZEN
        )
    assert guard.frozen_key("hybrid_ppr", "qwen2.5:3b") == "frozen.hybrid_ppr.qwen2-5-3b"
