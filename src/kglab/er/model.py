"""The Splink model (D-010, D-013): training, the check that refuses a degenerate fit, and scoring.

:func:`train` imports Splink lazily (the ``er`` dependency group), so ``kglab all`` never needs it.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

from kglab.er.records import SPLINK_METHOD, NameRecord, ScoredPair
from kglab.er.rules import blocking_rules, scored_by_model

SEED = 20261214
MIN_M = 1e-6  # a model with a smaller m probability is degenerate and refused
SUBSET_LABEL = "every word of the shorter name, two or more, in the longer"  # a level of the name comparison


class ModelCheckError(RuntimeError):
    """The fitted model is degenerate: it must not be used to score or to draw a sample."""


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.12g}")
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items() if k != "linker_uid"}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value


def stabilise_model(path: Path) -> None:
    """Make a saved Splink model byte-stable: drop the random linker id, round floats to 12 digits.

    EM is deterministic here up to the last bits of a float (about 1e-15), which a committed file should not
    show as a change.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(
        json.dumps(_rounded(data), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )


def check_model(model: dict[str, Any]) -> None:
    """Refuse a degenerate model (D-010).

    Every level must be trained, with an m probability of at least ``MIN_M`` (a smaller one is a veto no
    evidence can overturn). The name comparison must rank its levels: the Bayes factors fall strictly from the
    first level (above 1) until the first level that counts against a match, and every level after that counts
    against a match too. The order among those last levels is free: an acronym and its full name share no
    word, so "no shared word" may count less against a match than "one shared word". An EM fit that learnt
    "shares words" rather than "same organisation" fails this, as the first fit did (D-010).

    The word-subset level (``SUBSET_LABEL``, D-013) is another kind of evidence, not a step on the similarity
    scale, so it is left out of the ranking and must only favour a match. (Its pairs are never identical: the
    same canonical name is decided by rule, before the model.)
    """
    for comparison in model["comparisons"]:
        levels = [lv for lv in comparison["comparison_levels"] if not lv.get("is_null_level")]
        name = comparison["output_column_name"]
        for lv in levels:
            if "m_probability" not in lv:  # EM never saw the level: it has no evidence to weigh
                msg = f"{name}: no m probability for '{lv['label_for_charts']}' (the level was never trained)"
                raise ModelCheckError(msg)
            if lv["m_probability"] < MIN_M:
                msg = f"{name}: m = {lv['m_probability']:.3g} for '{lv['label_for_charts']}' (below {MIN_M})"
                raise ModelCheckError(msg)
        if name == "name":
            subset = [
                lv["m_probability"] / lv["u_probability"]
                for lv in levels
                if lv["label_for_charts"] == SUBSET_LABEL
            ]
            levels = [lv for lv in levels if lv["label_for_charts"] != SUBSET_LABEL]
            factors = [lv["m_probability"] / lv["u_probability"] for lv in levels]
            shown = [f"{f:.3g}" for f in factors]
            if any(f <= 1 for f in subset):
                msg = f"name: the word-subset level must favour a match: {subset}"
                raise ModelCheckError(msg)
            against = next((i for i, f in enumerate(factors) if f < 1), None)
            if factors[0] <= 1 or against is None:
                msg = f"name: the first level must favour a match and the last oppose it: {shown}"
                raise ModelCheckError(msg)
            if any(b >= a for a, b in pairwise(factors[: against + 1])) or any(
                f >= 1 for f in factors[against:]
            ):
                msg = f"name: Bayes factors are not ranked: {shown}"
                raise ModelCheckError(msg)


def train(records: Sequence[NameRecord], model_path: Path) -> list[ScoredPair]:
    """Fit the Splink model (written to ``model_path``, checked) and score the pairs it is responsible for."""
    import splink.comparison_level_library as cll  # noqa: PLC0415 - the er dependency group only
    import splink.comparison_library as cl  # noqa: PLC0415
    from splink import DuckDBAPI, Linker, SettingsCreator, block_on  # noqa: PLC0415

    name = cl.CustomComparison(
        output_column_name="name",
        comparison_description="the core name: identical, spelt alike, or sharing words",
        comparison_levels=[
            cll.NullLevel("core_norm"),
            cll.ExactMatchLevel("core_norm"),
            cll.JaroWinklerLevel("core_norm", 0.95),
            cll.CustomLevel(
                "len(list_intersect(tokens_l, tokens_r)) = least(len(tokens_l), len(tokens_r))"
                " AND least(len(tokens_l), len(tokens_r)) >= 2",
                label_for_charts=SUBSET_LABEL,
            ),
            cll.Or(cll.JaroWinklerLevel("core_norm", 0.88), cll.ArrayIntersectLevel("tokens", 3)),
            cll.ArrayIntersectLevel("tokens", 2),
            cll.ArrayIntersectLevel("tokens", 1),
            cll.ElseLevel(),
        ],
    )
    settings = SettingsCreator(
        link_type="dedupe_only",
        unique_id_column_name="unique_id",
        comparisons=[
            name,
            cl.ArrayIntersectAtSizes("abbrevs", [1]),
            cl.ExactMatch("ref"),
            cl.ExactMatch("country_key"),
        ],
        blocking_rules_to_generate_predictions=blocking_rules(block_on),
        retain_intermediate_calculation_columns=False,
    )
    rows = [r.features() for r in records]
    linker = Linker(DuckDBAPI().register(rows), settings)
    linker.training.estimate_probability_two_random_records_match([block_on("name_norm")], recall=0.6)
    linker.training.estimate_u_using_random_sampling(max_pairs=2_000_000, seed=SEED)
    # EM only where true matches are common, or its "match" class learns "shares words", not identity (D-010):
    # pairs sharing a short form train the name and the reference; pairs sharing a reference train the rest.
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("abbrev_key"))
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("ref"))
    linker.misc.save_model_to_json(str(model_path), overwrite=True)
    stabilise_model(model_path)
    check_model(json.loads(model_path.read_text(encoding="utf-8")))
    features = {r["unique_id"]: r for r in rows}
    pairs = []
    for p in linker.inference.predict().as_record_list():
        left, right = sorted((str(p["unique_id_l"]), str(p["unique_id_r"])))
        if not scored_by_model(features[left], features[right]):
            continue
        weight, probability = round(float(p["match_weight"]), 6), round(float(p["match_probability"]), 6)
        pairs.append(ScoredPair(left, right, SPLINK_METHOD, weight, probability))
    return sorted(pairs, key=lambda s: (s.left, s.right))
