"""The person-name scan of committed answers (D-001 item 8).

No question or gold answer targets a person, but a grounded arm reads document text, and a model may copy a
name, an e-mail address or a phone number from it into an answer or a quote. Before a run is committed its
answers pass this scan; a judge's outputs will too. The same rules also run when a record is written
(:mod:`kglab.eval.screen`), which withholds a breaking answer, so this scan is the second check, not the only
one.

**What is scanned.** In every answer of a run (the cache records of ``cache/`` and the item records of
``items/``): each ``answer``, ``citations`` and ``quotes`` string. A citation should be a source id, but the
model writes it, so it is scanned too.

**The rules.** No model is used; each rule is a fixed pattern, so the scan is deterministic and its misses are
predictable:

- ``email``: an e-mail address;
- ``phone``: a phone number after a label (``Tel``, ``Phone``, ``Fax``, ``Mobile``) or written with a
  ``+`` country code and separators, so amounts and years are not taken for phone numbers;
- ``honorific``: ``Mr``, ``Mrs``, ``Ms``, ``Miss``, ``Dr``, ``Prof``, ``Sir`` or ``Dame`` before a
  capitalised word;
- ``role``: a role that names a person (``task team leader``, ``team leader``, ``prepared by``,
  ``contact person``, ``focal point``) before two capitalised words;
- ``known``: a name from the raw IATI files' ``person-name`` elements (the contacts that ingestion drops,
  ``RESEARCH_NOTES`` D3b), matched case-insensitively as whole words. The list is read from ``data/raw``,
  which is local, and kept in memory only: it is personal data and is never written or printed.

**What is reported.** For each hit, the record's file, the field and the rule, never the matched text, so the
report itself holds no personal data. A run with any hit is not committed. A hit here means the write-time
screen missed it (a record written before the screen existed, or a contact list that has changed since), and
the run is made again under a new run id rather than edited.

The scan finds names written in these patterns and names the raw files list; a bare name in a quote with no
honorific or role is missed unless it is a listed contact. That limit is why quotes are capped (EVAL_DESIGN
section 3) and why the overlap check (12 words in a row) runs on every commit as well.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from kglab import paths

RAW_IATI = paths.REPO / "data" / "raw" / "iati"
RULES: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "phone": re.compile(
        r"(?i:\b(?:tel|phone|fax|mobile)\b\.?\s*:?\s*)\+?\d[\d ()./-]{6,}\d"
        r"|\+\d{1,3}[ ()./-]+\d[\d ()./-]{5,}\d"
    ),
    "honorific": re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof|Sir|Dame)\b\.?\s+[A-Z][\w'-]+"),
    "role": re.compile(
        r"(?i:\b(?:task team leader|team leader|prepared by|contact person|focal point)s?\b)"
        r"\s*[:,-]?\s*[A-Z][\w'-]+\s+[A-Z][\w'-]+"
    ),
}
MIN_KNOWN_CHARS = 5  # a listed contact shorter than this ("A B") is too short to match safely


@dataclass(frozen=True)
class Hit:
    file: str  # the record's path, relative to the run folder
    field: str  # "answer", "citations" or "quotes"
    rule: str


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def known_names(raw: Path = RAW_IATI) -> frozenset[str]:
    """The ``person-name`` narratives of the raw IATI files under ``raw``, normalised (empty without them)."""
    found: set[str] = set()
    for path in sorted(raw.rglob("*.xml")) if raw.is_dir() else ():
        for _, element in ET.iterparse(path, events=("end",)):
            if element.tag == "person-name":
                for narrative in element.iter("narrative"):
                    name = _norm(narrative.text or "")
                    if len(name) >= MIN_KNOWN_CHARS and " " in name:
                        found.add(name)
                element.clear()
    return frozenset(found)


def rules_hit(text: str, known: frozenset[str] = frozenset()) -> list[str]:
    """The rules ``text`` breaks, in a fixed order."""
    hits = [name for name, pattern in RULES.items() if pattern.search(text)]
    if known:
        folded = f" {' '.join(re.findall(r'[^\W_]+', _norm(text)))} "
        if any(f" {' '.join(re.findall(r'[^\W_]+', name))} " in folded for name in known):
            hits.append("known")
    return hits


def _answers(run_dir: Path) -> Iterator[tuple[Path, dict[str, object]]]:
    for folder in ("cache", "items"):
        for path in sorted((run_dir / folder).glob("*/*.json")):
            body = json.loads(path.read_text(encoding="utf-8"))
            answer = body.get("answer")
            if isinstance(answer, dict):
                yield path, answer


def scan(run_dir: Path, known: frozenset[str] = frozenset()) -> list[Hit]:
    """Every hit in the answers of the run at ``run_dir``."""
    hits: list[Hit] = []
    for path, answer in _answers(run_dir):
        for field in ("answer", "citations", "quotes"):
            values = answer.get(field)
            strings: Iterable[object] = values if isinstance(values, list) else ()
            for value in strings:
                if isinstance(value, str):
                    rel = path.relative_to(run_dir).as_posix()
                    hits += [Hit(rel, field, rule) for rule in rules_hit(value, known)]
    return sorted(set(hits), key=lambda h: (h.file, h.field, h.rule))
