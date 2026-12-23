"""The dense index: one bge-small vector per unit, computed once, kept on this machine only.

Embeddings of local-use text are partly invertible, so they are never committed (D-001 item 3): the index
lives in a gitignored folder (``data/index`` by default). It is written in shards of :data:`SHARD` units, each
a ``.npy`` matrix and a ``.jsonl`` list of the units it holds (id and SHA-256 of the indexed text). A shard is
written whole and moved into place, its list last, so an interrupted build leaves only whole shards and the
next one resumes: a unit whose id is in a shard with the same indexed-text SHA-256 is not embedded again. A
unit whose text or header changed is embedded again, and the newest shard wins.

What is committed is the build manifest (:func:`manifest`): the counts, the model pin, the corpus manifest
SHA, the SHA-256 of the vectors in corpus order, the timings and the runtime, no text and no vector. Its
identity (:func:`identity_sha256`) leaves out the timings and the runtime, so the same index built again, on
another day or machine, has the same identity when its vectors are the same.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from kglab import paths
from kglab.retrieval import RetrievalError, models
from kglab.retrieval.corpus import HEADER_VERSION, Corpus, sha256

if TYPE_CHECKING:
    import numpy.typing as npt

    Vectors = npt.NDArray[np.float32]
else:
    Vectors = Any

INDEX_DIR = paths.REPO / "data" / "index"  # gitignored
MANIFEST = paths.REPO / "data" / "retrieval" / "index-manifest.json"  # committed
FORMAT = "dense-index-1"
NOT_IDENTITY = ("runs", "total", "runtime")  # when and where a build ran, not what it built
SHARD = 512
DIM = 384


def dense_dir(index_dir: Path) -> Path:
    return index_dir / "dense"


@dataclass(frozen=True)
class Stored:
    """Which units the index holds, by id: the SHA-256 of the text each was embedded from, and where."""

    keys: Mapping[str, tuple[str, int, int]]  # unit id -> (indexed-text SHA-256, shard number, row)
    shards: int


def _state(folder: Path, model: models.ModelPin) -> None:
    """The model the folder's vectors were made by: written once, then every build and load checks it."""
    path = folder / "state.json"
    want = {"format": FORMAT, "model": model.name, "revision": model.revision, "dim": DIM}
    if path.is_file():
        have = json.loads(path.read_text(encoding="utf-8"))
        if have != want:
            msg = f"{folder} holds vectors of {have}, not {want}: use another index folder"
            raise RetrievalError(msg)
        return
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(want, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def stored(folder: Path) -> Stored:
    """The units of the whole shards in the folder, numbered from 0 (a shard with no list is not whole)."""
    keys: dict[str, tuple[str, int, int]] = {}
    n = 0
    while (folder / f"shard-{n:05d}.jsonl").is_file():
        with (folder / f"shard-{n:05d}.jsonl").open(encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        for row, entry in enumerate(rows):
            keys[str(entry["id"])] = (str(entry["sha256"]), n, row)
        n += 1
    return Stored(keys, n)


def _write_shard(folder: Path, n: int, ids: Sequence[str], shas: Sequence[str], vectors: Vectors) -> None:
    matrix, listing = folder / f"shard-{n:05d}.npy", folder / f"shard-{n:05d}.jsonl"
    tmp = folder / f"shard-{n:05d}.part.npy"
    with tmp.open("wb") as fh:
        np.save(fh, np.asarray(vectors, dtype=np.float32))
    tmp.replace(matrix)
    tmp_list = listing.with_name(listing.name + ".part")
    with tmp_list.open("w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(
            json.dumps({"id": i, "sha256": s}, sort_keys=True) + "\n" for i, s in zip(ids, shas, strict=True)
        )
    tmp_list.replace(listing)  # the list last: a shard without one is not counted


@dataclass(frozen=True)
class BuildResult:
    units: int
    reused: int
    embedded: int
    seconds: float

    @property
    def units_per_second(self) -> float | None:
        return round(self.embedded / self.seconds, 2) if self.embedded and self.seconds > 0 else None


def build(  # noqa: PLR0913 - the optional parts are keyword-only
    corpus: Corpus,
    embed: models.Embed,
    index_dir: Path = INDEX_DIR,
    *,
    headers: bool = True,
    model: models.ModelPin = models.EMBEDDING,
    shard: int = SHARD,
    progress: Callable[[int, int], None] | None = None,
) -> BuildResult:
    """Embed each unit the index does not hold with its current indexed text, a shard at a time; resumable."""
    folder = dense_dir(index_dir)
    _state(folder, model)
    have = stored(folder)
    todo = []
    for i, u in enumerate(corpus.units):
        text = corpus.indexed_text(i, headers=headers)
        digest = sha256(text)
        if have.keys.get(u.id, ("",))[0] != digest:
            todo.append((u.id, digest, text))
    start = time.perf_counter()
    n = have.shards
    for lo in range(0, len(todo), shard):
        part = todo[lo : lo + shard]
        vectors = embed([t for _, _, t in part])
        if vectors.shape != (len(part), DIM):
            msg = f"the embedding model returned {vectors.shape}, not {(len(part), DIM)}"
            raise RetrievalError(msg)
        _write_shard(folder, n, [i for i, _, _ in part], [d for _, d, _ in part], vectors)
        n += 1
        if progress is not None:
            progress(lo + len(part), len(todo))
    seconds = round(time.perf_counter() - start, 3)
    return BuildResult(len(corpus), len(corpus) - len(todo), len(todo), seconds)


def load(
    corpus: Corpus,
    index_dir: Path = INDEX_DIR,
    *,
    headers: bool = True,
    model: models.ModelPin = models.EMBEDDING,
) -> Vectors:
    """The corpus's vectors in corpus order. Refuses an index that lacks a unit or holds it for other text."""
    folder = dense_dir(index_dir)
    if not (folder / "state.json").is_file():
        msg = f"no dense index in {folder}; run `kglab retrieval index` first"
        raise RetrievalError(msg)
    _state(folder, model)
    have = stored(folder)
    missing = 0
    where: list[tuple[int, int]] = []
    for i, u in enumerate(corpus.units):
        got = have.keys.get(u.id)
        if got is None or got[0] != sha256(corpus.indexed_text(i, headers=headers)):
            missing += 1
            where.append((-1, -1))
        else:
            where.append((got[1], got[2]))
    if missing:
        msg = (
            f"the dense index lacks {missing} of {len(corpus)} units; finish it with `kglab retrieval index`"
        )
        raise RetrievalError(msg)
    out = np.zeros((len(corpus), DIM), dtype=np.float32)
    by_shard: dict[int, list[tuple[int, int]]] = {}
    for i, (s, row) in enumerate(where):
        by_shard.setdefault(s, []).append((i, row))
    for s, pairs in sorted(by_shard.items()):
        matrix = np.load(folder / f"shard-{s:05d}.npy")
        rows = np.array([r for _, r in pairs], dtype=np.int64)
        out[np.array([i for i, _ in pairs], dtype=np.int64)] = matrix[rows]
    return out


def vectors_sha256(vectors: Vectors) -> str:
    """The SHA-256 of the vectors in corpus order, as little-endian float32 bytes."""
    return hashlib.sha256(np.ascontiguousarray(vectors, dtype="<f4").tobytes()).hexdigest()


def identity_sha256(body: Mapping[str, Any]) -> str:
    """The SHA-256 of a build manifest without :data:`NOT_IDENTITY`: what was built, not when or where."""
    kept = {k: v for k, v in body.items() if k not in NOT_IDENTITY}
    return hashlib.sha256(json.dumps(kept, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:  # pragma: no cover - the enrich group is installed with numpy
        return None


def manifest(  # noqa: PLR0913 - keyword-only record fields
    corpus: Corpus,
    result: BuildResult,
    *,
    headers: bool,
    batch_size: int,
    model: models.ModelPin = models.EMBEDDING,
    previous: Mapping[str, Any] | None = None,
    vectors: str | None = None,
) -> dict[str, Any]:
    """The committed record of a build: what was indexed, with what, how long it took, and on what. A resumed
    build of the same corpus with the same model keeps the earlier runs (``previous``, the last manifest), so
    the totals are of the whole build."""
    run: dict[str, Any] = {
        "embedded": result.embedded,
        "reused": result.reused,
        "seconds": result.seconds,
        "units_per_second": result.units_per_second,
        "batch_size": batch_size,
        "finished_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
    }
    same = (
        previous is not None
        and previous.get("corpus_manifest_sha256") == corpus.manifest_sha256
        and previous.get("embedding_model") == model.as_dict()
        and previous.get("unit_headers") == headers
    )
    runs = [*(previous or {}).get("runs", []), run] if same else [run]
    embedded = sum(int(r["embedded"]) for r in runs)
    seconds = round(sum(float(r["seconds"]) for r in runs), 3)
    return {
        "format": FORMAT,
        "corpus_manifest_sha256": corpus.manifest_sha256,
        "scope_sha256": corpus.scope_sha256,
        "units": corpus.counts(),
        "unit_headers": headers,
        "header_version": HEADER_VERSION,
        "embedding_model": model.as_dict(),
        "dim": DIM,
        "max_tokens": 512,
        "shard_size": SHARD,
        "vectors_sha256": vectors,
        "runs": runs,
        "total": {
            "embedded": embedded,
            "seconds": seconds,
            "units_per_second": round(embedded / seconds, 2) if embedded and seconds > 0 else None,
        },
        "runtime": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "cpus": os.cpu_count(),
            "fastembed": _version("fastembed"),
            "onnxruntime": _version("onnxruntime"),
            "numpy": _version("numpy"),
        },
    }


def read_manifest(path: Path = MANIFEST) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return body


def write_manifest(body: Mapping[str, Any], path: Path = MANIFEST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)
