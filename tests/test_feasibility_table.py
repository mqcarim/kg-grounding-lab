"""The census table (kglab.feasibility.table): packs, scenarios, unlocks, the further reports and TABLE.md."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from kglab.feasibility import faudit as fa
from kglab.feasibility import ladder
from kglab.feasibility import table as tb
from kglab.feasibility.allocate import Split
from kglab.feasibility.ladder import Entry, FamilyRow
from kglab.feasibility.packb import Drawn, PackB
from kglab.feasibility.templates import CATEGORIES

PLANNED: dict[Split, dict[str, int]] = {
    "test": dict.fromkeys(CATEGORIES, 8),
    "dev": dict.fromkeys(CATEGORIES, 2),
}
PACKS = tb.pack_items(groups=["g1"], anchors=["o1", "o2"], whitelist=["wb-sector-AB"], pairs=["c-1"])


def _family(c: str, split: Split, k: int, **kw: Any) -> FamilyRow:
    return FamilyRow(f"{c}-{split}-{k}", c, split, reserve=False, signature=f"sig-{c}-{split}-{k}", **kw)


def world() -> tuple[list[Entry], dict[str, FamilyRow]]:
    """Every category: 8 test families and 2 dev, one drawn instance each, needing nothing unless set."""
    entries: list[Entry] = []
    families: dict[str, FamilyRow] = {}
    for c in CATEGORIES:
        for split, n in (("test", 8), ("dev", 2)):
            for k in range(n):
                kw: dict[str, str] = {}
                if c == "d":
                    d1_side = "dac" if k % 2 else "worldbank"  # d2 reads both taxonomies (D-027, B3)
                    kw = {"part": "d1" if k < 6 else "d2", "side": d1_side if k < 6 else "cross"}
                if c == "f":
                    kw = {"absence": "no-record" if k % 2 else "no-value"}
                if c == "a" and k == 0:
                    kw = {"cq": "CQ1"}
                fam = _family(c, split, k, **kw)  # type: ignore[arg-type]
                families[fam.id] = fam
                items: frozenset[str] = frozenset()
                if c == "b" and split == "test" and k == 0:
                    items = frozenset({"er:g1"})
                if c == "b" and split == "test" and k == 1:
                    items = frozenset({"anchor:o1"})
                if c == "d" and kw.get("part") == "d2":
                    items = frozenset({"enrich:wb-sector-AB"})
                if c == "d" and split == "test" and k == 5:  # the third d1 family on the DAC side
                    items = frozenset({"er:g1"})
                entries.append(
                    Entry(
                        id=f"{fam.id}|0",
                        family=fam.id,
                        category=c,
                        split=split,  # type: ignore[arg-type]
                        items=items,
                        tags=frozenset({"er-verified"} if c == "b" and k == 0 else {"none"}),
                        sources=frozenset({"adb" if k % 2 else "worldbank"}),
                        country="KEN",
                        rank=None,
                        anchors=(f"ent-{c}-{k % 3}",),
                        touches_dev=c == "c" and split == "test" and k < 2,
                        printed_name=c == "a" and k == 3,
                        full_graph="equal" if c == "a" and k == 0 else "",
                    )
                )
    return entries, families


def build(**kw: Any) -> dict[str, Any]:
    entries, families = world()
    inputs = tb.Inputs(packs=PACKS, cqs=("CQ1", "CQ2"), **kw)
    return tb.build(entries, families, inputs, planned=PLANNED)


def test_each_scenario_is_its_packs_items() -> None:
    found = tb.scenarios(PACKS)
    assert found["S0"] == frozenset()
    assert found["S1"] == {"er:g1"}
    assert found["S2"] == {"er:g1", "enrich:wb-sector-AB"}
    assert found["S3"] == {"er:g1", "anchor:o1", "anchor:o2"}
    assert found["S4"] == {"er:g1", "anchor:o1", "anchor:o2", "enrich:wb-sector-AB", "census:c-1"}
    with pytest.raises(tb.TableError, match="pack B holds items of another layer"):
        tb.scenarios({**PACKS, "B": frozenset({"er:o1"})})


def test_a_pack_unlocks_alone_what_needs_only_it_and_last_what_needs_it_with_others() -> None:
    def entry(i: str, *items: str) -> Entry:
        return Entry(
            i, f"fam-{i}", "b", "test", frozenset(items), frozenset(), frozenset({"adb"}), "KEN", None
        )

    entries = [entry("x"), entry("a", "er:g1"), entry("ab", "er:g1", "anchor:o1"), entry("c", "census:c-1")]
    got = tb.unlocks(entries, PACKS)
    assert got["A"]["alone"] == {"instances": 1, "families": 1}
    assert got["A"]["last"] == {"instances": 2, "families": 2}
    assert got["B"]["alone"] == {"instances": 0, "families": 0}
    assert got["B"]["last"] == {"instances": 1, "families": 1}
    assert got["census"]["alone"]["instances"] == got["census"]["last"]["instances"] == 1
    assert got["enrichment"]["alone"]["instances"] == 0
    assert got["A"]["minutes"] == [45, 60]
    assert got["A"]["alone_instances_per_minute"] == [round(1 / 60, 2), round(1 / 45, 2)]
    assert got["A"]["items"] == 1


def test_every_category_has_a_row_per_scenario_that_follows_its_items() -> None:
    table = build()
    assert list(table["categories"]) == list(CATEGORIES)
    b = table["categories"]["b"]
    assert [b[s]["test"] for s in tb.SCENARIOS] == [6, 7, 7, 8, 8]
    assert b["S0"]["status"] == "not assessed"  # 6 drawn test families, under 8
    assert b["S3"]["status"] == "feasible"
    assert table["categories"]["e"]["S4"]["status"] == "anchors eligible, gold pending"
    assert table["categories"]["a"]["S0"]["anchors_test"] == 3
    assert table["scenarios"]["S2"] == {"packs": ["A", "enrichment"], "items": 2}


def test_c3s_sides_count_no_reserve_family() -> None:
    """D-027, B3.4; D-026, R6: a reserve family the ladder's second rung draws on counts for no side."""
    entries, families = world()
    fam = FamilyRow("d-test-r", "d", "test", reserve=True, signature="sig-r", part="d1", side="dac")
    families[fam.id] = fam
    base = next(e for e in entries if e.family == "d-test-1")
    entries += [
        replace(base, id=f"d-test-r|{k}", family=fam.id, rank=k, anchors=(f"r{k}",)) for k in range(3)
    ]
    table = tb.build(entries, families, tb.Inputs(packs=PACKS, cqs=("CQ1",)), planned=PLANNED)
    rung = ladder.climb("d", entries, families, tb.scenarios(PACKS)["S0"], planned=PLANNED)
    assert "d-test-r" in {by.family for by in entries if by.id in rung.test}  # drawn on, yet ...
    assert table["reports"]["d_sides"]["S0"] == {"dac": 2, "worldbank": 3, "d2": 0, "c3_assessed": False}


