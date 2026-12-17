"""The census table (kglab.feasibility.table): packs, scenarios, unlocks, the further reports and TABLE.md."""

from __future__ import annotations

import json
from typing import Any

import pytest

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
                    kw = {"part": "d1" if k < 5 else "d2", "side": "dac" if k % 2 else "worldbank"}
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
                entries.append(
                    Entry(
                        id=f"{fam.id}|0",
                        family=fam.id,
                        category=c,
                        split=split,  # type: ignore[arg-type]
                        items=items,
                        tags=frozenset({"er-verified"} if c == "b" and k == 0 else {"none"}),
                        source="adb" if k % 2 else "worldbank",
                        country="KEN",
                        rank=None,
                        anchors=(f"ent-{c}-{k % 3}",),
                        touches_dev=c == "c" and split == "test" and k < 2,
                        printed_name=c == "a" and k == 3,
                        full_graph=c == "a" and k == 0,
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
        return Entry(i, f"fam-{i}", "b", "test", frozenset(items), frozenset(), "adb", "KEN", None)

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


def test_the_further_reports() -> None:
    rep = build()["reports"]
    assert rep["d_sides"]["S0"] == {"dac": 2, "worldbank": 3, "c3_assessed": False}  # the d1 families only
    assert rep["d_sides"]["S2"] == {"dac": 4, "worldbank": 4, "c3_assessed": True}
    assert rep["d1_alone"]["S4"] == "not assessed"  # five d1 families
    assert rep["b_without_er_verified"]["S4"] == {"status": "not assessed", "test": 7, "test_families": 7}
    assert rep["dev_families_sharing_a_test_signature"] == []
    assert rep["test_instances_touching_a_dev_entity"]["c"] == 2
    assert rep["printed_names"]["a"] == 1  # family 3, which only the test split has
    assert rep["f_by_absence"] == {"no-record": 4, "no-value": 4}
    assert rep["full_graph_per_cq"] == {"CQ1": 2, "CQ2": 0}
    assert rep["pack_b"] == {}
    assert rep["pack_a"] == tb.PACK_A_NOTE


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
    assert "- (d) test families under S2: DAC side 4, World Bank side 4; C3 assessed." in page
    assert "| A | 1 | 45 to 60 | 1, 1 | 1, 1 | 0.02 to 0.02 |" in page
    assert "test: link 9, non-link 4" in page
    assert page.endswith("\n") and "\r" not in page
