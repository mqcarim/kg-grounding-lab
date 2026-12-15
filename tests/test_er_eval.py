"""The entity-resolution evaluator: joining labels to the design, estimates, intervals and agreement."""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import er, er_eval
from kglab.er_eval import Labelled


def design_row(pid: str, stratum: str, size: int, same: bool, weight: float | None = None) -> dict[str, Any]:
    return {
        "pair_id": pid,
        "stratum": stratum,
        "stratum_size": size,
        "same_cluster": same,
        "match_weight": weight,
    }


def label(pid: str, value: str, *, repeat: bool = False, sample: str = er.SAMPLE_ID) -> dict[str, Any]:
    return {"sample_id": sample, "pair_id": pid, "repeat": repeat, "label": value, "note": ""}


def item(stratum: str, size: int, same: bool, value: str, weight: float | None = None) -> Labelled:
    return Labelled(f"{stratum}-{size}-{same}-{value}", stratum, size, same, weight, value)


# ------------------------------------------------------------------------------------------------ join

DESIGN = [design_row("p1", "w>=10", 50, True, 12.0), design_row("p2", "w<-5", 900, False, -9.0)]


def test_labels_join_the_design_and_repeats_pair_up() -> None:
    items, repeats = er_eval.join(
        DESIGN,
        [label("p1", "same"), label("p2", "unsure"), label("p1", "different", repeat=True)],
    )
    assert items == [
        Labelled("p1", "w>=10", 50, True, 12.0, "same"),
        Labelled("p2", "w<-5", 900, False, -9.0, "unsure"),
    ]
    assert repeats == [("same", "different")]


def test_a_repeat_without_its_first_showing_is_not_a_pair() -> None:
    items, repeats = er_eval.join(DESIGN, [label("p1", "same", repeat=True)])
    assert items == [] and repeats == []


@pytest.mark.parametrize(
    ("labels", "match"),
    [
        ([label("p1", "same", sample="er-gold-other")], "expected 'er-gold-"),
        ([label("p9", "same")], "not a pair of the sample"),
        ([label("p1", "maybe")], "is not one of"),
        ([label("p1", "same"), label("p1", "different")], "labelled twice"),
        ([label("p1", "same", repeat=True), label("p1", "same", repeat=True)], "twice as a repeat"),
        ([{"pair_id": "p1", "label": "same"}], "sample None"),
    ],
)
def test_labels_that_do_not_fit_are_errors(labels: list[dict[str, Any]], match: str) -> None:
    with pytest.raises(er_eval.LabelError, match=match):
        er_eval.join(DESIGN, labels)


# ------------------------------------------------------------------------------------------------ estimates

# Stratum A: 100 pairs, 4 labelled, so each stands for 25. Stratum B: 10 pairs, 2 labelled, 5 each.
ITEMS = [
    item("A", 100, True, "same"),
    item("A", 100, True, "same"),
    item("A", 100, True, "different"),
    item("A", 100, False, "same"),
    item("B", 10, False, "different"),
    item("B", 10, True, "unsure"),
]


def test_counts_are_weighted_by_stratum() -> None:
    found = er_eval.estimate(ITEMS)
    assert (found["tp"], found["fp"], found["fn"]) == (50, 25, 25)
    assert found["precision"] == pytest.approx(2 / 3) and found["recall"] == pytest.approx(2 / 3)
    assert found["f1"] == pytest.approx(2 / 3)


def test_unsure_labels_bound_the_estimate() -> None:
    same = er_eval.estimate(ITEMS, unsure="same")
    assert (same["tp"], same["fp"], same["fn"]) == (55, 25, 25)  # B now has 2 decided: 5 each
    different = er_eval.estimate(ITEMS, unsure="different")
    assert (different["tp"], different["fp"], different["fn"]) == (50, 30, 25)


def test_strata_can_be_left_out() -> None:
    found = er_eval.estimate(ITEMS, include=lambda s: s == "B", unsure="same")
    assert (found["tp"], found["fp"], found["fn"]) == (5, 0, 0)
    assert found["precision"] == 1 and found["recall"] == 1


def test_nothing_predicted_leaves_precision_undefined() -> None:
    found = er_eval.estimate([item("A", 10, False, "different")])
    assert found == {"tp": 0, "fp": 0, "fn": 0, "precision": None, "recall": None, "f1": None}
    assert er_eval.estimate([item("A", 10, True, "different")])["f1"] is None  # precision 0, recall undefined