def test_the_further_reports() -> None:
    rep = build()["reports"]
    assert rep["d_sides"]["S0"] == {"dac": 2, "worldbank": 3, "d2": 0, "c3_assessed": False}
    assert rep["d_sides"]["S1"] == {"dac": 3, "worldbank": 3, "d2": 0, "c3_assessed": True}
    assert rep["d_sides"]["S2"] == {"dac": 3, "worldbank": 3, "d2": 2, "c3_assessed": True}  # d2 counts apart
    assert rep["d1_alone"]["S4"] == "not assessed"  # five d1 families
    assert rep["b_without_er_verified"]["S4"] == {
        "status": "not assessed, dev short",
        "test": 7,
        "test_families": 7,
    }
    assert rep["dev_families_sharing_a_test_signature"] == []
    assert rep["test_instances_touching_a_dev_entity"]["c"] == 2
    assert rep["printed_names"]["a"] == 1  # family 3, which only the test split has
    assert rep["f_by_absence"] == {"no-record": 4, "no-value": 4}
    assert rep["full_graph_per_cq"] == {"CQ1": 2, "CQ2": 0}
    assert rep["full_graph_different_per_cq"] == {"CQ1": 0, "CQ2": 0}
    assert rep["pack_b"] == {}
    assert rep["pack_a"] == tb.PACK_A_NOTE
    assert rep["f_families"] == rep["e_families"] == {}  # computed by the census, which passes none here
    assert rep["disjoint"] == dict.fromkeys(CATEGORIES, True)
    assert rep["cross_source"] == {}


