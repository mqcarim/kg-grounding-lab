"""The vector arm: retrieval, the source blocks under the shared budget, one call; through the runner.

Synthetic text and stand-in models only (tests/_retrieval_fake.py): every unit's text holds the made-up word
:data:`MARKER`, and no file a run writes may hold it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from kglab.eval import EvalError, arms, canonical, context, prompts, screen, sha256_text
from kglab.eval.cache import Cache, KeyFields
from kglab.eval.runner import RunResult, RunSpec, item_path, run
from kglab.eval.vector import (
    JOINER,
    NO_SOURCES,
    SOURCE_BLOCK,
    Vector,
    fit_blocks,
    index_manifest_sha256,
    source_block,
)
from kglab.retrieval import RetrievalError, dense, search
from kglab.retrieval import corpus as corpus_mod
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import Corpus, Unit
from tests._eval_fake import OPTIONS, FakeOllama
from tests._retrieval_fake import SCOPE, fake_embed, fake_rerank, synthetic_text

MARKER = "quorblemarker"
CONFIG = RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=4)
GRID = "Which tariff does the grid feeder substation meter apply?"
CANAL = "Which canal reservoir pump serves the irrigation drainage?"
QUESTION = arms.Question("q1", "dev", "a", "a-fam", "a-t1", GRID)


def _texts() -> dict[str, str]:
    texts = {
        f"chunk:wds-900001:{n:016x}": synthetic_text(n, paragraphs=1, words=30) + f" {MARKER} grid."
        for n in range(1, 6)
    }
    texts["chunk:wb-P900002-abstract:00000000000000aa"] = synthetic_text(50, paragraphs=1) + f" {MARKER}."
    texts["factsheet:wb-P900001"] = f"Project fact sheet: wb-P900001\nTitle: Grid tariff feeder {MARKER}"
    texts["factsheet:wb-P900002"] = f"Project fact sheet: wb-P900002\nTitle: Canal pump reservoir {MARKER}"
    return texts


def _unit(uid: str, text: str) -> Unit:
    if uid.startswith("factsheet:"):
        project = uid.removeprefix("factsheet:")
        return Unit(uid, "factsheet", None, (project,), corpus_mod.sha256(text))
    doc = uid.split(":")[1]
    project = "wb-P900002" if "P900002" in doc else "wb-P900001"
    head = corpus_mod.header("Project Appraisal Document", doc, [project.removeprefix("wb-")])
    return Unit(uid, "local", doc, (project,), corpus_mod.sha256(text), head)


def _corpus(texts: dict[str, str] | None = None) -> Corpus:
    texts = texts or _texts()
    return corpus_mod.make_corpus(((_unit(u, t), t) for u, t in texts.items()), SCOPE)


class CountingRerank:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, query: str, passages: Sequence[str]) -> list[float]:
        self.calls += 1
        return fake_rerank(query, passages)


def _arm(
    corpus: Corpus | None = None, config: RetrievalConfig = CONFIG, rerank: CountingRerank | None = None
) -> Vector:
    c = corpus or _corpus()
    vectors = fake_embed([c.indexed_text(i, headers=config.unit_headers) for i in range(len(c))])
    ranker = rerank or CountingRerank()
    return Vector(
        open_corpus=lambda: c,
        open_vectors=lambda _c, _h: vectors,
        open_models=lambda: (fake_embed, ranker),
        retrieval=config,
    )


def _shown_ids(messages: Sequence[Any]) -> list[str]:
    return re.findall(r"^\[(.+)\]$", messages[-1]["content"], re.MULTILINE)


def _answer(_model: str, messages: list[dict[str, str]]) -> str:
    """Cites the first source shown and one id that was not shown."""
    first = _shown_ids(messages)[0]
    body = {"answer": ["x"], "abstain": False, "citations": [first, "chunk:not-shown"], "quotes": []}
    return json.dumps(body)


def _questions(path: Path) -> Path:
    rows = [
        {"id": qid, "split": "dev", "category": "a", "family": "a-fam", "template": "t", "question": q}
        for qid, q in (("q1", GRID), ("q/2", CANAL))
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _spec(tmp_path: Path, **kw: Any) -> RunSpec:
    base: dict[str, Any] = {
        "run_id": "vec-1",
        "split": "dev",
        "arm": "vector",
        "model": "qwen3:8b",
        "questions": _questions(tmp_path / "q.jsonl"),
        "root": tmp_path / "runs",
        "options": OPTIONS,
        "repeat": 2,
    }
    return RunSpec(**(base | kw))


def _run(spec: RunSpec, fake: FakeOllama, arm: Vector, tmp_path: Path) -> RunResult:
    return run(spec, client=fake.client(), repo_root=tmp_path, arm=arm)


def _item(result: RunResult, n: int = 0) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(item_path(result.run_dir, result.items[n].key).read_text("utf-8"))
    return body


# ------------------------------------------------------------------------------------------------ prompts


def test_the_prompt_shows_each_kept_unit_as_a_block_with_its_id(tmp_path: Path) -> None:
    arm = _arm()
    arm.begin_run(tmp_path / "a")
    messages, chunks, sha, shown = arm.prompt(QUESTION)
    corpus = arm.corpus
    run_file = json.loads((tmp_path / "a" / "retrieval" / "q1.json").read_text(encoding="utf-8"))
    ranked = [e["id"] for e in run_file["stages"]["reranked"]]
    assert list(shown.ids) == ranked  # four short units: all fit, best first
    blocks = [source_block(i, corpus.texts[corpus.positions[i]]) for i in ranked]
    user = prompts.template_text("vector").replace("{sources}", JOINER.join(blocks))
    assert messages[1]["content"] == user.replace("{question}", GRID)
    assert messages[0]["content"] == prompts.template_text("instruction")
    assert blocks[0].startswith(f"[{ranked[0]}]\n")
    assert "Appraisal Document" not in messages[1]["content"]  # the unit's own text, not its index header
    assert chunks == tuple((i, corpus.units[corpus.positions[i]].text_sha256) for i in ranked)
    assert sha == arm.template_sha()
    # the same inputs give the same bytes, in another arm with another run folder
    other = _arm()
    other.begin_run(tmp_path / "b")
    again = other.prompt(QUESTION)
    assert canonical([messages, chunks, sha]) == canonical([again[0], again[1], again[2]])


def test_the_template_is_neutral_and_holds_each_slot_once() -> None:
    text = prompts.template_text("vector")
    assert text.count("{sources}") == 1 and text.count("{question}") == 1
    assert text.rstrip("\n").endswith("Question: {question}")
    for word in ("kg-grounding", "world bank", "iati", "corpus", "lab", "category", "abstain", "premise"):
        assert not re.search(rf"\b{word}\b", text, re.IGNORECASE)


def test_the_budget_keeps_whole_units_in_rank_order(tmp_path: Path) -> None:
    arm = _arm()
    arm.begin_run(tmp_path)
    ids = [u.id for u in arm.corpus.units]
    blocks = [source_block(i, arm.corpus.texts[n]) for n, i in enumerate(ids)]
    budget = len(blocks[0]) + len(JOINER) + len(blocks[1]) + len(JOINER) + len(blocks[2]) - 1
    shown = arm.show(ids, budget=budget)
    assert shown.ids == tuple(ids[:2])  # the third does not fit whole, so it and all after it are left out
    assert shown.text == JOINER.join(blocks[:2])
    assert shown.chars <= budget and not shown.cut
    assert fit_blocks(blocks, budget) == tuple(blocks[:2])
    # a first unit longer than the budget is cut to it, and shown alone
    cut = arm.show(ids, budget=20)
    assert cut.ids == (ids[0],) and cut.cut
    assert len(cut.text) == 20 and cut.text.endswith(context.ELLIPSIS)
    assert cut.chunks == ((ids[0], arm.corpus.units[0].text_sha256),)
    # nothing retrieved: nothing shown, and the prompt says so
    empty = arm.show([])
    assert (empty.ids, empty.chunks, empty.text, empty.chars) == ((), (), NO_SOURCES, 0)


def test_only_local_use_units_are_screened_so_an_answer_may_repeat_an_open_fact_sheet(tmp_path: Path) -> None:
    label = "Multisector aid for basic social services and other social infrastructure in rural districts"
    texts = _texts() | {"factsheet:wb-P900001": f"Project fact sheet: wb-P900001\nDAC purpose codes: {label}"}
    arm = _arm(_corpus(texts))
    arm.begin_run(tmp_path)
    chunk = next(u.id for u in arm.corpus.units if u.kind == "local")
    shown = arm.show(["factsheet:wb-P900001", chunk])
    assert shown.ids == ("factsheet:wb-P900001", chunk)
    assert label in shown.text and label not in shown.local and shown.local.startswith(f"[{chunk}]")
    copied = " ".join(texts[chunk].split()[:14])
    check = screen.Screen()
    assert check.problems({"answer": [label]}, local=shown.local, shown=shown.text) == []  # open data
    assert check.problems({"answer": [copied]}, local=shown.local, shown=shown.text) == [
        "answer 1 shares 12 words in a row with a source shown"
    ]
    assert arm.show(["factsheet:wb-P900001"]).local == ""  # no local-use unit, nothing to screen


def test_the_shared_budget_holds_long_units(tmp_path: Path) -> None:
    long = {k: (v + " ") * 200 for k, v in _texts().items()}  # about 40,000 characters each
    arm = _arm(_corpus(long))
    arm.begin_run(tmp_path)
    messages, chunks, _, shown = arm.prompt(QUESTION)
    assert len(shown.text) <= context.SOURCE_CHARS
    assert len(chunks) == 1 and shown.cut
    assert _shown_ids(messages) == [chunks[0][0]]


def test_the_cache_key_changes_when_a_shown_units_text_changes(tmp_path: Path) -> None:
    arm = _arm()
    arm.begin_run(tmp_path / "a")
    _, chunks, sha, shown = arm.prompt(QUESTION)
    texts = _texts()
    texts[shown.ids[0]] += " grid tariff"  # still the best unit, with other text
    changed = _arm(_corpus(texts))
    changed.begin_run(tmp_path / "b")
    _, chunks2, sha2, shown2 = changed.prompt(QUESTION)
    assert shown2.ids == shown.ids and sha2 == sha
    assert chunks2[0][1] != chunks[0][1] and chunks2[1:] == chunks[1:]

    def key(c: tuple[tuple[str, str], ...], corpus_sha: str) -> str:
        return KeyFields("vector", "q1", "m@d", {"repeat": 0}, sha, c, corpus_sha).key

    assert key(chunks, "c" * 64) != key(chunks2, "c" * 64)  # the chunk alone changes the key
    assert arm.corpus_manifest_sha != changed.corpus_manifest_sha


# ------------------------------------------------------------------------------------------------ loading


def test_a_missing_dense_index_is_refused_before_the_run_writes_anything(tmp_path: Path) -> None:
    c = _corpus()
    arm = Vector(
        open_corpus=lambda: c,
        open_vectors=lambda corpus, headers: dense.load(corpus, tmp_path / "none", headers=headers),
        open_models=lambda: (fake_embed, fake_rerank),
        retrieval=CONFIG,
    )
    spec = _spec(tmp_path)
    with pytest.raises(EvalError, match=r"no dense index in .*`kglab retrieval index`"):
        _run(spec, FakeOllama(), arm, tmp_path)
    assert not (spec.root / spec.run_id).exists()


def test_an_incomplete_dense_index_is_refused(tmp_path: Path) -> None:
    c = _corpus()
    part = corpus_mod.make_corpus(
        ((u, t) for u, t in zip(c.units[:3], c.texts[:3], strict=True)), c.scope_sha256
    )
    dense.build(part, fake_embed, tmp_path / "index")
    arm = Vector(
        open_corpus=lambda: c,
        open_vectors=lambda corpus, headers: dense.load(corpus, tmp_path / "index", headers=headers),
        open_models=lambda: (fake_embed, fake_rerank),
        retrieval=CONFIG,
    )
    with pytest.raises(EvalError, match=r"lacks 5 of 8 units; finish it with `kglab retrieval index`"):
        _ = arm.config
    with_full = Vector(
        open_corpus=lambda: c,
        open_vectors=lambda corpus, headers: dense.load(corpus, tmp_path / "index", headers=headers),
        open_models=lambda: (fake_embed, fake_rerank),
        retrieval=CONFIG,
    )
    dense.build(c, fake_embed, tmp_path / "index")
    assert with_full.corpus_manifest_sha == c.manifest_sha256  # once finished, the arm loads it


def test_any_index_or_model_failure_is_one_eval_error_naming_the_command() -> None:
    def no_index(_c: Corpus, _h: bool) -> Any:
        raise RetrievalError("shard 3 is unreadable")

    arm = _arm()
    arm.open_vectors = no_index
    with pytest.raises(EvalError, match=r"shard 3 is unreadable; build it with `kglab retrieval index`"):
        _ = arm.corpus

    def no_models() -> Any:
        raise RetrievalError("the reranker is not in the cache")

    arm = _arm()
    arm.open_models = no_models
    with pytest.raises(EvalError, match="cannot load its models: the reranker is not in the cache"):
        _ = arm.corpus

    def no_fastembed() -> Any:
        raise ModuleNotFoundError("no fastembed", name="fastembed")

    arm.open_models = no_fastembed
    with pytest.raises(EvalError, match=r"enrich dependency group \(fastembed is missing\)"):
        _ = arm.corpus

    def no_corpus() -> Corpus:
        raise RetrievalError("wds-1: no local chunk list")

    arm = _arm()
    arm.open_corpus = no_corpus
    with pytest.raises(EvalError, match="cannot read its corpus: wds-1: no local chunk list"):
        _ = arm.corpus


def test_an_arm_needs_its_run_folder() -> None:
    with pytest.raises(EvalError, match="begin_run"):
        _arm().prompt(QUESTION)


def test_the_arm_is_registered_and_loads_nothing_until_used() -> None:
    assert "vector" in arms.ARMS
    arm = arms.get("vector")
    assert isinstance(arm, Vector)
    assert arm._retriever is None
    assert arm.retrieval == RetrievalConfig()


# ------------------------------------------------------------------------------------------------- config


def test_the_config_names_every_setting_and_its_hash_follows_them(tmp_path: Path) -> None:
    arm = _arm()
    config = arm.config
    assert set(config) == {
        "retrieval",
        "corpus_manifest_sha256",
        "units",
        "dense_index_manifest_sha256",
        "source_chars",
        "source_block",
        "templates",
    }
    assert config["retrieval"] == {"config": CONFIG.as_dict(), "config_sha256": CONFIG.sha256}
    assert config["corpus_manifest_sha256"] == arm.corpus.manifest_sha256 == arm.corpus_manifest_sha
    assert config["units"] == {"local": 6, "open": 0, "factsheet": 2, "total": 8}
    assert config["source_chars"] == context.SOURCE_CHARS
    assert config["source_block"]["version"] == SOURCE_BLOCK
    assert config["templates"] == {
        "instruction": prompts.template_sha("instruction"),
        "vector": prompts.template_sha("vector"),
    }
    assert config["dense_index_manifest_sha256"] is None
    shas = {
        arms.config_sha(arm),
        arms.config_sha(_arm(config=RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3))),
    }
    manifest = tmp_path / "index-manifest.json"
    manifest.write_text('{"format": "dense-index-1"}\n', encoding="utf-8", newline="\n")
    with_manifest = _arm()
    with_manifest.dense_manifest_sha256 = index_manifest_sha256(manifest)
    assert with_manifest.dense_manifest_sha256 == dense.identity_sha256({"format": "dense-index-1"})
    manifest.write_text('{"format": "dense-index-1", "runs": [1]}\n', encoding="utf-8", newline="\n")
    assert index_manifest_sha256(manifest) == with_manifest.dense_manifest_sha256  # timings are not identity
    shas.add(arms.config_sha(with_manifest))
    assert len(shas) == 3
    assert arms.config_sha(_arm()) == arms.config_sha(arm)  # the same inputs, the same config
    assert index_manifest_sha256(tmp_path / "none.json") is None
    manifest.write_text("{not json", encoding="utf-8")
    assert index_manifest_sha256(manifest) is None


# ---------------------------------------------------------------------------------------------- the runner


def test_a_run_writes_items_cache_records_and_run_files_with_no_source_text(tmp_path: Path) -> None:
    rerank = CountingRerank()
    arm = _arm(rerank=rerank)
    spec = _spec(tmp_path)
    fake = FakeOllama(answer=_answer)
    result = _run(spec, fake, arm, tmp_path)
    assert (result.called, result.cached) == (4, 0)
    assert rerank.calls == 2  # one retrieval per question, not per repeat
    assert any(MARKER in c["messages"][1]["content"] for c in fake.chats)  # the model saw the text

    run_files = sorted((result.run_dir / "retrieval").glob("*.json"))
    assert [p.name for p in run_files] == ["q%2F2.json", "q1.json"]
    store = Cache(spec.root, spec.run_id)
    for n, item in enumerate(result.items):
        assert item.status == "ok" and len(item.calls) == 1
        body = _item(result, n)
        retrieve, answer = body["steps"]
        run_file = result.run_dir / retrieve["run_file"]
        on_disk = json.loads(run_file.read_text(encoding="utf-8"))
        assert retrieve["run_sha256"] == sha256_text(canonical(on_disk))
        assert retrieve["reranked"] == on_disk["stages"]["reranked"]
        assert retrieve["kept"] == len(retrieve["shown"]) == 4
        assert retrieve["shown"] == [e["id"] for e in on_disk["stages"]["reranked"]][: retrieve["kept"]]
        assert 0 < retrieve["source_chars"] <= context.SOURCE_CHARS
        record = store.get(item.calls[0])
        assert record is not None
        assert [c for c, _ in record.fields.chunks] == retrieve["shown"]  # the ids the model may cite
        assert record.fields.corpus_manifest_sha == arm.corpus_manifest_sha
        assert "stage" not in record.fields.params
        assert answer == {
            "stage": "answer",
            "address": item.calls[0],
            "status": "ok",
            "citations": {"shown": 1, "other": 1},
        }
        assert body["validity"] is None
        assert set(body["timings"]) == {"retrieval_ns"}
    shown_to_model = [_shown_ids(c["messages"]) for c in fake.chats]
    assert shown_to_model[0] == _item(result, 0)["steps"][0]["shown"]
    timings = [_item(result, n)["timings"]["retrieval_ns"] for n in range(4)]
    assert timings[0] is not None and timings[1] is None  # the repeat reused the ranking

    manifest = result.manifest
    assert manifest["arm"]["name"] == "vector"
    assert manifest["corpus_manifest_sha"] == arm.corpus_manifest_sha
    assert set(manifest["prompt_templates"]) == {"instruction", "vector"}
    assert manifest["counts"] == {
        "questions": 2,
        "items": 4,
        "cached": 0,
        "called": 4,
        "ok": 4,
        "malformed": 0,
        "refused": 0,
    }
    written = [p for p in tmp_path.joinpath("runs").rglob("*") if p.is_file()]
    assert {p.parent.name for p in written} >= {"retrieval", "vec-1"}
    kept = result.run_dir / "prompts"  # the run's copy of its templates: instructions, never a source
    assert sorted(p.name for p in kept.iterdir()) == ["instruction.txt", "vector.txt"]
    for path in written:
        data = path.read_bytes()
        assert MARKER.encode() not in data  # no unit text
        assert GRID.encode() not in data  # no question
        if path.parent != kept:
            assert b"Your sources are" not in data  # no prompt text outside the template copy


def test_a_resume_reads_back_each_ranking_and_sends_nothing(tmp_path: Path) -> None:
    spec = _spec(tmp_path)
    result = _run(spec, FakeOllama(answer=_answer), _arm(), tmp_path)
    run_files = sorted((result.run_dir / "retrieval").glob("*.json"))
    items = sorted(p.read_bytes() for p in (result.run_dir / "items").rglob("*.json"))
    files = [p.read_bytes() for p in run_files]
    again, fresh_rerank = FakeOllama(answer=_answer), CountingRerank()
    rerun = _run(spec, again, _arm(rerank=fresh_rerank), tmp_path)
    assert again.chats == [] and fresh_rerank.calls == 0
    assert (rerun.called, rerun.cached) == (0, 4)
    assert sorted(p.read_bytes() for p in (result.run_dir / "items").rglob("*.json")) == items
    assert [p.read_bytes() for p in run_files] == files


def test_a_run_file_of_another_config_is_not_reused(tmp_path: Path) -> None:
    arm = _arm()
    arm.begin_run(tmp_path)
    arm.prompt(QUESTION)
    path = tmp_path / "retrieval" / "q1.json"
    first = json.loads(path.read_text(encoding="utf-8"))
    other_config = RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=2)
    rerank = CountingRerank()
    other = _arm(config=other_config, rerank=rerank)
    other.begin_run(tmp_path)
    _, chunks, _, _ = other.prompt(QUESTION)
    assert rerank.calls == 1 and len(chunks) == 2
    second = json.loads(path.read_text(encoding="utf-8"))
    assert second["config_sha256"] == other_config.sha256 != first["config_sha256"]
    assert second["format"] == search.RUN_FORMAT


def test_a_malformed_reply_is_cached_and_counts_no_citations(tmp_path: Path) -> None:
    spec = _spec(tmp_path, repeat=1, limit=1)
    result = _run(spec, FakeOllama(answer=lambda _m, _msgs: "not json"), _arm(), tmp_path)
    assert result.items[0].status == "malformed" and result.items[0].answer is None
    answer = _item(result)["steps"][1]
    assert (answer["status"], answer["citations"]) == ("malformed", {"shown": 0, "other": 0})
    assert result.manifest["counts"]["malformed"] == 1


def test_a_broken_index_reranker_or_run_file_is_handled(tmp_path: Path) -> None:
    c = _corpus()
    short = Vector(
        open_corpus=lambda: c,
        open_vectors=lambda _c, _h: fake_embed(["grid"]),  # one vector for eight units
        open_models=lambda: (fake_embed, fake_rerank),
        retrieval=CONFIG,
    )
    with pytest.raises(EvalError, match=r"1 vectors for 8 units; rebuild it with `kglab retrieval index`"):
        _ = short.corpus
    arm = _arm()
    arm.open_models = lambda: (fake_embed, lambda _q, _p: [1.0])
    arm.begin_run(tmp_path / "a")
    with pytest.raises(EvalError, match="q1: retrieval failed: the reranker returned 1 scores"):
        arm.prompt(QUESTION)
    with pytest.raises(EvalError, match="names a unit the corpus does not hold: chunk:none"):
        _arm().show(["chunk:none"])
    # a run file that is not JSON is not reused: the ranking is made again and the file rewritten
    arm = _arm()
    arm.begin_run(tmp_path / "b")
    path = tmp_path / "b" / "retrieval" / "q1.json"
    path.parent.mkdir(parents=True)
    path.write_text("{half a file", encoding="utf-8")
    _, chunks, _, _ = arm.prompt(QUESTION)
    assert json.loads(path.read_text(encoding="utf-8"))["question_id"] == "q1" and chunks


def test_without_the_enrich_group_the_arm_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys  # noqa: PLC0415

    import kglab.eval  # noqa: PLC0415

    monkeypatch.delattr(kglab.eval, "vector", raising=False)
    monkeypatch.setitem(sys.modules, "kglab.eval.vector", None)
    with pytest.raises(EvalError, match="the vector arm needs the enrich dependency group"):
        arms.get("vector")
