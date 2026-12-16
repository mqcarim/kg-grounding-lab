"""Families and the instance draw (FEASIBILITY.md sections 3 and 7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from kglab.feasibility import allocate as al
from kglab.feasibility.draw import digest
from kglab.feasibility.templates import Slot, Template


def tmpl(tid: str, family: str, category: str = "b") -> Template:
    return Template(
        tid, family, category, "", "", "", "", False, "{p}", "set", "", "", "", 3, True, "x",
        (Slot("p", "project", "id"),), "", "", Path(f"{tid}.toml"),
    )  # fmt: skip


SIGNATURES = {"t1": "s-a", "t2": "s-a", "t3": "s-b", "t4": "s-c"}


def test_templates_with_one_signature_form_one_family() -> None:
    found = al.families(
        [tmpl("t1", "fa"), tmpl("t2", "fa"), tmpl("t3", "fb"), tmpl("t4", "fc", "c")],
        lambda t: SIGNATURES[t.id],
    )
    assert [(f.id, f.category, f.signature, f.templates) for f in found] == [
        ("fa", "b", "s-a", ("t1", "t2")),
        ("fb", "b", "s-b", ("t3",)),
        ("fc", "c", "s-c", ("t4",)),
    ]


@pytest.mark.parametrize(
    ("pool", "reason"),
    [
        ([tmpl("t1", "fa"), tmpl("t2", "fb")], "share one signature"),
        ([tmpl("t1", "fa"), tmpl("t3", "fa")], "2 signatures"),
        ([tmpl("t1", "fa"), tmpl("t2", "fa", "c")], "2 categories"),
    ],
)
def test_a_signature_under_two_names_or_a_family_of_two_kinds_is_refused(
    pool: list[Template], reason: str
) -> None:
    with pytest.raises(al.AllocationError, match=reason):
        al.families(pool, lambda t: SIGNATURES[t.id])


@pytest.mark.parametrize(("count", "dev"), [(0, 0), (1, 2), (8, 2), (10, 2), (11, 3), (15, 3), (16, 4)])
def test_the_first_max_2_or_a_fifth_of_a_categorys_families_are_dev(count: int, dev: int) -> None:
    assert al.dev_count(count) == dev


def test_families_split_by_the_digest_of_their_signature_within_their_category() -> None:
    found = [al.Family(f"f{i}", "b", f"sig-{i}", ()) for i in range(11)] + [al.Family("g", "c", "sig-g", ())]
    order = al.family_order(found)
    assert [f.category for f in order] == ["b"] * 11 + ["c"]
    assert [f.id for f in order[:11]] == [
        f.id for f in sorted(found[:11], key=lambda f: digest("family", f.signature))
    ]
    split = al.split_families(found)
    assert [split[f.id] for f in order[:11]] == ["dev"] * 3 + ["test"] * 8
    assert split["g"] == "dev"  # a category of one family has no test family


def test_a_familys_queue_takes_one_instance_per_country_per_pass_in_digest_order() -> None:
    instances = [("KEN", "p1"), ("KEN", "p2"), ("KEN", "p3"), ("BGD", "p4"), ("UZB", "p5"), ("UZB", "p6")]
    q = al.queue("fam", instances, lambda i: (i[1],), lambda i: i[0])

    def by_digest(*ids: str) -> list[str]:
        return sorted(ids, key=lambda p: digest("instance", f"fam|{p}"))

    ken, uzb = by_digest("p1", "p2", "p3"), by_digest("p5", "p6")
    assert [p for _c, p in q] == ["p4", ken[0], uzb[0], ken[1], uzb[1], ken[2]]
    assert al.instance_id("fam", ["a", "b"]) == "fam|a|b"


def test_the_deal_gives_one_per_family_per_turn_until_the_planned_count_then_the_reserve() -> None:
    queues = {"f1": list(range(10)), "f2": [100, 101], "f3": [200, 201, 202]}
    d = al.deal(queues, ["f1", "f2", "f3"], planned=5)
    assert d.drawn == {"f1": [0, 1], "f2": [100, 101], "f3": [200]}
    assert d.count == 5
    assert d.reserve[:3] == [("f3", 201), ("f1", 2), ("f3", 202)]
    held = {f: len(d.drawn[f]) + sum(1 for g, _ in d.reserve if g == f) for f in queues}
    assert held == {"f1": 8, "f2": 2, "f3": 3}  # the cap holds over the drawn and the reserve together


def test_a_pool_too_small_draws_what_it_has() -> None:
    d = al.deal({"f1": [1, 2], "f2": []}, ["f1", "f2", "f9"], planned=40)
    assert d.drawn == {"f1": [1, 2], "f2": [], "f9": []}
    assert d.reserve == []
    assert al.PLANNED["test"]["b"] == 60
    assert sum(al.PLANNED["test"].values()) == 280
    assert sum(al.PLANNED["dev"].values()) == 70
