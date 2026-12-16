"""The (e) frame kinds' census and precision audit (D-025). Local only: it reads document text under data/raw.

It writes counts, ids and line numbers, never text (DATA_SOURCES section 2a). The rules are those of
src/kglab/feasibility/frame_kinds.py. The census decided no pair: the first version of this script, which
wrote data/feasibility/v1/frame-kinds-census.json, was consulted before the list (commit d9868b3).

    uv run python scripts/frame_kind_census.py --check       # the census on the final strata, a check only
    uv run python scripts/frame_kind_census.py --audit-draw  # the precision audit's items, by draw order
    uv run python scripts/frame_kind_census.py --audit-record VERDICTS.json  # the audit's counts
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab.feasibility import draw
from kglab.feasibility import frame_kinds as fk

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data" / "documents" / "worldbank.jsonl"
NORMALISED = ROOT / "data" / "normalised" / "worldbank.jsonl"
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "feasibility" / "v1"
CHECK = OUT / "frame-kinds-check.json"
DRAW = OUT / "frame-kinds-audit-draw.json"
AUDIT = OUT / "frame-kinds-audit.json"
MATCHED, BARE, MISSES = 5, 10, 30


@dataclass(frozen=True)
class Doc:
    id: str
    doc_type: str
    text_key: str
    stratum: str
    kinds: tuple[str, ...]
    lines: dict[str, tuple[int, ...]]  # kind -> 1-based line numbers of its matching headings
    bare_only: frozenset[str]  # kinds whose every matching heading matches only the bare pattern


def documents() -> list[Doc]:
    codes = fk.instrument_codes(NORMALISED)
    seen: set[str] = set()
    out: list[Doc] = []
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["id"] in seen:  # a document selected for two projects counts once (no two disagree)
            continue
        seen.add(row["id"])
        code = codes.get(row["project"])
        stratum = fk.stratum(row["doc_type"], row["date"], code)
        path = RAW / row["text_key"]
        if stratum is None or not path.exists():
            continue
        kinds = fk.kinds_for(row["doc_type"], row["date"], code)
        text = path.read_text(encoding="utf-8", errors="replace").splitlines()
        found = [(n, h) for n, h in ((n, fk.heading(raw)) for n, raw in enumerate(text, 1)) if h]
        lines: dict[str, tuple[int, ...]] = {}
        bare_only: set[str] = set()
        for kind in kinds:
            patterns = fk.patterns_for(row["doc_type"], kind)
            bare = fk.BARE.get(f"{row['doc_type']}|{kind}")
            rx = [fk.compiled(p) for p in patterns]
            others = [fk.compiled(p) for p in patterns if p != bare]
            hits = [(n, h) for n, h in found if any(r.match(h) for r in rx)]
            if hits:
                lines[kind] = tuple(n for n, _ in hits)
                if bare and not any(r.match(h) for _, h in hits for r in others):
                    bare_only.add(kind)
        out.append(
            Doc(row["id"], row["doc_type"], row["text_key"], stratum, kinds, lines, frozenset(bare_only))
        )
    return out


def census(docs: list[Doc]) -> dict[str, Any]:
    strata: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    kinds: dict[str, tuple[str, ...]] = {}
    for d in docs:
        strata[d.stratum]["documents"] += 1
        kinds[d.stratum] = d.kinds
        for kind in d.lines:
            strata[d.stratum][kind] += 1
    return {
        "status": "A check, not a decision: the list of D-025 was fixed from the guidelines, and no share"
        " decides a pair. Over the whole corpus; no per-split or per-country count.",
        "strata": {
            s: {"documents": c["documents"], "with_heading": {k: c[k] for k in kinds[s]}}
            for s, c in sorted(strata.items())
        },
    }


def item(d: Doc, kind: str, why: str) -> dict[str, Any]:
    return {
        "id": d.id,
        "doc_type": d.doc_type,
        "kind": kind,
        "drawn_as": why,
        "text_key": d.text_key,
        "heading_lines": list(d.lines.get(kind, ())),
    }


def audit_draw(docs: list[Doc]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    pairs = sorted({(d.doc_type, k) for d in docs for k in d.kinds})  # the list's 25 pairs
    for doc_type, kind in pairs:
        found = [d for d in docs if d.doc_type == doc_type and kind in d.lines]
        for d in draw.ordered(f"frame-audit|{doc_type}|{kind}", found, key=lambda x: x.id)[:MATCHED]:
            items.append(item(d, kind, "matched"))
    for key in sorted(fk.BARE):
        doc_type, kind = key.split("|")
        found = [d for d in docs if d.doc_type == doc_type and kind in d.bare_only]
        for d in draw.ordered(f"frame-audit-bare|{key}", found, key=lambda x: x.id)[:BARE]:
            items.append(item(d, kind, f"bare:{fk.BARE[key]}"))
    misses = [(d, k) for d in docs for k in d.kinds if k not in d.lines]
    for d, k in draw.ordered("frame-audit-miss", misses, key=lambda x: f"{x[0].id}|{x[1]}")[:MISSES]:
        items.append(item(d, k, "miss"))
    return {
        "about": "The (e) precision audit's items (D-025, step 3), drawn by the SHA-256 of"
        f" 20261216|<purpose>|<id>: {MATCHED} matched documents per pair, {BARE} per bare pattern, {MISSES}"
        " misses. Ids and line numbers only.",
        "items": items,
    }


def audit_record(draw_file: dict[str, Any], verdicts: list[dict[str, str]]) -> dict[str, Any]:
    """Counts of the audit: for a matched or bare item, is the body under the heading the kind's section;
    for a miss, does the document have the section under another heading."""
    by_key = {(v["id"], v["kind"], v["drawn_as"]): v["verdict"] for v in verdicts}
    rows = []
    for it in draw_file["items"]:
        verdict = by_key[(it["id"], it["kind"], it["drawn_as"])]
        rows.append({k: it[k] for k in ("id", "doc_type", "kind", "drawn_as")} | {"verdict": verdict})
    tally: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    for r in rows:
        group = r["drawn_as"] if r["drawn_as"] != "matched" else f"matched:{r['doc_type']}|{r['kind']}"
        tally[group][r["verdict"]] += 1
    return {"items": rows, "counts": {g: dict(sorted(c.items())) for g, c in sorted(tally.items())}}


def write(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--check", action="store_true")
    how.add_argument("--audit-draw", action="store_true")
    how.add_argument("--audit-record", type=Path, metavar="VERDICTS")
    args = parser.parse_args()
    if args.audit_record:
        payload = audit_record(
            json.loads(DRAW.read_text(encoding="utf-8")), json.loads(args.audit_record.read_text())
        )
        write(AUDIT, payload)
        for group, counts in payload["counts"].items():
            print(f"{group:60} {counts}")
        return 0
    docs = documents()
    if args.check:
        payload = census(docs)
        write(CHECK, payload)
        for s, cell in payload["strata"].items():
            n = cell["documents"]
            print(f"{s:40} n={n:<4} " + " ".join(f"{k}={v / n:.0%}" for k, v in cell["with_heading"].items()))
        return 0
    payload = audit_draw(docs)
    write(DRAW, payload)
    print(
        f"{len(payload['items'])} items: " + str(collections.Counter(i["drawn_as"] for i in payload["items"]))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
