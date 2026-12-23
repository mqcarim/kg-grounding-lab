"""The dense index: built once into a gitignored folder, checkpointed by unit id, resumable; and the pinned
models (kglab.retrieval.dense, kglab.retrieval.models). The index is built here over synthetic text only."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

from kglab import paths
from kglab.retrieval import RetrievalError, dense, models
from kglab.retrieval.corpus import make_corpus
from tests._paths import REPO
from tests._retrieval_fake import SCOPE, fake_embed, synthetic_corpus


class StopBuildError(Exception):
    pass


def test_the_index_folder_is_gitignored_and_its_manifest_path_is_not() -> None:
    ignored = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "data/index/" in ignored
    assert dense.INDEX_DIR == paths.REPO / "data" / "index"
    assert dense.MANIFEST.parent.name == "retrieval" and "index" not in dense.MANIFEST.parent.parts[-2:-1]


def test_a_build_embeds_every_unit_once_and_load_returns_them_in_corpus_order(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    result = dense.build(c, fake_embed, tmp_path / "index", shard=4)
    assert (result.units, result.reused, result.embedded) == (len(c), 0, len(c))
    vectors = dense.load(c, tmp_path / "index")
    expected = fake_embed([c.indexed_text(i, headers=True) for i in range(len(c))])
    assert vectors.shape == (len(c), dense.DIM) and vectors.dtype == np.float32
    assert np.allclose(vectors, expected)
    again = dense.build(c, fake_embed, tmp_path / "index", shard=4)
    assert (again.reused, again.embedded, again.units_per_second) == (len(c), 0, None)


def test_an_interrupted_build_resumes_where_it_stopped(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    calls: list[int] = []

    def failing(texts: Sequence[str]) -> npt.NDArray[np.float32]:
        calls.append(len(texts))
        if len(calls) == 3:
            raise StopBuildError
        return fake_embed(texts)

    with pytest.raises(StopBuildError):
        dense.build(c, failing, tmp_path / "index", shard=3)
    held = dense.stored(dense.dense_dir(tmp_path / "index"))
    assert held.shards == 2 and len(held.keys) == 6  # two whole shards; nothing of the third
    seen: list[int] = []
    progress: list[tuple[int, int]] = []

    def counting(texts: Sequence[str]) -> npt.NDArray[np.float32]:
        seen.append(len(texts))
        return fake_embed(texts)

    result = dense.build(
        c, counting, tmp_path / "index", shard=3, progress=lambda d, t: progress.append((d, t))
    )
    assert (result.reused, result.embedded) == (6, len(c) - 6) and sum(seen) == len(c) - 6
    assert progress[-1] == (len(c) - 6, len(c) - 6)
    assert np.allclose(
        dense.load(c, tmp_path / "index"),
        fake_embed([c.indexed_text(i, headers=True) for i in range(len(c))]),
    )


def test_a_half_written_shard_is_not_counted(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    dense.build(c, fake_embed, tmp_path / "index", shard=100)
    folder = dense.dense_dir(tmp_path / "index")
    np.save(folder / "shard-00001.npy", np.zeros((2, dense.DIM), dtype=np.float32))  # a matrix with no list
    assert dense.stored(folder).shards == 1


def test_a_unit_whose_indexed_text_changed_is_embedded_again_and_the_newest_vector_wins(
    tmp_path: Path,
) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    dense.build(c, fake_embed, tmp_path / "index")
    result = dense.build(c, fake_embed, tmp_path / "index", headers=False)  # chunks lose their header
    changed = sum(1 for u in c.units if u.header)
    assert result.embedded == changed > 0
    plain = fake_embed(list(c.texts))
    assert np.allclose(dense.load(c, tmp_path / "index", headers=False), plain)


def test_load_refuses_a_missing_or_incomplete_index(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    with pytest.raises(RetrievalError, match="no dense index"):
        dense.load(c, tmp_path / "index")
    part = make_corpus(list(zip(c.units, c.texts, strict=True))[:3], SCOPE)
    dense.build(part, fake_embed, tmp_path / "index")
    with pytest.raises(RetrievalError, match=f"lacks {len(c) - 3} of {len(c)} units"):
        dense.load(c, tmp_path / "index")


def test_vectors_of_another_model_or_shape_are_refused(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    dense.build(c, fake_embed, tmp_path / "index")
    other = models.ModelPin("other", "org/other", "0" * 40, {}, "MIT", 1)
    with pytest.raises(RetrievalError, match="use another index folder"):
        dense.build(c, fake_embed, tmp_path / "index", model=other)
    with pytest.raises(RetrievalError, match="returned"):
        dense.build(c, lambda texts: fake_embed(texts, dim=8), tmp_path / "fresh")


def test_the_build_manifest_records_counts_model_corpus_and_time_and_sums_resumed_runs(
    tmp_path: Path,
) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    first = dense.build(
        make_corpus(list(zip(c.units, c.texts, strict=True))[:4], SCOPE), fake_embed, tmp_path / "i"
    )
    body = dense.manifest(c, first, headers=True, batch_size=64)
    path = tmp_path / "retrieval" / "index-manifest.json"
    dense.write_manifest(body, path)
    second = dense.build(c, fake_embed, tmp_path / "i")
    body = dense.manifest(c, second, headers=True, batch_size=64, previous=dense.read_manifest(path))
    assert body["corpus_manifest_sha256"] == c.manifest_sha256
    assert body["units"] == c.counts()
    assert body["embedding_model"] == models.EMBEDDING.as_dict()
    files = {name: sha for sha, name in body["embedding_model"]["files"]}
    assert files["model_optimized.onnx"].startswith("51f1bd0a")
    assert [r["embedded"] for r in body["runs"]] == [4, len(c) - 4]
    assert body["total"]["embedded"] == len(c)
    assert set(body["runtime"]) == {"python", "platform", "cpus", "fastembed", "onnxruntime", "numpy"}
    text = json.dumps(body)
    assert not any(t in text for t in c.texts)  # no unit text
    other = dense.manifest(c, second, headers=False, batch_size=64, previous=body)
    assert len(other["runs"]) == 1  # another index (no headers): the earlier runs are not its runs
    assert dense.read_manifest(tmp_path / "none.json") is None


def test_the_index_identity_is_what_was_built_not_when_or_where(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path / "chunks")
    result = dense.build(c, fake_embed, tmp_path / "i")
    vectors = dense.load(c, tmp_path / "i")
    sha = dense.vectors_sha256(vectors)
    assert sha == dense.vectors_sha256(vectors.copy()) != dense.vectors_sha256(vectors * 2)
    body = dense.manifest(c, result, headers=True, batch_size=64, vectors=sha)
    assert body["vectors_sha256"] == sha
    again = {**body, "runs": [], "total": {}, "runtime": {"cpus": 1}}  # another day, another machine
    assert dense.identity_sha256(again) == dense.identity_sha256(body)
    assert dense.identity_sha256({**body, "vectors_sha256": "0" * 64}) != dense.identity_sha256(body)
    assert dense.identity_sha256({**body, "unit_headers": False}) != dense.identity_sha256(body)


def test_a_model_folder_is_used_only_with_every_pinned_file_and_hash(tmp_path: Path) -> None:
    pin = models.ModelPin("m", "org/m", "a" * 40, {"config.json": "0" * 64}, "MIT", 2)
    with pytest.raises(RetrievalError, match="--download"):
        models.model_folder(pin, tmp_path)
    folder = pin.snapshot(tmp_path)
    folder.mkdir(parents=True)
    with pytest.raises(RetrievalError, match=r"config\.json: no file"):
        models.model_folder(pin, tmp_path)
    (folder / "config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(RetrievalError, match=r"config\.json: sha256 44136fa3"):
        models.model_folder(pin, tmp_path)


def test_the_pins_name_small_widely_used_models_under_the_size_limit() -> None:
    assert models.EMBEDDING.name == "BAAI/bge-small-en-v1.5"
    assert models.RERANKER.name == "Xenova/ms-marco-MiniLM-L-6-v2"
    for pin in (models.EMBEDDING, models.RERANKER):
        assert len(pin.revision) == 40
        assert all(len(h) == 64 for h in pin.files.values())
    assert models.EMBEDDING.size_bytes + models.RERANKER.size_bytes < 2 * 10**9
    assert models.RERANKER.size_bytes < 500 * 10**6


_CACHE = paths.model_cache()
_HAVE_MODELS = all(pin.snapshot(_CACHE).is_dir() for pin in (models.EMBEDDING, models.RERANKER))


@pytest.mark.skipif(not _HAVE_MODELS, reason="the pinned models are not in the local model cache")
def test_the_real_models_from_the_local_cache_embed_and_rerank_synthetic_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")  # no network: the cached, checked files only
    for pin in (models.EMBEDDING, models.RERANKER):
        folder = models.model_folder(pin, _CACHE)
        assert sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) == pin.size_bytes
    embed = models.embedder(_CACHE, batch_size=8)
    c = synthetic_corpus(tmp_path / "chunks")
    result = dense.build(c, embed, tmp_path / "index")
    vectors = dense.load(c, tmp_path / "index")
    assert result.embedded == len(c) and vectors.shape == (len(c), 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)
    assert embed([]).shape == (0, 384)
    rerank = models.reranker(_CACHE)
    scores = rerank("solar battery storage", ["solar battery storage inverter", "culvert drainage levee"])
    assert len(scores) == 2 and scores[0] > scores[1]
    assert os.environ["HF_HUB_OFFLINE"] == "1"
