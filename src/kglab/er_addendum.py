"""The recall addendum's key and estimates (D-019). Every number here is post hoc: D-013's verdict stands.

**The key.** Each pair has two AI labels, round 1 Claude Sonnet 5.5 and round 2 Claude Opus 5.5, each blind to
the other and to every score. Agree gives the label; differ gives *unsure* (D-013's rule). A round must label
every pair of the draw exactly once, with the fields ``PROMPT.md`` asks for, or nothing is keyed.

**The cells.** D-013's design stays, except for its two never-scored strata:

- ``unscored-other``: its 67,534 pairs are the 30 D-013 drew, taken whole with their gold-v2 labels, and the
  other 67,504 in the six sub-strata the addendum drew from (N_h pairs each, n_h labelled);
- ``unscored-cannot-link``: all 1,113 pairs, labelled by the addendum. D-013's 30 labels of them are compared
  with the addendum's, not used.

**The estimates.** The design-based point estimate is D-013's (:func:`kglab.er_eval.estimate`) over these
cells: unsure pairs left out, then counted as same, then as different. Then three statements of uncertainty:

1. *Jeffreys.* In each cell the match rate has the posterior Beta(s + 1/2, n - s + 1/2); 100,000 draws give
   each cell N_h x rate matches. It is stated twice, as D-019 says "for each stratum and sub-stratum": with
   the addendum's six sub-strata pooled into one cell (its draw is proportional, so every pair of the 67,504
   had the same chance), and with each sub-stratum a cell. The second is the stricter: each empty cell's
   prior adds about N_h / 2n_h matches, all missed, whatever the labels say. A match is a miss unless the
   resolver put its two records in one cluster. Where the cell's labelled pairs are all predicted one way,
   its matches go that way; where they are mixed, the share caught has its own Jeffreys posterior,
   Beta(caught + 1/2, missed + 1/2).
   *Post-hoc implementation note:* D-019 names only the match-rate Beta; the share caught is what turns
   matches into recall in the cells where the prediction is mixed, and a cell with no pair predicted same
   counts every match as missed.
2. *Exact bound.* A cell with no match among its n labelled pairs could hold up to N_h (1 - 0.05^(1/n)) of
   them (the exact one-sided 95% bound); D-019 states it for ``unscored-other`` whole, whose pairs all had the
   same chance, and recall falls to its floor if every such match was missed.
3. *Clustered.* Pairs that share a record are not independent. A pair belongs to the resolver cluster of its
   left record; the clusters, with all their pairs, are resampled with replacement within each cell, 2,000
   times. Like D-013's bootstrap, cells taken whole are resampled too.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from kglab import er_eval
from kglab.er.addendum import SAMPLE_ID, SEED
from kglab.er.sample import EXACT_STRATUM, UNSCORED_CANNOT_LINK, UNSCORED_OTHER
from kglab.er_eval import Labelled

ROUNDS = {"round-1": "claude-sonnet-5-5", "round-2": "claude-opus-5-5"}  # D-019, as D-013
LABELS = ("same", "different", "unsure")
CONFIDENCES = ("high", "medium", "low")
FIELDS = frozenset({"sample_id", "pair_id", "label", "confidence", "note", "labeller", "guide_version"})
GUIDE_VERSION = 2
DRAWS = 100_000  # Jeffreys posterior draws
BOOTSTRAP = 2_000  # clustered resamples
TARGET = 0.60  # D-010's recall target: below it, the README says so (D-019)
DRAWN_BY_D013 = f"{UNSCORED_OTHER}/drawn-by-D-013"  # the 30 pairs D-013 drew, a cell taken whole
LABELS_FILE = "labels.jsonl"
REPORT = "evaluation.json"


class AnswerError(ValueError):
    """A round that does not label every pair of the draw exactly once, as PROMPT.md asks."""


# ---------------------------------------------------------------------------------------------- the key


def read_round(directory: Path, pair_ids: Iterable[str], labeller: str) -> dict[str, dict[str, Any]]:
    """One round's answers by pair, checked strictly: every pair once, every field as asked, nothing else."""
    wanted = set(pair_ids)
    got: dict[str, dict[str, Any]] = {}
    files = sorted(directory.glob("sheet-*.jsonl"))
    if not files:
        msg = f"{directory}: no answers"
        raise AnswerError(msg)
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            where = f"{directory.name}/{path.name}:{n}"
            problem = _problem(row, labeller)
            if problem:
                msg = f"{where}: {problem}"
                raise AnswerError(msg)
            if row["pair_id"] in got:
                msg = f"{where}: pair {row['pair_id']} labelled twice"
                raise AnswerError(msg)
            got[row["pair_id"]] = row
    missing, extra = sorted(wanted - set(got)), sorted(set(got) - wanted)
    if missing or extra:
        msg = f"{directory}: {len(missing)} pair(s) of the draw not labelled, {len(extra)} not of the draw"
        raise AnswerError(msg)
    return got


