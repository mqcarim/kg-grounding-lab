"""The census after the checks (kglab.feasibility.run): pack B, discards, the deal, the whitelist, files."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from kglab.feasibility import allocate, ladder
from kglab.feasibility import faudit as fa
from kglab.feasibility import packb as pb
from kglab.feasibility import run as rn
from kglab.feasibility import table as tb
from kglab.feasibility import whitelist as wl
from kglab.feasibility.allocate import Split
from kglab.feasibility.instances import Check, Outcome
from kglab.feasibility.templates import CATEGORIES, Slot, Template

SKOS_CLOSE = "<http://www.w3.org/2004/02/skos/core#closeMatch>"
PLANNED: dict[Split, dict[str, int]] = {
    "test": dict.fromkeys(CATEGORIES, 3),
    "dev": dict.fromkeys(CATEGORIES, 1),
}


def tmpl(  # noqa: PLR0913 - a fixture's knobs
    tid: str, family: str, *, category: str = "b", slot: str = "project", reserve: bool = False,
    answer: str = "set", gold: str = "SELECT ?answer WHERE { ?p ?q ?answer }",
) -> Template:  # fmt: skip
    return Template(
        tid, family, category, "", "", "", "", reserve, "{x}", answer, "", "", "", 3, True, "x",
        (Slot("x", slot, "id"),), "", gold, Path(f"{tid}.toml"),
    )  # fmt: skip


def ok(t: str, value: str, *items: str, tags: tuple[str, ...] = ("none",)) -> Outcome:
    return Outcome(t, (("x", value),), None, tags, tuple(sorted(items)))


CLUSTERS = [
    pb.Cluster("er/r-a", ("ra1", "ra2"), frozenset({"KEN"}), 5, False),  # test, several records
    pb.Cluster("er/r-b", ("rb1",), frozenset({"RWA"}), 4, False),  # dev, one record
    pb.Cluster("er/r-c", ("rc1",), frozenset({"KEN"}), 4, False),  # test, never bound by an instance
]
WORLD = rn.World(
    clusters=CLUSTERS,
    rows={"er/r-a": 10, "er/r-b": 10, "er/r-c": 10},
    dev_countries=frozenset({"RWA"}),
    test_countries=frozenset({"KEN"}),
    groups=frozenset({"g1"}),
    pairs=frozenset({"c-1"}),
    sectors=frozenset({"wb-sector-AB", "wb-sector-CD"}),
    fallback=frozenset({"wb-sector-ZZ"}),
    cqs=("CQ1",),
    planned=PLANNED,
)


def facts(t: Template, o: Outcome) -> rn.Facts:
    return rn.Facts(
        country="RWA" if o.slots[0][1].endswith("dev") else "KEN", sources=frozenset({"worldbank"})
    )


def pool() -> tuple[list[Template], list[allocate.Family], dict[str, list[Outcome]]]:
    templates = [
        tmpl("t-org", "f-org", slot="organisation"),
        tmpl("t-proj", "f-proj"),
        tmpl("t-proj2", "f-proj"),  # a second wording of f-proj
        tmpl("t-res", "f-res", reserve=True),
        tmpl("t-d2", "f-d2", category="d", gold=f"SELECT ?answer WHERE {{ ?s {SKOS_CLOSE} ?answer }}"),
    ]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes = {
        "t-org": [
            ok("t-org", "er/r-a", "anchor:er/r-a"),
            ok("t-org", "er/r-b", "anchor:er/r-b", "census:c-9"),  # needs a pair no pack verifies
            Outcome("t-org", (("x", "er/r-c"),), "surface"),
            ok("t-org", "er/r-z", "anchor:er/r-z"),  # an organisation outside pack B's frame: never drawn
        ],
        "t-proj": [ok("t-proj", "p1"), ok("t-proj", "p2", "er:g1")],
        "t-proj2": [ok("t-proj2", "p1"), ok("t-proj2", "p3")],
        "t-res": [ok("t-res", "p4")],
        "t-d2": [ok("t-d2", "p5", "enrich:wb-sector-AB", tags=("enrich-verified",))],
    }
    return templates, families, outcomes


def census(world: rn.World = WORLD) -> rn.Census:
    templates, families, outcomes = pool()
    return rn.census(templates, families, outcomes, facts, world)


def test_only_bound_organisations_are_eligible_and_the_draw_is_pack_bs() -> None:
    templates, _, outcomes = pool()
    assert rn.eligible_anchors(templates, outcomes) == {"er/r-a", "er/r-b", "er/r-z"}  # r-c failed its check
    found = census()
    assert [a.organisation for a in found.packb.anchors] == ["er/r-b", "er/r-a"]  # dev first
    assert found.packb.frame == 3


def test_an_instance_whose_anchor_was_not_drawn_is_discarded_and_a_cut_is_costed() -> None:
    found = census(replace(WORLD, rows={"er/r-a": 10, "er/r-b": 595, "er/r-c": 10}))
    assert [a.organisation for a in found.packb.cut] == ["er/r-a"]
    assert found.discarded == {"b": 2}
    assert found.table["reports"]["pack_b"]["cut_cost"] == {"b": 1}
    assert found.unplaced["t-org", (("x", "er/r-z"),)] == "its anchor was not drawn"
    assert all(p.outcome.slots != (("x", "er/r-a"),) for p in found.placed)
    assert found.unplaced["t-org", (("x", "er/r-a"),)] == "its anchor was cut"


def test_one_binding_in_two_templates_of_a_family_is_one_instance() -> None:
    found = census()
    proj = [p.outcome for p in found.placed if p.family == "f-proj"]
    assert sorted((o.template, o.slots[0][1]) for o in proj) == [
        ("t-proj", "p2"),
        ("t-proj2", "p1"),  # R9: t-proj2's duplicate digest for p1 (0209...) is below t-proj's (2fb1...)
        ("t-proj2", "p3"),
    ]
    assert found.unplaced["t-proj", (("x", "p1"),)] == "the same question as t-proj2"
    assert found.table["reports"]["duplicate_bindings"] == {"b": {"bindings": 1, "differing": 0}}


def test_reserve_families_are_dealt_whole_to_the_reserve() -> None:
    found = census()
    res = [p for p in found.placed if p.family == "f-res"]
    assert [(p.rank, p.outcome.slots[0][1]) for p in res] == [(0, "p4")]
    assert found.reserve_families == {"f-res"}


def test_a_family_mixing_reserve_and_planned_templates_is_refused() -> None:
    templates = [tmpl("t1", "f"), tmpl("t2", "f", reserve=True)]
    families = allocate.families(templates, lambda t: "sig")
    with pytest.raises(rn.RunError, match="mixes reserve and planned"):
        rn.census(templates, families, {}, facts, WORLD)


def test_the_whitelist_is_the_closure_with_every_sector_once_a_quantifier_crosses() -> None:
    found = census()
    assert found.whitelist.concepts == ("wb-sector-AB", "wb-sector-CD", "wb-sector-ZZ")
    assert rn.crosses(tmpl("x", "y", gold=f"SELECT ?a WHERE {{ ?s {SKOS_CLOSE} ?a }}"))
    assert not rn.crosses(tmpl("x", "y"))
    templates, families, outcomes = pool()
    count = [t for t in templates if t.id != "t-d2"] + [
        tmpl(
            "t-d2",
            "f-d2",
            category="d",
            answer="value",
            gold=f"SELECT ?answer WHERE {{ ?s {SKOS_CLOSE} ?answer }}",
        )
    ]
    single = rn.census(count, families, outcomes, facts, WORLD)
    assert single.whitelist.concepts == ("wb-sector-AB", "wb-sector-ZZ")  # a single value quantifies nothing


def test_a_drawn_anchor_left_with_nothing_available_is_reported() -> None:
    assert census().orphaned == ("er/r-b",)


def test_the_files() -> None:
    found = census()
    out = rn.files(found, dev=["RWA"], test=["KEN"])
    assert set(out) == {
        "families.jsonl",
        "instances.jsonl",
        "anchors.json",
        "whitelist.json",
        "table.json",
        "TABLE.md",
    }
    families = [json.loads(line) for line in out["families.jsonl"].splitlines()]
    assert {f["id"] for f in families} == {"f-org", "f-proj", "f-res", "f-d2"}
    assert next(f for f in families if f["id"] == "f-d2")["tags"] == ["enrich-verified"]
    rows = [json.loads(line) for line in out["instances.jsonl"].splitlines()]
    assert len(rows) == 10  # every binding the checks saw
    failed = [r for r in rows if r["failed"]]
    assert [(r["template"], r["failed"]) for r in failed] == [("t-org", "surface")]
    twin = next(r for r in rows if r["template"] == "t-proj" and r["slots"] == {"x": "p1"})
    assert twin["unplaced"] == "the same question as t-proj2"
    anchors = json.loads(out["anchors.json"])
    assert anchors["pack_b"]["orphaned"] == ["er/r-b"]
    assert anchors["dev_countries"] == ["RWA"]
    assert json.loads(out["whitelist.json"])["count"] == 3
    assert json.loads(out["table.json"]) == json.loads(json.dumps(found.table))
    assert all(text.endswith("\n") and "\r" not in text for text in out.values())


def test_r8_splits_discards_by_slot_and_by_cause_and_r1_counts_anchors_outside_the_slots() -> None:
    templates, families, outcomes = pool()
    outcomes["t-proj"].append(ok("t-proj", "p7", "anchor:er/r-q"))  # an organisation filling no slot
    outcomes["t-proj"].append(ok("t-proj", "p8", "anchor:er/r-a"))  # drawn: it survives R8
    found = rn.census(
        templates, families, outcomes, facts, replace(WORLD, rows={"er/r-a": 10, "er/r-b": 595})
    )
    rep = found.table["reports"]
    assert rep["anchor_discards"] == {
        "b": {"organisation slot": {"cut": 1, "not drawn": 1}, "other": {"cut": 1, "not drawn": 1}}
    }
    assert found.discarded == {"b": 4}
    assert rep["pack_b"]["cut_cost"] == {"b": 2}
    assert rep["slot_instances_lost_to_unmerged"] == {
        "b": 2
    }  # under G-org and R8: the organisation-slot discards
    assert rep["anchors_outside_slots"] == {"b": {"instances": 2, "survive": 0}}  # r-a was cut in this world
    glossary = [*templates, tmpl("t-reg", "f-reg", slot="registry-organisation")]
    families_g = allocate.families(glossary, lambda t: f"sig-{t.family}")
    outcomes_g = {
        **outcomes,
        "t-reg": [ok("t-reg", "er/r-q", "anchor:er/r-q")],
    }  # only organisation slots count
    found = rn.census(
        glossary, families_g, outcomes_g, facts, replace(WORLD, rows={"er/r-a": 10, "er/r-b": 595})
    )
    assert found.table["reports"]["anchor_discards"]["b"]["other"] == {"cut": 1, "not drawn": 2}
    kept = rn.census(templates, families, outcomes, facts, WORLD).table["reports"]["anchors_outside_slots"]
    assert kept == {"b": {"instances": 2, "survive": 1}}


def test_r9_chooses_after_the_discard_so_a_discarded_template_never_takes_a_binding() -> None:
    templates, families, outcomes = pool()
    outcomes["t-proj2"] = [ok("t-proj2", "p1", "anchor:er/r-z"), ok("t-proj2", "p3")]  # p1: never drawn
    found = rn.census(templates, families, outcomes, facts, WORLD)
    assert ("t-proj", "p1") in {(p.outcome.template, p.outcome.slots[0][1]) for p in found.placed}
    assert found.unplaced["t-proj2", (("x", "p1"),)] == "its anchor was not drawn"
    assert found.table["reports"]["duplicate_bindings"] == {}


def test_r9_flags_a_binding_whose_templates_answer_differently() -> None:
    templates, families, outcomes = pool()
    outcomes["t-proj2"][0] = replace(outcomes["t-proj2"][0], answer_digest="other")
    found = rn.census(templates, families, outcomes, facts, WORLD)
    assert found.table["reports"]["duplicate_bindings"] == {"b": {"bindings": 1, "differing": 1}}
    outcomes["t-proj2"][0] = replace(outcomes["t-proj2"][0], answer_digest="", tags=("registry-exact",))
    found = rn.census(templates, families, outcomes, facts, WORLD)
    assert found.table["reports"]["duplicate_bindings"] == {"b": {"bindings": 1, "differing": 1}}


def test_r8_sensitivity_deals_the_discarded_instances_and_leaves_them_unavailable() -> None:
    templates, families, outcomes = pool()
    found = rn.census(templates, families, outcomes, facts, WORLD)
    sensitivity = found.table["reports"]["anchor_discard_sensitivity"]
    assert set(sensitivity) == set(CATEGORIES)
    assert sensitivity["a"] == dict.fromkeys(("S0", "S1", "S2", "S3", "S4"), "not assessed, dev short")
    assert set(sensitivity["b"].values()) <= {"not assessed", "not assessed, dev short"}


def test_disjoint_is_computed_over_the_placed_instances_and_exempts_glossary_slots() -> None:
    templates = [tmpl("t-d", "f-d"), tmpl("t-t", "f-t"), tmpl("t-u", "f-u"), tmpl("t-y", "f-y", slot="year")]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    split = allocate.split_families(families)
    dev = next(f for f in split if split[f] == "dev")
    test = next(f for f in split if split[f] == "test" and f != "f-y")
    tid = {f.id: f.templates[0] for f in families}
    outcomes = {
        tid[dev]: [ok(tid[dev], "p1")],
        tid[test]: [ok(tid[test], "p1")],  # p1 anchors both splits
        "t-y": [ok("t-y", "2020")],  # a glossary slot: exempt
    }
    found = rn.census(templates, families, outcomes, facts, WORLD)
    assert found.table["reports"]["disjoint"]["b"] is False
    assert found.table["reports"]["entities_in_both_splits"] == ["project:p1"]
    assert "anchors not disjoint" in found.table["categories"]["b"]["S4"]["reasons"]
    assert rn.entity_anchors(tmpl("t", "f", slot="year"), ok("t", "2020")) == frozenset()


def test_g7_reruns_negating_instances_under_every_scenario_where_they_are_available() -> None:
    negating = "SELECT ?answer WHERE { ?p ?q ?answer FILTER NOT EXISTS { ?answer ?r ?s } }"
    templates = [tmpl("t-n", "f-n", gold=negating), tmpl("t-p", "f-p")]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes = {"t-n": [ok("t-n", "p1", "er:g1")], "t-p": [ok("t-p", "p2")]}  # g1: pack A, so not under S0
    asked: list[tuple[str, frozenset[str]]] = []

    def same(t: Template, slots: tuple[tuple[str, str], ...], items: frozenset[str]) -> str:
        asked.append((t.id, items))
        return ""

    rn.census(templates, families, outcomes, facts, WORLD, rerun=same)
    assert [t for t, _ in asked] == ["t-n"] * 4  # every preset it is available under; never t-p

    def differs(t: Template, slots: tuple[tuple[str, str], ...], items: frozenset[str]) -> str:
        return "other" if "er:g1" in items else ""

    with pytest.raises(rn.RunError, match=r"t-n at p1 under S1"):
        rn.census(templates, families, outcomes, facts, WORLD, rerun=differs)


def test_cross_source_templates_are_dealt_on_their_own_outside_every_ladder() -> None:
    templates, families, outcomes = pool()
    x = [tmpl(f"t-x{k}", f"f-x{k}", category="x", slot="organisation") for k in range(3)]
    templates += x
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    for k, t in enumerate(x):
        outcomes[t.id] = [ok(t.id, f"er/r-x{k}-{v}", "census:c-1") for v in range(10)]
    outcomes["t-x0"][0] = ok(
        "t-x0", "er/r-c", "anchor:er/r-c", "census:c-1"
    )  # a pack B cluster no other binds
    found = rn.census(templates, families, outcomes, facts, WORLD)
    assert "er/r-c" not in {a.organisation for a in found.packb.anchors}  # x never makes an anchor eligible
    placed = [p for p in found.placed if p.category == "x"]
    assert len(placed) == 24  # 3 families, each at its cap of 8: no planned count
    assert {p.rank for p in placed} == {None}
    block = found.table["reports"]["cross_source"]
    assert block["families"] == {"dev": 2, "test": 1}
    assert block["available_s4"] == 24
    assert block["census_pairs_s4"] == 1
    assert block["uzbekistan_s4"] == 0
    assert all(c in CATEGORIES for c in found.table["categories"])
    assert found.table["reports"]["beyond_the_cap"] == {"x": 5}  # 2, 2 and 1: R8 discarded x0's er/r-c
    assert found.table["reports"]["anchor_discards"]["x"] == {"organisation slot": {"not drawn": 1}}


def test_a_whitelist_that_cannot_be_cut_to_the_cap_stops_the_census(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wl.whitelist, "__defaults__", (1,))  # the census calls it with the default cap
    with pytest.raises(rn.RunError, match="no theme-crossing template is left"):
        census()


def test_a_concept_beside_a_country_slot_anchors_nothing_for_disjoint() -> None:
    two = replace(
        tmpl("t", "f", slot="concept:sector"),
        slots=(Slot("x", "concept:sector", "id"), Slot("c", "country", "id")),
    )
    found = Outcome("t", (("x", "wb-sector-AB"), ("c", "country-KEN")), None)
    assert rn.entity_anchors(two, found) == {"country:country-KEN"}
    alone = tmpl("t", "f", slot="concept:sector")
    assert rn.entity_anchors(alone, ok("t", "wb-sector-AB")) == {"concept:sector:wb-sector-AB"}


def test_an_e_template_with_no_gold_query_goes_through_the_census() -> None:
    """D-027, A1: no step after the checks reads (e)'s missing gold query (R4's flag, G7's rerun)."""
    templates, _families, outcomes = pool()
    templates.append(
        replace(tmpl("t-e", "f-e", category="e", slot="document", answer="narrative", gold=""), cap=1)
    )
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes["t-e"] = [ok("t-e", "wds-1"), ok("t-e", "wds-2")]

    def rerun(_t: Template, _slots: object, _scenario: frozenset[str]) -> str:
        return ""

    found = rn.census(templates, families, outcomes, facts, WORLD, rerun=rerun)
    assert sorted(dict(p.outcome.slots)["x"] for p in found.placed if p.category == "e") == ["wds-1", "wds-2"]


