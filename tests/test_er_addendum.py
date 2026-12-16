"""The recall addendum's key and estimates (D-019): strict reading, D-013's key rule, cells and bounds."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kglab import er_addendum as ea
from kglab import er_eval
from kglab.er.addendum import SAMPLE_ID
from kglab.er_eval import Labelled

SONNET, OPUS = ea.ROUNDS["round-1"], ea.ROUNDS["round-2"]


def answer(pid: str, label: str = "different", labeller: str = SONNET, **extra: Any) -> dict[str, Any]:
    row = {
        "sample_id": SAMPLE_ID,
        "pair_id": pid,
        "label": label,
        "confidence": "high",
        "note": f"note for {pid}",
        "labeller": labeller,
        "guide_version": 2,
    }
    return {**row, **extra}


def write(folder: Path, sheets: dict[str, list[dict[str, Any]]]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in sheets.items():
        text = "".join(json.dumps(r) + "\n" for r in rows)
        (folder / f"{name}.jsonl").write_text(text, encoding="utf-8")
    return folder


# ----------------------------------------------------------------------------------------- reading a round


def test_a_round_is_read_across_its_sheets(tmp_path: Path) -> None:
    folder = write(tmp_path / "round-1", {"sheet-01": [answer("p-1")], "sheet-02": [answer("p-2", "same")]})
    got = ea.read_round(folder, ["p-1", "p-2"], SONNET)
    assert {k: v["label"] for k, v in got.items()} == {"p-1": "different", "p-2": "same"}


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([answer("p-1")], "of the draw not labelled"),
        ([answer("p-1"), answer("p-2"), answer("p-3")], "1 not of the draw"),
        ([answer("p-1"), answer("p-1"), answer("p-2")], "labelled twice"),
        ([answer("p-1", label="maybe"), answer("p-2")], "label 'maybe'"),
        ([answer("p-1", confidence=3), answer("p-2")], "confidence 3"),
        ([answer("p-1", labeller=OPUS), answer("p-2")], "labeller 'claude-opus-5-5'"),
        ([answer("p-1", guide_version=1), answer("p-2")], "guide version 1"),
        ([answer("p-1", sample_id="other"), answer("p-2")], "sample 'other'"),
        ([answer("p-1", note="  "), answer("p-2")], "no note"),
        ([answer("p-1", repeat=False), answer("p-2")], "fields"),
    ],
)
def test_a_round_that_breaks_the_prompt_is_refused(
    tmp_path: Path, rows: list[dict[str, Any]], message: str
) -> None:
    folder = write(tmp_path / "round-1", {"sheet-01": rows})
    with pytest.raises(ea.AnswerError, match=message):
        ea.read_round(folder, ["p-1", "p-2"], SONNET)


def test_a_round_with_no_answers_is_refused(tmp_path: Path) -> None:
    (tmp_path / "round-1").mkdir()
    with pytest.raises(ea.AnswerError, match="no answers"):
        ea.read_round(tmp_path / "round-1", ["p-1"], SONNET)


# ------------------------------------------------------------------------------------------------ the key


def test_the_key_keeps_agreement_and_marks_disagreement_unsure() -> None:
    one = {p: answer(p, lab) for p, lab in (("p-1", "same"), ("p-2", "different"), ("p-3", "same"))}
    two = {
        p: answer(p, lab, OPUS) for p, lab in (("p-1", "same"), ("p-2", "different"), ("p-3", "different"))
    }
    keyed = {r["pair_id"]: r for r in ea.key(one, two)}
    assert {p: r["label"] for p, r in keyed.items()} == {"p-1": "same", "p-2": "different", "p-3": "unsure"}
    assert keyed["p-3"]["round_1"] == "same"
    assert keyed["p-3"]["round_2"] == "different"
    assert all(r["sample_id"] == SAMPLE_ID and r["guide_version"] == 2 for r in keyed.values())


# --------------------------------------------------------------------------------------------- the cells


def v2_row(pid: str, stratum: str, size: int, said: bool = False, left: str = "r-a") -> dict[str, Any]:
    return {"pair_id": pid, "stratum": stratum, "stratum_size": size, "same_cluster": said,
            "match_weight": None, "left": left}  # fmt: skip


def add_row(pid: str, stratum: str, sub: str | None, size: int, left: str = "r-a") -> dict[str, Any]:
    row = {"pair_id": pid, "stratum": stratum, "stratum_size": size, "same_cluster": False, "left": left}
    if sub is not None:
        row |= {"substratum": sub, "substratum_size": size}
    return row


def test_cells_replace_the_two_never_scored_strata() -> None:
    v2 = [
        v2_row("p-r", "rule", 184, said=True),
        v2_row("p-o1", "unscored-other", 67_534),
        v2_row("p-o2", "unscored-other", 67_534),
        v2_row("p-c", "unscored-cannot-link", 1_113),
    ]
    labels = [
        {"pair_id": p, "label": "same" if p == "p-r" else "different"} for p in ("p-r", "p-o1", "p-o2", "p-c")
    ]
    design = [
        add_row("p-a", "unscored-other", "other-country/j<0.2", 49_100),
        add_row("p-c", "unscored-cannot-link", None, 1_113),
    ]
    keyed = [{"pair_id": "p-a", "label": "different"}, {"pair_id": "p-c", "label": "same"}]
    listed = ea.cells(v2, labels, design, keyed)
    assert [it.pair_id for it in listed].count(
        "p-c"
    ) == 1  # D-013's cannot-link label gives way to the census
    cells = {it.pair_id: it for it in listed}
    assert (cells["p-r"].stratum, cells["p-r"].stratum_size) == ("rule", 184)
    assert (cells["p-o1"].stratum, cells["p-o1"].stratum_size) == (ea.DRAWN_BY_D013, 2)
    assert (cells["p-a"].stratum, cells["p-a"].stratum_size) == ("unscored-other/other-country/j<0.2", 49_100)
    assert (cells["p-c"].stratum, cells["p-c"].label) == ("unscored-cannot-link", "same")  # the addendum's
    assert len(cells) == 5


def item(pid: str, cell: str, size: int, label: str, said: bool = False) -> Labelled:
    return Labelled(pid, cell, size, said, None, label)


def test_pooled_merges_the_addendum_sub_strata_only() -> None:
    items = [
        item("a", "unscored-other/x", 100, "different"),
        item("b", "unscored-other/y", 50, "different"),
        item("c", ea.DRAWN_BY_D013, 30, "different"),
        item("d", "rule", 184, "same", said=True),
    ]
    out = {it.pair_id: it for it in ea.pooled(items)}
    assert out["a"].stratum == out["b"].stratum == "unscored-other/drawn-by-addendum"
    assert out["a"].stratum_size == out["b"].stratum_size == 150
    assert out["c"] == items[2]
    assert out["d"] == items[3]


# ------------------------------------------------------------------------------------------- the bounds


def test_the_zero_match_bound_is_d019s_number() -> None:
    assert ea.zero_bound(67_534, 3_500) == pytest.approx(57.8, abs=0.05)  # as D-019 states it in advance
    assert ea.zero_bound(100, 1) == pytest.approx(95.0)


def caught_and_missed() -> list[Labelled]:
    return [
        *(item(f"t{k}", "rule", 10, "same", said=True) for k in range(10)),  # 10 caught
        *(item(f"m{k}", "w-5..0", 20, "same" if k < 5 else "different") for k in range(10)),  # 10 missed
        *(item(f"o{k}", "unscored-other/x", 1_000, "different") for k in range(100)),
    ]


def test_recall_floor_adds_the_bound_as_missed_matches() -> None:
    items = caught_and_missed()
    floor = ea.recall_floor(items)
    bound = ea.zero_bound(1_000, 100)
    assert floor["matches_bound95"] == pytest.approx(bound)
    assert floor["recall_floor"] == pytest.approx(10 / (10 + 10 + bound))


def test_recall_floor_is_none_once_a_missed_match_is_seen_there() -> None:
    items = [*caught_and_missed(), item("o-same", "unscored-other/x", 1_000, "same")]
    floor = ea.recall_floor(items)
    assert floor["recall_floor"] is None and floor["missed_seen"] == 1


def test_a_caught_match_there_leaves_the_bound_on_misses() -> None:
    items = [*caught_and_missed(), item("o-caught", "unscored-other/x", 1_000, "same", said=True)]
    floor = ea.recall_floor(items)
    assert floor["matches_seen"] == 1 and floor["missed_seen"] == 0
    assert floor["matches_bound95"] == pytest.approx(ea.zero_bound(1_000, 101))
    found = er_eval.estimate(items, include=lambda c: c != "exact-name")
    assert floor["recall_floor"] == pytest.approx(
        found["tp"] / (found["tp"] + found["fn"] + ea.zero_bound(1_000, 101))
    )


def test_jeffreys_is_certain_when_every_match_is_caught() -> None:
    items = [item(f"t{k}", "rule", 10, "same" if k else "different", said=True) for k in range(10)]
    got = ea.jeffreys(items, draws=200)
    assert got["recall_median"] == got["recall_ci95"][0] == got["recall_ci95"][1] == 1.0


def test_jeffreys_counts_matches_of_an_unpredicted_cell_as_missed() -> None:
    items = caught_and_missed()
    with_prior = ea.jeffreys(items, draws=4_000)
    lo, hi = with_prior["recall_ci95"]
    assert 0 < lo < with_prior["recall_median"] < hi < 1
    # the empty 1,000-pair cell's prior alone is worth ~ 1000 * 0.5 / 101 ~ 5 missed matches
    point = er_eval.estimate(items)["recall"]
    assert with_prior["recall_median"] < point


def test_jeffreys_catches_nothing_where_nothing_is_predicted_same() -> None:
    items = [item(f"m{k}", "w-5..0", 20, "same" if k < 5 else "different") for k in range(10)]
    got = ea.jeffreys(items, draws=200)
    assert got["recall_median"] == 0.0 and got["recall_ci95"] == [0.0, 0.0]


def test_jeffreys_is_reproducible() -> None:
    assert ea.jeffreys(caught_and_missed(), draws=300) == ea.jeffreys(caught_and_missed(), draws=300)


def test_clustered_moves_an_entitys_pairs_together() -> None:
    items = caught_and_missed()
    one_entity = dict.fromkeys((it.pair_id for it in items), "e")  # each cell is one entity: no variance
    got = ea.clustered(items, one_entity, resamples=50)
    point = er_eval.estimate(items)["recall"]
    assert got["recall"] is not None
    assert got["recall"][0] == pytest.approx(point)
    assert got["recall"][1] == pytest.approx(point)
    apart = {it.pair_id: it.pair_id for it in items}  # every pair its own entity: the pair bootstrap
    lo, hi = ea.clustered(items, apart, resamples=300)["recall"] or [0, 0]
    assert lo < point < hi


def test_evaluate_reports_the_headline_and_its_bounds() -> None:
    v2 = [v2_row("p-x", "exact-name", 225, said=True), v2_row("p-r", "rule", 184, said=True)]
    labels = [{"pair_id": "p-x", "label": "same"}, {"pair_id": "p-r", "label": "same"}]
    design = [
        add_row(f"p-{k}", "unscored-other", "other-country/j<0.2", 1_000, left=f"r-{k}") for k in range(20)
    ]
    one = {d["pair_id"]: answer(d["pair_id"]) for d in design}
    two = {d["pair_id"]: answer(d["pair_id"], labeller=OPUS) for d in design}
    entity = {"r-a": "c-a", **{f"r-{k}": f"c-{k}" for k in range(20)}}
    report = ea.evaluate(v2, labels, design, (one, two), entity, draws=200, resamples=50)
    head = report["headline_without_exact_names"]
    assert head["recall"] == 1.0  # no miss seen: every labelled match was caught
    assert head["exact_bound"]["recall_floor"] == pytest.approx(184 / (184 + ea.zero_bound(1_000, 20)))
    assert head["jeffreys"]["stratum"]["recall_median"] < 1.0
    assert report["rounds"]["agree"] == 20
    assert report["post_hoc"] is True
    assert report["by_cell"]["unscored-other/other-country/j<0.2"]["zero_match_bound95"] == pytest.approx(
        ea.zero_bound(1_000, 20)
    )


def test_cli_key_writes_the_labels_and_the_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from kglab import cli, er  # noqa: PLC0415 - the command's heavy imports, only here

    monkeypatch.setattr(er, "ER_DIR", tmp_path)
    folder = tmp_path / "gold-v2-addendum"
    assert cli.main(["addendum", "--key"]) == 2  # nothing drawn
    design = [
        add_row(f"p-{k}", "unscored-other", "other-country/j<0.2", 500, left=f"r-{k}") for k in range(5)
    ]
    v2 = [v2_row("p-r", "rule", 184, said=True)]
    for path, rows in (
        (folder / "design.jsonl", design),
        (tmp_path / "gold-v2" / "design.jsonl", v2),
        (tmp_path / "gold-v2" / "labels.jsonl", [{"pair_id": "p-r", "label": "same"}]),
        (
            tmp_path / "clusters.jsonl",
            [{"record_id": f"r-{k}", "cluster": f"c-{k}"} for k in ("a", *range(5))],
        ),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    write(folder / "rounds" / "round-1", {"sheet-01": [answer(d["pair_id"]) for d in design]})
    assert cli.main(["addendum", "--key"]) == 1  # round 2 has no answers
    assert "no answers" in capsys.readouterr().err
    write(folder / "rounds" / "round-2", {"sheet-01": [answer(d["pair_id"], labeller=OPUS) for d in design]})
    assert cli.main(["addendum", "--key"]) == 0
    assert "post hoc, D-019" in capsys.readouterr().out
    labels = (folder / ea.LABELS_FILE).read_text(encoding="utf-8").splitlines()
    assert len(labels) == 5 and all(json.loads(x)["label"] == "different" for x in labels)
    report = json.loads((folder / ea.REPORT).read_text(encoding="utf-8"))
    assert report["decision"] == "D-019" and report["pairs"] == 5
