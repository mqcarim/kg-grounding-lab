"""Synthetic documents, a synthetic corpus and stand-in models for the retrieval tests.

Every text here is made up from a fixed word list: no test reads, quotes or copies a World Bank document
(DATA_SOURCES.md section 2a). The stand-in embedder hashes tokens to vectors, so texts that share words are
close; the stand-in reranker counts the query's tokens in a passage.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import numpy.typing as npt

from kglab import chunks, documents
from kglab.documents import DocumentRecord, OpenText
from kglab.retrieval import corpus as corpus_mod
from kglab.retrieval import factsheet
from kglab.retrieval.bm25 import tokens

WORDS = (
    "grid",
    "feeder",
    "substation",
    "tariff",
    "meter",
    "pump",
    "reservoir",
    "canal",
    "pipeline",
    "borehole",
    "culvert",
    "bridge",
    "highway",
    "rail",
    "depot",
    "terminal",
    "ferry",
    "turbine",
    "inverter",
    "battery",
    "storage",
    "solar",
    "wind",
    "hydro",
    "dam",
    "spillway",
    "levee",
    "irrigation",
    "drainage",
    "sewer",
    "latrine",
    "chlorine",
    "valve",
    "booster",
    "corridor",
    "junction",
    "toll",
    "axle",
    "pavement",
)
DOC_TYPES = {"pad": "Project Appraisal Document", "pid": "Project Information Document"}
SCOPE = "0" * 64


def synthetic_text(seed: int, paragraphs: int = 6, words: int = 60) -> str:
    """Paragraphs of made-up sentences, each sentence ending with a full stop."""
    rng = random.Random(seed)
    out = []
    for _ in range(paragraphs):
        sentences = []
        for _ in range(max(1, words // 10)):
            sentences.append(" ".join(rng.choice(WORDS) for _ in range(10)).capitalize() + ".")
        out.append(" ".join(sentences))
    return "\n\n".join(out)


def local_document(seed: int, folder: Path, project: str = "P900001") -> tuple[DocumentRecord, bytes]:
    """A synthetic local-use document: its bytes, its chunk list written to ``folder``, and its index row."""
    raw = synthetic_text(seed).encode("utf-8")
    listed = chunks.chunk(raw)
    doc = f"wds-{900000 + seed}"
    documents.write_chunks({doc: listed}, folder)
    record = DocumentRecord(
        id=doc,
        project=project,
        doc_type="pad" if seed % 2 else "pid",
        title="Synthetic document",
        date="2020-01-01",
        url=f"https://example.org/{doc}",
        text_url=f"https://example.org/{doc}.txt",
        source_file=f"worldbank/documents/{project}.json",
        text_key=f"worldbank/documents/text/{doc}.txt",
        sha256=chunks.doc_id(raw),
        bytes=len(raw),
        chunks=len(listed),
        chunks_sha256=documents.chunk_digest(listed),
    )
    return record, raw


def open_text(n: int, project: str = "P900001") -> OpenText:
    return OpenText(
        id=f"wb-{project}-abstract" if n == 0 else f"wb-{project}-pdo",
        project_source="worldbank",
        project=project,
        doc_type="abstract" if n == 0 else "pdo",
        section="project_abstract" if n == 0 else "pdo",
        source_file="worldbank/projects/synthetic.json",
        text=synthetic_text(100 + n, paragraphs=1, words=30),
    )


def synthetic_corpus(folder: Path, documents_count: int = 3) -> corpus_mod.Corpus:
    """Local documents, two open texts and two fact sheets, all made up."""
    rows, raws = [], {}
    for seed in range(1, documents_count + 1):
        record, raw = local_document(seed, folder, project=f"P90000{seed % 2 + 1}")
        rows.append(record)
        raws[record.id] = raw
    sheets = [
        factsheet.FactSheet("wb-P900001", "Project fact sheet: wb-P900001\nIdentifier: P900001\nTitle: Grid"),
        factsheet.FactSheet(
            "wb-P900002", "Project fact sheet: wb-P900002\nIdentifier: P900002\nTitle: Canal"
        ),
    ]
    items = [
        *corpus_mod.local_units(rows, lambda r: raws[r.id], folder, DOC_TYPES),
        *corpus_mod.open_units([open_text(0), open_text(1)], {"abstract": "Project abstract", "pdo": "PDO"}),
        *corpus_mod.factsheet_units(sheets),
    ]
    return corpus_mod.make_corpus(items, SCOPE)


def _token_vector(token: str, dim: int) -> npt.NDArray[np.float32]:
    seed = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")
    return np.random.default_rng(seed).standard_normal(dim).astype(np.float32)


def fake_embed(texts: Sequence[str], dim: int = 384) -> npt.NDArray[np.float32]:
    """A bag of hashed token vectors, L2-normalised: texts sharing words are close."""
    out = np.zeros((len(texts), dim), dtype=np.float32)
    for i, text in enumerate(texts):
        for t in tokens(text):
            out[i] += _token_vector(t, dim)
        norm = float(np.linalg.norm(out[i]))
        if norm:
            out[i] /= norm
    return out


def fake_rerank(query: str, passages: Sequence[str]) -> list[float]:
    wanted = set(tokens(query))
    return [float(sum(1 for t in tokens(p) if t in wanted)) for p in passages]
