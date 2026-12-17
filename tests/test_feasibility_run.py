"""The census after the checks (kglab.feasibility.run): pack B, discards, the deal, the whitelist, files."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from kglab.feasibility import allocate
from kglab.feasibility import packb as pb
from kglab.feasibility import run as rn
from kglab.feasibility.allocate import Split
from kglab.feasibility.instances import Outcome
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
    return rn.Facts(country="RWA" if o.slots[0][1].endswith("dev") else "KEN", source="worldbank")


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
        ("t-proj", "p1"),
        ("t-proj", "p2"),
        ("t-proj2", "p3"),
    ]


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
    twin = next(r for r in rows if r["template"] == "t-proj2" and r["slots"] == {"x": "p1"})
    assert twin["unplaced"] == "the same question as t-proj"
    anchors = json.loads(out["anchors.json"])
    assert anchors["pack_b"]["orphaned"] == ["er/r-b"]
    assert anchors["dev_countries"] == ["RWA"]
    assert json.loads(out["whitelist.json"])["count"] == 3
    assert json.loads(out["table.json"]) == json.loads(json.dumps(found.table))
    assert all(text.endswith("\n") and "\r" not in text for text in out.values())
