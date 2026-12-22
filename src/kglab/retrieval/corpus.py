"""The retrievable units of the ``vector`` arm, each with a stable id and a text SHA-256.

Three kinds, sorted together by id:

* ``local`` - a chunk of a World Bank project document (D-015), id ``chunk:<document id>:<chunk id>``. Its
  text is read on this machine only: the document's bytes from the raw cache, checked against the index's
  SHA-256; the chunk list from ``data/interim/chunks``, checked against the index's digest; each chunk's text
  checked against its own SHA-256. Any mismatch stops the run and names the document, never its words.
* ``open`` - a chunk of the open text slice (D-001 item 7: abstracts, development objectives, IATI
  descriptions), the same id form, cut by the same chunker.
* ``factsheet`` - one per project, id ``factsheet:<project local id>`` (:mod:`kglab.retrieval.factsheet`).

The chunk id is D-015's ``sha256(doc_id|norm|chunker|start|end)[:16]``; the document id is in the unit id
because two documents can hold the same bytes (240 open texts repeat another word for word), as in the graph's
chunk IRIs.

A chunk is indexed with a one-line **header** (``hdr-1``) naming its document's type and id and its projects'
identifiers: open metadata from the committed index and tables, never the document's words. The header is not
part of the unit's text or its SHA-256, which stay the chunk's own (the cache key of D-001 item 1).

The **corpus manifest SHA** is the SHA-256 of the canonical JSON ``{"scope_sha256": ..., "units": [[id,
text_sha256], ...]}``, the units sorted by id: a change of scope (D-002) or of any unit's text changes it.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from kglab import chunks, documents, paths, tables
from kglab.build import slug
from kglab.documents import DocumentRecord, OpenText
from kglab.eval import canonical, sha256_text
from kglab.fetch import documents as wds
from kglab.fetch.cache import CacheCorruptError, MissingFromCacheError, RawCache
from kglab.retrieval import RetrievalError, factsheet

HEADER_VERSION = "hdr-1"
KINDS = ("local", "open", "factsheet")
RAW_DIR = paths.REPO / "data" / "raw"


@dataclass(frozen=True)
class Unit:
    id: str
    kind: str  # local, open or factsheet
    doc: str | None  # the document's id (wds-…, wb-P…-abstract, iati-…-description-N); None for a fact sheet
    projects: tuple[str, ...]  # the projects' local ids (wb-P116919, iati-…)
    text_sha256: str  # of the unit's own text, UTF-8
    header: str = ""  # open metadata the unit is indexed with (hdr-1); empty for a fact sheet


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def header(doc_type_label: str, doc: str, identifiers: Iterable[str]) -> str:
    """``hdr-1``: ``<document type> <document id> of project <identifier>[, <identifier>]``, one line."""
    return f"{doc_type_label} {doc} of project {', '.join(sorted(identifiers))}\n"


@dataclass(frozen=True)
class Corpus:
    """The units sorted by id, with their texts in the same order."""

    units: tuple[Unit, ...]
    texts: tuple[str, ...]
    scope_sha256: str

    def __post_init__(self) -> None:
        if len(self.units) != len(self.texts):
            msg = "a corpus needs one text per unit"
            raise ValueError(msg)
        ids = [u.id for u in self.units]
        if ids != sorted(set(ids)):
            msg = "a corpus's units must be sorted by id, each id once"
            raise ValueError(msg)

    def __len__(self) -> int:
        return len(self.units)

    @cached_property
    def manifest_sha256(self) -> str:
        units = [[u.id, u.text_sha256] for u in self.units]
        return sha256_text(canonical({"scope_sha256": self.scope_sha256, "units": units}))

    @cached_property
    def positions(self) -> Mapping[str, int]:
        return {u.id: i for i, u in enumerate(self.units)}

    def indexed_text(self, i: int, *, headers: bool) -> str:
        """What BM25, the embedding model and the reranker read for unit ``i``."""
        return self.units[i].header + self.texts[i] if headers else self.texts[i]

    def counts(self) -> dict[str, int]:
        kinds = Counter(u.kind for u in self.units)
        return {k: kinds[k] for k in KINDS} | {"total": len(self.units)}


def make_corpus(items: Iterable[tuple[Unit, str]], scope_sha256: str) -> Corpus:
    """A corpus of (unit, text) pairs in any order; each text is checked against its unit's SHA-256."""
    pairs = sorted(items, key=lambda p: p[0].id)
    for unit, text in pairs:
        if sha256(text) != unit.text_sha256:
            msg = f"{unit.id}: the text does not match its SHA-256"
            raise RetrievalError(msg)
    return Corpus(tuple(u for u, _ in pairs), tuple(t for _, t in pairs), scope_sha256)


def read_chunk_list(path: Path) -> list[chunks.Chunk]:
    """A document's local chunk list (``data/interim/chunks/<document id>.jsonl``: offsets and hashes)."""
    with path.open(encoding="utf-8") as fh:
        return [chunks.Chunk(**json.loads(line)) for line in fh if line.strip()]