@given(
    st.lists(
        st.tuples(st.sampled_from("ABC"), st.booleans(), st.sampled_from(["same", "different"])),
        min_size=1,
        max_size=40,
    )
)
def test_a_census_is_plain_counting(rows: list[tuple[str, bool, str]]) -> None:
    sizes = {s: sum(r[0] == s for r in rows) for s in "ABC"}  # every pair of every stratum labelled
    items = [item(s, sizes[s], same, value) for s, same, value in rows]
    found = er_eval.estimate(items)
    assert found["tp"] == pytest.approx(sum(same and v == "same" for _, same, v in rows))
    assert found["fp"] == pytest.approx(sum(same and v == "different" for _, same, v in rows))
    assert found["fn"] == pytest.approx(sum(not same and v == "same" for _, same, v in rows))


# ------------------------------------------------------------------------------------------------ intervals


def test_the_bootstrap_is_seeded_and_brackets_the_estimate() -> None:
    items = [item("A", 200, i % 5 != 0, "same" if i % 7 else "different") for i in range(40)]
    items += [item("B", 1000, False, "same" if i % 9 == 0 else "different") for i in range(40)]
    first = er_eval.bootstrap(items, resamples=300)
    assert first == er_eval.bootstrap(items, resamples=300)
    point = er_eval.estimate(items)
    for metric in ("precision", "recall", "f1"):
        interval = first[metric]
        assert interval is not None
        assert interval[0] <= point[metric] <= interval[1]
        assert 0 < interval[1] - interval[0] < 0.5  # each resample keeps its strata's sizes


def test_no_interval_where_the_metric_is_mostly_undefined() -> None:
    items = [item("A", 10, False, "different") for _ in range(5)]
    assert er_eval.bootstrap(items, resamples=50) == {"precision": None, "recall": None, "f1": None}


def test_the_rule_of_three_floor() -> None:
    items = [item("A", 100, True, "same")] * 4 + [item("B", 1000, False, "different")] * 30
    found = er_eval.estimate(items)
    assert found["recall"] == 1  # no miss seen in B
    floor = er_eval.recall_floor(items)
    assert floor == pytest.approx(100 / (100 + 1000 * 3 / 30))  # B might hide 3 / 30 of its pairs
    seen_a_miss = [*items[:-1], item("B", 1000, False, "same")]
    assert er_eval.recall_floor(seen_a_miss) == pytest.approx(er_eval.estimate(seen_a_miss)["recall"])
    tiny = [item("A", 100, True, "same"), item("C", 50, False, "different")]
    assert er_eval.recall_floor(tiny) == pytest.approx(100 / (100 + 50))  # 3 / 1 is capped at all of C


def test_the_rule_of_three_floor_for_precision() -> None:
    # A: 10 labelled, 5 merged and all right; B: 20 labelled, none merged
    items = [item("A", 100, i < 5, "same") for i in range(10)]
    items += [item("B", 1000, False, "different") for _ in range(20)]
    assert er_eval.estimate(items)["precision"] == 1
    # A's merges might hold 3 false ones among the 5 seen: 100 * 3 / 10 = 30 false merges in the frame
    assert er_eval.precision_floor(items) == pytest.approx(50 / (50 + 30))
    few = [item("A", 100, i < 2, "same") for i in range(10)]
    assert er_eval.precision_floor(few) == pytest.approx(20 / (20 + 20))  # only 2 merged: at most both wrong
    seen = [*items[:9], item("A", 100, True, "different")]
    assert er_eval.precision_floor(seen) == pytest.approx(er_eval.estimate(seen)["precision"])
    none_merged = [item("B", 1000, False, "different") for _ in range(5)]
    assert er_eval.precision_floor(none_merged) is None


# ------------------------------------------------------------------------------------------------ agreement


@pytest.mark.parametrize(
    ("pairs", "expected"),
    [
        ([], None),
        ([("same", "same"), ("different", "different")], 1.0),
        ([("same", "same")] * 3, None),  # one category only: chance agreement is total
        ([("same", "different"), ("different", "same")], -1.0),
        # 10 pairs: 8 agree; first labels 5 same, 5 different; repeats 5 same, 4 different, 1 unsure
        (
            [("same", "same")] * 4 + [("different", "different")] * 4
            + [("same", "unsure"), ("different", "same")],
            (0.8 - (5 * 5 + 5 * 4) / 100) / (1 - (5 * 5 + 5 * 4) / 100),
        ),
    ],
)  # fmt: skip
def test_kappa(pairs: list[tuple[str, str]], expected: float | None) -> None:
    got = er_eval.kappa(pairs)
    assert got == (None if expected is None else pytest.approx(expected))


