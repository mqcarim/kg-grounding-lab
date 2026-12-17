"""(f)'s two document checks (D-027, A2.1 to A2.3), run after ``guard`` and before ``study-country``.

A regular expression can show that a text states a field, never that it does not. So:

1. **``local-document``.** A binding fails if any anchor record has a local document (a row of the
   committed document index). It reads the index only. The table counts these bindings per template as
   "document check pending", toward nothing (D-024). For the World Bank this leaves the projects with no
   local document; IATI records have none.
2. **``document``.** For the bindings left, the template's ``document_patterns`` run over the anchor's own
   open text fields (abstract, development objective, IATI descriptions), one field at a time, and over
   every chunk, of a local document or of another record's open text, that holds the anchor's printed id
   as a whole token (case kept: no letter or digit on either side). A match is a hit, and a hit fails the
   binding; no narrower pattern rescues it.

A pattern is matched without regard to case, a space matching any run of white space or none
(:func:`kglab.feasibility.frame_kinds.compiled`). The open text is committed, so CI computes both checks
for it. Local text is not: :func:`scan` reads it on the maintainer's machine and writes
``document-check.json`` (:data:`RESULTS`): per indexed document its id and the SHA-256 of the text read,
and per (f) template the SHA-256 of its patterns and the hits found in local text, each as anchor,
document and chunk. No text. The scan covers the records with no local document only: the others fail
check 1 first. :func:`load` refuses a results file that does not cover exactly the index's documents with
the index's hashes, or whose templates or patterns are not the pool's (D-027, A2.3).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from kglab import chunks, feasibility
from kglab.documents import DocumentRecord, OpenText
from kglab.feasibility import facts
from kglab.feasibility.frame_kinds import compiled
from kglab.feasibility.templates import Template

RESULTS = feasibility.FEASIBILITY_DIR / "document-check.json"
Failed = Literal["local-document", "document"]
ANCHOR_TYPES = frozenset({"project"})  # the slot types whose records the check reads
Hit = tuple[str, str, str]  # anchor record, document id, chunk id


class DocumentCheckError(ValueError):
    """Local text that is missing or differs from the index, or a results file that is stale."""


_RUN = re.compile(r"[A-Za-z0-9]+")  # a run of letters and digits; a printed id is a whole token of them


class Namer:
    """Which records a text names, each by its printed id as a whole token. Each id is looked up by its
    first run of letters and digits, which must be a whole run of the text too, so a text is read once
    whatever the number of ids."""

    def __init__(self, identifiers: Mapping[str, str]) -> None:
        self._by_run: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for record, ident in sorted(identifiers.items()):
            first = _RUN.match(ident)
            if first is None:
                msg = f"{record}: printed id {ident!r} does not start with a letter or digit"
                raise DocumentCheckError(msg)
            self._by_run[first.group()].append((record, ident))

    def named(self, text: str) -> set[str]:
        """The records whose printed id the text holds with no letter or digit on either side (case kept)."""
        out: set[str] = set()
        for m in _RUN.finditer(text):
            for record, ident in self._by_run.get(m.group(), ()):
                end = m.start() + len(ident)
                if text.startswith(ident, m.start()) and not _RUN.match(text, end, end + 1):
                    out.add(record)
        return out


def patterns_sha256(t: Template) -> str:
    return hashlib.sha256("\n".join(t.document_patterns).encode()).hexdigest()


@dataclass(frozen=True)
class Piece:
    """A chunk of text: of an open text field (``owner`` is its record) or of a local document."""

    doc: str
    chunk: str
    text: str
    owner: str = ""


def open_pieces(texts: Iterable[OpenText], owner: Mapping[str, str]) -> list[Piece]:
    """Every chunk of every open text field, as the chunker cuts it, with the record the field belongs to."""
    out = []
    for o in texts:
        text = chunks.canonical(o.raw)
        for c in chunks.chunk(o.raw, open_text=True):
            out.append(Piece(o.id, c.id, text[c.start : c.end], owner.get(o.id, "")))
    return out


@dataclass(frozen=True)
class DocumentCheck:
    local: frozenset[str]  # records with a local document
    own: Mapping[str, tuple[str, ...]]  # each record's open text fields
    naming: Mapping[str, tuple[Piece, ...]]  # per record, the chunks of other records' open text naming it
    local_hits: Mapping[str, frozenset[Hit]]  # per (f) template, from the results file

    def failed(self, template: Template, anchors: Sequence[str]) -> Failed | None:
        """The first of the two checks this binding's anchor records fail, or None."""
        if not anchors:
            msg = f"{template.id}: (f) reads its anchors' documents, and the binding has no project slot"
            raise DocumentCheckError(msg)
        if any(a in self.local for a in anchors):
            return "local-document"
        found = [compiled(p) for p in template.document_patterns]
        hits = {h[0] for h in self.local_hits.get(template.id, frozenset())}
        for a in anchors:
            texts = [*self.own.get(a, ()), *(p.text for p in self.naming.get(a, ()))]
            if a in hits or any(rx.search(text) for rx in found for text in texts):
                return "document"
        return None