def test_the_census_reports_f_and_e_by_family_and_study_country_apart() -> None:
    """D-027: (f)'s pending, hit and clear with its twin (A2.7); (e)'s anchors, reserve and replacements
    (A1.5, A1.6); a binding outside the study apart from one on the wrong side (B1)."""
    templates, _families, outcomes = pool()
    f = replace(tmpl("t-f", "f-f", category="f", answer="absent"), cap=1, answerable="t-proj")
    f = replace(f, absence="absent-from-corpus")
    e = replace(tmpl("t-e", "f-e", category="e", slot="document", answer="narrative", gold=""), cap=1)
    other = replace(tmpl("t-e2", "f-e2", category="e", slot="document", answer="narrative", gold=""), cap=1)
    templates += [
        f,
        replace(e, doc_type="pad", kind="design-lessons"),
        replace(other, kind="appraisal-risks"),
    ]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    late: tuple[Check, ...] = (
        "local-document",
        "local-document",
        "document",
        "split",
        "answer",
        "full-graph",
    )
    outcomes["t-f"] = [Outcome("t-f", (("x", f"f{i}"),), x) for i, x in enumerate(late)] + [ok("t-f", "f9")]
    outcomes["t-e"] = [ok("t-e", "wds-1"), ok("t-e", "wds-2"), Outcome("t-e", (("x", "wds-3"),), "heading")]
    outcomes["t-e2"] = [ok("t-e2", "wds-1"), ok("t-e2", "wds-2")]
    outcomes["t-proj"].append(Outcome("t-proj", (("x", "p6"),), "study-country"))
    found = rn.census(templates, families, outcomes, facts, WORLD)
    rep = found.table["reports"]
    ff = rep["f_families"]["f-f"]
    assert (ff["kind"], ff["pending"], ff["hit"], ff["clear"]) == ("absent-from-corpus", 2, 1, 3)
    assert (ff["twins"], ff["twin_instances"]) == (["t-proj"], 2)
    assert ff["twin_family_dev"] == (["f-proj"] if found.family_split["f-proj"] == "dev" else [])
    assert ff["publishers"] == {"f": ["worldbank"], "twin": ["worldbank"]}
    assert rep["study_country_apart_from_split"]["b"] == {"study-country": 1, "split": 0}
    assert rep["study_country_apart_from_split"]["f"] == {"study-country": 0, "split": 1}
    fe = rep["e_families"]["f-e"]
    assert (fe["doc_type"], fe["kind"], fe["eligible"]) == ("pad", "design-lessons", 2)
    assert (fe["drawn"], fe["reserve"], fe["replaced"], fe["thin"]) == (0, 2, 0, False)
    e2 = {p.rank is None: dict(p.outcome.slots)["x"] for p in found.placed if p.family == "f-e2"}
    assert len(e2) == 2  # one drawn, one in reserve: rank 1, the category's rank 0 is f-e's
    assert [p.rank for p in found.placed if p.family == "f-e2" and p.rank is not None] == [1]

    def line(doc: str, kind: str = "appraisal-risks") -> rn.Replacement:
        return rn.Replacement(doc, kind, "pad/investment", "section not found", "no section")

    first, then = line(e2[True]), line(e2[False])
    after = rn.census(templates, families, outcomes, facts, replace(WORLD, replacements=(first,)))
    now = {dict(p.outcome.slots)["x"]: p for p in after.placed if p.family == "f-e2"}
    assert list(now) == [e2[False]]  # the rejected anchor leaves the deal ...
    assert (now[e2[False]].rank, now[e2[False]].outcome.items) == (None, ())  # ... and the next is drawn
    assert (
        after.unplaced["t-e2", (("x", e2[True]),)]
        == "replaced at gold-writing: section not found (D-027, A1.6)"
    )
    assert after.table["reports"]["e_families"]["f-e2"] | {"doc_type": ""} == {
        "doc_type": "", "kind": "appraisal-risks", "eligible": 2, "drawn": 1, "reserve": 1, "replaced": 1,
        "thin": False,
    }  # fmt: skip
    assert [p.rank for p in after.placed if p.family == "f-e"] == [
        p.rank for p in found.placed if p.family == "f-e"
    ]
    rows = [json.loads(r) for r in rn.files(after, dev=(), test=())["instances.jsonl"].splitlines()]
    assert [r.get("unplaced") for r in rows if r["template"] == "t-e2" and r["slots"]["x"] == e2[True]] == [
        "replaced at gold-writing: section not found (D-027, A1.6)"
    ]
    both = rn.census(templates, families, outcomes, facts, replace(WORLD, replacements=(first, then)))
    assert [p for p in both.placed if p.family == "f-e2"] == []  # none left
    e_rep = both.table["reports"]["e_families"]["f-e2"]
    assert (e_rep["replaced"], e_rep["thin"]) == (2, True)
    assert both.table["reports"]["e_families"]["f-e"]["replaced"] == 0  # same documents, another kind
    assert both.table["reports"]["e_replacements"] == {
        "by_kind": {"appraisal-risks": 2},
        "by_stratum": {"pad/investment": 2},
    }
    for lines, why in (
        ((first, first), "rejected twice"),
        ((line("wds-9"),), "never offered"),
    ):
        with pytest.raises(rn.RunError, match=why):
            rn.census(templates, families, outcomes, facts, replace(WORLD, replacements=lines))