def _problem(row: dict[str, Any], labeller: str) -> str | None:
    if set(row) != FIELDS:
        return f"fields {sorted(row)}, expected {sorted(FIELDS)}"
    checks = (
        (row["sample_id"] == SAMPLE_ID, f"sample {row['sample_id']!r}, expected {SAMPLE_ID!r}"),
        (row["label"] in LABELS, f"label {row['label']!r} is not one of {LABELS}"),
        (row["confidence"] in CONFIDENCES, f"confidence {row['confidence']!r} is not one of {CONFIDENCES}"),
        (row["guide_version"] == GUIDE_VERSION, f"guide version {row['guide_version']!r}, expected 2"),
        (row["labeller"] == labeller, f"labeller {row['labeller']!r}, expected {labeller!r}"),
        (bool(str(row["note"]).strip()), "no note"),
    )
    return next((msg for ok, msg in checks if not ok), None)


def key(one: dict[str, dict[str, Any]], two: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """D-013's rule: agree gives the label, differ gives unsure. One row per pair, by pair id."""
    return [
        {
            "sample_id": SAMPLE_ID,
            "pair_id": pid,
            "label": one[pid]["label"] if one[pid]["label"] == two[pid]["label"] else "unsure",
            "round_1": one[pid]["label"],
            "round_2": two[pid]["label"],
            "labelled_by": "ai-consensus",
            "guide_version": GUIDE_VERSION,
        }
        for pid in sorted(one)
    ]


# -------------------------------------------------------------------------------------------- the cells


def cells(
    v2_design: Sequence[dict[str, Any]],
    v2_labels: Sequence[dict[str, Any]],
    design: Sequence[dict[str, Any]],
    keyed: Sequence[dict[str, Any]],
) -> list[Labelled]:
    """D-013's labelled pairs with its two never-scored strata replaced by the addendum's, as the module says.
    Each item's ``stratum`` is its cell and ``stratum_size`` the cell's N_h."""
    first = {r["pair_id"]: r["label"] for r in v2_labels if not r.get("repeat")}
    out: list[Labelled] = []
    for d in v2_design:
        if d["stratum"] == UNSCORED_CANNOT_LINK:
            continue  # census in the addendum
        cell, size = d["stratum"], int(d["stratum_size"])
        if cell == UNSCORED_OTHER:
            cell, size = DRAWN_BY_D013, sum(x["stratum"] == UNSCORED_OTHER for x in v2_design)
        pid = d["pair_id"]
        out.append(Labelled(pid, cell, size, bool(d["same_cluster"]), d["match_weight"], first[pid]))
    label = {r["pair_id"]: r["label"] for r in keyed}
    for d in design:
        if d["stratum"] == UNSCORED_OTHER:
            cell, size = f"{UNSCORED_OTHER}/{d['substratum']}", int(d["substratum_size"])
        else:
            cell, size = d["stratum"], int(d["stratum_size"])
        out.append(Labelled(d["pair_id"], cell, size, bool(d["same_cluster"]), None, label[d["pair_id"]]))
    return out


def _addendum_drawn(cell: str) -> bool:
    """A sub-stratum of ``unscored-other`` that the addendum drew from."""
    return cell.startswith(f"{UNSCORED_OTHER}/") and cell != DRAWN_BY_D013


def pooled(items: Iterable[Labelled]) -> list[Labelled]:
    """The addendum's six sub-strata of ``unscored-other`` as one cell, of their summed size."""
    items = list(items)
    drawn = [it for it in items if _addendum_drawn(it.stratum)]
    size = sum({it.stratum: it.stratum_size for it in drawn}.values())
    name = f"{UNSCORED_OTHER}/drawn-by-addendum"
    return [replace(it, stratum=name, stratum_size=size) if it in drawn else it for it in items]


def _not_exact(cell: str) -> bool:
    return cell != EXACT_STRATUM


def _by_cell(
    items: Iterable[Labelled], unsure: er_eval.Unsure, include: Callable[[str], bool]
) -> dict[str, list[tuple[Labelled, str]]]:
    out: dict[str, list[tuple[Labelled, str]]] = defaultdict(list)
    for it in items:
        decided = er_eval._decided(it.label, unsure)
        if include(it.stratum) and decided is not None:
            out[it.stratum].append((it, decided))
    return out


# ------------------------------------------------------------------------------------------ the estimates


def jeffreys(
    items: Sequence[Labelled],
    *,
    draws: int = DRAWS,
    seed: int = SEED,
    unsure: er_eval.Unsure = "drop",
    include: Callable[[str], bool] = _not_exact,
) -> dict[str, Any]:
    """Recall's posterior from each cell's Jeffreys Beta on its match rate (see the module): median, 95%."""
    rng = random.Random(f"{seed}-jeffreys")
    plan = []
    for name in sorted(by := _by_cell(items, unsure, include)):
        members = by[name]
        n = len(members)
        s = sum(label == "same" for _, label in members)
        caught = sum(label == "same" and it.predicted_same for it, label in members)
        said = [it.predicted_same for it, _ in members]
        plan.append((members[0][0].stratum_size, n, s, caught, all(said), any(said)))
    recalls = []
    for _ in range(draws):
        tp = fn = 0.0
        for size, n, s, caught, all_said, any_said in plan:
            matches = size * rng.betavariate(s + 0.5, n - s + 0.5)
            if all_said:
                share = 1.0
            elif not any_said or s == 0:
                share = 0.0  # nothing here predicted same, or no match seen: every match counts as missed
            else:
                share = rng.betavariate(caught + 0.5, s - caught + 0.5)
            tp += matches * share
            fn += matches * (1 - share)
        recalls.append(tp / (tp + fn))
    recalls.sort()
    return {
        "draws": draws,
        "recall_median": recalls[draws // 2],
        "recall_ci95": [recalls[int(0.025 * draws)], recalls[min(draws - 1, int(0.975 * draws))]],
    }


def zero_bound(size: int, n: int, level: float = 0.95) -> float:
    """The most matches a part of N pairs can hold, at ``level``, when none of n drawn at random is one."""
    return float(size * (1 - (1 - level) ** (1 / n)))


def recall_floor(
    items: Sequence[Labelled], *, unsure: er_eval.Unsure = "drop", include: Callable[[str], bool] = _not_exact
) -> dict[str, Any]:
    """D-019's bound on X, the true matches *missed* in the drawn part of ``unscored-other``: if none of its
    labelled pairs is a missed match, it could still hold :func:`zero_bound` of them. Recall then, with the
    estimate's own true and false negatives. None when a missed match was seen there.

    *Post-hoc interpretation:* D-019 states the bound for "none of the 3,500 pairs is a match"; the quantity
    it bounds is X, the matches missed. A match the resolver caught is not a miss, so it leaves the bound
    standing (it counts as one of the n pairs that are not a missed match); ``matches_seen`` reports it."""
    found = er_eval.estimate(items, unsure=unsure, include=include)
    by = _by_cell(items, unsure, include)
    drawn = [(it, label) for name, m in by.items() if _addendum_drawn(name) for it, label in m]
    size = sum(m[0][0].stratum_size for name, m in by.items() if _addendum_drawn(name))
    seen = sum(label == "same" for _, label in drawn)
    missed = sum(label == "same" and not it.predicted_same for it, label in drawn)
    out = {"pairs": size, "labelled": len(drawn), "matches_seen": seen, "missed_seen": missed}
    if not drawn or missed:
        return {**out, "matches_bound95": None, "recall_floor": None}
    bound = zero_bound(size, len(drawn))
    return {
        **out,
        "matches_bound95": bound,
        "recall_floor": er_eval._ratio(found["tp"], found["tp"] + found["fn"] + bound),
    }


def clustered(  # noqa: PLR0913 - every option is keyword-only
    items: Sequence[Labelled],
    entity: dict[str, str],
    *,
    resamples: int = BOOTSTRAP,
    seed: int = SEED,
    unsure: er_eval.Unsure = "drop",
    include: Callable[[str], bool] = _not_exact,
) -> dict[str, list[float] | None]:
    """95% percentile intervals for recall and precision, resampling entities (clusters) within each cell."""
    rng = random.Random(f"{seed}-clustered")
    groups: dict[str, dict[str, list[Labelled]]] = defaultdict(lambda: defaultdict(list))
    for it in items:
        groups[it.stratum][entity[it.pair_id]].append(it)
    order = {cell: sorted(groups[cell]) for cell in sorted(groups)}
    draws: dict[str, list[float]] = {"recall": [], "precision": []}
    for _ in range(resamples):
        resample = [
            it
            for cell, names in order.items()
            for name in rng.choices(names, k=len(names))
            for it in groups[cell][name]
        ]
        found = er_eval.estimate(resample, unsure=unsure, include=include)
        for metric, values in draws.items():
            if found[metric] is not None:
                values.append(found[metric])
    out: dict[str, list[float] | None] = {}
    for metric, values in draws.items():
        values.sort()
        out[metric] = (
            None
            if len(values) < resamples / 2
            else [values[int(0.025 * len(values))], values[min(len(values) - 1, int(0.975 * len(values)))]]
        )
    return out


def agreement(one: dict[str, dict[str, Any]], two: dict[str, dict[str, Any]]) -> dict[str, Any]:
    pairs = [(one[p]["label"], two[p]["label"]) for p in sorted(one)]
    return {
        "pairs": len(pairs),
        "agree": sum(a == b for a, b in pairs),
        "kappa": er_eval.kappa(pairs),
        "differ": [p for p in sorted(one) if one[p]["label"] != two[p]["label"]],
    }


def evaluate(  # noqa: PLR0913 - every input is a committed file
    v2_design: Sequence[dict[str, Any]],
    v2_labels: Sequence[dict[str, Any]],
    design: Sequence[dict[str, Any]],
    rounds: tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]],
    entity_of_record: dict[str, str],
    *,
    draws: int = DRAWS,
    resamples: int = BOOTSTRAP,
) -> dict[str, Any]:
    """Every estimate D-019 names, as one JSON-ready report; ``labels`` is the key it rests on."""
    keyed = key(*rounds)
    items = cells(v2_design, v2_labels, design, keyed)
    pairs = {d["pair_id"]: d for d in (*v2_design, *design)}
    entity = {it.pair_id: entity_of_record[pairs[it.pair_id]["left"]] for it in items}
    label = {r["pair_id"]: r["label"] for r in keyed}
    before = {r["pair_id"]: r["label"] for r in v2_labels if not r.get("repeat")}
    again = sorted(p for p in label if p in before)
    headline = er_eval.estimate(items, include=_not_exact)
    recall = headline["recall"]
    by_cell = {}
    for name in sorted({it.stratum for it in items}):
        members = [it for it in items if it.stratum == name]
        counts = Counter(it.label for it in members)
        decided = counts["same"] + counts["different"]
        by_cell[name] = {
            "frame": members[0].stratum_size,
            "labelled": len(members),
            **{k: counts[k] for k in LABELS},
            "predicted_same": sum(it.predicted_same for it in members),
            "zero_match_bound95": zero_bound(members[0].stratum_size, decided)
            if decided and not counts["same"]
            else None,
        }
    return {
        "sample_id": SAMPLE_ID,
        "decision": "D-019",
        "post_hoc": True,
        "pairs": len(keyed),
        "labels": dict(sorted(Counter(r["label"] for r in keyed).items())),
        "rounds": {"round-1": ROUNDS["round-1"], "round-2": ROUNDS["round-2"], **agreement(*rounds)},
        "d013_labels_again": {
            "pairs": len(again),
            "agree": sum(label[p] == before[p] for p in again),
            "differ": [p for p in again if label[p] != before[p]],
        },
        "headline_without_exact_names": {
            **headline,
            "unsure_as_same": er_eval.estimate(items, unsure="same", include=_not_exact),
            "unsure_as_different": er_eval.estimate(items, unsure="different", include=_not_exact),
            "jeffreys": {
                "stratum": jeffreys(pooled(items), draws=draws),
                "substratum": jeffreys(items, draws=draws),
            },
            "clustered_ci95": clustered(items, entity, resamples=resamples),
            "exact_bound": recall_floor(items),
            "below_target": recall is not None and recall < TARGET,
        },
        "by_cell": by_cell,
    }


def labels_text(keyed: Sequence[dict[str, Any]]) -> str:
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in keyed)


def report_text(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"
