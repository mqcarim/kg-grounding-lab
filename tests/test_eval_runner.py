"""The runner: guard first, the split of every row, the digest, then each item once; resumable."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab.eval import EvalError, arms, canonical, guard, prompts, runner, sha256_text
from kglab.eval.cache import Cache, KeyFields, Record
from kglab.eval.guard import GuardRefusalError
from kglab.eval.models import ModelPinError
from kglab.eval.ollama import ChatOptions, OllamaError
from kglab.eval.runner import Calls, RunResult, RunSpec, context_summary, read_questions, run, write_item
from kglab.eval.screen import Screen
from tests._eval_fake import GOOD, OPTIONS, QWEN, FakeOllama, commit, git, sealed_repo, write_questions
from tests._paths import REPO


def _spec(tmp_path: Path, questions: Path, **kw: object) -> RunSpec:
    base: dict[str, object] = {
        "run_id": "dev-1",
        "split": "dev",
        "arm": "closed_book",
        "model": "qwen3:8b",
        "questions": questions,
        "root": tmp_path / "runs",
        "options": OPTIONS,
        "repeat": 2,
    }
    return RunSpec(**(base | kw))  # type: ignore[arg-type]


def _run(spec: RunSpec, fake: FakeOllama, repo_root: Path) -> RunResult:
    return run(spec, client=fake.client(), repo_root=repo_root)


def _frozen(questions: Path) -> dict[str, str]:
    """The frozen settings of a closed_book test run with qwen3:8b (the questions are not frozen)."""
    spec = _spec(questions.parent, questions, split="test", run_id="test-1", repeat=1)
    sha = runner.frozen_for(spec, arms.get("closed_book"), QWEN, Screen())
    return {guard.frozen_key("closed_book", QWEN.name): sha}


def _record_files(spec: RunSpec) -> list[Path]:
    return sorted((spec.root / spec.run_id / "cache").rglob("*.json"))


def test_a_run_writes_one_record_per_question_and_repeat(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 3))
    fake = FakeOllama()
    result = _run(spec, fake, tmp_path)
    assert (result.called, result.cached) == (6, 0)
    assert len(fake.chats) == 6
    assert len(_record_files(spec)) == 6
    assert [(i.question_id, i.repeat) for i in result.items] == [
        (f"q{q:03d}", r) for q in range(3) for r in range(2)
    ]
    record = Cache(spec.root, spec.run_id).get(result.items[0].key)
    assert record is not None
    assert record.status == "ok"
    assert record.answer == GOOD
    assert record.fields.model == QWEN.ref
    assert record.usage == {"prompt_eval_count": 120, "eval_count": 30}
    assert set(record.timings) == {
        "total_duration",
        "load_duration",
        "prompt_eval_duration",
        "eval_duration",
        "wall_ns",
    }


def test_repeats_have_keys_of_their_own(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 1), repeat=3)
    result = _run(spec, FakeOllama(), tmp_path)
    assert len({i.key for i in result.items}) == 3
    store = Cache(spec.root, spec.run_id)
    repeats = []
    for item in result.items:
        record = store.get(item.key)
        assert record is not None
        repeats.append(record.fields.params["repeat"])
        assert record.fields.params["think"] is False
        assert record.fields.params["format_sha256"] == prompts.SCHEMA_SHA
        assert record.fields.params["seed"] == 42
    assert repeats == [0, 1, 2]


def test_the_manifest_records_the_run_and_no_text(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 2)
    spec = _spec(tmp_path, questions)
    _run(spec, FakeOllama(), tmp_path)
    manifest = json.loads((spec.root / "dev-1" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "complete"
    assert manifest["model"] == {"name": "qwen3:8b", "digest": QWEN.digest}
    assert manifest["arm"]["name"] == "closed_book"
    assert len(manifest["arm"]["config_sha256"]) == 64
    assert set(manifest["prompt_templates"]) == {"instruction", "closed_book"}
    assert manifest["answer_schema_sha256"] == prompts.SCHEMA_SHA
    assert manifest["split"] == "dev"
    assert manifest["questions"]["sha256"] == guard.file_sha256(questions)
    assert manifest["server_version"] == "0.40.25"
    assert set(manifest["git"]) == {"commit", "dirty"}
    assert manifest["started"] <= manifest["finished"]
    assert manifest["counts"] == {
        "questions": 2,
        "items": 4,
        "cached": 0,
        "called": 4,
        "ok": 4,
        "malformed": 0,
        "refused": 0,
    }
    for path in (spec.root / "dev-1").rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert "Which country" not in text  # no question text
        assert "Answer the question" not in text  # no prompt text
    kept = spec.root / "dev-1" / "prompts"
    assert sorted(p.name for p in kept.iterdir()) == ["closed_book.txt", "instruction.txt"]
    assert (kept / "instruction.txt").read_bytes() == prompts.template_bytes("instruction")


def test_a_run_whose_template_copy_differs_is_refused(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 1))
    _run(spec, FakeOllama(), tmp_path)
    (spec.root / "dev-1" / "prompts" / "closed_book.txt").write_bytes(b"Edited: {question}\n")
    with pytest.raises(EvalError, match="copy of template closed_book differs"):
        _run(spec, FakeOllama(), tmp_path)


def test_a_crashed_run_resumes_where_it_stopped(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 3))
    with pytest.raises(ConnectionResetError):
        _run(spec, FakeOllama(fail_after=2), tmp_path)
    assert len(_record_files(spec)) == 2
    manifest = json.loads((spec.root / "dev-1" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "running"
    assert not list((spec.root / "dev-1" / "cache").rglob("*.tmp"))

    fake = FakeOllama()
    result = _run(spec, fake, tmp_path)
    assert (result.called, result.cached) == (4, 2)
    template = prompts.template_text("closed_book")
    assert [c["messages"][1]["content"] for c in fake.chats] == [
        prompts.fill(template, f"Which country is project P00000{n} in?") for n in (1, 1, 2, 2)
    ]
    assert len(_record_files(spec)) == 6
    manifest = json.loads((spec.root / "dev-1" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "complete"
    assert len(manifest["resumes"]) == 1

    again = FakeOllama()
    assert _run(spec, again, tmp_path).called == 0
    assert again.chats == []


def test_a_resume_with_other_settings_is_refused(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 1)
    _run(_spec(tmp_path, questions), FakeOllama(), tmp_path)
    other = _spec(tmp_path, questions, options=OPTIONS.__class__(seed=7, num_ctx=4096, num_predict=256))
    with pytest.raises(EvalError, match=r"exists with other settings \(options\)"):
        _run(other, FakeOllama(), tmp_path)


def test_a_malformed_answer_is_cached_as_a_failure_and_not_retried(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 2), repeat=1)

    def answer(_model: str, messages: list[dict[str, str]]) -> str:
        return "Rwanda, I think" if "P000000" in messages[1]["content"] else json.dumps(GOOD)

    result = _run(spec, FakeOllama(answer=answer), tmp_path)
    assert result.manifest["counts"]["malformed"] == 1
    record = Cache(spec.root, spec.run_id).get(result.items[0].key)
    assert record is not None
    assert record.status == "malformed"
    assert record.answer is None
    assert record.error is not None
    assert record.error.startswith("not JSON")
    assert record.output_chars == len("Rwanda, I think")
    assert "Rwanda" not in Cache(spec.root, spec.run_id).path(record.key).read_text(encoding="utf-8")

    again = FakeOllama()
    assert _run(spec, again, tmp_path).called == 0  # never retried silently
    assert again.chats == []


def test_an_answer_over_a_quote_cap_is_cached_as_refused_without_its_answer(tmp_path: Path) -> None:
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 1), repeat=1)
    long_quote = " ".join(["word"] * 30)
    fake = FakeOllama(answer=lambda *_: json.dumps(GOOD | {"quotes": [long_quote]}))
    result = _run(spec, fake, tmp_path)
    record = Cache(spec.root, spec.run_id).get(result.items[0].key)
    assert record is not None
    assert (record.status, record.answer) == ("refused", None)
    assert record.error is not None
    assert "quote 1 has 30 words" in record.error
    assert "word word" not in Cache(spec.root, spec.run_id).path(record.key).read_text(encoding="utf-8")
    assert result.manifest["counts"]["refused"] == 1


def test_a_row_of_another_split_is_refused_before_any_call(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 2, split="test")
    fake = FakeOllama()
    with pytest.raises(EvalError, match="line 1: question q000 is test, not dev; refused"):
        _run(_spec(tmp_path, questions), fake, tmp_path)
    assert fake.chats == []


def test_a_digest_mismatch_is_refused_before_any_call(tmp_path: Path) -> None:
    fake = FakeOllama(digests={"qwen3:8b": "0" * 64})
    with pytest.raises(ModelPinError, match="qwen3:8b has digest 000000000000"):
        _run(_spec(tmp_path, write_questions(tmp_path / "q.jsonl", 1)), fake, tmp_path)
    assert fake.chats == []
    assert not (tmp_path / "runs").exists()


def test_the_test_split_is_guarded_before_anything_else(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 1, split="test")
    fake = FakeOllama()
    with pytest.raises(GuardRefusalError, match="the test split is refused"):
        _run(_spec(tmp_path, questions, split="test", run_id="test-1"), fake, tmp_path)
    assert fake.requests == []


def test_a_test_run_completes_its_ledger_entry_once(tmp_path: Path) -> None:
    rows = write_questions(tmp_path / "q.jsonl", 2, split="test").read_text(encoding="utf-8")
    repo = sealed_repo(tmp_path / "repo", rows, _frozen(tmp_path / "q.jsonl"))
    spec = _spec(tmp_path, repo / "test-questions.jsonl", split="test", run_id="test-1", repeat=1)
    result = _run(spec, FakeOllama(), repo)
    assert result.called == 2
    ledger = json.loads((repo / guard.LEDGER).read_text(encoding="utf-8"))["runs"]
    assert [(e["run_id"], e["status"]) for e in ledger] == [("test-1", "complete")]
    fake = FakeOllama()
    with pytest.raises(GuardRefusalError, match="was run once"):
        _run(spec, fake, repo)
    assert fake.requests == []


def test_a_crashed_test_run_resumes_under_its_ledger_entry(tmp_path: Path) -> None:
    rows = write_questions(tmp_path / "q.jsonl", 2, split="test").read_text(encoding="utf-8")
    repo = sealed_repo(tmp_path / "repo", rows, _frozen(tmp_path / "q.jsonl"))
    spec = _spec(tmp_path, repo / "test-questions.jsonl", split="test", run_id="test-1", repeat=1)
    with pytest.raises(ConnectionResetError):
        _run(spec, FakeOllama(fail_after=1), repo)
    ledger = json.loads((repo / guard.LEDGER).read_text(encoding="utf-8"))["runs"]
    assert ledger[0]["status"] == "running"
    assert _run(spec, FakeOllama(), repo).called == 1
    ledger = json.loads((repo / guard.LEDGER).read_text(encoding="utf-8"))["runs"]
    assert ledger[0]["status"] == "complete"


def test_limit_takes_the_first_questions_and_extra_fields_are_ignored(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 5, gold=["x"], anchor="P1")
    result = _run(_spec(tmp_path, questions, limit=2, repeat=1), FakeOllama(), tmp_path)
    assert [i.question_id for i in result.items] == ["q000", "q001"]


@pytest.mark.parametrize(
    ("lines", "match"),
    [
        ("", "holds no questions"),
        ("{oops\n", "line 1: not JSON"),
        ("[1]\n", "line 1: not a JSON object"),
        ('{"id": "q1", "split": "dev"}\n', "missing or not a string: category, family, template, question"),
    ],
)
def test_a_bad_questions_file_is_refused(tmp_path: Path, lines: str, match: str) -> None:
    path = tmp_path / "q.jsonl"
    path.write_text(lines, encoding="utf-8")
    with pytest.raises(EvalError, match=match):
        read_questions(path, "dev")


def test_a_question_id_given_twice_is_refused(tmp_path: Path) -> None:
    path = write_questions(tmp_path / "q.jsonl", 1)
    path.write_text(path.read_text(encoding="utf-8") * 2, encoding="utf-8")
    with pytest.raises(EvalError, match="line 2: question q000 is given twice"):
        read_questions(path, "dev")


def test_repeat_and_limit_must_be_positive(tmp_path: Path) -> None:
    with pytest.raises(EvalError, match="at least 1"):
        _run(_spec(tmp_path, tmp_path / "q.jsonl", repeat=0), FakeOllama(), tmp_path)


def test_a_test_run_cannot_be_limited(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 2, split="test")
    fake = FakeOllama()
    with pytest.raises(EvalError, match="--limit is for dev only"):
        _run(_spec(tmp_path, questions, split="test", run_id="t", limit=1), fake, tmp_path)
    assert fake.requests == []


AS_BUILT_ANSWER_SCHEMA = {  # the answer schema before its caps, which the bench was made with
    "type": "object",
    "properties": {
        "answer": {"type": "array", "items": {"type": "string"}},
        "abstain": {"type": "boolean"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "quotes": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "abstain", "citations", "quotes"],
    "additionalProperties": False,
}


def test_closed_book_still_finds_a_committed_record_without_a_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The multi-call runner keeps closed_book's D-001 keys: a record of the committed dev benchmark is found
    in the cache, and nothing is sent or written. The bench was made with the as-built answer schema, which is
    part of every key, so the arm is given that schema, as the run's manifest records it."""
    root = REPO / "data" / "runs"
    run_id = "dev-bench-closed-book-qwen3-8b"
    as_built_sha = sha256_text(canonical(AS_BUILT_ANSWER_SCHEMA))
    monkeypatch.setattr(prompts, "ANSWER_SCHEMA", AS_BUILT_ANSWER_SCHEMA)
    committed = (
        root
        / run_id
        / "cache"
        / "02"
        / ("024c2556d9d8ec7560038836876b935aaf25aad34386dbda307cb8109960bd76.json")
    )
    before = committed.read_bytes()
    manifest = json.loads((root / run_id / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["answer_schema_sha256"] == as_built_sha
    options = ChatOptions(**{k: v for k, v in manifest["options"].items() if k != "temperature"})
    questions = read_questions(REPO / "data" / "questions" / "v1" / "dev-bench.jsonl", "dev")
    question = next(q for q in questions if q.id == "a-document-project|wds-13093989")
    fake = FakeOllama(answer=lambda *_: pytest.fail("a cached call was sent"))
    arm = arms.ClosedBook(folder=root / run_id / "prompts")  # the templates the run was made with
    assert dict(arm.template_shas()) == manifest["prompt_templates"]
    assert arms.config_sha(arm) == manifest["arm"]["config_sha256"]
    calls = Calls(Cache(root, run_id), fake.client(), QWEN, options, arm, question.id, 1)
    outcome = arm.answer(question, calls)
    assert calls.keys == [committed.stem]
    assert (calls.called, calls.cached) == (0, 1)
    assert outcome.status == "ok"
    assert outcome.answer is not None
    assert outcome.answer["citations"] == ["wds-13093989"]
    assert fake.requests == []
    assert committed.read_bytes() == before


def test_the_context_summary_counts_prompts_near_the_limit_and_the_stops(tmp_path: Path) -> None:
    cache = Cache(tmp_path, "run-1")
    cases = [(100, "stop"), (7_700, "stop"), (300, "length"), (None, runner.REPEAT_STOP)]
    for n, (tokens, reason) in enumerate(cases):
        fields = KeyFields("closed_book", f"q{n}", QWEN.ref, {"seed": n}, "t" * 64)
        if tokens is None:
            cache.put(runner.repeat_record(fields, 5))
            continue
        usage = {"prompt_eval_count": tokens, "eval_count": 1}
        cache.put(Record(fields, "malformed", None, "x", "o" * 64, 1, reason, usage))
    summary = context_summary(cache.folder, ChatOptions(seed=1, num_ctx=8192, num_predict=512))
    assert summary == {
        "num_ctx": 8192,
        "num_predict": 512,
        "calls": 4,
        "max_prompt_tokens": 7_700,
        "over": 1,  # 7,700 + 512 > 8,192: the reply may not fit
        "length_stops": 1,
        "repeat_stops": 1,
    }
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 1))
    manifest = _run(spec, FakeOllama(), tmp_path).manifest
    assert manifest["context"]["calls"] == manifest["counts"]["called"] and manifest["context"]["over"] == 0


