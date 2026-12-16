"""The recall addendum to D-013, as D-019 fixes it: which never-scored pairs are labelled.

Two strata of version 2's frame were never scored and stand behind few labels: ``unscored-other`` (67,534
pairs that share a word, behind 30 labels) and ``unscored-cannot-link`` (1,113 pairs the cannot-link rule kept
from the model). The addendum draws :data:`OTHER_N` pairs of the first, proportionally over six sub-strata so
every pair has the same chance, and takes the second whole. Its population is D-013's: the frame less the
development pairs of version 1; the 30 pairs D-013 drew from ``unscored-other`` are not drawn again.

It reads only the committed outputs of the frozen resolver (``data/er/records.jsonl``, ``pairs.jsonl``
and ``clusters.jsonl``) and the two earlier designs, so the draw is the same on every machine. ``gold-v2`` is
never written.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from kglab.er.io import read_jsonl, read_pairs, read_records
from kglab.er.records import NameRecord, ScoredPair
from kglab.er.sample import (
    DESIGN,
    UNSCORED_CANNOT_LINK,
    UNSCORED_OTHER,
    V1,
    V2,
    Candidate,
    _jaccard,
    frame,
    labelling_file,
    pair_id,
)

SEED = 20261216
SAMPLE_ID = f"er-gold-v2-addendum-{SEED}"
FOLDER = "gold-v2-addendum"
OTHER_N = 3_500
BANDS = ((0.0, 0.2, "j<0.2"), (0.2, 0.4, "j0.2..0.4"), (0.4, 1.01, "j>=0.4"))


def band(jaccard: float) -> str:
    for lo, hi, name in BANDS:
        if lo <= jaccard < hi:
            return name
    raise AssertionError(jaccard)  # pragma: no cover - the bands cover [0, 1]


def substratum(fa: dict[str, Any], fb: dict[str, Any]) -> str:
    """Same specific country or not, by Jaccard band of version 1's core-name words: rules with no model."""
    same = fa["country_key"] is not None and fa["country_key"] == fb["country_key"]
    jaccard = _jaccard(fa["frame_tokens"], fb["frame_tokens"])
    return f"{'same-country' if same else 'other-country'}/{band(jaccard)}"


def allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """``n`` shared out in proportion to ``sizes`` by largest remainder (ties by name), never above a size."""
    total = sum(sizes.values())
    quotas = {k: n * v / total for k, v in sizes.items()}
    out = {k: int(q) for k, q in quotas.items()}
    for k in sorted(sizes, key=lambda k: (-(quotas[k] - out[k]), k))[: n - sum(out.values())]:
        out[k] += 1
    return {k: min(v, sizes[k]) for k, v in sorted(out.items())}


@dataclass(frozen=True)
class Drawn:
    pair_id: str
    left: str
    right: str
    stratum: str
    substratum: str | None
    stratum_size: int  # the stratum's pairs in D-013's population
    substratum_size: int | None  # the sub-stratum's pairs that could be drawn
    same_cluster: bool


def draw(
    records: Sequence[NameRecord],
    pairs: Sequence[ScoredPair],
    found: dict[str, str],
    *,
    development: frozenset[str],
    drawn_before: frozenset[str],
) -> tuple[list[Drawn], dict[str, Any]]:
    """The addendum's pairs and the counts D-019 records."""
    strata = frame(records, pairs)
    features = {r.record_id: r.features() for r in records}

    def population(name: str) -> list[tuple[str, str]]:
        return sorted((a, b) for a, b, _ in strata.get(name, []) if pair_id(a, b) not in development)

    other = population(UNSCORED_OTHER)
    groups: dict[str, list[tuple[str, str]]] = {}
    for a, b in other:
        if pair_id(a, b) not in drawn_before:
            groups.setdefault(substratum(features[a], features[b]), []).append((a, b))
    sizes = {k: len(v) for k, v in groups.items()}
    quota = allocate(sizes, OTHER_N)
    out: list[Drawn] = []
    for name in sorted(groups):
        rng = random.Random(f"{SEED}-{name}")
        for a, b in sorted(rng.sample(groups[name], quota[name])):
            out.append(
                Drawn(
                    pair_id(a, b), a, b, UNSCORED_OTHER, name, len(other), sizes[name], found[a] == found[b]
                )
            )
    cannot = population(UNSCORED_CANNOT_LINK)
    out += [
        Drawn(pair_id(a, b), a, b, UNSCORED_CANNOT_LINK, None, len(cannot), None, found[a] == found[b])
        for a, b in cannot
    ]
    counts = {
        "sample_id": SAMPLE_ID,
        "seed": SEED,
        "population": {UNSCORED_OTHER: len(other), UNSCORED_CANNOT_LINK: len(cannot)},
        "drawn_before": sum(pair_id(a, b) in drawn_before for a, b in other),
        "substrata": dict(sorted(sizes.items())),
        "allocation": quota,
        "pairs": len(out),
        "same_cluster": sum(d.same_cluster for d in out),
        "bands": [list(b) for b in BANDS],
    }
    return out, counts