def anchors(template: Template, slots: Mapping[str, str]) -> list[str]:
    """The anchor records of a binding: its project slots' values."""
    return [slots[s.name] for s in template.slots if s.type in ANCHOR_TYPES]


def of(
    found: facts.Facts, texts: Sequence[OpenText], local_hits: Mapping[str, frozenset[Hit]]
) -> DocumentCheck:
    """The check over these facts, open texts and local hits. A field belongs to the record whose documents
    list it, as the facts read them."""
    owner = {d.id: r.id for r in found.records.values() for d in r.documents if not d.local}
    own: dict[str, list[str]] = defaultdict(list)
    for o in texts:
        if o.id not in owner:
            msg = f"{o.id}: an open text field no record lists"
            raise DocumentCheckError(msg)
        own[owner[o.id]].append(o.text)
    namer = Namer({r.id: r.identifier for r in found.records.values()})
    naming: dict[str, list[Piece]] = defaultdict(list)
    for piece in open_pieces(texts, owner):
        for record in sorted(namer.named(piece.text) - {piece.owner}):
            naming[record].append(piece)
    return DocumentCheck(
        local=frozenset(r.id for r in found.records.values() if any(d.local for d in r.documents)),
        own={r: tuple(ts) for r, ts in own.items()},
        naming={r: tuple(ps) for r, ps in naming.items()},
        local_hits=local_hits,
    )


def unlisted(found: facts.Facts) -> dict[str, str]:
    """The printed ids of the records with no local document: those the local scan reads for."""
    return {r.id: r.identifier for r in found.records.values() if not any(d.local for d in r.documents)}


# ------------------------------------------------------------------------------------------- the results file


def scan(
    index: Sequence[DocumentRecord],
    read: Callable[[DocumentRecord], bytes | None],
    identifiers: Mapping[str, str],
    pool: Iterable[Template],
) -> dict[str, Any]:
    """The local part of check 2, for the records in ``identifiers`` (those with no local document): every
    chunk of a local document that names one, and the (f) templates' patterns over it. Refuses unless every
    indexed document's text is present with the index's hash."""
    templates = sorted((t for t in pool if t.category == "f"), key=lambda t: t.id)
    rx = {t.id: [compiled(p) for p in t.document_patterns] for t in templates}
    hits: dict[str, set[Hit]] = {t.id: set() for t in templates}
    namer = Namer(identifiers)
    read_sha: dict[str, str] = {}
    for d in sorted(index, key=lambda d: d.id):
        raw = read(d)
        if raw is None:
            msg = f"{d.id}: the text is not on this machine; the scan needs every indexed document"
            raise DocumentCheckError(msg)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != d.sha256:
            msg = f"{d.id}: the text's SHA-256 is not the index's"
            raise DocumentCheckError(msg)
        read_sha[d.id] = digest
        text = chunks.canonical(raw)
        if not namer.named(text):
            continue
        for c in chunks.chunk(raw):
            piece = text[c.start : c.end]
            for record in sorted(namer.named(piece)):
                for tid, found in rx.items():
                    if any(p.search(piece) for p in found):
                        hits[tid].add((record, d.id, c.id))
    return {
        "decision": "D-027, A2.3",
        "documents": read_sha,
        "templates": {
            t.id: {"patterns_sha256": patterns_sha256(t), "hits": [list(h) for h in sorted(hits[t.id])]}
            for t in templates
        },
    }


def text(results: Mapping[str, Any]) -> str:
    return json.dumps(results, indent=2, sort_keys=True) + "\n"


def load(
    index: Sequence[DocumentRecord], pool: Iterable[Template], path: Path = RESULTS
) -> dict[str, frozenset[Hit]]:
    """The local hits of the committed results file, refused if it does not cover exactly the index's
    documents with the index's hashes, or if its templates or their patterns are not the pool's (f)."""
    try:
        results = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        msg = f"{path.name} is missing; run `kglab feasibility --document-check` where the texts are"
        raise DocumentCheckError(msg) from exc
    if results.get("documents") != {d.id: d.sha256 for d in index}:
        msg = f"{path.name} does not cover exactly the index's documents with the index's hashes (A2.3)"
        raise DocumentCheckError(msg)
    want = {t.id: patterns_sha256(t) for t in pool if t.category == "f"}
    have = {tid: v.get("patterns_sha256") for tid, v in results.get("templates", {}).items()}
    if have != want:
        stale = sorted(set(want) ^ set(have) | {t for t in want if t in have and have[t] != want[t]})
        msg = f"{path.name} is stale for {stale}; run `kglab feasibility --document-check`"
        raise DocumentCheckError(msg)
    return {
        tid: frozenset((str(a), str(d), str(c)) for a, d, c in v["hits"])
        for tid, v in results["templates"].items()
    }
