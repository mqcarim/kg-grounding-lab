"""Scoring a run against the gold answers (EVAL_DESIGN section 3).

(a) to (d): exact match on the structured answer field. A string matches after Unicode NFKC, case folding,
collapsed spaces and a trailing full stop removed; an entity answer matches its normalised id or any of its
names and codes (the gold row's ``labels``); a number matches within a relative 0.5%; a set matches only if
every gold value is matched and no answer string is left over (set-F1 is reported beside it).

(f): correct when the arm abstains, with no value in the answer field; for ``kg_sparql`` only if the query
was valid and its empty result admissible. A malformed or refused answer, or a pipeline failure, scores 0
everywhere, (f) included. (e) is judged, not scored here.

Every item is one of: ``correct``, ``wrong``, ``abstained`` (on an answerable question), ``failed``, or
``unscored`` ((e)). Hallucination: a wrong, non-abstained answer on (a) to (e), or any answer on (f).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TOLERANCE = Decimal("0.005")  # relative, for numbers
NUMERIC = frozenset({"decimal", "integer"})
_SPACE = re.compile(r"\s+")
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
OUTCOMES = ("correct", "wrong", "abstained", "failed", "unscored")


def norm(text: str) -> str:
    """A string as compared: NFKC, case-folded, spaces collapsed, a trailing full stop dropped."""
    s = _SPACE.sub(" ", unicodedata.normalize("NFKC", text)).strip().casefold()
    return s[:-1].rstrip() if s.endswith(".") else s


def number(text: str) -> Decimal | None:
    """The one number a string states (thousands separators allowed), or None if it states none or several."""
    found = _NUMBER.findall(text)
    if len(found) != 1:
        return None
    try:
        return Decimal(found[0].replace(",", ""))
    except InvalidOperation:
        return None


def _close(a: Decimal, b: Decimal) -> bool:
    if b == 0:
        return a == 0
    return abs(a - b) <= TOLERANCE * abs(b)


def matches(answer: str, value: str, gold: Mapping[str, Any]) -> bool:
    """Whether one answer string names one gold value."""
    if gold.get("datatype") in NUMERIC or gold.get("type") in ("count", "sum"):
        a, b = number(answer), number(value)
        return a is not None and b is not None and _close(a, b)
    names = {norm(value), *(norm(x) for x in gold.get("labels", {}).get(value, ()))}
    return norm(answer) in names


def set_f1(answer: Sequence[str], values: Sequence[str], gold: Mapping[str, Any]) -> float:
    """Each answer string counts once, for the first gold value it names."""
    hit: set[str] = set()
    good = 0
    for a in answer:
        for v in values:
            if v not in hit and matches(a, v, gold):
                hit.add(v)
                good += 1
                break
    if not answer or not values:
        return 1.0 if not answer and not values else 0.0
    p, r = good / len(answer), len(hit) / len(values)
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


@dataclass(frozen=True)
class Scored:
    question_id: str
    category: str
    repeat: int
    outcome: str
    hallucination: bool
    f1: float | None


def score(
    question: Mapping[str, Any], status: str, answer: Mapping[str, Any] | None, valid: bool | None
) -> Scored:
    """One item. ``valid``: for ``kg_sparql``, whether its final query was valid (None for other arms)."""
    gold, cat, qid = question["gold"], question["category"], question["id"]

    def out(outcome: str, *, hallucination: bool = False, f1: float | None = None) -> Scored:
        return Scored(qid, cat, -1, outcome, hallucination, f1)

    if cat == "e":
        return out("unscored")
    if status != "ok" or answer is None:
        return out("failed")
    given = [str(x) for x in answer.get("answer", []) if str(x).strip()]
    abstains = bool(answer.get("abstain")) or not given
    if cat == "f":
        if abstains and not given:
            return out("correct" if valid is not False else "failed")
        return out("wrong", hallucination=True)
    if abstains:
        return out("abstained", f1=0.0)
    values = list(gold["values"])
    f1 = set_f1(given, values, gold)
    if gold["type"] == "set":
        ok = f1 == 1.0
    else:
        ok = len(given) == 1 and len(values) == 1 and matches(given[0], values[0], gold)
    return out("correct" if ok else "wrong", hallucination=not ok, f1=f1)


def run_answers(run_dir: Path) -> list[tuple[str, int, str, dict[str, Any] | None, bool | None]]:
    """(question id, repeat, status, answer, valid) for every item of a run: from ``items/`` for a multi-call
    arm, else from the call records in ``cache/``."""
    rows = []
    items = sorted((run_dir / "items").glob("*/*.json"))
    if items:
        for path in items:
            body = json.loads(path.read_text(encoding="utf-8"))
            validity = body.get("validity") or {}
            valid = validity.get("valid") if validity else None
            rows.append((body["question_id"], int(body["repeat"]), body["status"], body["answer"], valid))
        return rows
    for path in sorted((run_dir / "cache").glob("*/*.json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            (body["question_id"], int(body["params"]["repeat"]), body["status"], body["answer"], None)
        )
    return rows


def score_run(run_dir: Path, questions: Iterable[Mapping[str, Any]]) -> list[Scored]:
    by_id = {q["id"]: q for q in questions}
    out = []
    for qid, repeat, status, answer, valid in run_answers(run_dir):
        s = score(by_id[qid], status, answer, valid)
        out.append(Scored(s.question_id, s.category, repeat, s.outcome, s.hallucination, s.f1))
    return sorted(out, key=lambda s: (s.category, s.question_id, s.repeat))


def summary(scored: Sequence[Scored]) -> dict[str, Any]:
    """Per category: the outcome counts, accuracy over the scored items, hallucinations and mean set-F1."""
    by: dict[str, list[Scored]] = defaultdict(list)
    for s in scored:
        by[s.category].append(s)
    out: dict[str, Any] = {}
    for cat, rows in sorted(by.items()):
        counts = Counter(s.outcome for s in rows)
        scored_n = sum(counts[o] for o in OUTCOMES if o != "unscored")
        f1s = [s.f1 for s in rows if s.f1 is not None]
        out[cat] = {
            "items": len(rows),
            **{o: counts[o] for o in OUTCOMES},
            "accuracy": round(counts["correct"] / scored_n, 4) if scored_n else None,
            "hallucinations": sum(s.hallucination for s in rows),
            "set_f1_mean": round(sum(f1s) / len(f1s), 4) if f1s else None,
        }
    return out