def local_units(
    index: Sequence[DocumentRecord],
    read_raw: Callable[[DocumentRecord], bytes],
    chunks_dir: Path,
    doc_type_labels: Mapping[str, str],
) -> Iterator[tuple[Unit, str]]:
    """Every chunk of every indexed World Bank document (a document shared by projects once), with its text,
    each check of D-015 made on the way."""
    rows: dict[str, list[DocumentRecord]] = defaultdict(list)
    for r in index:
        rows[r.id].append(r)
    for doc in sorted(rows):
        first = rows[doc][0]
        projects = tuple(sorted({f"wb-{r.project}" for r in rows[doc]}))
        head = header(
            doc_type_labels.get(first.doc_type, first.doc_type), doc, {r.project for r in rows[doc]}
        )
        path = chunks_dir / f"{doc}.jsonl"
        if first.chunks == 0 and not path.is_file():
            continue  # a text with no text in it (D-015): indexed with no chunks
        if not path.is_file():
            msg = f"{doc}: no local chunk list at {path}; run `kglab documents --offline` first"
            raise RetrievalError(msg)
        listed = read_chunk_list(path)
        if len(listed) != first.chunks or documents.chunk_digest(listed) != first.chunks_sha256:
            msg = f"{doc}: the local chunk list does not match the index's digest"
            raise RetrievalError(msg)
        if not listed:
            continue
        raw = read_raw(first)
        if chunks.doc_id(raw) != first.sha256:
            msg = f"{doc}: the text's bytes do not match the index's SHA-256"
            raise RetrievalError(msg)
        text = chunks.canonical(raw)
        for c in listed:
            piece = text[c.start : c.end]
            if sha256(piece) != c.text_sha256:
                msg = f"{doc}: chunk {c.id}'s text does not match its SHA-256"
                raise RetrievalError(msg)
            yield Unit(f"chunk:{doc}:{c.id}", "local", doc, projects, c.text_sha256, head), piece


def open_units(texts: Iterable[OpenText], doc_type_labels: Mapping[str, str]) -> Iterator[tuple[Unit, str]]:
    """Every chunk of the open text slice, cut as the graph cuts it."""
    for o in texts:
        project = f"wb-{o.project}" if o.project_source == "worldbank" else f"iati-{slug(o.project)}"
        head = header(doc_type_labels.get(o.doc_type, o.doc_type), o.id, [o.project])
        text = chunks.canonical(o.raw)
        for c in chunks.chunk(o.raw, open_text=True):
            unit = Unit(f"chunk:{o.id}:{c.id}", "open", o.id, (project,), c.text_sha256, head)
            yield unit, text[c.start : c.end]


def factsheet_units(sheets: Iterable[factsheet.FactSheet]) -> Iterator[tuple[Unit, str]]:
    for s in sheets:
        yield Unit(s.id, "factsheet", None, (s.project,), s.text_sha256), s.text


def doc_type_labels() -> dict[str, str]:
    """A document type's label by the index's name for it (``pad`` -> Project Appraisal Document)."""
    prefix = "doctype-"
    return {k[len(prefix) :]: v for k, v in factsheet.vocab_labels().items() if k.startswith(prefix)}


def raw_reader(raw_dir: Path = RAW_DIR, manifest: Path = wds.MANIFEST) -> Callable[[DocumentRecord], bytes]:
    """A reader of a document's bytes from the raw cache, which checks them against the documents manifest."""
    cache = RawCache(raw_dir, manifest)

    def read(r: DocumentRecord) -> bytes:
        try:
            return cache.get(r.text_key)
        except (MissingFromCacheError, CacheCorruptError) as exc:
            msg = f"{r.id}: {type(exc).__name__}; run `kglab documents --offline` first"
            raise RetrievalError(msg) from exc

    return read


def load_corpus(  # noqa: PLR0913 - every input has a committed or local default
    *,
    local: bool = True,
    tables_dir: Path = tables.TABLES_DIR,
    index_path: Path = documents.INDEX,
    chunks_dir: Path = documents.CHUNKS_DIR,
    read_raw: Callable[[DocumentRecord], bytes] | None = None,
    ctx: factsheet.Context | None = None,
) -> Corpus:
    """The whole corpus from the committed tables and index, and (``local``) the local texts and chunk lists.
    Without ``local``, the open corpus only (the open text slice and the fact sheets), which needs nothing
    beyond the repository."""
    t = tables.read_tables(tables_dir)
    index = tuple(documents.read_index(index_path))
    labels = doc_type_labels()
    ctx = ctx or factsheet.context(t, index)
    items: list[Iterable[tuple[Unit, str]]] = [
        open_units(documents.open_texts(t.worldbank, t.iati), labels),
        factsheet_units(factsheet.factsheets(ctx)),
    ]
    if local:
        items.append(local_units(index, read_raw or raw_reader(), chunks_dir, labels))
    return make_corpus((pair for group in items for pair in group), t.scope_sha256)
