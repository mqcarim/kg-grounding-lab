"""The gold sample (D-010, D-013): the sampling frame, the stratified draw, the labelling file, and the
samples kept under ``data/er``.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from kglab.er.cluster import THRESHOLD_WEIGHT
from kglab.er.model import SEED
from kglab.er.names import normalise_name
from kglab.er.records import EXACT_METHOD, RULE_METHODS, NameRecord, ScoredPair
from kglab.er.rules import comparable, in_frame

SAMPLE_ID = f"er-gold-{SEED}"  # version 1's labelled sample (D-010, D-012), now development data (D-013)

# Strata of the sampling frame and how many pairs each gives the first draw (D-010).
WEIGHT_STRATA = (
    ("w<-5", -math.inf, -5.0),
    ("w-5..0", -5.0, 0.0),
    ("w0..t", 0.0, THRESHOLD_WEIGHT),  # t: the cluster threshold as a match weight
    ("wt..10", THRESHOLD_WEIGHT, 10.0),
    ("w>=10", 10.0, math.inf),
)
EXACT_STRATUM = "exact-name"
RULE_STRATUM = "rule"  # canonical-name and short-form pairs: decided by rule, names written differently
UNSCORED_SIMILAR = "unscored-similar"  # never scored, comparable, word Jaccard >= 0.5
UNSCORED_CANNOT_LINK = "unscored-cannot-link"  # never scored because of the cannot-link rule, Jaccard >= 0.5
UNSCORED_OTHER = "unscored-other"  # never scored, sharing at least one word
UNSCORED = (UNSCORED_SIMILAR, UNSCORED_CANNOT_LINK, UNSCORED_OTHER)
SAMPLE_SIZES: dict[str, int] = {  # version 1's first draw (D-010)
    **{name: 40 for name, _, _ in WEIGHT_STRATA},
    EXACT_STRATUM: 20,
    UNSCORED_SIMILAR: 40,
    UNSCORED_CANNOT_LINK: 20,
    UNSCORED_OTHER: 20,
}
HOLDOUT_SIZES: dict[str, int] = {  # version 2's holdout draw, fixed before it (D-013)
    "w<-5": 80,
    "w-5..0": 60,
    "w0..t": 40,
    "wt..10": 60,
    "w>=10": 20,
    EXACT_STRATUM: 20,
    RULE_STRATUM: 60,
    UNSCORED_SIMILAR: 60,
    UNSCORED_CANNOT_LINK: 30,
    UNSCORED_OTHER: 30,
}
TOPUP_SIZES: dict[str, int] = dict.fromkeys(HOLDOUT_SIZES, 20)
SIMILAR_JACCARD = 0.5
REPEATS = 30  # pairs shown twice, blind, for intra-rater agreement
REPEAT_GAP = 100  # a repeat comes at least this many pairs after its original


@dataclass(frozen=True)
class Candidate:
    pair_id: str
    left: str
    right: str
    stratum: str
    stratum_size: int  # pairs in the stratum of the frame
    match_weight: float | None  # None for exact-name and unscored pairs


def weight_stratum(weight: float) -> str:
    for name, lo, hi in WEIGHT_STRATA:
        if lo <= weight < hi:
            return name
    raise AssertionError(weight)  # pragma: no cover - the strata cover every float


def pair_id(left: str, right: str) -> str:
    return "p-" + hashlib.sha256(f"{left}|{right}".encode()).hexdigest()[:12]


def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa | sb else 0.0


def frame(
    records: Sequence[NameRecord], pairs: Sequence[ScoredPair]
) -> dict[str, list[tuple[str, str, float | None]]]:
    """Every pair the evaluation can see, by stratum: (left, right, match weight).

    Scored pairs by match weight; exact-name pairs; and pairs never scored that share a word, split by rules
    that do not depend on the model. Pairs sharing no word are outside the frame: recall is measured among
    pairs that share a word (D-010).
    """
    out: dict[str, list[tuple[str, str, float | None]]] = defaultdict(list)
    seen = set()
    for p in sorted(pairs, key=lambda s: (s.left, s.right)):
        if p.method in RULE_METHODS:
            stratum = EXACT_STRATUM if p.method == EXACT_METHOD else RULE_STRATUM
        else:
            stratum = weight_stratum(p.match_weight or 0.0)
        out[stratum].append((p.left, p.right, p.match_weight))
        seen.add((p.left, p.right))
    features = {r.record_id: r.features() for r in records}
    for a, b in combinations(sorted(features), 2):
        fa, fb = features[a], features[b]
        if (a, b) in seen or not in_frame(fa, fb) or set(fa["frame_tokens"]).isdisjoint(fb["frame_tokens"]):
            continue
        similar = _jaccard(fa["frame_tokens"], fb["frame_tokens"]) >= SIMILAR_JACCARD
        if similar and not comparable(fa, fb):
            out[UNSCORED_CANNOT_LINK].append((a, b, None))
        elif similar:
            out[UNSCORED_SIMILAR].append((a, b, None))
        else:
            out[UNSCORED_OTHER].append((a, b, None))
    return dict(out)


def sample_candidates(  # noqa: PLR0913 - every option is keyword-only
    records: Sequence[NameRecord],
    pairs: Sequence[ScoredPair],
    *,
    sizes: dict[str, int] | None = None,
    seed: int = SEED,
    exclude: frozenset[str] = frozenset(),
    outside: frozenset[str] = frozenset(),
) -> list[Candidate]:
    """A stratified sample of the frame, without replacement, reproducible from the seed.

    ``exclude`` holds pair ids already drawn, for a top-up: they stay in the population but cannot be drawn
    again. ``outside`` holds pair ids that are not in the population at all: a holdout sample leaves out the
    development pairs (D-013). A stratum's size is its size in the population.
    """
    sizes = SAMPLE_SIZES if sizes is None else sizes
    rng = random.Random(seed)
    out: list[Candidate] = []
    strata = frame(records, pairs)
    for name in sorted(strata):
        members = [m for m in strata[name] if pair_id(m[0], m[1]) not in outside]
        eligible = [m for m in members if pair_id(m[0], m[1]) not in exclude]
        drawn = rng.sample(eligible, min(sizes.get(name, 0), len(eligible)))
        out += [Candidate(pair_id(a, b), a, b, name, len(members), w) for a, b, w in drawn]
    return out


def labelling_file(
    candidates: Sequence[Candidate],
    records: Sequence[NameRecord],
    *,
    seed: int = SEED,
    repeats: int = REPEATS,
    sample_id: str = SAMPLE_ID,
) -> list[dict[str, Any]]:
    """What the labeller sees, in order: each pair's two records, sides shuffled, with no score.

    ``repeats`` pairs whose names differ come back once more, sides swapped, at least ``REPEAT_GAP`` pairs
    after the first showing, for intra-rater agreement.
    """
    rng = random.Random(seed + 1)
    by_id = {r.record_id: r for r in records}

    def side(rid: str) -> dict[str, Any]:
        r = by_id[rid]
        return {
            "name": r.name,
            "ref": r.ref,
            "publisher": r.source,
            "country": r.country,
            "roles": list(r.roles),
            "mentions": r.mentions,
            "projects": list(r.titles),
        }

    rows: list[dict[str, Any]] = []
    for c in candidates:
        a, b = (c.left, c.right) if rng.random() < 0.5 else (c.right, c.left)
        rows.append(
            {"sample_id": sample_id, "pair_id": c.pair_id, "repeat": False, "a": side(a), "b": side(b)}
        )
    rng.shuffle(rows)
    n = len(rows)
    eligible = [
        i for i, row in enumerate(rows[: max(0, n - REPEAT_GAP)])
        if normalise_name(row["a"]["name"] or "") != normalise_name(row["b"]["name"] or "")
    ]  # fmt: skip
    keyed: list[tuple[float, dict[str, Any]]] = [(float(i), row) for i, row in enumerate(rows)]
    for i in sorted(rng.sample(eligible, min(repeats, len(eligible)))):
        again = {**rows[i], "repeat": True, "a": rows[i]["b"], "b": rows[i]["a"]}
        keyed.append((rng.uniform(i + REPEAT_GAP, n), again))
    return [row for _, row in sorted(keyed, key=lambda kr: kr[0])]


@dataclass(frozen=True)
class Sample:
    """A gold sample: its folder under ``data/er``, its id, its seed and its first draw's sizes."""

    folder: str
    sample_id: str
    seed: int
    sizes: dict[str, int]
    development: str | None  # the folder of the sample whose pairs this one leaves out of its population


V1 = Sample("gold", SAMPLE_ID, SEED, SAMPLE_SIZES, None)  # version 1's sample, development data from D-013
V2_SEED = 20261215
V2 = Sample("gold-v2", f"er-gold-v2-{V2_SEED}", V2_SEED, HOLDOUT_SIZES, V1.folder)  # the holdout (D-013)
SAMPLES = (V1, V2)
CURRENT = V2  # the sample the sampling commands draw, and the one the explorer reports
GOLD_DIR = CURRENT.folder
CANDIDATES = "candidates.jsonl"  # what the labeller sees
DESIGN = "design.jsonl"  # each drawn pair's stratum and the stratum's size; never shown to the labeller
LABELS = "labels.jsonl"  # the gold labels: the labelling tool's format (D-012: two AI models agreeing)


class FrozenSampleError(RuntimeError):
    """The gold candidates exist (or are labelled) and would be redrawn, or a top-up has nothing to add to."""
