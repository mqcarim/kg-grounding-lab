"""The pool-complete marker, ``eval/templates/POOL.json`` (D-026, G6; D-027, M1 and M2).

Until the marker exists the census counts no template (:func:`counted`), so no split, draw or ladder figure
can be read while the pool is written. The marker holds (M1):
- every template id with the SHA-256 of its file;
- the SHA-256 of each of :data:`FIXED` (``headings.json``, ``document-check.json``, the document index,
  ``gold-dataset.json``, ``design.json``, the (e) drop list, the first (f) patterns, and the modules for the
  gold dataset, the chunks and the open text) and of each module of ``src/kglab/feasibility/``.
Hashes are of LF bytes: a file holding a carriage return is refused, not hashed.

Once it exists every run checks the pool and those files against it. A file may differ only through a line of
``POOL-log.jsonl`` beside it (:func:`check_line`): one frozen file, or one template of the marker by a "drop"
(SHA-256 null) or a "defect fix" (G6 stage 2); the new SHA-256, or null for a file taken away; and an entry of
DECISIONS.md that allows it. A change a decision provides for, such as the (f) audit's pack (D-027, A2.4),
goes through ``design.json`` the same way. The last line for a name holds. :func:`log_change` writes a line
with the hash computed. The marker is written once (:func:`write`).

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

from kglab import documents, gold_dataset, paths
from kglab.feasibility import doccheck, headings, templates
from kglab.feasibility.templates import Template, check_e_pairs, file_hashes

MARKER = "POOL.json"
LOG = "POOL-log.jsonl"
VERSION = 1
DECISION = re.compile(r"(D-\d{3,})\b")
CHANGES = ("drop", "defect fix")  # the only changes a template may take after the marker (G6 stage 2)
SHA256 = re.compile(r"[0-9a-f]{64}")
CODE = "src/kglab/feasibility"
# M1's files, and those the census also rests on (the drop list, the first patterns, the chunker and the
# open text), by their path in the repository: fixed here, never read from a module's (patchable) constant.
FIXED = (
    "data/documents/worldbank.jsonl",
    "data/feasibility/v1/design.json",
    "data/feasibility/v1/document-check.json",
    "data/feasibility/v1/gold-dataset.json",
    "data/feasibility/v1/headings.json",
    "eval/templates/e/dropped.json",
    "eval/templates/f/patterns-first.json",
    "src/kglab/chunks.py",
    "src/kglab/documents.py",
    "src/kglab/gold_dataset.py",
)


class MarkerError(ValueError):
    pass


def frozen_files(root: Path = paths.REPO) -> list[str]:
    """Every file the marker hashes besides the templates: :data:`FIXED` and each module of the package,
    sub-packages included."""
    code = (root / CODE).rglob("*.py")  # a cache holds .pyc files only
    return sorted({*FIXED, *(p.relative_to(root).as_posix() for p in code)})


def _frozen_name(name: str) -> bool:
    return name in FIXED or (name.startswith(f"{CODE}/") and name.endswith(".py"))


def file_sha256(root: Path, name: str) -> str | None:
    """The SHA-256 of a file's bytes, or None if it is not there. A carriage return is refused: git checks the
    file out with LF on every OS, so a CRLF copy would hash differently from CI's."""
    path = root / name
    if not path.is_file():
        return None
    data = path.read_bytes()
    if b"\r" in data:
        msg = f"{name} holds a carriage return; renormalise it to LF (git add --renormalize) before hashing"
        raise MarkerError(msg)
    return hashlib.sha256(data).hexdigest()


def template_hashes(pool: Iterable[Template]) -> dict[str, str]:
    """Each template's SHA-256, refusing a carriage return as :func:`file_sha256` does."""
    for t in pool:
        if b"\r" in t.path.read_bytes():
            msg = f"{t.path.name} holds a carriage return; renormalise it to LF before hashing"
            raise MarkerError(msg)
    return file_hashes(list(pool))


def text(pool: Sequence[Template], root: Path = paths.REPO) -> str:
    files = {name: file_sha256(root, name) for name in frozen_files(root)}
    if missing := sorted(n for n, h in files.items() if h is None):
        msg = f"the marker hashes files that do not exist: {missing} (D-027, M1)"
        raise MarkerError(msg)
    body = {"complete": True, "version": VERSION, "templates": template_hashes(pool), "files": files}
    return json.dumps(body, indent=2, sort_keys=True) + "\n"