def test_a_replacement_of_an_anchor_never_offered_stops_the_census() -> None:
    templates, _families, outcomes = pool()
    e = replace(
        tmpl("t-e", "f-e", category="e", slot="document", answer="narrative", gold=""),
        cap=1,
        kind="design-lessons",
    )
    templates.append(e)
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes["t-e"] = [ok("t-e", "wds-1")]
    for doc, kind in (("wds-9", "design-lessons"), ("wds-1", "appraisal-risks")):
        stray = rn.Replacement(doc, kind, "pad/investment", "slice-answerable", "stated in the abstract")
        with pytest.raises(rn.RunError, match="never offered"):
            rn.census(templates, families, outcomes, facts, replace(WORLD, replacements=(stray,)))


def test_a_replacement_rejects_only_an_anchor_the_ladder_selects() -> None:
    """D-027, A1.6: a line rejects a drawn anchor, or one the ladder's fill took from the reserve once a
    family ran out; an anchor in reserve that nothing selects is refused, so no order is skipped."""
    templates, _families, outcomes = pool()
    e = replace(tmpl("t-e", "f-e", category="e", slot="document", answer="narrative", gold=""), cap=1)
    other = replace(tmpl("t-e2", "f-e2", category="e", slot="document", answer="narrative", gold=""), cap=1)
    templates += [replace(e, doc_type="pad", kind="design-lessons"), replace(other, kind="appraisal-risks")]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes["t-e"] = [ok("t-e", "wds-1"), ok("t-e", "wds-2")]
    outcomes["t-e2"] = [ok("t-e2", "wds-1"), ok("t-e2", "wds-2")]
    found = rn.census(templates, families, outcomes, facts, WORLD)
    e2 = {p.rank is None: dict(p.outcome.slots)["x"] for p in found.placed if p.family == "f-e2"}
    assert len(e2) == 2  # one drawn, one in reserve; the split's one planned (e) instance is drawn

    def run(*lines: rn.Replacement) -> rn.Census:
        return rn.census(templates, families, outcomes, facts, replace(WORLD, replacements=lines))

    def line(doc: str, kind: str = "appraisal-risks") -> rn.Replacement:
        return rn.Replacement(doc, kind, "pad/investment", "section not found", "no section")

    with pytest.raises(rn.RunError, match="not among the anchors the ladder selects"):
        run(line(e2[False]))  # in reserve, and the split is full: no gold-writer was given it
    first, then = line(e2[True]), line(e2[False])
    queue = sorted((p.rank, dict(p.outcome.slots)["x"]) for p in found.placed if p.family == "f-e")
    assert len(queue) == 2 and all(r is not None for r, _ in queue)  # f-e is all reserve
    thin = run(first, then)  # f-e2 runs out: the fill takes f-e's reserve in rank order
    assert [p.rank for p in thin.placed if p.family == "f-e"] == [r for r, _ in queue]
    with pytest.raises(rn.RunError, match="not among the anchors the ladder selects"):
        run(first, then, line(queue[1][1], "design-lessons"))  # the fill has not reached it
    once = run(first, then, line(queue[0][1], "design-lessons"))  # filled, so given: it may go
    assert [dict(p.outcome.slots)["x"] for p in once.placed if p.category == "e"] == [queue[1][1]]
    gone = run(first, then, line(queue[0][1], "design-lessons"), line(queue[1][1], "design-lessons"))
    assert [p for p in gone.placed if p.category == "e"] == []  # the fill moved on, and that one went too


