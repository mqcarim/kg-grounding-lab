"""An AI rater's answers on the verification packs, measured as the owner's will be (post-hoc, D-029).

Reads the four CSV files an AI rater returned for ``packs-v1`` (``id,verdict,ticks,confidence,note``, the
format of ``labels/packs-ai-rater/PROMPT.md``), checks every file against its pack (each id once, in no other
pack, every verdict one its item allows, a group's ticks its own names, at least one and not all), and turns
the rows into :class:`kglab.packs.Verdict` values so that :func:`kglab.packs.summary`, the function the
owner's verification log uses, measures them. It adds the breakdowns the log does not keep: each pack A
stratum, pack B's rows one by one, and the census by the census raters' label.

Nothing here is the owner's verification: no answer goes through ``kglab packs --ingest``, into
``gold-links`` or into the D-002 trigger. The CSV files stay local (``labels/`` is git-ignored); their SHA-256
is printed so the record can name them.

Usage: uv run python scripts/packs_ai_rater.py <folder with the four CSV files> [--date YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from kglab import packs

REPO = Path(__file__).resolve().parents[1]
PACKS = REPO / "data" / "packs" / "v1"
NAMES = ("pack-a", "pack-b", "enrichment", "census")


def _items(pack: str) -> dict[str, dict[str, Any]]:
    body = json.loads((PACKS / f"{pack}.json").read_text(encoding="utf-8"))
    return {i["id"]: i for s in body["sittings"] for i in s["items"]}


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or list(rows[0]) != ["id", "verdict", "ticks", "confidence", "note"]:
        raise SystemExit(f"{path.name}: the header is not id,verdict,ticks,confidence,note")
    return rows


def _anchors(items: Mapping[str, Any], rows: list[dict[str, str]], date: str) -> list[packs.Verdict]:
    """Pack B: an anchor's verdict is its rows, each marked; an anchor with no row is *seen*."""
    by_id = {r["id"]: r for r in rows}
    used: set[str] = set()
    out: list[packs.Verdict] = []
    for iid, it in items.items():
        if not it["rows"]:
            seen = by_id.get(iid)
            if seen is None or seen["verdict"] != "seen":
                raise SystemExit(f"pack-b: {iid} has no row and needs 'seen'")
            used.add(iid)
            out.append(packs.Verdict(iid, "seen", seen["note"], date, 0))
            continue
        marks: list[tuple[str, str]] = []
        for row in it["rows"]:
            mark = by_id.get(row["id"])
            if mark is None or mark["verdict"] not in ("yes", "no", "unsure"):
                raise SystemExit(f"pack-b: row {row['id']} is missing or not yes, no or unsure")
            used.add(row["id"])
            marks.append((row["id"], mark["verdict"]))
        notes = "; ".join(by_id[x]["note"] for x, _ in marks)
        out.append(packs.Verdict(iid, "done", notes, date, 0, rows=tuple(sorted(marks))))
    if extra := sorted(set(by_id) - used):
        raise SystemExit(f"pack-b: ids in no item: {extra}")
    return out


def verdicts(pack: str, rows: list[dict[str, str]], date: str) -> list[packs.Verdict]:
    """The rows as verdicts, after every check; a fault stops with its reason."""
    items = _items(pack)
    allowed = json.loads((PACKS / f"{pack}.json").read_text(encoding="utf-8"))["verdicts"]
    seen: Counter[str] = Counter(r["id"] for r in rows)
    if twice := sorted(i for i, n in seen.items() if n > 1):
        raise SystemExit(f"{pack}: ids given twice: {twice}")
    if odd := [r["id"] for r in rows if r["confidence"] not in ("high", "medium", "low")]:
        raise SystemExit(f"{pack}: confidence not high, medium or low: {odd}")
    if pack == "pack-b":
        return _anchors(items, rows, date)
    if missing := sorted(set(items) - set(seen)):
        raise SystemExit(f"{pack}: {len(missing)} items unanswered, first {missing[:3]}")
    if extra := sorted(set(seen) - set(items)):
        raise SystemExit(f"{pack}: ids in no item: {extra}")
    out: list[packs.Verdict] = []
    for r in rows:
        it = items[r["id"]]
        if r["verdict"] not in allowed[it["kind"]]:
            raise SystemExit(f"{pack}: {r['id']}: {r['verdict']!r} is not a {it['kind']} verdict")
        ticks = tuple(t for t in r["ticks"].split(";") if t)
        if it["kind"] == "group" and r["verdict"] == "not-one":
            names = {n["id"] for n in it["names"]}
            if not ticks or not set(ticks) <= names or set(ticks) == names:
                raise SystemExit(f"{pack}: {r['id']}: ticks must be some, not all, of its names")
        elif ticks:
            raise SystemExit(f"{pack}: {r['id']}: ticks on a {r['verdict']} verdict")
        out.append(packs.Verdict(r["id"], r["verdict"], r["note"], date, 0, ticked=ticks))
    return out


def breakdown(pack: str, vs: list[packs.Verdict], key: Mapping[str, Any]) -> dict[str, Any]:
    """What the log line does not keep: verdicts by stratum against the AI label, and pack B row by row."""
    if pack == "pack-b":
        rows: Counter[str] = Counter()
        for v in vs:
            ai = key[v.item]["ai"]
            for r, x in v.rows:
                rows[f"key {'member' if ai[r] else 'not member'}, rater {x}"] += 1
        return {"rows": dict(sorted(rows.items()))}
    strata: dict[str, Counter[str]] = {}
    for v in vs:
        e = key[v.item]
        if e["decoy"]:
            name = "decoy"
        elif pack == "pack-a":
            name = " ".join(e["what"].split(" ")[:2])
        elif pack == "census":
            name = {"same": "accepted", "different": "near miss"}.get(e["ai"], "review")
        else:
            name = f"decision, key {e['ai']}"
        strata.setdefault(name, Counter())[v.verdict] += 1
    return {k: dict(sorted(c.items())) for k, c in sorted(strata.items())}


def measure(folder: Path, date: str) -> dict[str, Any]:
    """Each pack's log line as :func:`kglab.packs.summary` gives it, its breakdown and the file's hash."""
    keys = json.loads((PACKS / "key.json").read_text(encoding="utf-8"))["packs"]
    report: dict[str, Any] = {}
    for pack in NAMES:
        path = folder / f"{pack}-ai.csv"
        vs = verdicts(pack, _rows(path), date)
        key = keys[pack]["items"]
        apart: frozenset[str] = frozenset()
        if pack == "enrichment":
            apart = packs.guide_named(json.loads((PACKS / f"{pack}.json").read_text(encoding="utf-8")))
        line = packs.summary(pack, vs, key, len(key), apart)
        line.pop("minutes")  # an AI rater has no time on screen
        report[pack] = {
            "csv_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "log_line": line,
            "breakdown": breakdown(pack, vs, key),
        }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--date", default="", help="the day the rater answered (YYYY-MM-DD)")
    args = ap.parse_args()
    json.dump(measure(args.folder, args.date), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