def load(
    er_dir: Path,
) -> tuple[list[NameRecord], list[ScoredPair], dict[str, str], frozenset[str], frozenset[str]]:
    """The frozen resolver's outputs, the development pairs (version 1) and what D-013 drew."""
    records = read_records(er_dir / "records.jsonl")
    pairs = read_pairs(er_dir / "pairs.jsonl")
    found = {r["record_id"]: r["cluster"] for r in read_jsonl(er_dir / "clusters.jsonl")}
    development = frozenset(d["pair_id"] for d in read_jsonl(er_dir / V1.folder / DESIGN))
    before = frozenset(d["pair_id"] for d in read_jsonl(er_dir / V2.folder / DESIGN))
    return records, pairs, found, development, before


def batches(drawn: Sequence[Drawn], records: Sequence[NameRecord]) -> list[list[dict[str, Any]]]:
    """What raters see, in order: D-013's labelling rows, no repeats, shuffled and sides swapped by seed."""
    candidates = [Candidate(d.pair_id, d.left, d.right, d.stratum, d.stratum_size, None) for d in drawn]
    rows = labelling_file(candidates, records, seed=SEED, repeats=0, sample_id=SAMPLE_ID)
    for row in rows:
        row.pop("repeat")  # D-019: no pair is shown twice, and the flag is gone
    return [rows]


def summary_of(counts: dict[str, Any], drawn: Sequence[Drawn]) -> dict[str, Any]:
    return {**counts, "by_stratum": dict(sorted(Counter(d.stratum for d in drawn).items()))}


SHEET = 100  # name pairs are short; a sheet is read whole in one session


def rendered(drawn: Sequence[Drawn], counts: dict[str, Any], records: Sequence[NameRecord]) -> dict[str, str]:
    """Every file of the draw, by path inside the addendum folder, as :func:`write_all` writes them."""
    design = "".join(json.dumps(asdict(d), sort_keys=True) + "\n" for d in drawn)
    files = {
        DESIGN: design,
        "draw.json": json.dumps(summary_of(counts, drawn), indent=2, sort_keys=True) + "\n",
    }
    rows = [row for batch in batches(drawn, records) for row in batch]
    for k in range(0, len(rows), SHEET):
        name = f"sheet-{k // SHEET + 1:02d}"
        items = [{"n": n, **row} for n, row in enumerate(rows[k : k + SHEET], start=k + 1)]
        body = {"sheet": name, "items": len(items), "label_each_pair_by_its_id": items}
        files[f"sheets/{name}.json"] = json.dumps(body, ensure_ascii=False, indent=2) + "\n"
    return files


def rated(folder: Path) -> list[Path]:
    """Answers already written: once any exists, the draw is frozen."""
    return sorted(folder.glob("rounds/*/sheet-*.jsonl"))


def write_all(files: dict[str, str], folder: Path) -> None:
    for old in (folder / "sheets").glob("sheet-*.json"):
        old.unlink()
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def differences(files: dict[str, str], folder: Path) -> list[str]:
    out = [
        n
        for n, t in sorted(files.items())
        if not (folder / n).is_file() or (folder / n).read_text(encoding="utf-8") != t
    ]
    extra = {f"sheets/{p.name}" for p in (folder / "sheets").glob("sheet-*.json")} - set(files)
    return out + sorted(extra)