def test_the_fill_may_select_two_reserve_anchors_of_one_family_and_either_may_be_rejected() -> None:
    """The method audit's case: two families run out, the fill takes two reserve anchors of a third, and a
    line may reject the later one first; one the fill never reached is refused."""
    t = {
        k: replace(tmpl(f"t-{k}", f"f-{k}", category="e", slot="document"), kind=kind)
        for k, kind in (("a", "design-lessons"), ("b", "appraisal-risks"), ("c", "context-problem"))
    }
    by_id = {x.id: x for x in t.values()}
    lane = rn.Facts(country="KEN")
    rows = {f"f-{k}": ladder.FamilyRow(f"f-{k}", "e", "test", False) for k in t}
    planned: dict[Split, dict[str, int]] = {"test": {"e": 3}, "dev": {"e": 0}}

    def placed(k: str, doc: str, rank: int | None) -> rn.Placed:
        return rn.Placed(ok(f"t-{k}", doc), f"f-{k}", "e", "test", lane, rank)

    deal = [
        placed("a", "wds-1", None), placed("b", "wds-2", None), placed("c", "wds-3", None),
        placed("a", "wds-4", 0), placed("a", "wds-5", 1), placed("a", "wds-6", 2),
    ]  # fmt: skip

    def selected(now: Sequence[rn.Placed]) -> frozenset[str]:
        return rn.e_selected(now, by_id, rows, planned)

    def line(doc: str, kind: str) -> rn.Replacement:
        return rn.Replacement(doc, kind, "pad/investment", "section not found", "no section")

    thin = [line("wds-2", "appraisal-risks"), line("wds-3", "context-problem")]
    out, _ = rn.apply_replacements(deal, by_id, [*thin, line("wds-5", "design-lessons")], selected)
    assert {dict(p.outcome.slots)["x"] for p in out} == {"wds-1", "wds-4", "wds-6"}
    with pytest.raises(rn.RunError, match="not among the anchors the ladder selects"):
        rn.apply_replacements(deal, by_id, [*thin, line("wds-6", "design-lessons")], selected)
    with pytest.raises(rn.RunError, match="not among the anchors the ladder selects"):
        rn.apply_replacements(deal, by_id, [line("wds-4", "design-lessons")], selected)  # nothing ran out


