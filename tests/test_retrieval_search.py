"""Fusion, rerank, the hashed config, the run files and ``kglab retrieval`` (kglab.retrieval.search, config,
commands; kglab.cli). Synthetic text and stand-in models only."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kglab import cli, paths
from kglab.retrieval import RetrievalError, bm25, commands, dense, search
from kglab.retrieval.config import AS_BUILT, QUERY_PREFIX, RetrievalConfig
from kglab.retrieval.corpus import Corpus
from tests._retrieval_fake import fake_embed, fake_rerank, synthetic_corpus


def _retriever(tmp_path: Path, config: RetrievalConfig | None = None) -> tuple[search.Retriever, Corpus]:
    c = synthetic_corpus(tmp_path / "chunks")
    config = config or RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3)
    vectors = fake_embed([c.indexed_text(i, headers=config.unit_headers) for i in range(len(c))])
    return search.Retriever(c, config, vectors, fake_embed, fake_rerank), c


def test_rrf_sums_reciprocal_ranks_and_breaks_ties_by_position() -> None:
    fused = search.rrf([[7, 3, 5], [3, 9]], k=60)
    assert fused == [(3, 1 / 62 + 1 / 61), (7, 1 / 61), (9, 1 / 62), (5, 1 / 63)]
    tied = search.rrf([[9, 3], [7, 3]], k=60)
    assert tied == [(3, 2 / 62), (7, 1 / 61), (9, 1 / 61)]  # 7 and 9 tie: the lower position first
    assert search.rrf([], k=60) == []


def test_the_config_holds_every_setting_and_its_hash_follows_each_one() -> None:
    c = RetrievalConfig()
    assert (c.bm25_k1, c.bm25_b, c.bm25_top_k, c.dense_top_k) == (1.2, 0.1, 100, 100)
    assert (c.rrf_k, c.fused_top_k, c.rerank_n, c.unit_headers) == (60, 50, 10, True)
    assert (c.lexical_first, c.factsheet_first, c.factsheet_all) == (0, 1, 0)
    assert c.query_prefix == QUERY_PREFIX and c.tokeniser == "tok-1"
    assert c.embedding_model == "BAAI/bge-small-en-v1.5"
    assert c.reranker_model == "Xenova/ms-marco-MiniLM-L-6-v2"
    assert RetrievalConfig.from_dict(c.as_dict()) == c
    hashes = {c.sha256}
    for change in (
        {"rrf_k": 61},
        {"rerank_n": 9},
        {"bm25_b": 0.7},
        {"unit_headers": False},
        {"query_prefix": ""},
        {"lexical_first": 1},
        {"lexical_first": 2},
        {"factsheet_first": 0},
        {"factsheet_all": 1},
    ):
        hashes.add(RetrievalConfig(**change).sha256)
    assert len(hashes) == 10
    with pytest.raises(ValueError, match="lexical_first must be between 0 and rerank_n"):
        RetrievalConfig(lexical_first=11)
    with pytest.raises(ValueError, match="lexical_first must be between 0 and rerank_n"):
        RetrievalConfig(lexical_first=-1)
    with pytest.raises(ValueError, match="factsheet_first must be 0 or 1"):
        RetrievalConfig(factsheet_first=2)
    with pytest.raises(ValueError, match="factsheet_first must be 0 or 1"):
        RetrievalConfig(lexical_first=10, factsheet_first=1)
    with pytest.raises(ValueError, match="factsheet_all must be 0 or 1, and 1 only with factsheet_first"):
        RetrievalConfig(factsheet_first=0, factsheet_all=1)
    with pytest.raises(ValueError, match="factsheet_all must be 0 or 1"):
        RetrievalConfig(factsheet_all=2)


def test_lexical_first_0_is_the_as_built_config_and_round_trips() -> None:
    as_built = RetrievalConfig(**AS_BUILT)
    # the hash the as-built run files record (data/runs/dev-tune-vector-qwen3-8b-02/retrieval)
    assert as_built.sha256 == "ef2cb634fa6c07d1d86b1f6a5d6f4231a000f4a03d917b2c1848657c07974da6"
    for n in (0, 1, 2):
        c = RetrievalConfig(lexical_first=n)
        assert RetrievalConfig.from_dict(c.as_dict()) == c
        assert RetrievalConfig.from_dict(json.loads(json.dumps(c.as_dict()))) == c
    with pytest.raises(ValueError, match="rerank_n cannot exceed"):
        RetrievalConfig(rerank_n=60)
    with pytest.raises(ValueError, match="rrf_k must be at least 1"):
        RetrievalConfig(rrf_k=0)


def test_the_four_stages_rank_by_their_own_rules(tmp_path: Path) -> None:
    r, c = _retriever(
        tmp_path, RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3, lexical_first=0)
    )
    query = "Which project is document wds-900001 a document of?"
    stages = r.stages(query)
    assert set(stages) == set(search.STAGES)
    bm25, dense_stage, fused, reranked = (stages[s] for s in search.STAGES)
    assert len(bm25.positions) <= 5 and len(dense_stage.positions) == 5
    assert list(bm25.scores) == sorted(bm25.scores, reverse=True)
    assert c.units[bm25.positions[0]].doc == "wds-900001"  # the header names the document
    expected = search.rrf([bm25.positions, dense_stage.positions], 60)[:6]
    assert list(zip(fused.positions, fused.scores, strict=True)) == expected
    assert len(reranked.positions) == 3 and set(reranked.positions) <= set(fused.positions)
    assert list(reranked.scores) == sorted(reranked.scores, reverse=True)


def test_lexical_first_keeps_the_best_bm25_units_first_even_when_the_rerank_would_drop_them(
    tmp_path: Path,
) -> None:
    query = "Which project is document wds-900001 a document of?"
    read: list[int] = []

    def contrary(q: str, passages: Sequence[str]) -> list[float]:  # likes what the fake likes least
        read.append(len(passages))
        return [-s for s in fake_rerank(q, passages)]

    c = synthetic_corpus(tmp_path / "chunks")
    base = RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3, **AS_BUILT)
    vectors = fake_embed([c.indexed_text(i, headers=base.unit_headers) for i in range(len(c))])
    as_built = search.Retriever(c, base, vectors, fake_embed, contrary).stages(query)
    best = as_built["bm25"].positions[0]
    assert best not in as_built["reranked"].positions  # the case the setting is for
    tuned = search.Retriever(c, replace(base, lexical_first=1), vectors, fake_embed, contrary).stages(query)
    kept = tuned["reranked"]
    assert kept.positions[0] == best and len(kept.positions) == 3 == len(set(kept.positions))
    assert list(kept.scores[1:]) == sorted(kept.scores[1:], reverse=True)  # the rest by the rerank
    assert kept.positions[1:] == as_built["reranked"].positions[:2]
    # a kept BM25 unit that fusion left out is read by the reranker as well
    read.clear()
    narrow = replace(base, fused_top_k=3, lexical_first=3)
    stages = search.Retriever(c, narrow, vectors, fake_embed, contrary).stages(query)
    first = stages["bm25"].positions[:3]
    assert stages["reranked"].positions == first
    assert read == [len(set(stages["fused"].positions) | set(first))]


def test_an_as_built_runs_recorded_config_reads_as_built_only_with_the_as_built_values() -> None:
    manifest = paths.REPO / "data" / "runs" / "dev-tune-vector-qwen3-8b-02" / "manifest.json"
    recorded = json.loads(manifest.read_text(encoding="utf-8"))["arm"]["config"]["retrieval"]
    assert "lexical_first" not in recorded["config"]
    assert (
        RetrievalConfig.from_dict(recorded["config"]).sha256 != recorded["config_sha256"]
    )  # today's default
    as_built = RetrievalConfig.from_dict({**recorded["config"], **AS_BUILT})
    assert as_built.sha256 == recorded["config_sha256"]


def test_settings_added_in_tuning_keep_the_hashes_the_committed_runs_record() -> None:
    for run, config in (
        ("dev-tune-vector-qwen3-8b-02", RetrievalConfig(**AS_BUILT)),
        ("dev-tune-vector-qwen3-8b-04", RetrievalConfig(**{**AS_BUILT, "lexical_first": 1})),
    ):
        manifest = paths.REPO / "data" / "runs" / run / "manifest.json"
        recorded = json.loads(manifest.read_text(encoding="utf-8"))["arm"]["config"]["retrieval"]
        assert config.sha256 == recorded["config_sha256"], run


def test_factsheet_first_keeps_bm25s_best_fact_sheet_next_even_when_the_rerank_would_drop_it(
    tmp_path: Path,
) -> None:
    def contrary(q: str, passages: Sequence[str]) -> list[float]:  # ranks every fact sheet last
        scores = fake_rerank(q, passages)
        return [
            -100.0 if p.startswith("Project fact sheet") else s for p, s in zip(passages, scores, strict=True)
        ]

    c = synthetic_corpus(tmp_path / "chunks")
    sheets = {p for p, u in enumerate(c.units) if u.kind == "factsheet"}
    query = "Which project is document wds-900001 a document of? Canal"  # a chunk first, a sheet later
    base = RetrievalConfig(
        bm25_top_k=13, dense_top_k=5, fused_top_k=6, rerank_n=3, **{**AS_BUILT, "lexical_first": 1}
    )
    vectors = fake_embed([c.indexed_text(i, headers=base.unit_headers) for i in range(len(c))])
    plain = search.Retriever(c, base, vectors, fake_embed, contrary).stages(query)
    lexical = plain["bm25"].positions
    best_sheet = next(p for p in lexical if p in sheets)
    assert lexical[0] not in sheets and best_sheet not in plain["reranked"].positions  # the case it is for
    tuned = search.Retriever(c, replace(base, factsheet_first=1), vectors, fake_embed, contrary).stages(query)
    kept = tuned["reranked"].positions
    assert kept[:2] == (lexical[0], best_sheet) and len(kept) == 3 == len(set(kept))
    # when BM25's best unit is a fact sheet, it is kept once, and the rerank fills the rest
    sheet_query = "Project fact sheet: identifier P900002, title Canal"
    once = search.Retriever(c, replace(base, factsheet_first=1), vectors, fake_embed, contrary).stages(
        sheet_query
    )
    assert once["bm25"].positions[0] in sheets
    assert once["reranked"].positions[0] == once["bm25"].positions[0]
    assert len(once["reranked"].positions) == 3 == len(set(once["reranked"].positions))


def test_factsheet_all_finds_the_best_fact_sheet_beyond_bm25s_top_k(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    sheets = [p for p, u in enumerate(c.units) if u.kind == "factsheet"]
    query = "Which project is document wds-900001 a document of? Canal"
    top = RetrievalConfig(bm25_top_k=1, dense_top_k=5, fused_top_k=6, rerank_n=3, factsheet_first=1)
    vectors = fake_embed([c.indexed_text(i, headers=top.unit_headers) for i in range(len(c))])

    def contrary(q: str, passages: Sequence[str]) -> list[float]:  # ranks every fact sheet last
        return [
            -100.0 if p.startswith("Project fact sheet") else s
            for p, s in zip(passages, fake_rerank(q, passages), strict=True)
        ]

    r = search.Retriever(c, top, vectors, fake_embed, contrary)
    scores = r.bm25.scores(query)
    best = max(sheets, key=lambda p: (scores[p], -p))
    assert scores[best] > 0 and r.stages(query)["bm25"].positions[0] not in sheets  # BM25's 1 is a chunk
    assert list(r.factsheet_positions) == sheets
    within = r.stages(query)["reranked"].positions  # no fact sheet among BM25's 1: nothing is kept first
    every = r.with_config(replace(top, factsheet_all=1)).stages(query)["reranked"].positions
    assert best not in within
    assert every[0] == best and len(every) == 3 == len(set(every))
    assert (
        r.with_config(replace(top, factsheet_all=1)).stages("zzzz qqqq")["reranked"].positions
    )  # none scores


def test_the_best_fact_sheet_of_all_ties_to_the_smaller_position_and_needs_a_score(tmp_path: Path) -> None:
    r, c = _retriever(tmp_path, RetrievalConfig(factsheet_first=1, factsheet_all=1))
    sheets = [p for p, u in enumerate(c.units) if u.kind == "factsheet"]
    assert len(sheets) >= 2
    scores = np.zeros(len(c), dtype=np.float64)
    assert r._best_factsheet(scores) is None  # no fact sheet scores: none is kept first
    scores[sheets[1]] = scores[sheets[0]] = 2.0
    chunk = next(p for p, u in enumerate(c.units) if u.kind != "factsheet")
    scores[chunk] = 5.0  # the best score, but not a fact sheet's: not taken
    assert r._best_factsheet(scores) == sheets[0]


def test_lexical_first_keeps_what_bm25_found_when_it_found_fewer_or_nothing(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    config = RetrievalConfig(
        bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3, **{**AS_BUILT, "lexical_first": 3}
    )
    vectors = fake_embed([c.indexed_text(i, headers=config.unit_headers) for i in range(len(c))])
    r = search.Retriever(c, config, vectors, fake_embed, fake_rerank)
    df = Counter(tok for text in r.texts for tok in set(bm25.tokens(text)))
    rare = next(tok for tok, n in sorted(df.items()) if n == 1)  # a word only one unit holds
    one = r.bm25.top(rare, 5)
    assert len(one) == 1  # BM25 found fewer units than lexical_first
    stages = r.stages(rare)
    kept = stages["reranked"].positions
    assert kept[: len(one)] == tuple(p for p, _ in one) and len(kept) == 3 == len(set(kept))
    none = r.stages("zzzz qqqq")  # no BM25 hit: the rerank keeps the dense units alone
    assert none["bm25"].positions == () and len(none["reranked"].positions) == 3


def test_a_run_file_holds_ids_scores_and_hashes_and_no_text(tmp_path: Path) -> None:
    r, c = _retriever(tmp_path)
    body = r.run("a-document-project|wds-900001", "Which project is document wds-900001 a document of?")
    assert body["format"] == "retrieval-run-1"
    assert body["config_sha256"] == r.config.sha256
    assert body["corpus_manifest_sha256"] == c.manifest_sha256
    assert list(body["stages"]) == list(search.STAGES)
    for name, entries in body["stages"].items():
        for e in entries:
            assert set(e) == ({"id", "score", "text_sha256"} if name == "reranked" else {"id", "score"})
            assert e["id"] in c.positions and round(e["score"], 6) == e["score"]
    sha = {u.id: u.text_sha256 for u in c.units}
    assert all(e["text_sha256"] == sha[e["id"]] for e in body["stages"]["reranked"])
    path = search.run_path(tmp_path / "runs", body["question_id"])
    assert path.name == "a-document-project%7Cwds-900001.json"
    search.write_run(path, body)
    text = path.read_text(encoding="utf-8")
    assert json.loads(text) == body
    for unit_text in c.texts:
        for line in unit_text.split("\n"):
            assert line.strip() == "" or line not in text  # no unit's text, not even a line of it
    assert "header" not in text


def test_retrieval_is_deterministic(tmp_path: Path) -> None:
    r, _ = _retriever(tmp_path)
    q = "solar battery storage near the substation"
    assert r.run("q1", q) == r.run("q1", q)


def test_the_retriever_refuses_vectors_of_another_corpus_and_a_reranker_that_drops_passages(
    tmp_path: Path,
) -> None:
    r, c = _retriever(tmp_path)
    with pytest.raises(RetrievalError, match="vectors for"):
        search.Retriever(c, r.config, r.vectors[:2], fake_embed, fake_rerank)
    broken = search.Retriever(c, r.config, r.vectors, fake_embed, lambda q, ps: [1.0])
    with pytest.raises(RetrievalError, match="reranker returned 1 scores"):
        broken.stages("grid substation")


def test_questions_are_read_by_id_and_refused_when_malformed(tmp_path: Path) -> None:
    good = tmp_path / "q.jsonl"
    good.write_text('{"id": "q1", "question": "grid?", "split": "dev"}\n\n{"id": "q2", "question": "dam?"}\n')
    assert search.read_questions(good) == [("q1", "grid?"), ("q2", "dam?")]
    for body, match in (
        ('{"id": "q1"}\n', "q.jsonl:1"),
        ("not json\n", "q.jsonl:1"),
        ('{"id": 1, "question": "x"}\n', "must be strings"),
        ('{"id": "q", "question": "x"}\n{"id": "q", "question": "y"}\n', "more than once"),
    ):
        good.write_text(body, encoding="utf-8")
        with pytest.raises(RetrievalError, match=match):
            search.read_questions(good)


def test_a_search_resumes_keeping_run_files_made_with_the_same_question_config_and_corpus(
    tmp_path: Path,
) -> None:
    r, _ = _retriever(tmp_path)
    asked = [("q1", "grid substation"), ("q2", "canal levee")]
    written, kept = search.search_all(r, asked, tmp_path / "runs")
    assert (len(written), kept) == (2, [])
    written, kept = search.search_all(r, asked, tmp_path / "runs")
    assert (written, len(kept)) == ([], 2)
    written, kept = search.search_all(r, [("q1", "grid substation, changed")], tmp_path / "runs")
    assert len(written) == 1


def test_the_commands_build_the_index_then_write_run_files_and_a_manifest(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    opts = commands.Options(
        index_dir=tmp_path / "index", manifest=tmp_path / "retrieval" / "index-manifest.json"
    )
    said: list[str] = []
    assert commands.index(opts, corpus=c, embed=fake_embed, say=said.append) == 0
    assert any(f"{len(c):,} units" in s for s in said)
    manifest = json.loads(opts.manifest.read_text(encoding="utf-8"))
    assert manifest["corpus_manifest_sha256"] == c.manifest_sha256
    questions = tmp_path / "q.jsonl"
    questions.write_text('{"id": "a|1", "question": "Which document is wds-900002?"}\n', encoding="utf-8")
    out = tmp_path / "runs"
    code = commands.search_questions(
        opts, questions, out, corpus=c, embed=fake_embed, rerank=fake_rerank, say=said.append
    )
    assert code == 0
    run = json.loads((out / "a%7C1.json").read_text(encoding="utf-8"))
    assert run["stages"]["reranked"]
    folder = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert folder["config_sha256"] == RetrievalConfig().sha256 == run["config_sha256"]
    assert folder["index_manifest_corpus_sha256"] == c.manifest_sha256 == folder["corpus_manifest_sha256"]
    assert folder["questions"] == 1 and folder["reranker"]["name"] == "Xenova/ms-marco-MiniLM-L-6-v2"
    assert np.allclose(dense.load(c, opts.index_dir)[0], fake_embed([c.indexed_text(0, headers=True)])[0])


def test_the_cli_has_retrieval_index_and_search_and_reports_a_missing_index_in_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parser = cli.build_parser()
    args = parser.parse_args(["retrieval", "index", "--index-dir", str(tmp_path), "--open-only"])
    assert (args.retrieval_command, args.open_only, args.download, args.batch_size) == (
        "index",
        True,
        False,
        64,
    )
    args = parser.parse_args(["retrieval", "search", "--questions", "q.jsonl", "--out", "runs"])
    assert (args.questions, args.out) == (Path("q.jsonl"), Path("runs"))
    with pytest.raises(SystemExit):
        parser.parse_args(["retrieval", "search", "--out", "runs"])  # --questions is required
    capsys.readouterr()
    questions = tmp_path / "q.jsonl"
    questions.write_text('{"id": "q1", "question": "grid?"}\n', encoding="utf-8")
    code = cli.main(
        ["retrieval", "search", "--questions", str(questions), "--out", str(tmp_path / "runs"), "--open-only",
         "--index-dir", str(tmp_path / "none")]
    )  # fmt: skip
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("error: no dense index") and err.count("\n") == 1


def test_a_config_file_sets_any_field_and_a_bad_one_is_refused_in_one_line(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    assert commands.Options().settings() == RetrievalConfig()
    path.write_text('{"rrf_k": 30, "rerank_n": 5}', encoding="utf-8")
    assert commands.Options(config=path).settings() == RetrievalConfig(rrf_k=30, rerank_n=5)
    for body in ('{"no_such_setting": 1}', '{"rerank_n": 0}', "not json"):
        path.write_text(body, encoding="utf-8")
        with pytest.raises(RetrievalError, match=r"config\.json: not a retrieval config"):
            commands.Options(config=path).settings()
    args = cli.build_parser().parse_args(["retrieval", "index", "--config", str(path)])
    assert args.config == path