def test_an_item_record_is_kept_when_only_its_timings_differ_and_refused_otherwise(tmp_path: Path) -> None:
    body = {"key": "k1", "answer": ["a"], "timings": {"total_ns": 1}}
    path = write_item(tmp_path, "k1", body)
    write_item(tmp_path, "k1", {**body, "timings": {"total_ns": 2}})
    assert json.loads(path.read_text(encoding="utf-8"))["timings"] == {"total_ns": 1}
    with pytest.raises(EvalError, match=r"item k1 .*\(answer\): not overwritten"):
        write_item(tmp_path, "k1", {**body, "answer": ["b"]})
    assert json.loads(path.read_text(encoding="utf-8"))["answer"] == ["a"]


def test_a_resume_at_another_commit_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    commit(repo, "runner.py")
    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 2), repeat=1)
    with pytest.raises(ConnectionResetError):
        _run(spec, FakeOllama(fail_after=1), repo)
    commit(repo, "fix.py")
    fake = FakeOllama()
    with pytest.raises(EvalError, match=r"was started at commit .* use a new run id"):
        _run(spec, fake, repo)
    assert [path for method, path, _ in fake.requests if method == "POST"] == []  # no call was sent


def test_a_changed_frozen_setting_changes_the_frozen_hash(tmp_path: Path) -> None:
    questions = write_questions(tmp_path / "q.jsonl", 1, split="test")
    spec = _spec(tmp_path, questions, split="test", run_id="test-1", repeat=1)
    base = runner.frozen_for(spec, arms.get("closed_book"), QWEN, Screen())
    other_id = _spec(tmp_path, questions, split="test", run_id="test-2", repeat=1)
    assert runner.frozen_for(other_id, arms.get("closed_book"), QWEN, Screen()) == base
    assert runner.frozen_for(spec, arms.get("closed_book"), QWEN, Screen(frozenset({"a b"}))) != base
    twice = _spec(tmp_path, questions, split="test", run_id="test-1", repeat=2)
    assert runner.frozen_for(twice, arms.get("closed_book"), QWEN, Screen()) != base


def test_a_reply_the_server_stops_for_repeating_is_cached_and_the_run_goes_on(
    tmp_path: Path,
) -> None:
    def answer(_model: str, messages: list[dict[str, str]]) -> str:
        if "P000000" in json.dumps(messages):
            raise OllamaError(
                'POST /api/chat: HTTP 500: {"error":"prediction aborted, token repeat limit reached"}'
            )
        return json.dumps(GOOD)

    spec = _spec(tmp_path, write_questions(tmp_path / "q.jsonl", 2), repeat=1)
    first = _run(spec, FakeOllama(answer=answer), tmp_path)
    assert [i.status for i in first.items] == ["malformed", "ok"]
    assert first.manifest["context"]["repeat_stops"] == 1
    record = Cache(spec.root, spec.run_id).get(first.items[0].key)
    assert record is not None and record.done_reason == runner.REPEAT_STOP and record.output_chars == 0
    fake = FakeOllama(answer=answer)
    assert _run(spec, fake, tmp_path).called == 0  # a resume does not send it again
    assert fake.chats == []