def test_pack_b_against_its_frame_and_what_its_cut_costs() -> None:
    packb = PackB(
        anchors=(Drawn("o1", "KEN", True, 1, 20), Drawn("o2", "KEN", False, 2, 10)),
        cut=(Drawn("o3", "NPL", True, 3, 30),),
        frame=147,
        frame_several=58,
    )
    pb = build(packb=packb, cut_cost={"b": 4})["reports"]["pack_b"]
    assert pb["drawn"] == 2
    assert pb["drawn_several"] == 1
    assert pb["rows"] == 30
    assert pb["cut"] == ["o3"]
    assert pb["cut_rows"] == 30
    assert pb["b_test_instances_by_stratum"] == {"several": 1, "one": 0}
    assert pb["cut_cost"] == {"b": 4}


def test_a_shared_signature_and_a_shared_id_are_caught() -> None:
    entries, families = world()
    families["a-dev-0"] = FamilyRow("a-dev-0", "a", "dev", reserve=False, signature="sig-a-test-1")
    shared = tb.build(entries, families, tb.Inputs(packs=PACKS), planned=PLANNED)["reports"]
    assert shared["dev_families_sharing_a_test_signature"] == ["a-dev-0"]
    with pytest.raises(tb.TableError, match="share an id"):
        tb.build([*entries, entries[0]], families, tb.Inputs(packs=PACKS), planned=PLANNED)


def test_the_json_is_stable_and_the_page_shows_its_numbers() -> None:
    table = build(concept_split={"dev": {"link": 3}, "test": {"link": 9, "non-link": 4}})
    text = tb.dump(table)
    assert text == tb.dump(json.loads(text))
    page = tb.markdown(json.loads(text))
    assert page == tb.markdown(table)
    assert "| (b) | S0 | not assessed | 6 (6) | short | 6 of 8 | 2 | 3, 2 |" in page
    assert "| (e) | S4 | anchors eligible, gold pending |" in page
    e = next(line for line in page.splitlines() if line.startswith("| (e) | S0 |"))
    assert "dev short" not in e
    entries, families = world()
    no_e_dev = [x for x in entries if not (x.category == "e" and x.split == "dev")]
    short = tb.markdown(tb.build(no_e_dev, families, tb.Inputs(packs=PACKS), planned=PLANNED))
    e = next(line for line in short.splitlines() if line.startswith("| (e) | S0 |"))
    assert "| anchors eligible, gold pending |" in e
    assert e.count("dev short") == 1  # (e)'s status is fixed, so the flag says it (R7)
    empty = tb.markdown(tb.build([], families, tb.Inputs(packs=PACKS), planned=PLANNED))
    rows = [line for line in empty.splitlines() if line.startswith("| (") and "| S0 |" in line]
    assert len(rows) == len(CATEGORIES)
    assert all(line.count("dev short") == 1 for line in rows)  # once: in the status, or in (e)'s flags
    assert "- (d) test families under S2: d1 DAC side 3, d1 World Bank side 3, d2 2; C3 assessed." in page
    assert "| A | 1 | 45 to 60 | 2, 2 | 2, 2 | 0.03 to 0.04 |" in page  # a (b) and a (d) family
    assert "test: link 9, non-link 4" in page
    assert page.endswith("\n") and "\r" not in page


