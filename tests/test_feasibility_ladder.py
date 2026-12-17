"""The ladder of D-022 F5 (kglab.feasibility.ladder): each rung, its readings and the table's flags."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import Any

import pytest

from kglab.feasibility import ladder
from kglab.feasibility.allocate import Split
from kglab.feasibility.ladder import Entry, FamilyRow

PLANNED: dict[Split, dict[str, int]] = {"test": {"b": 16, "e": 12}, "dev": {"b": 4, "e": 4}}
ADB = frozenset({"adb"})


def world(  # noqa: PLR0913 - a fixture's knobs
    *,
    category: str = "b",
    test_families: int = 8,
    dev_families: int = 2,
    per_family: int = 2,
    reserve_per_family: int = 1,
    item: str = "",
    sources: tuple[str, ...] = ("worldbank", "adb"),
) -> tuple[list[Entry], dict[str, FamilyRow]]:
    """``test_families`` x ``per_family`` drawn test instances, each family with reserves behind them."""
    entries: list[Entry] = []
    families: dict[str, FamilyRow] = {}
    rank = 0
    splits: tuple[tuple[Split, int], ...] = (("test", test_families), ("dev", dev_families))
    for split, n in splits:
        for f in range(n):
            fam = f"{category}{split}-{f}"
            families[fam] = FamilyRow(fam, category, split, reserve=False)
            for k in range(per_family + reserve_per_family):
                drawn = k < per_family
                entries.append(
                    Entry(
                        id=f"{fam}|{k}",
                        family=fam,
                        category=category,
                        split=split,
                        items=frozenset({item}) if item and drawn else frozenset(),
                        tags=frozenset({"er-verified"} if item and drawn else {"none"}),
                        sources=frozenset({sources[(f + k) % len(sources)]}),
                        country="KEN" if k % 2 else "NPL",
                        rank=None if drawn else rank,
                    )
                )
                if not drawn:
                    rank += 1
    return entries, families


def reserve_family(fam: str, n: int, tags: set[str], start: int) -> list[Entry]:
    return [Entry(f"{fam}|{k}", fam, "b", "test", frozenset(), frozenset(tags), ADB, "KEN", start + k)
            for k in range(n)]  # fmt: skip


def climb(entries: list[Entry], families: dict[str, FamilyRow], scenario: set[str] | None = None,
          **kw: Any) -> ladder.Rung:  # fmt: skip
    return ladder.climb("b", entries, families, scenario or set(), planned=PLANNED, **kw)


def test_feasible_without_a_fill() -> None:
    entries, families = world(test_families=8, per_family=2)  # 16 drawn test instances, 16 planned
    rung = climb(entries, families)
    assert rung.step == "feasible"
    assert rung.status == "feasible"
    assert rung.reasons == ()
    assert rung.filled == 0
    assert not rung.dev_short
    assert rung.drawn_test_families == rung.test_families == 8
    assert rung.family_status == "reached, no margin"


def test_filled_from_the_reserve_in_reserve_order() -> None:
    entries, families = world(test_families=8, per_family=1, reserve_per_family=1)
    entries += [  # a second reserve instance per family, ranked after every first one
        Entry(
            f"{e.family}|9", e.family, "b", e.split, e.items, e.tags, e.sources, e.country, 50 + (e.rank or 0)
        )
        for e in entries
        if e.rank is not None
    ]
    rung = climb(entries, families)  # 8 drawn test, 16 planned: 8 from the reserve
    assert rung.step == "filled"
    assert len(rung.test) == 16
    assert all(i.endswith("|1") for i in rung.test[8:])
    reserve = sorted(
        (e for e in entries if e.split == "test" and e.rank is not None), key=lambda e: e.rank or 0
    )
    assert list(rung.test[8:]) == [e.id for e in reserve[:8]]


def test_reserve_families_fill_only_when_their_tags_need_nothing() -> None:
    entries, families = world(test_families=8, per_family=1, reserve_per_family=0)
    families["r-ok"] = FamilyRow("r-ok", "b", "test", reserve=True)
    families["r-er"] = FamilyRow("r-er", "b", "test", reserve=True)
    entries += reserve_family("r-ok", 3, {"none", "registry-exact"}, start=100)
    entries += reserve_family("r-er", 3, {"none"}, start=50)  # ahead of r-ok in rank order
    entries.append(
        Entry("r-er|9", "r-er", "b", "test", frozenset(), frozenset({"er-verified"}), ADB, "KEN", 99)
    )
    rung = climb(entries, families)
    assert rung.test[8:] == ("r-ok|0", "r-ok|1", "r-ok|2")  # one er-verified instance bars the whole family
    assert rung.step == "reduced"  # 11 of 16: two thirds is 11
    assert rung.status == "reduced: runs at 11 of 16, dev short"  # 2 dev instances of 4 planned
    assert rung.reasons == ("11 of 16 test instances",)
    assert rung.test_families == 8  # a reserve family adds instances, never a counted family (R6)
    assert rung.drawn_test_families == 8


def test_a_reserve_family_never_lifts_the_floor() -> None:
    """R6: seven drawn families stay seven, however many reserve families could fill."""
    entries, families = world(test_families=7, per_family=1, reserve_per_family=0)
    for r in range(3):
        families[f"r{r}"] = FamilyRow(f"r{r}", "b", "test", reserve=True)
        entries += reserve_family(f"r{r}", 2, {"none"}, start=10 * r)
    rung = climb(entries, families)
    assert len(rung.test) == 13
    assert rung.test_families == 7
    assert rung.step == "not assessed"
    assert rung.reasons == ("7 test families counted, under 8",)
    assert rung.family_status == "short"


def test_two_thirds_is_the_line_between_reduced_and_not_assessed() -> None:
    assert ladder.two_thirds(40) == 27
    assert ladder.two_thirds(60) == 40
    assert ladder.two_thirds(12) == 8
    entries, families = world(test_families=8, per_family=1, reserve_per_family=0)
    planned: dict[Split, dict[str, int]] = {"test": {"b": 12}, "dev": {"b": 2}}
    assert ladder.climb("b", entries, families, set(), planned=planned).step == "reduced"  # 8: two thirds
    extra = Entry("bdev-0|5", "bdev-0", "b", "dev", frozenset(), frozenset(), ADB, "KEN", None)
    with pytest.raises(ladder.LadderError, match="dev: more drawn"):
        ladder.climb("b", [*entries, extra], families, set(), planned=planned)
    entries, families = world(test_families=9, per_family=1, reserve_per_family=0)
    planned = {"test": {"b": 14}, "dev": {"b": 2}}  # 9 of 14, under 10
    rung = ladder.climb("b", entries, families, set(), planned=planned)
    assert rung.step == "not assessed"
    assert rung.reasons == ("9 test instances, under two thirds of 14",)


def test_a_scenario_removes_instances_whose_items_it_lacks() -> None:
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0, item="er:org-1")
    assert climb(entries, families, {"er:org-1"}).step == "feasible"
    rung = climb(entries, families, set())
    assert rung.step == "not assessed"
    assert rung.drawn_test_families == 0
    assert rung.test == ()


def test_reserves_unavailable_under_the_scenario_are_skipped() -> None:
    entries, families = world(test_families=8, per_family=1, reserve_per_family=1)
    first = min((e for e in entries if e.rank is not None and e.split == "test"), key=lambda e: e.rank or 0)
    entries = [
        Entry(
            e.id, e.family, e.category, e.split, frozenset({"anchor:x"}), e.tags, e.sources, e.country, e.rank
        )
        if e is first
        else e
        for e in entries
    ]
    rung = climb(entries, families)
    assert first.id not in rung.test
    assert len(rung.test) == 15  # 8 drawn and the 7 other reserves
    assert climb(entries, families, {"anchor:x"}).test[8] == first.id


def test_dev_short_is_reported_and_never_decides_the_step() -> None:
    """R7."""
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0, dev_families=1)
    rung = climb(entries, families)
    assert rung.dev_short
    assert rung.step == "feasible"
    assert rung.status == "feasible, dev short"  # never "feasible" alone
    assert rung.dev_families == 1
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0, dev_families=2)
    assert not climb(entries, families).dev_short
    assert climb(entries, families).status == "feasible"
    fewer = [e for e in entries if e.id != "bdev-1|1"]  # two families, three of four instances
    assert climb(fewer, families).dev_short


def test_anchors_not_disjoint_is_not_assessed() -> None:
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    rung = climb(entries, families, disjoint=False)
    assert rung.step == "not assessed"
    assert rung.reasons == ("anchors not disjoint",)


def test_family_status_bands() -> None:
    assert ladder.family_status(12) == "reached with margin"
    assert ladder.family_status(11) == "reached, no margin"
    assert ladder.family_status(8) == "reached, no margin"
    assert ladder.family_status(7) == "short"


def test_source_dominated_above_sixty_percent() -> None:
    assert ladder.dominance("b", Counter({"adb": 6, "worldbank": 4}), 10) == ""
    assert ladder.dominance("b", Counter({"adb": 7, "worldbank": 3}), 10) == "source-dominated"
    assert ladder.dominance("b", Counter(), 0) == ""
    assert ladder.dominance("b", Counter({"mixed": 10, "none": 10}), 10) == ""  # neither is a source
    assert (
        ladder.dominance("e", Counter({"worldbank": 1, "adb": 9}), 10) == "source-dominated (by construction)"
    )
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0, sources=("adb",))
    assert climb(entries, families).flag == "source-dominated"
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    assert climb(entries, families).flag == ""


def test_documents_are_pending_whatever_they_reach() -> None:
    entries, families = world(category="e", test_families=12, per_family=1, reserve_per_family=0)
    rung = ladder.climb("e", entries, families, set(), planned=PLANNED)
    assert rung.step == "feasible"
    assert rung.family_status == "reached with margin"
    assert rung.status == "anchors eligible, gold pending"
    assert rung.flag == "source-dominated (by construction)"


def test_counts_by_country_and_source_cover_the_test_instances() -> None:
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    rung = climb(entries, families)
    assert rung.by_country == (("KEN", 8), ("NPL", 8))
    assert rung.by_source == (("adb", 8), ("worldbank", 8))


def test_a_category_never_reads_another_category() -> None:
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    other, other_families = world(category="e", test_families=8, per_family=2, reserve_per_family=0)
    rung = climb(entries + other, families | other_families)
    assert all(i.startswith("b") for i in rung.test + rung.dev)
    assert len(rung.test) == 16


def test_more_drawn_than_planned_or_an_unknown_family_is_refused() -> None:
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    with pytest.raises(ladder.LadderError, match="test: more drawn"):
        ladder.climb("b", entries, families, set(), planned={"test": {"b": 15}, "dev": {"b": 4}})
    with pytest.raises(ladder.LadderError, match="families the pool lacks"):
        climb(entries, {k: v for k, v in families.items() if k != "btest-3"})


def test_a_family_whose_drawn_instance_is_unavailable_counts_when_its_own_reserve_fills() -> None:
    """R6 part 1: the family is counted on what is selected after the fill, drawn or its own reserve."""
    entries, families = world(test_families=8, per_family=1, reserve_per_family=2, item="er:org-1")
    rung = climb(entries, families)  # every drawn instance needs er:org-1; the reserves need nothing
    assert rung.drawn_test_families == 0
    assert rung.test_families == 8
    assert len(rung.test) == 16
    assert rung.step == "filled"
    assert rung.family_status == "reached, no margin"


def test_a_publisher_among_the_publishers_of_most_test_instances_dominates() -> None:
    """R11: an instance with two publishers counts once for each, and ``mixed`` once."""
    entries, families = world(test_families=8, per_family=2, reserve_per_family=0)
    both = frozenset({"adb", "worldbank"})
    entries = [replace(e, sources=both) if e.split == "test" and e.id.endswith("|1") else e for e in entries]
    rung = climb(entries, families)
    assert dict(rung.by_source) == {"adb": 12, "worldbank": 12, "mixed": 8}
    assert rung.flag == "source-dominated"  # adb is among the publishers of 12 of 16
    bare = [replace(e, sources=frozenset()) for e in entries]
    assert dict(climb(bare, families).by_source) == {"none": 16}
    assert climb(bare, families).flag == ""
