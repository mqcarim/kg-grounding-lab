"""Files: JSON Lines rows written and read back as records, pairs and candidates."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from kglab.er.records import NameRecord, ScoredPair
from kglab.er.sample import Candidate


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def as_row(obj: NameRecord | ScoredPair | Candidate) -> dict[str, Any]:
    row = asdict(obj)
    return {k: list(v) if isinstance(v, tuple) else v for k, v in row.items()}


def read_records(path: Path) -> list[NameRecord]:
    return [
        NameRecord(**{**r, "roles": tuple(r["roles"]), "titles": tuple(r["titles"])})
        for r in read_jsonl(path)
    ]


def read_pairs(path: Path) -> list[ScoredPair]:
    return [ScoredPair(**r) for r in read_jsonl(path)]
