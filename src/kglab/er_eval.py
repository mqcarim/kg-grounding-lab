"""Evaluate organisation entity resolution against the gold labels (D-010, D-012).

The estimate is design-based. Stratum h of the frame holds N_h pairs; n_h of them were drawn at random and
labelled, so each labelled pair stands for N_h / n_h pairs of its stratum. Weighted counts of true positives,
false positives and false negatives give precision, recall and F1 over the whole frame, not just over the
sample, which over-draws the rare strata on purpose.

The prediction scored is the one frozen in the design file at draw time: whether the two records ended in one
cluster. That is what the graph uses, so chains and the cluster rules count, not just the pair's own score.

"unsure" labels are left out of the main estimate and bound it: once counted as "same", once as "different".
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from kglab import er

LABELS = ("same", "different", "unsure")
BOOTSTRAP = 2000  # stratified bootstrap resamples for the 95% intervals
ENOUGH_SAME = 100  # fewer labelled "same" pairs than this, or
ENOUGH_DIFFERENT = 150  # fewer "different" ones, and a top-up is due (D-010)
REPORT = "evaluation.json"  # written next to the labels
PR_WEIGHTS = (-5.0, -2.5, 0.0, 2.5, er.THRESHOLD_WEIGHT, 6.0, 8.0, 10.0, 12.0)  # match weights (bits)

Unsure = Literal["drop", "same", "different"]


class LabelError(ValueError):
    """The labels do not fit the sample: wrong sample, unknown pair, unknown label or a duplicate."""


@dataclass(frozen=True)
class Labelled:
    pair_id: str
    stratum: str
    stratum_size: int  # N_h
    predicted_same: bool  # same cluster when the sample was drawn
    match_weight: float | None  # None for exact-name and unscored pairs
    label: str


def join(
    design: Sequence[dict[str, Any]], labels: Sequence[dict[str, Any]], sample_id: str = er.SAMPLE_ID
) -> tuple[list[Labelled], list[tuple[str, str]]]:
    """The labelled pairs, and the (first, repeat) label of each pair labelled twice. Strict: any label that
    does not fit the sample is an error, never skipped."""
    by_pair = {d["pair_id"]: d for d in design}
    seen: set[tuple[str, bool]] = set()
    first: dict[str, str] = {}
    again: dict[str, str] = {}
    for row in labels:
        where = f"label for {row.get('pair_id')!r}"
        if row.get("sample_id") != sample_id:
            msg = f"{where}: sample {row.get('sample_id')!r}, expected {sample_id!r}"
            raise LabelError(msg)
        if row.get("pair_id") not in by_pair:
            msg = f"{where}: not a pair of the sample"
            raise LabelError(msg)
        if row.get("label") not in LABELS:
            msg = f"{where}: label {row.get('label')!r} is not one of {LABELS}"
            raise LabelError(msg)
        key = (row["pair_id"], bool(row.get("repeat")))
        if key in seen:
            msg = f"{where}: labelled twice" + (" as a repeat" if key[1] else "")
            raise LabelError(msg)
        seen.add(key)
        (again if key[1] else first)[row["pair_id"]] = row["label"]
    items = [
        Labelled(
            pid,
            by_pair[pid]["stratum"],
            int(by_pair[pid]["stratum_size"]),
            bool(by_pair[pid]["same_cluster"]),
            by_pair[pid]["match_weight"],
            label,
        )
        for pid, label in sorted(first.items())
    ]
    repeats = [(first[pid], label) for pid, label in sorted(again.items()) if pid in first]
    return items, repeats


def _decided(label: str, unsure: Unsure) -> str | None:
    if unsure not in ("drop", "same", "different"):
        msg = f"unsure labels are dropped, or counted as same or different, not {unsure!r}"
        raise ValueError(msg)
    if label != "unsure":
        return label
    return None if unsure == "drop" else unsure


def _ratio(a: float, b: float) -> float | None:
    return a / b if b > 0 else None


def estimate(
    items: Iterable[Labelled],
    *,
    unsure: Unsure = "drop",
    include: Callable[[str], bool] = lambda _s: True,
    predict: Callable[[Labelled], bool] = lambda it: it.predicted_same,
) -> dict[str, Any]:
    """Weighted TP, FP and FN over the strata ``include`` keeps; precision, recall and F1 from them."""
    by_stratum: dict[str, list[tuple[Labelled, str]]] = defaultdict(list)
    for it in items:
        decided = _decided(it.label, unsure)
        if include(it.stratum) and decided is not None:
            by_stratum[it.stratum].append((it, decided))
    tp = fp = fn = 0.0
    for members in by_stratum.values():
        weight = members[0][0].stratum_size / len(members)
        for it, label in members:
            said = predict(it)
            tp += weight * (said and label == "same")
            fp += weight * (said and label == "different")
            fn += weight * (not said and label == "same")
    precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
    f1 = None if precision is None or recall is None else _ratio(2 * precision * recall, precision + recall)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def bootstrap(
    items: Sequence[Labelled],
    *,
    resamples: int = BOOTSTRAP,
    seed: int = er.SEED,
    **options: Any,
) -> dict[str, tuple[float, float] | None]:
    """95% percentile intervals for precision, recall and F1, resampling within each stratum."""
    rng = random.Random(seed)
    strata: dict[str, list[Labelled]] = defaultdict(list)
    for it in items:
        strata[it.stratum].append(it)
    draws: dict[str, list[float]] = {"precision": [], "recall": [], "f1": []}
    for _ in range(resamples):
        resample = [it for name in sorted(strata) for it in rng.choices(strata[name], k=len(strata[name]))]
        found = estimate(resample, **options)
        for metric, values in draws.items():
            if found[metric] is not None:
                values.append(found[metric])
    out: dict[str, tuple[float, float] | None] = {}
    for metric, values in draws.items():
        values.sort()
        if len(values) < resamples / 2:  # mostly undefined: no interval worth stating
            out[metric] = None
        else:
            out[metric] = (
                values[int(0.025 * len(values))],
                values[min(len(values) - 1, int(0.975 * len(values)))],
            )
    return out


def recall_floor(items: Sequence[Labelled], **options: Any) -> float | None:
    """Recall if each stratum in which no missed match was seen had, in truth, the most the rule of three
    allows (3 / n_h of its pairs, the 95% bound when 0 of n_h are seen). A lower bound for recall."""
    found = estimate(items, **options)
    by_stratum: dict[str, list[Labelled]] = defaultdict(list)
    for it in items:
        if _decided(it.label, options.get("unsure", "drop")) is not None:
            by_stratum[it.stratum].append(it)
    extra = 0.0
    for members in by_stratum.values():
        if not any(not m.predicted_same for m in members):
            continue  # nothing here was predicted different: a miss here cannot be seen in the sample
        if any(
            not m.predicted_same and _decided(m.label, options.get("unsure", "drop")) == "same"
            for m in members
        ):
            continue  # a miss was seen and is in the estimate already
        extra += members[0].stratum_size * min(1.0, 3 / len(members))
    return _ratio(found["tp"], found["tp"] + found["fn"] + extra)


def precision_floor(items: Sequence[Labelled], **options: Any) -> float | None:
    """Precision if each stratum in which no false merge was seen held, in truth, the most the rule of three
    allows: 3 of its k merged pairs seen (or all k, if fewer), scaled to the frame as N_h / n_h. A lower bound
    for precision where the bootstrap has no false merge to resample. Added after the first scores (D-012)."""
    found = estimate(items, **options)
    unsure = options.get("unsure", "drop")
    include = options.get("include", lambda _s: True)
    by_stratum: dict[str, list[tuple[Labelled, str]]] = defaultdict(list)
    for it in items:
        decided = _decided(it.label, unsure)
        if include(it.stratum) and decided is not None:
            by_stratum[it.stratum].append((it, decided))
    extra = 0.0
    for members in by_stratum.values():
        merged = [label for it, label in members if it.predicted_same]
        if not merged or "different" in merged:
            continue  # nothing merged here, or a false merge was seen and is in the estimate already
        extra += members[0][0].stratum_size * min(len(merged), 3) / len(members)
    return _ratio(found["tp"], found["tp"] + found["fp"] + extra)


def kappa(pairs: Sequence[tuple[str, str]]) -> float | None:
    """Cohen's kappa over the three labels: intra-rater agreement between a pair's two showings."""
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(first[k] * second[k] for k in LABELS) / (n * n)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def pr_curve(items: Sequence[Labelled]) -> list[dict[str, Any]]:
    """Pairwise precision and recall if a pair were a match at or above each match weight (exact-name pairs
    always are, unscored pairs never): how the threshold trades one for the other, without clustering."""
    out = []
    for w in PR_WEIGHTS:

        def said(it: Labelled, w: float = w) -> bool:
            if it.stratum == er.EXACT_STRATUM:
                return True
            return it.match_weight is not None and it.match_weight >= w

        found = estimate(items, predict=said)
        out.append({"match_weight": w, "precision": found["precision"], "recall": found["recall"]})
    return out


def _not_exact(stratum: str) -> bool:
    return stratum != er.EXACT_STRATUM


def _scored(stratum: str) -> bool:
    return stratum not in er.UNSCORED


def evaluate(
    design: Sequence[dict[str, Any]],
    labels: Sequence[dict[str, Any]],
    *,
    sample_id: str = er.SAMPLE_ID,
    resamples: int = BOOTSTRAP,
) -> dict[str, Any]:
    """Every estimate D-010 pre-registers, as one JSON-ready report."""
    items, repeats = join(design, labels, sample_id)
    counts = Counter(it.label for it in items)
    drawn = Counter(d["stratum"] for d in design)
    labelled = Counter(it.stratum for it in items)

    def report(**options: Any) -> dict[str, Any]:
        return {
            **estimate(items, **options),
            "ci95": bootstrap(items, resamples=resamples, **options),
            "recall_floor_rule_of_three": recall_floor(items, **options),
            "precision_floor_rule_of_three": precision_floor(items, **options),
            # the same section with every unsure label counted one way, then the other (D-010)
            "unsure_as_same": estimate(items, unsure="same", **options),
            "unsure_as_different": estimate(items, unsure="different", **options),
        }

    return {
        "sample_id": sample_id,
        "pairs_drawn": len(design),
        "pairs_labelled": len(items),
        "labels": {k: counts[k] for k in LABELS},
        "headline_without_exact_names": report(include=_not_exact),
        "all_strata": report(),
        "scored_strata_only": report(include=_scored),  # recall given the blocking rules
        "unsure_as_same": estimate(items, unsure="same"),
        "unsure_as_different": estimate(items, unsure="different"),
        "intra_rater": {"repeats": len(repeats), "kappa": kappa(repeats)},
        "pr_curve": pr_curve(items),
        "by_stratum": {
            name: {
                "frame": next(int(d["stratum_size"]) for d in design if d["stratum"] == name),
                "drawn": drawn[name],
                "labelled": labelled[name],
                "same": sum(it.stratum == name and it.label == "same" for it in items),
            }
            for name in sorted(drawn)
        },
        "topup_due": counts["same"] < ENOUGH_SAME or counts["different"] < ENOUGH_DIFFERENT,
    }