def test_the_pr_curve_trades_precision_for_recall() -> None:
    items = [
        item(er.EXACT_STRATUM, 50, True, "same"),
        item("w>=10", 20, True, "same", 12.0),
        item("wt..10", 20, True, "different", 7.0),
        item("w0..t", 20, False, "same", 2.0),
        item(er.UNSCORED_SIMILAR, 500, False, "same"),
    ]
    curve = er_eval.pr_curve(items)
    assert [c["match_weight"] for c in curve] == list(er_eval.PR_WEIGHTS)
    recalls = [c["recall"] for c in curve]
    assert recalls == sorted(recalls, reverse=True)  # a higher bar never finds more
    at = {c["match_weight"]: c for c in curve}
    assert at[12.0]["precision"] == 1 and at[12.0]["recall"] == pytest.approx(70 / 590)
    assert at[0.0]["precision"] == pytest.approx(90 / 110)  # w0..t, wt..10, w>=10 and exact
    assert at[-5.0]["recall"] == pytest.approx(90 / 590)  # unscored pairs are never matches


# ------------------------------------------------------------------------------------------------ the report


def test_the_report() -> None:
    design = [design_row(f"e{i}", er.EXACT_STRATUM, 300, True) for i in range(5)]
    design += [design_row(f"h{i}", "w>=10", 40, True, 11.0) for i in range(5)]
    design += [design_row(f"s{i}", er.UNSCORED_SIMILAR, 400, False) for i in range(5)]
    labels = [label(f"e{i}", "same") for i in range(5)]
    labels += [label(f"h{i}", "same" if i else "different") for i in range(5)]
    labels += [label(f"s{i}", ("unsure", "same", "different", "different")[i]) for i in range(4)]  # s4 not
    labels += [label("h1", "same", repeat=True), label("h0", "same", repeat=True)]
    report = er_eval.evaluate(design, labels, resamples=200)
    assert report["pairs_drawn"] == 15 and report["pairs_labelled"] == 14
    assert report["labels"] == {"same": 10, "different": 3, "unsure": 1}
    head = report["headline_without_exact_names"]
    assert head["tp"] == pytest.approx(32) and head["fp"] == pytest.approx(8)
    assert head["precision"] == pytest.approx(0.8)
    assert report["all_strata"]["tp"] == pytest.approx(332)
    assert report["all_strata"]["fn"] == pytest.approx(400 / 3)  # the miss among unscored pairs
    assert report["scored_strata_only"]["fn"] == 0 and report["scored_strata_only"]["recall"] == 1
    assert report["intra_rater"]["repeats"] == 2
    assert report["by_stratum"]["w>=10"] == {"frame": 40, "drawn": 5, "labelled": 5, "same": 4}
    assert report["by_stratum"][er.UNSCORED_SIMILAR]["labelled"] == 4
    assert report["topup_due"]
    assert report["unsure_as_same"]["fn"] == pytest.approx(2 * 400 / 4)
    bounds = report["headline_without_exact_names"]  # the unsure bounds of the headline itself
    assert bounds["unsure_as_same"]["tp"] == pytest.approx(32)
    assert bounds["unsure_as_same"]["fn"] == pytest.approx(200)
    assert bounds["unsure_as_different"]["fn"] == pytest.approx(100)
    assert report["all_strata"]["unsure_as_same"]["tp"] == pytest.approx(332)
    items, _ = er_eval.join(design, labels, er.SAMPLE_ID)
    with pytest.raises(ValueError, match="not 'maybe'"):
        er_eval.estimate(items, unsure="maybe")  # type: ignore[arg-type]
    assert len(report["pr_curve"]) == len(er_eval.PR_WEIGHTS)


def test_enough_labels_need_no_topup() -> None:
    n_same, n_diff = er_eval.ENOUGH_SAME, er_eval.ENOUGH_DIFFERENT
    design = [design_row(f"p{i}", "w>=10", 1000, True, 12.0) for i in range(n_same + n_diff)]
    labels = [label(f"p{i}", "same" if i < n_same else "different") for i in range(n_same + n_diff)]
    assert not er_eval.evaluate(design, labels, resamples=10)["topup_due"]
    assert er_eval.evaluate(design, labels[1:], resamples=10)["topup_due"]  # one "same" short
    assert er_eval.evaluate(design, labels[:-1], resamples=10)["topup_due"]  # one "different" short
