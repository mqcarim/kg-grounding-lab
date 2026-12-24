"""The declared grid of retrieval settings (``kglab retrieval grid``), on synthetic data and fake models."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from kglab.eval import guard
from kglab.retrieval import RetrievalError, commands, dense, grid, search
from kglab.retrieval.config import AS_BUILT, RetrievalConfig
from tests._paths import REPO
from tests._retrieval_fake import fake_embed, fake_rerank, synthetic_corpus

ROWS = [
    {
        "id": "a-x|1",
        "category": "a",
        "question": "Which project is document wds-900001 a document of?",
        "gold": {"datatype": "id", "values": ["wb-P900002"], "labels": {"wb-P900002": ["Canal", "P900002"]}},
        "slots": {"document": "wds-900001"},
    },
    {
        "id": "b-x|1",
        "category": "b",
        "question": "What is the title of project P900001?",
        "gold": {"datatype": "text", "values": ["Grid"], "labels": {}},
        "slots": {"project": "wb-P900001"},
    },
    {
        "id": "c-x|1",
        "category": "c",
        "question": "How many projects are there?",
        "gold": {"datatype": "integer", "values": ["2"]},
        "slots": {},
    },
    {"id": "e-x|1", "category": "e", "question": "Skipped", "gold": {}, "slots": {}},
]


def _questions(tmp_path: Path) -> Path:
    path = tmp_path / "dev.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in ROWS), encoding="utf-8")
    return path


def test_the_grid_starts_at_the_as_built_settings_and_every_entry_is_a_valid_config() -> None:
    first = {"lexical_first": 0, "factsheet_first": 0, "factsheet_all": 0, "bm25_b": 0.75, "rerank_n": 10}
    assert grid.GRID[0] == first
    # factsheet_all only with factsheet_first: 3 of its 4 pairings
    assert len(grid.GRID) == 2 * 3 * 4 * 2 == len({json.dumps(dict(g), sort_keys=True) for g in grid.GRID})
    shas = {RetrievalConfig(**g).sha256 for g in grid.GRID}
    assert len(shas) == len(grid.GRID)
    assert RetrievalConfig(**grid.GRID[0]).sha256 == RetrievalConfig(**AS_BUILT).sha256  # as built


def test_the_first_grids_settings_are_the_second_grids_without_factsheet_all() -> None:
    body = json.loads(
        (REPO / "data" / "runs" / "dev-grid-retrieval-01" / "grid.json").read_text(encoding="utf-8")
    )
    recorded = [(row["settings"], row["config_sha256"]) for row in body["rows"]]
    without = [
        {k: v for k, v in g.items() if k != "factsheet_all"} for g in grid.GRID if not g["factsheet_all"]
    ]
    assert [s for s, _ in recorded] == without
    assert [sha for _, sha in recorded] == [RetrievalConfig(**s).sha256 for s in without]


def test_questions_carry_their_gold_strings_and_anchor_and_counts_are_not_measured(tmp_path: Path) -> None:
    asked = grid.read_questions(_questions(tmp_path), {"wds-900001": "wb-P900002"})
    assert [q.id for q in asked] == ["a-x|1", "b-x|1", "c-x|1"]  # (a) to (d) only
    a, b, c = asked
    assert a.gold == ("wb-p900002", "canal", "p900002") and a.anchor == "factsheet:wb-P900002"
    assert b.gold == ("grid",) and b.anchor == "factsheet:wb-P900001"
    assert c.gold == () and c.anchor is None  # an integer count is not measured
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"id": "x"}\n', encoding="utf-8")
    with pytest.raises(RetrievalError, match=r"bad\.jsonl:1"):
        grid.read_questions(bad, {})
    test = tmp_path / "test.jsonl"
    test.write_text(json.dumps({**ROWS[0], "split": "test"}) + "\n", encoding="utf-8")
    with pytest.raises(RetrievalError, match="dev questions only"):
        grid.read_questions(test, {})


def test_the_memo_scores_each_pair_once() -> None:
    calls: list[int] = []

    def counted(query: str, passages: Sequence[str]) -> list[float]:
        calls.append(len(passages))
        return [float(len(p)) for p in passages]

    memo = grid.memo_rerank(counted)
    assert memo("q", ["aa", "b"]) == [2.0, 1.0]
    assert memo("q", ["b", "ccc", "aa", "ccc"]) == [1.0, 3.0, 2.0, 3.0]
    assert calls == [2, 1]


def test_the_rule_chooses_the_most_gold_then_anchors_then_the_first() -> None:
    rows = [
        {"gold_shown": 3, "anchor_shown": 1},
        {"gold_shown": 4, "anchor_shown": 0},
        {"gold_shown": 4, "anchor_shown": 2},
        {"gold_shown": 4, "anchor_shown": 2},
    ]
    assert grid.choose(rows) == 2
    with pytest.raises(RetrievalError, match="empty grid"):
        grid.choose([])


def test_the_command_measures_every_config_and_records_no_unit_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    opts = commands.Options(
        index_dir=tmp_path / "index", manifest=tmp_path / "retrieval" / "index-manifest.json"
    )
    assert commands.index(opts, corpus=c, embed=fake_embed, say=lambda _: None) == 0
    small = [g for g in grid.GRID if g["rerank_n"] == 10][:4]
    said: list[str] = []
    asked = grid.read_questions(_questions(tmp_path), {"wds-900001": "wb-P900002"})
    vectors = dense.load(c, opts.index_dir)
    base = RetrievalConfig(bm25_top_k=10, dense_top_k=10, fused_top_k=10)
    retriever = search.Retriever(c, base, vectors, fake_embed, grid.memo_rerank(fake_rerank))
    body = grid.run(retriever, asked, commands._shown, grid=small, say=said.append)
    assert len(body["rows"]) == 4 == len(said)
    assert body["rows"][0]["settings"] == grid.GRID[0]
    for row in body["rows"]:
        assert row["gold_measured"] == 2 and row["anchors"] == 2
        assert 0 <= row["gold_shown"] <= 2 and 0 <= row["anchor_shown"] <= 2
    assert body["chosen_settings"] == body["rows"][body["chosen"]]["settings"]
    text = json.dumps(body)
    assert not any(t in text for t in c.texts if len(t) > 40)  # no unit text
    # the whole command writes grid.json with the corpus, the index and the code it ran on
    out = tmp_path / "grid"
    order: list[str] = []
    run, dirty = grid.run, guard.git_dirty

    def read_tree(repo: Path) -> bool | None:
        order.append("git")
        return dirty(repo)

    def measured(*args: Any, **kwargs: Any) -> dict[str, Any]:
        order.append("grid")
        return run(*args, **kwargs)

    monkeypatch.setattr(guard, "git_dirty", read_tree)
    monkeypatch.setattr(grid, "run", measured)
    code = commands.grid_questions(
        opts, _questions(tmp_path), out, corpus=c, embed=fake_embed, rerank=fake_rerank, say=said.append
    )
    assert code == 0
    written = json.loads((out / "grid.json").read_text(encoding="utf-8"))
    assert written["format"] == grid.FORMAT and len(written["rows"]) == len(grid.GRID)
    assert written["corpus_manifest_sha256"] == c.manifest_sha256
    assert written["dense_index_sha256"] is not None and set(written["git"]) == {"commit", "dirty"}
    assert order == ["git", "grid"]  # the tree is read before the grid runs, not after


def test_another_config_may_not_change_the_models_or_the_query_prefix(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    base = RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3)
    vectors = fake_embed([c.indexed_text(i, headers=True) for i in range(len(c))])
    r = search.Retriever(c, base, vectors, fake_embed, fake_rerank)
    same_bm25 = r.with_config(RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=4))
    assert same_bm25.bm25 is r.bm25 and same_bm25.config.rerank_n == 4 and r.config.rerank_n == 3
    other_b = r.with_config(
        RetrievalConfig(bm25_top_k=5, dense_top_k=5, fused_top_k=6, rerank_n=3, bm25_b=0.3)
    )
    assert other_b.bm25 is not r.bm25
    query = "Which document is wds-900002?"
    fresh = search.Retriever(c, other_b.config, vectors, fake_embed, fake_rerank)
    assert other_b.stages(query) == fresh.stages(query)  # the same as a retriever built for it
    with pytest.raises(RetrievalError, match="not the models or the query prefix"):
        r.with_config(RetrievalConfig(query_prefix=""))
