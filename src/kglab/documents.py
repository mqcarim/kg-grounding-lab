"""The documents the graph describes, and their chunks (decision D-015).

Two kinds:

- *World Bank project documents* (local-use tier, D-001). Their text never leaves this machine. The committed
  index (``data/documents/worldbank.jsonl``) holds each document's metadata, the SHA-256 and size of its
  bytes, its number of chunks and a digest of its chunk list; the chunks themselves (ids, offsets, text
  hashes, sections, pages) are written to ``data/interim/chunks/`` (gitignored), from which anyone with the
  same bytes rebuilds the same list, and the digest proves it.
- *Open text* (open tier): a World Bank project's abstract and development objective (Projects API, CC BY
  4.0) and an IATI activity's descriptions (the publisher's IATI licence). Each field is one document whose
  bytes are its UTF-8 text; its chunks carry their text into the graph.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from functools import partial
from pathlib import Path
from typing import TypeVar
from urllib.parse import quote

from kglab import chunks, paths
from kglab.fetch import documents as wds
from kglab.fetch.cache import CacheCorruptError, MissingFromCacheError, RawCache, UpstreamChangedError
from kglab.fetch.http import FetchBlockedError, FetchError, NotFoundError, PoliteClient
from kglab.tables import IatiRow, WbRow

DOCS_DIR = paths.REPO / "data" / "documents"
INDEX = DOCS_DIR / "worldbank.jsonl"
UNAVAILABLE = DOCS_DIR / "unavailable.jsonl"  # what the source refused or did not have, and why
CHUNKS_DIR = paths.REPO / "data" / "interim" / "chunks"
T = TypeVar("T")
IATI_DESCRIPTION_TYPES = {"1": "general", "2": "objectives", "3": "target groups"}


@dataclass(frozen=True)
class DocumentRecord:
    """A World Bank project document as the index commits it: no text."""

    id: str  # wds-<WDS id>
    project: str
    doc_type: str
    title: str
    date: str
    url: str  # the document's page on Documents & Reports
    text_url: str
    source_file: str  # the raw-cache key of the project's document list
    text_key: str  # the raw-cache key of the text
    sha256: str  # of the text file's bytes: the document's id in its chunks (D-001)
    bytes: int
    chunks: int
    chunks_sha256: str  # over the chunk list, one "id start end text_sha256" line per chunk


def chunk_digest(items: Iterable[chunks.Chunk]) -> str:
    lines = [f"{c.id} {c.start} {c.end} {c.text_sha256}" for c in items]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


@dataclass
class Corpus:
    """What one run over the World Bank projects found."""

    projects: int = 0
    listed: list[wds.DocumentMeta] = field(default_factory=list)  # every core-type document listed
    selected: list[wds.DocumentMeta] = field(default_factory=list)
    rows: list[DocumentRecord] = field(default_factory=list)
    chunked: dict[str, list[chunks.Chunk]] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)  # cache keys not cached, offline: the run is incomplete
    unavailable: dict[str, str] = field(default_factory=dict)  # key -> why the source did not give it
    failed: dict[str, str] = field(default_factory=dict)  # key -> an error to fix: the run is incomplete
    changed: dict[str, str] = field(default_factory=dict)  # key -> how it changed upstream: incomplete too

    @property
    def complete(self) -> bool:
        return not self.missing and not self.failed and not self.changed


def gather(
    client: PoliteClient | None,
    cache: RawCache,
    projects: Iterable[str],
    known: Mapping[str, str] | None = None,
) -> Corpus:
    """List, select, fetch (``client=None``: from the cache only), index and chunk the World Bank documents
    of the projects. A file the source refuses (blocked: recorded, never worked around) or does not have is
    unavailable, with the reason; offline, a file ``known`` to be unavailable stays so, with its recorded
    reason, and any other uncached file is missing. Any other fetch error, a corrupt cache file or a
    malformed document list is a failure, recorded with its key. A file whose bytes changed upstream is
    recorded as changed (unless the cache accepts changes), and every other file is still tried, so one run
    reports them all. A run with a missing, failed or changed file is not complete."""
    out, known = Corpus(), known or {}

    def attempt(key: str, action: Callable[[], T]) -> T | None:
        if client is None and key in known and key not in cache:
            out.unavailable[key] = known[key]
            return None
        try:
            return action()
        except FetchBlockedError as exc:
            out.unavailable[key] = f"blocked: {exc}"
        except NotFoundError as exc:
            out.unavailable[key] = f"not found: {exc}"
        except MissingFromCacheError:
            out.missing.append(key)
        except UpstreamChangedError as exc:
            out.changed[key] = str(exc)
        except (FetchError, CacheCorruptError, ValueError) as exc:
            out.failed[key] = f"{type(exc).__name__}: {exc}"
        return None

    for project in sorted(set(projects)):
        out.projects += 1
        listed = attempt(wds.meta_key(project), partial(wds.fetch_metadata, client, cache, project))
        out.listed += listed or []
    out.selected = wds.select(out.listed)
    have = [d for d in out.selected if attempt(d.text_key, partial(wds.fetch_text, client, cache, d))]
    out.rows, out.chunked = index_worldbank(cache, have)
    return out


def _write_lines(path: Path, lines: Iterable[str]) -> None:
    """The lines written to a temporary file beside ``path``, then moved over it: a reader never sees half."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        for line in lines:
            fh.write(line + "\n")
    tmp.replace(path)


