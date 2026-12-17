"""The pool-complete marker, ``eval/templates/POOL.json`` (D-026, G6; D-027, M1 and M2).

Until the marker exists the census counts no template (:func:`counted`), so no split, draw or ladder figure
can be read while the pool is written. The marker holds (M1):
- every template id with the SHA-256 of its file;
- the SHA-256 of ``headings.json`` and ``document-check.json``, of the document index, ``gold-dataset.json``
  and ``design.json``, and of each file of ``src/kglab/feasibility/`` and of ``src/kglab/gold_dataset.py``.

Once it exists every run checks the pool and those files against it. A file may differ only through a line of
``POOL-log.jsonl`` beside it that names the file (or the template), its new SHA-256 (null for one taken away)
and the DECISIONS entry that allows the change (G6 stage 2): a template's logged drop or defect fix, or a
change a decision provides for, such as the (f) audit's pack (D-027, A2.4). The last line for a file holds.

``kglab feasibility --complete-pool`` writes the marker, and refuses (M2) unless the authoring run finds
every template done with no ``agree`` or ``guard`` failure; (e) has a file or a listed drop for each of its
25 pairs; both results files exist and agree with the index; the gold dataset of the build, which refuses a
DAC concept no record uses (B4), is the committed ``gold-dataset.json``; ``design.json`` is what ``--write``
would write; and every (f) file has its patterns, ``answerable``, ``neighbour`` and ``neighbour_reason``. It
never refuses for a family count.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import documents, feasibility, gold_dataset, paths
from kglab.feasibility import doccheck, frame_kinds, headings
from kglab.feasibility.templates import TEMPLATES_DIR, Template, check_e_pairs, file_hashes

MARKER = "POOL.json"
LOG = "POOL-log.jsonl"
DECISION = re.compile(r"D-\d{3}\b")


class MarkerError(ValueError):
    pass


def frozen_files(root: Path = paths.REPO) -> list[str]:
    """M1's files besides the templates, by their path in the repository."""
    fixed = [
        headings.RESULTS,
        doccheck.RESULTS,
        documents.INDEX,
        gold_dataset.SUMMARY_FILE,
        feasibility.FEASIBILITY_DIR / frame_kinds.DESIGN,
    ]
    named = [p.relative_to(paths.REPO).as_posix() for p in fixed]
    code = sorted((root / "src" / "kglab" / "feasibility").glob("*.py"))
    return sorted({*named, "src/kglab/gold_dataset.py", *(p.relative_to(root).as_posix() for p in code)})


def file_sha256(root: Path, name: str) -> str | None:
    path = root / name
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def text(pool: Sequence[Template], root: Path = paths.REPO) -> str:
    files = {name: file_sha256(root, name) for name in frozen_files(root)}
    if missing := sorted(n for n, h in files.items() if h is None):
        msg = f"the marker hashes files that do not exist: {missing} (D-027, M1)"
        raise MarkerError(msg)
    body = {"complete": True, "templates": file_hashes(list(pool)), "files": files}
    return json.dumps(body, indent=2, sort_keys=True) + "\n"


def _log(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for r in rows:
        named = ("template" in r) != ("file" in r)
        if not named or "sha256" not in r or not DECISION.match(str(r.get("decision", ""))):
            msg = f"{path.name}: {r} names no file or template, new SHA-256 and DECISIONS entry (D-026, G6)"
            raise MarkerError(msg)
    return rows


def expected(directory: Path) -> tuple[dict[str, str | None], dict[str, str | None]]:
    """The templates' and files' hashes the marker and its log hold now."""
    marker = json.loads((directory / MARKER).read_text(encoding="utf-8"))
    want_t: dict[str, str | None] = dict(marker["templates"])
    want_f: dict[str, str | None] = dict(marker["files"])
    for r in _log(directory / LOG):
        if "template" in r:
            want_t[str(r["template"])] = r["sha256"]
        else:
            want_f[str(r["file"])] = r["sha256"]
    return want_t, want_f


def _differing(want: Mapping[str, str | None], have: Mapping[str, str | None]) -> list[str]:
    return sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))


def counted(pool: list[Template], directory: Path = TEMPLATES_DIR, root: Path = paths.REPO) -> list[Template]:
    """The templates the census counts: none before the marker; after it, the whole pool, which with every
    frozen file must match the marker and its log."""
    if not (directory / MARKER).is_file():
        return []
    want_t, want_f = expected(directory)
    have_t: dict[str, str | None] = dict(file_hashes(pool))
    if changed := _differing(want_t, have_t):  # a logged drop (null) matches a template not there
        msg = f"the pool differs from {MARKER} in {changed}; a change after it is a logged one (D-026, G6)"
        raise MarkerError(msg)
    names = set(want_f) | set(frozen_files(root))
    have_f = {n: file_sha256(root, n) for n in names}
    if changed := _differing({n: want_f.get(n) for n in names}, have_f):
        msg = f"files differ from {MARKER} and its log: {changed}; log each with its DECISIONS entry (M1)"
        raise MarkerError(msg)
    return pool


# ------------------------------------------------------------------------------------------- M2's refusals


@dataclass(frozen=True)
class Ready:
    """What ``--complete-pool`` found, besides the pool."""

    authoring_done: bool  # every template done, no agree or guard failure
    e_dropped: Mapping[tuple[str, str], str]
    index: Sequence[documents.DocumentRecord]
    codes: Mapping[str, str | None]  # each project's instrument code
    gold: Mapping[str, Any]  # the build's gold dataset summary, assembled with B4's refusal
    design: str  # design.json as --write would write it


def refusal(pool: Iterable[Template], ready: Ready, root: Path = paths.REPO) -> str | None:  # noqa: PLR0911
    """The first of M2's rules the pool breaks, or None."""
    pool = list(pool)
    if not ready.authoring_done:
        return "the authoring run has a template not done, or an agree or guard failure"
    try:
        check_e_pairs(pool, ready.e_dropped)
    except ValueError as exc:
        return str(exc)
    try:
        doccheck.load(ready.index, pool, root / doccheck.RESULTS.relative_to(paths.REPO))
        headings.load(ready.index, ready.codes, root / headings.RESULTS.relative_to(paths.REPO))
    except ValueError as exc:
        return str(exc)
    gold = root / gold_dataset.SUMMARY_FILE.relative_to(paths.REPO)
    if not gold.is_file() or gold.read_text(encoding="utf-8") != gold_dataset.summary_text(dict(ready.gold)):
        return f"{gold.name} is not the build's gold dataset; run `kglab gold-dataset --write`"
    design = root / (feasibility.FEASIBILITY_DIR / frame_kinds.DESIGN).relative_to(paths.REPO)
    if not design.is_file() or design.read_text(encoding="utf-8") != ready.design:
        return f"{design.name} is stale; run `kglab feasibility --write`"
    fields = ("document_patterns", "answerable", "neighbour", "neighbour_reason")
    if lacking := sorted(t.id for t in pool if t.category == "f" and not all(getattr(t, f) for f in fields)):
        return f"(f) files without their patterns, answerable, neighbour and neighbour_reason: {lacking}"
    return None
