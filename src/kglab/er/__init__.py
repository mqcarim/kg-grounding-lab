"""Organisation entity resolution (decisions D-007 and D-010): name records, a model, the gold-set sample.

The unit of resolution is a **name record**: one distinct (publisher, name, IATI reference, country) among the
organisation mentions that the exact rules of D-009 left unresolved, plus one record per label of each
registry organisation, so a cluster that reaches a registry record resolves to that organisation. A record
keeps how many mentions it stands for and up to three of their project titles, as context for labelling.

Resolution has two steps:

1. **exact names** (``exact-name-1``): two records with the same normalised name are the same organisation,
   unless the cannot-link rule forbids it; the labels of one registry organisation are one organisation;
2. **Splink** (``splink-1``) scores every other pair the blocking rules generate.

Clusters are the connected components of the pairs at match probability 0.95 or more, fixed before any label.

Everything here except :func:`train` is plain Python; :func:`train` imports Splink lazily (the ``er``
dependency group), so ``kglab all`` never needs it. The gold-set sample, its labelling file and the
evaluation are in this package and :mod:`kglab.er_eval`; the method is fixed in D-010.

The package's modules, by responsibility: :mod:`~kglab.er.names` (name canonicalisation),
:mod:`~kglab.er.records` (name records and scored pairs), :mod:`~kglab.er.rules` (comparability, blocking
and the rule-decided pairs), :mod:`~kglab.er.model` (Splink training and the model check),
:mod:`~kglab.er.cluster` (clusters), :mod:`~kglab.er.sample` (the gold sample) and :mod:`~kglab.er.io`
(files). :func:`run` stays here, so that ``er.ER_DIR``, ``er.train``, ``er.CURRENT`` and ``er.SAMPLES``
are the names it reads.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

import pyoxigraph as ox

from kglab import paths
from kglab.er.cluster import CLUSTER_THRESHOLD, THRESHOLD_WEIGHT, clusters
from kglab.er.io import as_row, read_jsonl, read_pairs, read_records, write_jsonl
from kglab.er.model import MIN_M, SEED, SUBSET_LABEL, ModelCheckError, check_model, stabilise_model, train
from kglab.er.names import (
    BODY_WORDS,
    COUNTRY_NAMES,
    INSTRUMENT_WORDS,
    LEGAL_FORMS,
    LEGAL_PHRASES,
    LEGAL_WORDS,
    SPELLINGS,
    STATE_FORM_WORDS,
    STATE_PREFIXES,
    STATE_SUFFIXES,
    STATE_WORDS,
    STOPWORDS,
    abbreviations,
    bare_short_form,
    canonical_name,
    core_name,
    declared_short_forms,
    lists_bodies,
    normalise_name,
    state_of,
    tokens,
)
from kglab.er.records import (
    ANY,
    CANONICAL_METHOD,
    CROSSWALK_METHODS,
    DOMESTIC_ROLES,
    EXACT_METHOD,
    MULTI,
    NONE,
    PORTFOLIO_METHOD,
    PUBLIC_BODY_WORDS,
    REGISTRY,
    RULE_METHODS,
    SHORT_FORM_METHOD,
    SPLINK_METHOD,
    NameRecord,
    ScoredPair,
    record_id,
    records_from_store,
    registry_records,
)
from kglab.er.rules import (
    PORTFOLIO_WORDS,
    SIBLING_JW,
    _jaro_winkler,
    blocked,
    blocking_rules,
    comparable,
    exact_name_pairs,
    in_frame,
    portfolio,
    portfolio_pairs,
    same_canonical,
    same_name,
    scored_by_model,
    short_form_pairs,
    siblings,
)
from kglab.er.sample import (
    CANDIDATES,
    CURRENT,
    DESIGN,
    EXACT_STRATUM,
    GOLD_DIR,
    HOLDOUT_SIZES,
    LABELS,
    REPEAT_GAP,
    REPEATS,
    RULE_STRATUM,
    SAMPLE_ID,
    SAMPLE_SIZES,
    SAMPLES,
    SIMILAR_JACCARD,
    TOPUP_SIZES,
    UNSCORED,
    UNSCORED_CANNOT_LINK,
    UNSCORED_OTHER,
    UNSCORED_SIMILAR,
    V1,
    V2,
    V2_SEED,
    WEIGHT_STRATA,
    Candidate,
    FrozenSampleError,
    Sample,
    frame,
    labelling_file,
    pair_id,
    sample_candidates,
    weight_stratum,
)
from kglab.organisations import Registry

ER_DIR = paths.REPO / "data" / "er"

__all__ = [
    "ANY",
    "BODY_WORDS",
    "CANDIDATES",
    "CANONICAL_METHOD",
    "CLUSTER_THRESHOLD",
    "COUNTRY_NAMES",
    "CROSSWALK_METHODS",
    "CURRENT",
    "DESIGN",
    "DOMESTIC_ROLES",
    "ER_DIR",
    "EXACT_METHOD",
    "EXACT_STRATUM",
    "GOLD_DIR",
    "HOLDOUT_SIZES",
    "INSTRUMENT_WORDS",
    "LABELS",
    "LEGAL_FORMS",
    "LEGAL_PHRASES",
    "LEGAL_WORDS",
    "MIN_M",
    "MULTI",
    "NONE",
    "PORTFOLIO_METHOD",
    "PORTFOLIO_WORDS",
    "PUBLIC_BODY_WORDS",
    "REGISTRY",
    "REPEATS",
    "REPEAT_GAP",
    "RULE_METHODS",
    "RULE_STRATUM",
    "SAMPLES",
    "SAMPLE_ID",
    "SAMPLE_SIZES",
    "SEED",
    "SHORT_FORM_METHOD",
    "SIBLING_JW",
    "SIMILAR_JACCARD",
    "SPELLINGS",
    "SPLINK_METHOD",
    "STATE_FORM_WORDS",
    "STATE_PREFIXES",
    "STATE_SUFFIXES",
    "STATE_WORDS",
    "STOPWORDS",
    "SUBSET_LABEL",
    "THRESHOLD_WEIGHT",
    "TOPUP_SIZES",
    "UNSCORED",
    "UNSCORED_CANNOT_LINK",
    "UNSCORED_OTHER",
    "UNSCORED_SIMILAR",
    "V1",
    "V2",
    "V2_SEED",
    "WEIGHT_STRATA",
    "Candidate",
    "FrozenSampleError",
    "ModelCheckError",
    "NameRecord",
    "Sample",
    "SampleMode",
    "ScoredPair",
    "Trainer",
    "_jaro_winkler",
    "abbreviations",
    "as_row",
    "bare_short_form",
    "blocked",
    "blocking_rules",
    "canonical_name",
    "check_model",
    "clusters",
    "comparable",
    "core_name",
    "declared_short_forms",
    "exact_name_pairs",
    "frame",
    "in_frame",
    "labelling_file",
    "lists_bodies",
    "normalise_name",
    "pair_id",
    "portfolio",
    "portfolio_pairs",
    "read_jsonl",
    "read_pairs",
    "read_records",
    "record_id",
    "records_from_store",
    "registry_records",
    "run",
    "same_canonical",
    "same_name",
    "sample_candidates",
    "scored_by_model",
    "short_form_pairs",
    "siblings",
    "stabilise_model",
    "state_of",
    "tokens",
    "train",
    "weight_stratum",
    "write_jsonl",
]

# ------------------------------------------------------------------------------------------------ the run

Trainer = Callable[[Sequence[NameRecord], Path], list[ScoredPair]]
SampleMode = Literal["none", "new", "again", "topup"]


def _check_sample_mode(gold: Path, sample: SampleMode) -> None:
    if sample == "new" and (gold / CANDIDATES).exists():
        msg = f"{gold / CANDIDATES} exists: the sample is frozen (resample to draw it again)"
        raise FrozenSampleError(msg)
    if sample == "again" and (gold / LABELS).exists():
        msg = f"{gold / LABELS} exists: a labelled sample is never redrawn (a top-up adds to it)"
        raise FrozenSampleError(msg)
    if sample == "topup" and not (gold / DESIGN).exists():
        msg = f"{gold / DESIGN} does not exist: there is no sample to top up"
        raise FrozenSampleError(msg)


def _design_row(c: Candidate, found: dict[str, str], draw: int) -> dict[str, Any]:
    """A drawn pair as the evaluator needs it: its stratum, and the prediction frozen at draw time."""
    return {**as_row(c), "draw": draw, "same_cluster": found[c.left] == found[c.right]}


def run(
    store: ox.Store,
    registry: Registry,
    out_dir: Path | None = None,
    *,
    sample: SampleMode = "none",
    trainer: Trainer | None = None,
) -> dict[str, Any]:
    """Records, model, pairs and clusters into ``out_dir``; and, by ``sample``, the gold candidates.

    ``"new"`` draws the sample and refuses to replace one; ``"again"`` redraws it, refused once labels exist;
    ``"topup"`` adds ``TOPUP_SIZES`` more pairs per stratum, never one already drawn, with the next seed.
    """
    out_dir = out_dir or ER_DIR
    gold = out_dir / GOLD_DIR
    _check_sample_mode(gold, sample)
    records = records_from_store(store) + registry_records(registry)
    out_dir.mkdir(parents=True, exist_ok=True)
    model_pairs = (trainer or train)(records, out_dir / "model.json")
    rule_pairs = exact_name_pairs(records)
    decided = {(p.left, p.right) for p in rule_pairs}
    model_pairs = [p for p in model_pairs if (p.left, p.right) not in decided]  # a rule decided it already
    pairs = sorted(rule_pairs + model_pairs, key=lambda s: (s.left, s.right))
    found = clusters(records, pairs)
    write_jsonl(out_dir / "records.jsonl", (as_row(r) for r in records))
    write_jsonl(out_dir / "pairs.jsonl", (as_row(p) for p in pairs))
    write_jsonl(out_dir / "clusters.jsonl", ({"record_id": r, "cluster": c} for r, c in found.items()))
    sizes = Counter(found.values())
    summary: dict[str, Any] = {
        "records": len(records),
        "mentions": sum(r.mentions for r in records),
        "exact_name_pairs": sum(p.method == EXACT_METHOD for p in pairs),
        "rule_pairs": sum(p.method in RULE_METHODS and p.method != EXACT_METHOD for p in pairs),
        "scored_pairs": sum(p.method == SPLINK_METHOD for p in pairs),
        "cluster_threshold": CLUSTER_THRESHOLD,
        "clusters": len(sizes),
        "records_in_clusters_of_two_or_more": sum(n for n in sizes.values() if n > 1),
        "frame": {name: len(m) for name, m in sorted(frame(records, pairs).items())},
    }
    development = (
        frozenset(d["pair_id"] for d in read_jsonl(out_dir / CURRENT.development / DESIGN))
        if CURRENT.development and (out_dir / CURRENT.development / DESIGN).exists()
        else frozenset()
    )
    if sample in ("new", "again"):
        candidates = sample_candidates(
            records, pairs, sizes=CURRENT.sizes, seed=CURRENT.seed, outside=development
        )
        write_jsonl(
            gold / CANDIDATES,
            labelling_file(candidates, records, seed=CURRENT.seed, sample_id=CURRENT.sample_id),
        )
        write_jsonl(gold / DESIGN, (_design_row(c, found, 1) for c in candidates))
    elif sample == "topup":
        design = read_jsonl(gold / DESIGN)
        draw = max(int(d["draw"]) for d in design) + 1
        candidates = sample_candidates(
            records,
            pairs,
            sizes=TOPUP_SIZES,
            seed=CURRENT.seed + draw,
            exclude=frozenset(d["pair_id"] for d in design),
            outside=development,
        )
        rows = read_jsonl(gold / CANDIDATES) + labelling_file(
            candidates, records, seed=CURRENT.seed + draw, repeats=0, sample_id=CURRENT.sample_id
        )
        write_jsonl(gold / CANDIDATES, rows)
        write_jsonl(gold / DESIGN, [*design, *(_design_row(c, found, draw) for c in candidates)])
    for kept in SAMPLES:  # each sample on disk, whichever command drew it: the file never depends on mode
        folder = out_dir / kept.folder
        if (folder / DESIGN).exists():
            design = read_jsonl(folder / DESIGN)
            key = "gold_sample" if kept == CURRENT else f"gold_sample_{kept.folder.replace('-', '_')}"
            summary[key] = {
                "sample_id": kept.sample_id,
                "pairs": len(design),
                "draws": max(int(d["draw"]) for d in design),
                "shown": len(read_jsonl(folder / CANDIDATES)),
            }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return {**summary, "drawn": len(candidates)} if sample != "none" else summary
