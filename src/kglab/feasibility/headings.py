"""(e)'s heading check and its stratum test (D-027, A1.2 to A1.4).

**The stratum** of a local document comes from committed fields only: its type and date in the document index
and its projects' ``instrument_code`` in the normalised records, through :func:`frame_kinds.kinds_for`. A
document of several projects is one candidate; it is a candidate for a pair only if ``kinds_for`` gives the
kind for every one of its projects (:attr:`Stratum.every`). :meth:`Kinds.check_candidates` holds an (e)
template's candidates query to exactly those documents, at every run: any difference is an error (A1.2).

**The heading check** (A1.3): ``headings.json`` lists the kind for the document. The census and the
authoring runner read that file and never open local text. :func:`scan`, the one local command, runs the
heading rule of D-025 over each local document that has a stratum, read as D-025's audited census read it
(UTF-8, a bad byte replaced, split into lines), and writes per document its id, the SHA-256 of the bytes
read and the kinds of its stratum whose section the rule finds: no text and no heading (A1.4). It refuses
unless every such document's text is present with the index's hash. :func:`load` refuses a file that does
not cover exactly the index's documents that have a stratum, with the index's hashes, or that lists a kind
``kinds_for`` does not give.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import feasibility
from kglab.documents import DocumentRecord
from kglab.feasibility import frame_kinds

RESULTS = feasibility.FEASIBILITY_DIR / "headings.json"


class HeadingsError(ValueError):
    """Local text that is missing or differs from the index, a stale results file, or a stratum mismatch."""


@dataclass(frozen=True)
class Stratum:
    doc_type: str
    listed: frozenset[str]  # the kinds kinds_for gives for any of its projects: what the file covers
    every: frozenset[str]  # the kinds it gives for every one of its projects: the pairs it is a candidate for
    sha256: str
    text_key: str


def strata(index: Iterable[DocumentRecord], codes: Mapping[str, str | None]) -> dict[str, Stratum]:
    """Each local document that has a stratum, by id, from the index and the projects' instrument codes."""
    rows: dict[str, list[DocumentRecord]] = defaultdict(list)
    for r in index:
        rows[r.id].append(r)
    out: dict[str, Stratum] = {}
    for doc, rs in sorted(rows.items()):
        first = rs[0]
        if any((r.doc_type, r.date, r.sha256) != (first.doc_type, first.date, first.sha256) for r in rs):
            msg = f"{doc}: its index rows disagree on its type, date or hash"
            raise HeadingsError(msg)
        kinds = [frozenset(frame_kinds.kinds_for(r.doc_type, r.date, codes.get(r.project))) for r in rs]
        listed = frozenset().union(*kinds)
        if listed:
            out[doc] = Stratum(
                first.doc_type, listed, frozenset.intersection(*kinds), first.sha256, first.text_key
            )
    return out


def found(doc_type: str, kinds: Iterable[str], raw: bytes) -> list[str]:
    """The kinds whose section D-025's heading rule finds in a document's text."""
    lines = frame_kinds.headings(raw.decode("utf-8", errors="replace"))
    return sorted(k for k in kinds if frame_kinds.matching(doc_type, k, lines))


def scan(
    index: Iterable[DocumentRecord],
    codes: Mapping[str, str | None],
    read: Callable[[str], bytes | None],
) -> dict[str, Any]:
    """The heading rule over every local document that has a stratum, read by its raw-cache key."""
    out: dict[str, dict[str, Any]] = {}
    for doc, s in strata(index, codes).items():
        raw = read(s.text_key)
        if raw is None:
            msg = f"{doc}: the text is not on this machine; the rule needs every document with a stratum"
            raise HeadingsError(msg)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != s.sha256:
            msg = f"{doc}: the text's SHA-256 is not the index's"
            raise HeadingsError(msg)
        out[doc] = {"sha256": digest, "kinds": found(s.doc_type, s.listed, raw)}
    return {"decision": "D-027, A1.4", "documents": out}


def text(results: Mapping[str, Any]) -> str:
    return json.dumps(results, indent=2, sort_keys=True) + "\n"


@dataclass(frozen=True)
class Kinds:
    """What (e)'s checks read: each document's stratum, and the kinds the heading rule found."""

    strata: Mapping[str, Stratum]
    found: Mapping[str, frozenset[str]]

    def candidates(self, doc_type: str, kind: str) -> frozenset[str]:
        """The documents a pair's candidates query must give (A1.2)."""
        return frozenset(d for d, s in self.strata.items() if s.doc_type == doc_type and kind in s.every)

    def check_candidates(self, template: str, doc_type: str, kind: str, given: Iterable[str]) -> None:
        """Refuses a candidates query whose documents are not exactly the stratum's."""
        want, got = self.candidates(doc_type, kind), frozenset(given)
        if got != want:
            more, fewer = sorted(got - want)[:3], sorted(want - got)[:3]
            msg = (
                f"{template}: its candidates are not the documents of its stratum (D-027, A1.2): beyond it"
                f" {more or 'none'}, missing {fewer or 'none'} (at most three of each, no count)"
            )
            raise HeadingsError(msg)

    def heading(self, doc: str, kind: str) -> bool:
        """The heading check: the rule found the kind's section in the document."""
        return kind in self.found.get(doc, frozenset())


def load(index: Iterable[DocumentRecord], codes: Mapping[str, str | None], path: Path = RESULTS) -> Kinds:
    """The committed file with the strata it covers, refused unless it covers exactly the index's documents
    that have a stratum, with the index's hashes, and lists only kinds their stratum gives (A1.4)."""
    found_strata = strata(index, codes)
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))["documents"]
    except FileNotFoundError as exc:
        msg = f"{path.name} is missing; run `kglab feasibility --headings` where the texts are"
        raise HeadingsError(msg) from exc
    if set(listed) != set(found_strata):
        msg = f"{path.name} does not cover exactly the index's documents that have a stratum (A1.4)"
        raise HeadingsError(msg)
    out: dict[str, frozenset[str]] = {}
    for doc, s in found_strata.items():
        entry = listed[doc]
        if entry["sha256"] != s.sha256:
            msg = f"{path.name}: {doc}'s hash is not the index's (A1.4)"
            raise HeadingsError(msg)
        kinds = frozenset(entry["kinds"])
        if not kinds <= s.listed:
            msg = f"{path.name}: {doc} lists {sorted(kinds - s.listed)}, which its stratum does not give"
            raise HeadingsError(msg)
        out[doc] = kinds
    return Kinds(found_strata, out)