def test_a_stated_f_item_stays_dealt_unavailable_with_its_siblings_and_the_audit_is_reported() -> None:
    """D-027, A2.4: a stated (or unsure) item is a gold error. It stays dealt with the item audit:stated, as
    does R9's sibling (the other template's binding of the same slot values), so the ladder's usual fill takes
    its place and no sibling returns it; a placed instance outside the pack is "not audited"."""
    templates, _families, outcomes = pool()
    f = replace(tmpl("t-f", "f-f", category="f", answer="absent"), cap=1, answerable="t-proj")
    templates += [
        replace(f, absence="absent-from-corpus"),
        replace(f, id="t-f2", absence="absent-from-corpus"),
    ]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    for t in ("t-f", "t-f2"):
        outcomes[t] = [ok(t, "f1"), ok(t, "f2"), ok(t, "f3")]
    before = rn.census(templates, families, outcomes, facts, WORLD)
    first = [p for p in before.placed if p.category == "f" and p.rank is None]
    assert len(first) == 1
    gone = fa.Item(first[0].outcome.template, first[0].outcome.slots)
    world = replace(WORLD, audit_pack=(gone,), audit_verdicts={gone.id: "unsure"})
    after = rn.census(templates, families, outcomes, facts, world)
    assert [(p.id, p.rank) for p in after.placed] == [(p.id, p.rank) for p in before.placed]
    dealt = {p.outcome.slots: p.outcome.items for p in after.placed if p.category == "f"}
    assert dealt[gone.slots] == (fa.STATED_ITEM,)
    assert all(items == () for slots, items in dealt.items() if slots != gone.slots)
    rows = [json.loads(r) for r in rn.files(after, dev=(), test=())["instances.jsonl"].splitlines()]
    flagged = {(r["template"], r["slots"]["x"]) for r in rows if r.get("stated_in_audit")}
    assert flagged == {(t, dict(gone.slots)["x"]) for t in ("t-f", "t-f2")}
    assert all(r["stated_in_audit"] is True for r in rows if "stated_in_audit" in r)
    marked = {(t, o.slots) for t in ("t-f", "t-f2") for o in after.outcomes[t] if fa.STATED_ITEM in o.items}
    assert marked == {("t-f", gone.slots), ("t-f2", gone.slots)}  # the sibling too
    assert not any(fa.STATED_ITEM in o.items for os in before.outcomes.values() for o in os)
    for s in tb.SCENARIOS:
        was, now = before.table["categories"]["f"][s], after.table["categories"]["f"][s]
        assert (was["filled"], now["filled"], now["dev"]) == (0, 1, was["dev"])
    audit = after.table["reports"]["f_audit"]
    assert (audit["drawn"], audit["audited"], audit["stated"], audit["status"]) == (1, 1, 1, fa.FAILED)
    placed_f = sorted(
        fa.Item(p.outcome.template, p.outcome.slots).id for p in after.placed if p.category == "f"
    )
    assert audit["not_audited"] == sorted(set(placed_f) - {gone.id})
    assert len(audit["not_audited"]) == 2  # a reserve instance counts too
    assert audit["stale"] == []
    assert before.table["reports"]["f_audit"] == {}  # no pack, nothing reported
    unread = replace(WORLD, audit_pack=(gone,))
    assert rn.census(templates, families, outcomes, facts, unread).table["reports"]["f_audit"]["status"] == (
        fa.NOT_AUDITED
    )
    kept = rn.census(
        templates, families, outcomes, facts, replace(world, audit_verdicts={gone.id: "not stated"})
    )
    assert all(fa.STATED_ITEM not in p.outcome.items for p in kept.placed)
    assert kept.table["reports"]["f_audit"]["status"] == "audited"


