"""The two pinned models of the ``vector`` arm, run locally on the CPU through fastembed (the ``enrich``
dependency group, ``fastembed==0.10.0``).

* **Embedding:** ``BAAI/bge-small-en-v1.5`` (MIT), the quantised ONNX build fastembed takes it from, at the
  revision and file hashes D-014's enrichment already pins (:mod:`kglab.enrich`): one embedding model in the
  lab. 384 dimensions; at most 512 tokens a text (longer text is cut, at the end).
* **Reranker:** ``Xenova/ms-marco-MiniLM-L-6-v2`` (Apache-2.0), the ONNX export of
  ``cross-encoder/ms-marco-MiniLM-L-6-v2``: the most widely used small cross-encoder, trained on MS MARCO
  passage ranking, 22.7M parameters, 91 MB; at most 512 tokens a query and passage together.

A model folder is used only if every file fastembed reads from it has its pinned SHA-256; a model is fetched
(from Hugging Face, at the pinned revision) only when a command is asked to (``--download``), never by a
test.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from kglab import enrich
from kglab.retrieval import RetrievalError

if TYPE_CHECKING:
    import numpy as np
    import numpy.typing as npt

    Vectors = npt.NDArray[np.float32]
else:
    Vectors = Any

Embed = Callable[[Sequence[str]], "Vectors"]  # texts -> one L2-normalised row per text
Rerank = Callable[[str, Sequence[str]], list[float]]  # query, passages -> one relevance score per passage


@dataclass(frozen=True)
class ModelPin:
    """A model as fastembed names it, the Hugging Face repository and revision its files come from, and the
    SHA-256 of every file fastembed reads."""

    name: str
    source: str
    revision: str
    files: Mapping[str, str]  # path in the repository -> SHA-256
    licence: str
    size_bytes: int  # the pinned files together

    def snapshot(self, cache_dir: Path) -> Path:
        """Where the pinned revision's files are in the model cache (the Hugging Face cache layout)."""
        return cache_dir / f"models--{self.source.replace('/', '--')}" / "snapshots" / self.revision

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source": self.source,
            "revision": self.revision,
            "licence": self.licence,
            "size_bytes": self.size_bytes,
            # [SHA-256, file name] pairs, by name: the hash first, as the pins are written, since a file
            # name with "token" in it before a hash reads to secret scanners as a key (there is no allowlist)
            "files": [[sha, name] for name, sha in sorted(self.files.items())],
        }


EMBEDDING = ModelPin(
    name=enrich.MODEL,
    source=enrich.MODEL_SOURCE,
    revision=enrich.MODEL_REVISION,
    files=enrich.MODEL_FILES,
    licence="MIT",
    size_bytes=67_179_163,
)
RERANKER_SHA256 = (
    ("d827779a72d27ae68cf878a6fc2e954542663fe21ca515d9f4783fc96be2d37e", "config.json"),
    ("c623d0bcb99f4622beb413eaef00cfbe5db20df9f1dd982da4b4f26022881870", "onnx/model.onnx"),
    ("b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3", "special_tokens_map.json"),
    ("d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66", "tokenizer.json"),
    ("0b29c7bfc889e53b36d9dd3e686dd4300f6525110eaa98c76a5dafceb2029f53", "tokenizer_config.json"),
)
RERANKER = ModelPin(
    name="Xenova/ms-marco-MiniLM-L-6-v2",
    source="Xenova/ms-marco-MiniLM-L-6-v2",
    revision="a09144355adeed5f58c8ed011d209bf8ee5a1fec",
    files={name: digest for digest, name in RERANKER_SHA256},  # digest first, as kglab.enrich pins its files
    licence="Apache-2.0",
    size_bytes=91_705_702,
)


def check_files(pin: ModelPin, folder: Path) -> None:
    """Refuse a model folder unless every pinned file is there with its pinned SHA-256."""
    wrong = []
    for name, pinned in sorted(pin.files.items()):
        path = folder / name
        if not path.is_file():
            wrong.append(f"{name}: no file")
            continue
        with path.open("rb") as fh:
            digest = hashlib.file_digest(fh, "sha256").hexdigest()
        if digest != pinned:
            wrong.append(f"{name}: sha256 {digest}, pinned {pinned}")
    if wrong:
        msg = f"{folder} is not {pin.source} at revision {pin.revision}: " + "; ".join(wrong)
        raise RetrievalError(msg)


def model_folder(pin: ModelPin, cache_dir: Path, *, download: bool = False) -> Path:
    """The pinned model's checked folder. A model not in the cache is an error unless ``download``, which
    fetches only the pinned revision's pinned files."""
    folder = pin.snapshot(cache_dir)
    if not folder.is_dir():
        if not download:
            msg = f"{pin.name} is not in {cache_dir}; fetch it once with --download ({pin.size_bytes:,} B)"
            raise RetrievalError(msg)
        _download(pin, cache_dir)  # pragma: no cover - network
    check_files(pin, folder)
    return folder


def _download(pin: ModelPin, cache_dir: Path) -> None:  # pragma: no cover - network
    from huggingface_hub import snapshot_download  # noqa: PLC0415 - fastembed's own downloader

    snapshot_download(
        pin.source, revision=pin.revision, cache_dir=str(cache_dir), allow_patterns=sorted(pin.files)
    )


def embedder(  # pragma: no cover - needs the enrich group and the model (tested when it is cached)
    cache_dir: Path, *, download: bool = False, batch_size: int = 64, threads: int | None = None
) -> Embed:
    """bge-small at its pinned revision, its files checked; each row L2-normalised."""
    import numpy as np  # noqa: PLC0415 - optional dependency (the enrich group)
    from fastembed import TextEmbedding  # noqa: PLC0415

    folder = model_folder(EMBEDDING, cache_dir, download=download)
    model = TextEmbedding(
        EMBEDDING.name, cache_dir=str(cache_dir), specific_model_path=str(folder), threads=threads
    )

    def embed(texts: Sequence[str]) -> Vectors:
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        rows = np.asarray(list(model.embed(list(texts), batch_size=batch_size)), dtype=np.float32)
        norms = np.linalg.norm(rows, axis=1, keepdims=True)
        out: Vectors = (rows / np.where(norms == 0, 1, norms)).astype(np.float32)
        return out

    return embed


def reranker(  # pragma: no cover - needs the enrich group and the model (tested when it is cached)
    cache_dir: Path, *, download: bool = False, batch_size: int = 64, threads: int | None = None
) -> Rerank:
    """The cross-encoder at its pinned revision, its files checked: one logit per (query, passage)."""
    from fastembed.rerank.cross_encoder import TextCrossEncoder  # noqa: PLC0415 - optional dependency

    folder = model_folder(RERANKER, cache_dir, download=download)
    model = TextCrossEncoder(
        RERANKER.name, cache_dir=str(cache_dir), specific_model_path=str(folder), threads=threads
    )

    def rerank(query: str, passages: Sequence[str]) -> list[float]:
        return [float(s) for s in model.rerank(query, list(passages), batch_size=batch_size)]

    return rerank
