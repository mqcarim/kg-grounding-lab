"""World Bank project documents from Documents & Reports (WDS API v3): the local-use tier (decision D-001).

The documents carry no open licence: they are "for public use" under non-commercial, no-derivatives site
terms (DATA_SOURCES.md section 2). They are fetched into the gitignored raw cache, read and chunked locally,
and never committed. Their manifest (``data/manifests/documents.jsonl``) is committed: document key, URL,
SHA-256, byte length, retrieval time and the terms, never text.

For each World Bank project in scope the metadata of its documents is fetched once (allow-listed fields: no
author or staff names), and at most one document of each core type is selected by a fixed rule
(:func:`select`): English, with a text version, the latest by document date. A file (a project's document
list or a document's text) that was fetched before and now differs from its manifest checksum is not
written: it is reported as stale and the run fails closed, so nothing is re-listed or re-indexed silently. A
document list is checked before it is cached, so a page that does not parse is never written either.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from kglab import paths
from kglab.fetch.cache import ManifestEntry, MissingFromCacheError, RawCache
from kglab.fetch.http import PoliteClient, Response

API = "https://search.worldbank.org/api/v3/wds"
SOURCE = "worldbank-documents"
TERMS = "https://www.worldbank.org/ext/en/legal/terms-conditions"
MANIFEST = paths.REPO / "data" / "manifests" / "documents.jsonl"
ROWS = 500  # one page: no project in scope has more documents (checked by the fetch, which refuses more)

# Requested fields. The API adds entityids, guid, pdfurl and abstracts whatever is asked: they stay in the
# raw cache, and nothing but these fields is read.
FIELDS: tuple[str, ...] = (
    "id", "docty", "docdt", "lang", "txturl", "url", "repnb", "display_title", "projectid",
)  # fmt: skip
KEPT: frozenset[str] = frozenset(FIELDS)

# The core project documents of D-001, by their WDS document type, to the lab's document-type code. Older
# names of the same document are the same type.
TYPES: Mapping[str, str] = {
    "Project Appraisal Document": "pad",
    "Staff Appraisal Report": "pad",
    "Program Document": "program-document",
    "Project Paper": "project-paper",
    "Project Information Document": "pid",
    "Implementation Completion and Results Report": "icr",
    "Implementation Completion Report": "icr",
    "Implementation Completion Report Review": "icr-review",
}
LANGUAGE = "English"


class StaleDocumentError(RuntimeError):
    """A file fetched before now has other bytes than its manifest records: it is not re-indexed."""


@dataclass(frozen=True)
class DocumentMeta:
    """One document of a project, as the WDS API describes it (allow-listed fields only)."""

    id: str  # wds-<WDS document id>
    project: str
    doc_type: str  # the lab's code, from TYPES
    wds_type: str
    title: str
    date: str  # yyyy-mm-dd
    language: str
    text_url: str
    url: str
    report_number: str

    @property
    def text_key(self) -> str:
        return text_key(self.id)


def meta_key(project: str) -> str:
    return f"worldbank/documents/meta/{project}.json"


def text_key(doc_id: str) -> str:
    return f"worldbank/documents/text/{doc_id}.txt"


def params_for(project: str) -> dict[str, str]:
    return {"format": "json", "proid": project, "rows": str(ROWS), "os": "0", "fl": ",".join(FIELDS)}


def parse_metadata(body: bytes, project: str) -> list[DocumentMeta]:
    """Every core-type document the API lists for the project, in WDS id order; other types are skipped.

    Raises ValueError if the page is not a document list, does not hold every document the API counts, or
    lists a core document with no numeric id or that does not name the project among its projects
    (``projectid`` is a comma-separated list when a document serves several, as an additional-financing paper
    does)."""
    data = json.loads(body)
    if not isinstance(data, dict) or not isinstance(data.get("documents") or {}, dict):
        msg = f"{project}: not a WDS document list"
        raise ValueError(msg)
    docs = {k: v for k, v in (data.get("documents") or {}).items() if k != "facets"}
    if int(data.get("total", 0)) > len(docs):
        msg = f"{project}: the API lists {data['total']} documents but returned {len(docs)}"
        raise ValueError(msg)
    out = []
    for raw in docs.values():
        d = {k: v for k, v in raw.items() if k in KEPT}
        if d.get("docty") not in TYPES:
            continue
        if not str(d.get("id") or "").isdigit():
            msg = f"{project}: a {d['docty']} with no WDS id"
            raise ValueError(msg)
        if project not in str(d.get("projectid") or "").split(","):  # a document can serve several projects
            msg = f"{project}: document {d.get('id')} belongs to {d.get('projectid')!r}"
            raise ValueError(msg)
        meta = DocumentMeta(
            id=f"wds-{d['id']}", project=project, doc_type=TYPES[d["docty"]], wds_type=d["docty"],
            title=str(d.get("display_title") or "").strip(), date=str(d.get("docdt") or "")[:10],
            language=str(d.get("lang") or ""), text_url=str(d.get("txturl") or ""),
            url=str(d.get("url") or ""), report_number=str(d.get("repnb") or ""),
        )  # fmt: skip
        out.append(meta)
    return sorted(out, key=lambda m: int(m.id.removeprefix("wds-")))


def select(docs: Iterable[DocumentMeta]) -> list[DocumentMeta]:
    """At most one document of each type per project: English, with a text version, the latest by date (then
    the highest WDS id). Fixed before any document text was read (D-015)."""
    best: dict[tuple[str, str], DocumentMeta] = {}
    for d in docs:
        if d.language != LANGUAGE or not d.text_url:
            continue
        key = (d.project, d.doc_type)
        rank = (d.date, int(d.id.removeprefix("wds-")))
        if key not in best or rank > (best[key].date, int(best[key].id.removeprefix("wds-"))):
            best[key] = d
    return [best[k] for k in sorted(best)]


def fetch_metadata(client: PoliteClient | None, cache: RawCache, project: str) -> list[DocumentMeta]:
    """The project's documents (or, with ``client=None``, from the cache only: MissingFromCacheError if the
    list is not cached). A list fetched now is parsed before it is cached, and one the manifest already
    records must match its SHA-256, else StaleDocumentError."""
    key = meta_key(project)
    if key in cache:
        return parse_metadata(cache.get(key), project)
    if client is None:
        msg = f"offline and not cached: {key}"
        raise MissingFromCacheError(msg)
    response = client.get(API, params_for(project))
    docs = parse_metadata(response.body, project)
    _check_unchanged(cache, key, response, project)
    cache.put(key, response, source=SOURCE, licence=TERMS)
    return docs


def fetch_text(client: PoliteClient | None, cache: RawCache, doc: DocumentMeta) -> ManifestEntry:
    """The document's text file, fetched once. A document in the manifest but not on disk (another machine,
    a cleared cache) is fetched again and must match its recorded SHA-256, else StaleDocumentError."""
    key = doc.text_key
    if key in cache:
        cache.get(key)  # verifies the checksum
        return cache.entry(key)
    if client is None:
        msg = f"offline and not cached: {key}"
        raise MissingFromCacheError(msg)
    response = client.get(doc.text_url)
    _check_unchanged(cache, key, response, doc.id)
    return cache.put(key, response, source=SOURCE, licence=TERMS)


def _check_unchanged(cache: RawCache, key: str, response: Response, what: str) -> None:
    """StaleDocumentError if the manifest records the key with other bytes than the response's."""
    try:
        known: ManifestEntry | None = cache.entry(key)
    except MissingFromCacheError:
        known = None
    if known is not None and hashlib.sha256(response.body).hexdigest() != known.sha256:
        msg = (
            f"{what} changed upstream since {known.retrieved_at} ({key}): not re-indexed (D-001); "
            "to accept the new version, remove its manifest entry and record why"
        )
        raise StaleDocumentError(msg)


def as_row(doc: DocumentMeta) -> dict[str, Any]:
    return {
        "id": doc.id, "project": doc.project, "doc_type": doc.doc_type, "wds_type": doc.wds_type,
        "title": doc.title, "date": doc.date, "language": doc.language, "text_url": doc.text_url,
        "url": doc.url, "report_number": doc.report_number,
    }  # fmt: skip