def test_a_pack_item_with_no_valid_instance_is_stale_not_an_error() -> None:
    """D-027, A2.4: a pack item whose instance is gone (a template dropped by a logged change) is reported
    stale; its verdict still counts, one never answered leaves the count, and an item left unanswered keeps
    the audit incomplete."""
    templates, _families, outcomes = pool()
    f = replace(tmpl("t-f", "f-f", category="f", answer="absent"), cap=1, answerable="t-proj")
    templates.append(replace(f, absence="absent-from-corpus"))
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes["t-f"] = [ok("t-f", "f1"), ok("t-f", "f2")]
    gone = fa.Item("t-f", (("x", "f9"),))
    other = fa.Item("t-proj", (("x", "p1"),))
    asked = fa.Item("t-f", (("x", "f1"),))
    world = replace(WORLD, audit_pack=(gone, other, asked), audit_verdicts={gone.id: "not stated"})
    audit = rn.census(templates, families, outcomes, facts, world).table["reports"]["f_audit"]
    assert audit["stale"] == sorted([gone.id, other.id])
    assert (audit["drawn"], audit["expected"], audit["audited"], audit["stated"]) == (3, 2, 1, 0)
    assert audit["status"] == "audit incomplete: 1 of 2 answered"
    assert "share" not in audit