def test_d026_reports_count_what_the_rulings_ask_and_the_page_shows_them() -> None:
    entries, families = world()
    entries = [
        replace(e, link_read=True, tags=frozenset({"registry-exact"}) if e.id.endswith("-0|0") else e.tags)
        if e.category == "f"
        else replace(e, dropped=e.category == "d", full_graph="different" if e.full_graph else "")
        for e in entries
    ]
    inputs = tb.Inputs(
        packs=PACKS,
        cqs=("CQ1", "CQ2"),
        f_families={
            "f-x": {
                "kind": "absent-from-corpus",
                "pending": 4,
                "hit": 1,
                "clear": 9,
                "twins": ["a-x"],
                "twin_instances": 12,
                "twin_family_dev": ["a-x"],
                "publishers": {"f": ["worldbank"], "twin": ["worldbank"]},
            }
        },
        late_failures={"b": {"study-country": 3, "split": 5}},
        e_families={
            "e-pad-design-lessons": {
                "doc_type": "pad",
                "kind": "design-lessons",
                "eligible": 30,
                "drawn": 2,
                "reserve": 6,
                "replaced": 7,
                "thin": True,
            }
        },
        e_replacements={"by_kind": {"design-lessons": 7}, "by_stratum": {"pad/investment": 7}},
        f_audit={
            "drawn": 30,
            "expected": 30,
            "audited": 30,
            "stated": 4,
            "not_audited": ["f-x|p1", "f-x|p2"],
            "stale": ["f-x|p9"],
            "share": 0.1333,
            "wilson95": [0.0531, 0.2968],
            "status": "the document check failed its audit",
        },
        discards={"b": {"organisation slot": {"not drawn": 2, "cut": 1}, "other": {"not drawn": 1}}},
        sensitivity={
            "b": dict.fromkeys(tb.SCENARIOS, "reduced: runs at 6 of 8, dev short"),
            "f": dict.fromkeys(tb.SCENARIOS, "not assessed"),
        },
        duplicates={"a": {"bindings": 2, "differing": 1}},
        outside_slots={"b": {"instances": 4, "survive": 1}},
        beyond_cap={"c": 5},
        disjoint={"c": False},
        in_both_splits=("project:wb-P9",),
        cross={
            "families": {"dev": 2, "test": 9},
            "instances": {"dev": 4, "test": 30},
            "available_s4": 28,
            "anchors_s4": 27,
            "census_pairs_s4": 25,
            "by_lane_s4": {"KEN": 3, "UZB": 25},
            "uzbekistan_s4": 25,
        },
    )
    table = tb.build(entries, families, inputs, planned=PLANNED)
    rep = table["reports"]
    assert rep["f_none_reading_a_link_predicate"] == {"dev": 1, "test": 7}  # one per split is registry-exact
    assert sum(rep["dropped_at_the_whitelist_cap"].values()) == rep["dropped_at_the_whitelist_cap"]["d"] > 0
    assert rep["full_graph_per_cq"] == {"CQ1": 0, "CQ2": 0}  # "different" is never a full-graph instance
    assert rep["full_graph_different_per_cq"] == {"CQ1": 2, "CQ2": 0}
    assert rep["f_families"]["f-x"]["twins"] == ["a-x"]
    assert table["categories"]["c"]["S4"]["status"].startswith("not assessed")
    assert "anchors not disjoint" in table["categories"]["c"]["S4"]["reasons"]
    page = tb.markdown(table)
    for line in (
        "- Instances discarded before the deal, their anchor not drawn or cut (R8): (b) organisation slot"
        " cut 1, not drawn 2, other not drawn 1.",
        "- Instances that need an anchor for an organisation filling no slot (R1): (b) 4, 1 surviving R8;"
        " such an instance survives only when its organisation was also drawn as a slot anchor.",
        "- Bindings given by two templates of one family (R9): (a) 2, 1 with differing answers or tags.",
        "- Instances beyond a family's cap of 8, never offered (R3): c 5.",
        "- Anchors disjoint between dev and test: not in (c): project:wb-P9.",
        "Uzbekistan holds 25 of 28.",
        "| (b) | " + " | ".join(["reduced: runs at 6 of 8, dev short"] * 5) + " |",
        "- (f) family f-x (absent-from-corpus): bindings pending the document check 4, hit 1, clear 9;"
        " twin a-x with 12 instances; twin family dev, so no test items: a-x; publishers worldbank,"
        " the twin's worldbank.",
        "- Bindings failing `study-country`, apart from the wrong side (D-027, B1): (b) 3, wrong side 5.",
        "- (e) family e-pad-design-lessons: 30 anchors eligible; as first dealt 2 drawn, reserve 6;"
        " replaced 7; thin.",
        "- (e) replacements by kind: design-lessons 7; by stratum: pad/investment 7.",
        "- The owner's audit of (f) (D-027, A2.4): the document check failed its audit: 30 of 30 audited, 4"
        " stated (share 13.3%, Wilson 95% 5.3% to 29.7%); placed (f) instances outside the pack, not audited,"
        " 2; stale items 1.",
        "**(f): the document check failed its audit (D-027, A2.4). H-S2 is not assessed; nothing is retuned"
        " or rerun.**",
        "| (f), the document check failed its audit | S4 | ",
        "\n| (f), the document check failed its audit | ",  # by source and by country
        "| (f), the document check failed its audit | " + " | ".join(["not assessed"] * 5) + " |",
    ):
        assert line in page
    assert page.index("**(f):") < page.index("## Each category")
    assert "| (f) |" not in page

    def page_with(audit: dict[str, Any]) -> str:
        return tb.markdown(tb.build(entries, families, replace(inputs, f_audit=audit), planned=PLANNED))

    calm = page_with({})
    assert (
        "- The owner's audit of (f) (D-027, A2.4): not drawn; it is drawn after the first counted census."
        in calm
    )
    assert "**(f)" not in calm
    assert "failed its audit |" not in calm
    assert "| (f) | S4 |" in calm
    waiting: dict[str, Any] = {
        "drawn": 31,
        "expected": 31,
        "audited": 0,
        "stated": 0,
        "not_audited": ["f-x|p1"],
    }
    waiting |= {"stale": [], "status": "not audited"}
    assert (
        "(D-027, A2.4): 31 items drawn; not audited; placed (f) instances outside the pack, not audited, 1;"
        " stale items 0." in page_with(waiting)
    )
    partial = waiting | {"audited": 5, "stated": 4, "status": "audit incomplete: 5 of 31 answered"}
    found = page_with(partial)
    assert "(D-027, A2.4): audit incomplete: 5 of 31 answered, 4 stated so far, not scored; placed" in found
    assert "**(f)" not in found
    sure = page_with(partial | {"expected": 30, "stale": ["f-x|p9"], "status": fa.FAILED})
    assert (
        "(D-027, A2.4): the document check failed its audit: 4 stated in 5 of 30 answered (1 stale before an"
        " answer, never asked), more than a tenth of 30 whatever the rest say; not scored; placed" in sure
    )
    assert "**(f): the document check failed its audit" in sure
    scored = page_with(
        partial | {"expected": 30, "audited": 30, "stated": 0, "share": 0.0, "wilson95": [0.0, 0.1135]}
    )
    assert (
        "audit incomplete: 5 of 31 answered: 30 of 31 audited (1 stale before an answer, never asked), 0"
        in scored
    )


def test_statuses_is_the_ladder_per_category_and_scenario() -> None:
    entries, families = world()
    got = tb.statuses(entries, families, tb.scenarios(PACKS), {"c": False}, planned=PLANNED)
    table = tb.build(entries, families, tb.Inputs(packs=PACKS, disjoint={"c": False}), planned=PLANNED)
    assert got == {c: {s: table["categories"][c][s]["status"] for s in tb.SCENARIOS} for c in CATEGORIES}


def test_the_fixture_only_competency_questions_are_left_out_of_the_full_graph_counts() -> None:
    """D-027, A3: one full-graph instance per competency question a template carries (14 of 17)."""
    entries, families = world()
    table = tb.build(
        entries, families, tb.Inputs(packs=PACKS, cqs=("CQ01", "CQ05", "CQ06", "CQ12")), planned=PLANNED
    )
    assert set(table["reports"]["full_graph_per_cq"]) == {"CQ01"}
    assert set(table["reports"]["full_graph_different_per_cq"]) == {"CQ01"}
    assert "CQ05, CQ06, CQ12 are fixture tests only (D-027, A3)." in tb.markdown(table)
