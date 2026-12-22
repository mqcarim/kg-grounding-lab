"""The test-split guard and the run-once ledger (EVAL_DESIGN section 2; the pre-registration plan, Q4).

``dev`` is always allowed. ``test`` is allowed only when all of these hold, and a refusal names every one
that does not:

a. the tag ``prereg-v1`` exists and is an ancestor of ``HEAD`` (the design was frozen before this run);
b. ``acceptance.yaml`` at the repository root names the sealed questions file (``sealed.test_questions``)
   and its SHA-256 (``sealed.test_questions_sha256``), the file there has that hash, and the questions file
   the run reads is that file (same hash);
c. the run-once ledger ``data/runs/test-ledger.json`` has no entry for this arm and model, or has one with
   this run id and status ``running`` (a resume after a crash).

The ledger holds one entry per arm and model (the model by name: a new digest does not buy a second run).
:func:`allow` writes the entry with status ``running`` when a test run starts; :func:`complete` marks it
``complete`` when every item has a record, and a ``complete`` entry refuses every later test run of that arm
and model.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kglab.eval import EvalError
from kglab.eval.cache import check_run_id, write_atomic

TAG = "prereg-v1"
ACCEPTANCE = "acceptance.yaml"
LEDGER = Path("data") / "runs" / "test-ledger.json"
SEALED_PATH_KEY = "sealed.test_questions"
SEALED_SHA_KEY = "sealed.test_questions_sha256"
SPLITS = ("dev", "test")


class GuardRefusalError(EvalError):
    """The test split may not be run now. The message names every reason."""


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ------------------------------------------------------------------------------------------- the YAML subset


def _unquote(value: str) -> str:
    """A scalar without its quotes, or without a trailing comment when it is bare."""
    if value[:1] in ("'", '"') and (end := value.find(value[0], 1)) > 0:
        return value[1:end]
    return value.split(" #", 1)[0].rstrip()


def flat_keys(text: str) -> dict[str, str]:
    """The scalar values of a YAML file's nested mappings, by dotted key (``sealed.test_questions_sha256``).

    A small reader for the plain block style ``acceptance.yaml`` uses: ``key: value`` lines nested by
    indentation, comments, quoted or bare scalars. Sequences (``- ...``) and block scalars (``|``, ``>``)
    are skipped with everything nested in them. A dotted key that occurs twice is an error, so a reader
    cannot be pointed at the wrong one of two values."""
    found: dict[str, str] = {}
    stack: list[tuple[int, str]] = []  # (indent, key) of the open mappings
    skip_deeper_than: int | None = None
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith(("#", "---", "...")):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if skip_deeper_than is not None:
            if indent > skip_deeper_than or (indent == skip_deeper_than and stripped.startswith("-")):
                continue
            skip_deeper_than = None
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if stripped.startswith("-"):
            skip_deeper_than = indent
            continue
        key, sep, value = stripped.partition(":")
        if not sep:
            msg = f"{ACCEPTANCE} line {number}: not a 'key: value' line"
            raise GuardRefusalError(msg)
        dotted = ".".join([*(k for _, k in stack), _unquote(key.strip())])
        value = value.strip()
        if not value or value.startswith("#"):
            stack.append((indent, _unquote(key.strip())))
            continue
        if value[0] in "|>":
            skip_deeper_than = indent
            continue
        if dotted in found:
            msg = f"{ACCEPTANCE} line {number}: {dotted} is given twice"
            raise GuardRefusalError(msg)
        found[dotted] = _unquote(value)
    return found


# ------------------------------------------------------------------------------------------------- the checks


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=repo_root, capture_output=True, text=True, check=False)


def git_head(repo_root: Path) -> str | None:
    """The commit checked out at ``repo_root``, or None outside a git checkout."""
    try:
        done = _git(repo_root, "rev-parse", "--verify", "HEAD")
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def git_dirty(repo_root: Path) -> bool | None:
    """Whether tracked files differ from ``HEAD`` (None outside a git checkout)."""
    try:
        done = _git(repo_root, "status", "--porcelain", "--untracked-files=no")
    except OSError:
        return None
    return bool(done.stdout.strip()) if done.returncode == 0 else None


def tag_problem(repo_root: Path) -> str | None:
    """(a) Why the tag does not guard this checkout, if it does not."""
    try:
        top = _git(repo_root, "rev-parse", "--show-toplevel")
    except OSError:
        return "git is not available, so the tag cannot be checked"
    if top.returncode != 0 or not Path(top.stdout.strip()).samefile(repo_root):
        return f"{repo_root} is not the top of a git checkout"
    if _git(repo_root, "rev-parse", "-q", "--verify", f"refs/tags/{TAG}^{{commit}}").returncode != 0:
        return f"the tag {TAG} does not exist: the design is not frozen"
    ancestor = _git(repo_root, "merge-base", "--is-ancestor", f"refs/tags/{TAG}", "HEAD")
    if ancestor.returncode == 1:
        return f"the tag {TAG} is not an ancestor of HEAD"
    if ancestor.returncode != 0:
        return f"git merge-base failed: {ancestor.stderr.strip()}"
    return None


def seal_problem(repo_root: Path, questions: Path | None) -> str | None:  # noqa: PLR0911 - one per check
    """(b) Why the sealed questions file does not check out, if it does not."""
    acceptance = repo_root / ACCEPTANCE
    if not acceptance.is_file():
        return f"{ACCEPTANCE} is missing at the repository root"
    try:
        keys = flat_keys(acceptance.read_text(encoding="utf-8"))
    except GuardRefusalError as exc:
        return str(exc)
    missing = [k for k in (SEALED_PATH_KEY, SEALED_SHA_KEY) if not keys.get(k)]
    if missing:
        return f"{ACCEPTANCE} does not give {' or '.join(missing)}"
    sealed = repo_root / keys[SEALED_PATH_KEY]
    if not sealed.is_file():
        return f"the sealed questions file {keys[SEALED_PATH_KEY]} is missing"
    actual = file_sha256(sealed)
    if actual != keys[SEALED_SHA_KEY].lower():
        return (
            f"the sealed questions file {keys[SEALED_PATH_KEY]} has SHA-256 {actual[:12]}, not the sealed one"
        )
    if questions is None:
        return "no questions file was named, so it cannot be checked against the seal"
    if file_sha256(questions) != actual:
        return f"the questions file {questions.name} is not the sealed file"
    return None


def read_ledger(repo_root: Path) -> list[dict[str, Any]]:
    path = repo_root / LEDGER
    if not path.is_file():
        return []
    try:
        runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    except (ValueError, KeyError, TypeError) as exc:
        msg = f"the ledger {LEDGER.as_posix()} cannot be read ({exc}); it is not overwritten"
        raise GuardRefusalError(msg) from exc
    if not isinstance(runs, list) or not all(isinstance(r, dict) for r in runs):
        msg = f"the ledger {LEDGER.as_posix()} is not a list of runs; it is not overwritten"
        raise GuardRefusalError(msg)
    return runs


def _write_ledger(repo_root: Path, runs: list[dict[str, Any]]) -> None:
    write_atomic(repo_root / LEDGER, json.dumps({"runs": runs}, indent=2, sort_keys=True) + "\n")


def _entry(runs: list[dict[str, Any]], arm: str, model: str) -> dict[str, Any] | None:
    return next((r for r in runs if r.get("arm") == arm and r.get("model") == model), None)


def ledger_problem(runs: list[dict[str, Any]], *, run_id: str, arm: str, model: str) -> str | None:
    """(c) Why the run-once ledger refuses this run, if it does."""
    entry = _entry(runs, arm, model)
    other = next((r for r in runs if r.get("run_id") == run_id and r is not entry), None)
    if other is not None:
        return f"run id {run_id} is the test run of {other.get('arm')} with {other.get('model')}"
    if entry is None:
        return None
    if entry.get("status") == "complete":
        return f"the test split was run once for {arm} with {model} (run {entry.get('run_id')}, complete)"
    if entry.get("run_id") != run_id:
        return (
            f"test run {entry.get('run_id')} of {arm} with {model} is {entry.get('status')}; resume it with"
            f" that run id"
        )
    if entry.get("status") != "running":
        return f"the ledger's entry for {arm} with {model} has an unknown status {entry.get('status')!r}"
    return None


@dataclass(frozen=True)
class Permit:
    split: str
    resumed: bool  # a test run that the ledger already shows as running


def allow(  # noqa: PLR0913 - keyword-only; the ledger needs arm and model
    split: str,
    *,
    repo_root: Path,
    run_id: str,
    arm: str = "",
    model: str = "",
    questions: Path | None = None,
) -> Permit:
    """Whether this run may go on. ``dev`` always may. For ``test`` every check in the module docstring must
    pass; then the ledger entry is written with status ``running`` (or left as it is, on a resume).
    Raises :class:`GuardRefusalError` naming every reason otherwise."""
    check_run_id(run_id)
    if split not in SPLITS:
        msg = f"unknown split {split!r}: {' or '.join(SPLITS)}"
        raise GuardRefusalError(msg)
    if split == "dev":
        return Permit(split, resumed=False)
    if not arm or not model:
        msg = "a test run must name its arm and model, for the run-once ledger"
        raise GuardRefusalError(msg)
    runs = read_ledger(repo_root)
    reasons = [
        r
        for r in (
            tag_problem(repo_root),
            seal_problem(repo_root, questions),
            ledger_problem(runs, run_id=run_id, arm=arm, model=model),
        )
        if r
    ]
    if reasons:
        raise GuardRefusalError("the test split is refused: " + "; ".join(reasons))
    if _entry(runs, arm, model) is not None:
        return Permit(split, resumed=True)
    entry = {
        "arm": arm,
        "model": model,
        "run_id": run_id,
        "status": "running",
        "started": _now(),
        "commit": git_head(repo_root),
    }
    _write_ledger(repo_root, [*runs, entry])
    return Permit(split, resumed=False)


def complete(split: str, *, repo_root: Path, run_id: str, arm: str, model: str) -> None:
    """Mark a finished test run ``complete`` in the ledger (nothing to do for dev)."""
    if split != "test":
        return
    runs = read_ledger(repo_root)
    entry = _entry(runs, arm, model)
    if entry is None or entry.get("run_id") != run_id or entry.get("status") != "running":
        msg = f"the ledger has no running test run {run_id} of {arm} with {model} to complete"
        raise GuardRefusalError(msg)
    entry["status"] = "complete"
    entry["finished"] = _now()
    _write_ledger(repo_root, runs)