def test_an_e_instances_anchor_is_its_one_document_slot() -> None:
    """D-027, A1.1: the replacement file names the document, whatever other slot the template has."""
    two = replace(
        tmpl("t-e", "f-e", category="e"), slots=(Slot("p", "project", "id"), Slot("x", "document", "id"))
    )
    assert rn._document_of(two, Outcome("t-e", (("p", "wb-P1"), ("x", "wds-1")), None)) == "wds-1"
    with pytest.raises(rn.RunError, match="one document slot"):
        rn._document_of(tmpl("t-e", "f-e", category="e"), ok("t-e", "wds-1"))


def test_a_replacement_draws_the_familys_next_reserve_instance_by_its_own_queue() -> None:
    """D-027, A1.6: the next is the family's reserve instance of lowest rank; another family is untouched."""
    t = replace(tmpl("t-e", "f-e", category="e", slot="document"), kind="design-lessons")
    by_id = {"t-e": t}
    lane = rn.Facts(country="KEN")

    def placed(doc: str, family: str, rank: int | None) -> rn.Placed:
        return rn.Placed(ok("t-e", doc), family, "e", "test", lane, rank)

    deal = [
        placed("wds-1", "F", None),
        placed("wds-2", "F", 3),
        placed("wds-3", "F", 1),
        placed("wds-4", "G", 0),
    ]
    line = rn.Replacement("wds-1", "design-lessons", "pad/investment", "section not found", "no section")
    out, rejected = rn.apply_replacements(deal, by_id, [line], lambda now: frozenset(p.id for p in now))
    assert {dict(p.outcome.slots)["x"]: p.rank for p in out} == {"wds-2": 3, "wds-3": None, "wds-4": 0}
    assert rejected == {
        ("t-e", (("x", "wds-1"),)): "replaced at gold-writing: section not found (D-027, A1.6)"
    }


def test_two_e_instances_of_one_kind_on_one_document_stop_the_census() -> None:
    """D-027, A1.6 with A1.2: a replacement line names a document and a kind, so two placed instances
    that share both could not be told apart. A1.2 keeps a document to one type; the census refuses if not."""
    templates, _families, outcomes = pool()
    e = replace(tmpl("t-e", "f-e", category="e", slot="document", answer="narrative", gold=""), cap=1)
    templates += [
        replace(e, doc_type="pad", kind="appraisal-risks"),
        replace(e, id="t-e2", family="f-e2", doc_type="icr", kind="appraisal-risks"),
    ]
    families = allocate.families(templates, lambda t: f"sig-{t.family}")
    outcomes["t-e"] = [ok("t-e", "wds-1")]
    outcomes["t-e2"] = [ok("t-e2", "wds-1")]
    with pytest.raises(rn.RunError, match="share a kind and a document"):
        rn.census(templates, families, outcomes, facts, WORLD)