def write(body: str, directory: Path | None = None) -> Path:
    """Write the marker once: a second marker, or one beside an old log, would re-baseline every hash."""
    folder = directory or templates.TEMPLATES_DIR
    if there := [n for n in (MARKER, LOG) if (folder / n).exists()]:
        msg = f"{there} already exist: the marker is written once; a change after it is a logged one (G6)"
        raise MarkerError(msg)
    target = folder / MARKER
    temporary = folder / (MARKER + ".tmp")  # a write stopped midway leaves no half a marker
    temporary.write_bytes(body.encode())
    temporary.replace(target)
    return target


def decisions(root: Path = paths.REPO) -> frozenset[str]:
    """The DECISIONS entries a log line may cite."""
    path = root / "docs" / "DECISIONS.md"
    if not path.is_file():
        msg = "docs/DECISIONS.md is missing: a log line cites one of its entries"
        raise MarkerError(msg)
    found = re.findall(r"^## (D-\d{3,})\b", path.read_text(encoding="utf-8"), re.MULTILINE)
    return frozenset(found)


def _read_marker(directory: Path) -> dict[str, Any]:
    try:
        body = json.loads((directory / MARKER).read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MarkerError(f"{MARKER} is not JSON: {exc}") from exc
    if (
        not isinstance(body, dict)
        or body.get("complete") is not True
        or body.get("version") != VERSION
        or not isinstance(body.get("templates"), dict)
        or not isinstance(body.get("files"), dict)
    ):
        msg = f"{MARKER} is not a version-{VERSION} marker with its templates and files"
        raise MarkerError(msg)
    return body


def check_line(row: object, listed: Mapping[str, object], known: frozenset[str]) -> None:
    """One log line: a frozen file, or a template of the marker by a drop or a defect fix; its new SHA-256
    (null for one taken away, and for every drop); and a DECISIONS entry that exists."""
    if not isinstance(row, dict) or ("template" in row) == ("file" in row):
        msg = f"{row}: a log line names one file or one template"
        raise MarkerError(msg)
    sha, decision = row.get("sha256", ""), DECISION.match(str(row.get("decision", "")))
    if not (sha is None or (isinstance(sha, str) and SHA256.fullmatch(sha))):  # a missing one reads as ""
        msg = f"{row}: sha256 is the new SHA-256 (64 hex digits), or null for a file taken away"
        raise MarkerError(msg)
    if decision is None or decision.group(1) not in known:
        msg = f"{row}: decision must cite an entry of DECISIONS.md, such as 'D-027, A2.4'"
        raise MarkerError(msg)
    if "file" in row:
        if not _frozen_name(str(row["file"])):
            msg = f"{row}: {row['file']} is not a file the marker freezes"
            raise MarkerError(msg)
        return
    change = row.get("change")
    if (
        not isinstance(row["template"], str)
        or row["template"] not in listed
        or change not in CHANGES
        or (change == "drop") != (sha is None)
    ):
        msg = f"{row}: a template of the marker changes only by a drop (sha256 null) or a defect fix (G6)"
        raise MarkerError(msg)


def _log(directory: Path, root: Path, listed: Mapping[str, object]) -> list[dict[str, Any]]:
    path = directory / LOG
    if not path.is_file():
        return []
    known = decisions(root)
    rows = []
    try:
        body = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise MarkerError(f"{LOG} is not UTF-8: {exc}") from exc
    for n, line in enumerate(body.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise MarkerError(f"{LOG} line {n} is not JSON: {exc}") from exc
        check_line(row, listed, known)
        rows.append(row)
    return rows


def expected(directory: Path, root: Path = paths.REPO) -> tuple[dict[str, str | None], dict[str, str | None]]:
    """The templates' and files' hashes the marker and its log hold now: the last line for each holds."""
    marker = _read_marker(directory)
    want_t: dict[str, str | None] = dict(marker["templates"])
    want_f: dict[str, str | None] = dict(marker["files"])
    for r in _log(directory, root, marker["templates"]):
        _apply(want_t, want_f, r)
    return want_t, want_f


def _apply(want_t: dict[str, str | None], want_f: dict[str, str | None], row: Mapping[str, Any]) -> None:
    """One line on the hashes so far. A dropped template stays dropped, and a file is taken away (null) only
    if the marker or a line before hashed it."""
    if "template" in row:
        name = str(row["template"])
        if want_t[name] is None:
            msg = f"{row}: {name} was dropped, and a dropped template never returns (D-026, G6)"
            raise MarkerError(msg)
        want_t[name] = row["sha256"]
        return
    name = str(row["file"])
    if row["sha256"] is None and want_f.get(name) is None:
        msg = f"{row}: {name} is not there and nothing hashed it, so there is nothing to take away (M1)"
        raise MarkerError(msg)
    want_f[name] = row["sha256"]


def dropped(directory: Path | None = None) -> frozenset[str]:
    """The templates the log drops: each id begins with its category. Read from the log's drop lines alone, so
    a copy that holds the log but not the marker (the mutation runner's) knows them too; wherever the marker
    is, :func:`counted` checks every line against it."""
    path = (directory or templates.TEMPLATES_DIR) / LOG
    if not path.is_file():
        return frozenset()
    out = set()
    for n, line in enumerate(path.read_bytes().decode("utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise MarkerError(f"{LOG} line {n} is not JSON: {exc}") from exc
        if isinstance(row, dict) and row.get("change") == "drop":
            out.add(str(row.get("template")))
    return frozenset(out)


def _differing(want: Mapping[str, str | None], have: Mapping[str, str | None]) -> list[str]:
    """Each name whose hash differs, with the hash found now (what a log line would give)."""
    return [
        f"{k}: now {have.get(k) or 'absent'}"
        for k in sorted(set(want) | set(have))
        if want.get(k) != have.get(k)
    ]


def counted(pool: list[Template], directory: Path | None = None, root: Path = paths.REPO) -> list[Template]:
    """The templates the census counts: none before the marker; after it, the whole pool, which with every
    frozen file must match the marker and its log."""
    folder = directory or templates.TEMPLATES_DIR
    if not (folder / MARKER).is_file():
        return []
    want_t, want_f = expected(folder, root)
    have_t: dict[str, str | None] = dict(template_hashes(pool))
    if changed := _differing(want_t, have_t):  # a logged drop (null) matches a template not there
        msg = f"the pool differs from {MARKER} and its log: {changed}; log each change (D-026, G6)"
        raise MarkerError(msg)
    names = set(want_f) | set(frozen_files(root))
    have_f = {n: file_sha256(root, n) for n in names}
    if changed := _differing({n: want_f.get(n) for n in names}, have_f):
        msg = f"files differ from {MARKER} and its log: {changed}; log each with its DECISIONS entry (M1)"
        raise MarkerError(msg)
    return pool


def log_change(  # noqa: PLR0913 - the line, and where it goes
    name: str, decision: str, pool: Sequence[Template], *, change: str = "", directory: Path | None = None,
    root: Path = paths.REPO,
) -> dict[str, Any]:  # fmt: skip
    """Append one log line, with the hash computed here: for a template of the marker (``change`` is "drop"
    or "defect fix") or for a frozen file. Refused before the marker, or if the line breaks a rule."""
    folder = directory or templates.TEMPLATES_DIR
    marker = _read_marker(folder) if (folder / MARKER).is_file() else None
    if marker is None:
        msg = f"no {MARKER}: before the marker nothing is logged"
        raise MarkerError(msg)
    if name in marker["templates"]:
        found = {t.id: t for t in pool}
        sha = template_hashes([found[name]])[name] if name in found else None
        row: dict[str, Any] = {"template": name, "change": change, "sha256": sha, "decision": decision}
    else:
        row = {"file": name, "sha256": file_sha256(root, name), "decision": decision}
    check_line(row, marker["templates"], decisions(root))
    want_t, want_f = expected(folder, root)  # the log so far holds, and this line follows it
    _apply(want_t, want_f, row)
    log = folder / LOG
    torn = log.is_file() and not log.read_bytes().endswith(b"\n") and log.stat().st_size > 0
    with log.open("a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if torn else "") + json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    return row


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
        doccheck.load(ready.index, pool, root / "data/feasibility/v1/document-check.json")
        headings.load(ready.index, ready.codes, root / "data/feasibility/v1/headings.json")
    except ValueError as exc:
        return str(exc)
    gold = root / "data/feasibility/v1/gold-dataset.json"
    if not gold.is_file() or gold.read_text(encoding="utf-8") != gold_dataset.summary_text(dict(ready.gold)):
        return f"{gold.name} is not the build's gold dataset; run `kglab gold-dataset --write`"
    design = root / "data/feasibility/v1/design.json"
    if not design.is_file() or design.read_text(encoding="utf-8") != ready.design:
        return f"{design.name} is stale; run `kglab feasibility --write`"
    fields = ("document_patterns", "answerable", "neighbour", "neighbour_reason")
    if lacking := sorted(t.id for t in pool if t.category == "f" and not all(getattr(t, f) for f in fields)):
        return f"(f) files without their patterns, answerable, neighbour and neighbour_reason: {lacking}"
    return None