def write_unavailable(unavailable: Mapping[str, str], path: Path = UNAVAILABLE) -> None:
    _write_lines(
        path,
        (
            json.dumps({"key": key, "reason": why}, ensure_ascii=False, sort_keys=True)
            for key, why in sorted(unavailable.items())
        ),
    )


def read_unavailable(path: Path = UNAVAILABLE) -> dict[str, str]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    return {str(r["key"]): str(r["reason"]) for r in rows}


def index_worldbank(
    cache: RawCache, selected: Sequence[wds.DocumentMeta]
) -> tuple[list[DocumentRecord], dict[str, list[chunks.Chunk]]]:
    """The index rows (one per project a document is selected for) and the chunks of every selected document
    whose text is cached, by document id; a document shared by two projects is read and chunked once."""
    rows, chunked, seen = [], {}, {}
    for d in selected:
        if d.text_key not in cache:
            continue
        if d.id not in seen:
            raw = cache.get(d.text_key)
            chunked[d.id] = chunks.chunk(raw)
            seen[d.id] = (chunks.doc_id(raw), len(raw))
        sha, size = seen[d.id]
        got = chunked[d.id]
        rows.append(
            DocumentRecord(
                id=d.id,
                project=d.project,
                doc_type=d.doc_type,
                title=d.title,
                date=d.date,
                url=d.url,
                text_url=d.text_url,
                source_file=wds.meta_key(d.project),
                text_key=d.text_key,
                sha256=sha,
                bytes=size,
                chunks=len(got),
                chunks_sha256=chunk_digest(got),
            )
        )
    return sorted(rows, key=lambda r: (r.id, r.project)), chunked


def write_index(rows: Iterable[DocumentRecord], path: Path = INDEX) -> None:
    _write_lines(path, (json.dumps(asdict(r), ensure_ascii=False, sort_keys=True) for r in rows))


def read_index(path: Path = INDEX) -> list[DocumentRecord]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as fh:
        return [DocumentRecord(**json.loads(line)) for line in fh if line.strip()]


def write_chunks(chunked: dict[str, list[chunks.Chunk]], folder: Path = CHUNKS_DIR) -> None:
    """The local chunk list of each document (gitignored: the offsets of local-use text stay local)."""
    for doc, items in sorted(chunked.items()):
        _write_lines(folder / f"{doc}.jsonl", (json.dumps(asdict(c), sort_keys=True) for c in items))


# ------------------------------------------------------------------------------------------------ open text


@dataclass(frozen=True)
class OpenText:
    """One open text field, treated as a document."""

    id: str  # wb-<project>-abstract, wb-<project>-pdo or iati-<slug>-description-<n>
    project_source: str  # worldbank or the IATI source id
    project: str  # the project's id in its source
    doc_type: str  # abstract, pdo or iati-description
    section: str  # where in the record the text is: project_abstract, pdo, description (general) ...
    source_file: str  # the raw-cache key the record came from
    text: str

    @property
    def raw(self) -> bytes:
        return self.text.encode("utf-8")


def open_texts(wb_rows: Iterable[WbRow], iati_rows: Iterable[IatiRow]) -> list[OpenText]:
    """The open text of the normalised tables: each non-empty field is one document."""
    out = []
    for row in wb_rows:
        p = row.project
        for name, section, text in (("abstract", "project_abstract", p.abstract), ("pdo", "pdo", p.pdo)):
            if (text or "").strip():
                out.append(OpenText(f"wb-{p.id}-{name}", "worldbank", p.id, name, section, row.source_file,
                                    str(text)))  # fmt: skip
    for irow in iati_rows:
        a = irow.activity
        for n, (kind, text) in enumerate(a.descriptions, 1):
            if text.strip():
                section = f"description ({IATI_DESCRIPTION_TYPES.get(kind, kind)})"
                doc = f"iati-{_slug(a.identifier)}-description-{n}"
                key = irow.source_file
                out.append(OpenText(doc, a.source, a.identifier, "iati-description", section, key, text))
    return sorted(out, key=lambda o: o.id)


def _slug(identifier: str) -> str:
    """As ``build.slug``: unreserved characters kept, the rest percent-encoded (a test keeps them equal)."""
    return quote(identifier, safe="-._~")
