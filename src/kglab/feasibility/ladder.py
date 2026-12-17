"""The ladder of D-022 F5, per category and scenario (FEASIBILITY.md section 8).

A scenario is a set of verified items (``layer:id``). An instance is available under it when every item it
needs is in it. Per category:

1. **Feasible:** at least 8 test and 2 dev families hold an available drawn instance, both splits reach their
   planned counts, and the anchors are disjoint.
2. **Filled:** with those families, the short split is filled from the category's reserve instances (available
   ones, in reserve order), then from its reserve families whose tags are only ``none`` or ``registry-exact``
   (in their own deal order), up to the planned count.
3. **Reduced:** still short, but the test split holds two thirds of its planned count: the category runs at
   the number it reaches.
4. **Not assessed:** fewer than 8 test families hold a drawn instance, or fewer than two thirds of the planned
   test questions are reached, or the anchors are not disjoint.

Readings, the tool's (R6 and R7 of FEASIBILITY.md section 8):

* **R6.** The floor of 8 test families, and the family status, are counted on the families that hold an
  available drawn instance, before any fill, as F5's order says ("enough families, too few instances");
  reserve families add instances only. A reserve family's tags are the union of its instances' tags.
* **R7.** The dev split never decides a category's test: dev families under 2 or dev instances under the
  planned count are reported as "dev short" beside the step the test split reaches, and dev is filled the same
  way.

The table's family status is D-022's: "reached with margin" at 12 or more test families, "reached, no
margin" at 8 to 11, "short" below 8. A category with more than 60% of its test instances from one source is
flagged "source-dominated"; (e) is flagged "source-dominated (by construction)" and its status is "anchors
eligible, gold pending", never "reached" (D-024, Q6).
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from kglab.feasibility.allocate import PLANNED, Split

Step = Literal["feasible", "filled", "reduced", "not assessed"]
TEST_FAMILY_FLOOR = 8
DEV_FAMILY_FLOOR = 2
MARGIN_FAMILIES = 12
DOMINANT_SHARE = 0.6
FILL_TAGS = frozenset({"none", "registry-exact"})
DOCUMENT_CATEGORY = "e"  # World Bank only by construction: local documents exist for its projects only
PENDING = "anchors eligible, gold pending"


class LadderError(ValueError):
    """Entries the draw cannot have made: more drawn instances than planned, or a family the pool lacks."""


@dataclass(frozen=True)
class Entry:
    """One valid instance, as the ladder sees it."""

    id: str
    family: str
    category: str
    split: Split
    items: frozenset[str]  # "layer:id"
    tags: frozenset[str]
    source: str  # the publisher of its anchor, or "mixed"
    country: str  # the study country (alpha-3) its split is decided by
    rank: int | None  # None: drawn; else its place in the reserve, or in its reserve families' deal
    anchors: tuple[str, ...] = ()  # its slot entities (ids), for the table's anchor counts
    touches_dev: bool = False  # a test answer that holds a dev-country entity (F2 asks for the count)
    printed_name: bool = False  # its single answer is an unmerged organisation's printed name (D-024, Q3)
    full_graph: bool = False  # (f): answerable on the full graph though absent from the gold dataset


@dataclass(frozen=True)
class FamilyRow:
    id: str
    category: str
    split: Split
    reserve: bool  # a family of reserve templates
    signature: str = ""  # canonical JSON
    part: str = ""  # (d): d1 or d2
    side: str = ""  # (d): dac or worldbank
    absence: str = ""  # (f): the kind of absence
    cq: str = ""  # the competency question its templates instantiate, if any


@dataclass(frozen=True)
class Rung:
    """A category's place on the ladder under one scenario."""

    category: str
    step: Step
    reasons: tuple[str, ...]  # why it is not feasible, in check order
    dev_short: bool
    test: tuple[str, ...]  # the instances it runs on, drawn first, then fills
    dev: tuple[str, ...]
    drawn_test_families: int  # holding an available drawn instance: the floor and the family status read this
    test_families: int  # holding a selected instance, reserve families included
    dev_families: int
    filled: int  # instances added from the reserve and reserve families, both splits
    planned_test: int
    by_source: tuple[tuple[str, int], ...]  # test instances, by source
    by_country: tuple[tuple[str, int], ...]
    family_status: str
    flag: str  # "", "source-dominated" or "source-dominated (by construction)"

    @property
    def status(self) -> str:
        if self.category == DOCUMENT_CATEGORY:
            return PENDING
        if self.step == "reduced":
            return f"reduced: runs at {len(self.test)} of {self.planned_test}"
        return self.step


def two_thirds(planned: int) -> int:
    return math.ceil(2 * planned / 3)


def family_status(test_families: int) -> str:
    if test_families >= MARGIN_FAMILIES:
        return "reached with margin"
    if test_families >= TEST_FAMILY_FLOOR:
        return "reached, no margin"
    return "short"


def available(entry: Entry, scenario: frozenset[str]) -> bool:
    return entry.items <= scenario


def dominance(category: str, sources: Counter[str]) -> str:
    if category == DOCUMENT_CATEGORY:
        return "source-dominated (by construction)"
    total = sum(sources.values())
    if total and max(sources.values()) > DOMINANT_SHARE * total:
        return "source-dominated"
    return ""


def _fill(
    have: list[Entry], pool: Iterable[Entry], planned: int, scenario: frozenset[str]
) -> tuple[list[Entry], int]:
    out = list(have)
    added = 0
    for e in pool:
        if len(out) >= planned:
            break
        if available(e, scenario):
            out.append(e)
            added += 1
    return out, added


def _ranked(entries: Iterable[Entry]) -> list[Entry]:
    return sorted((e for e in entries if e.rank is not None), key=lambda e: e.rank or 0)


def climb(  # noqa: PLR0913 - what F5 reads
    category: str,
    entries: Iterable[Entry],
    families: Mapping[str, FamilyRow],
    scenario: Iterable[str],
    *,
    disjoint: bool = True,
    planned: Mapping[Split, Mapping[str, int]] = PLANNED,
) -> Rung:
    """F5's ladder for one category under one scenario (a set of items)."""
    items = frozenset(scenario)
    mine = [e for e in entries if e.category == category]
    if unknown := sorted({e.family for e in mine} - set(families)):
        msg = f"({category}) instances of families the pool lacks: {unknown[:3]}"
        raise LadderError(msg)
    tags_of: dict[str, set[str]] = {}
    for e in mine:
        tags_of.setdefault(e.family, set()).update(e.tags)
    fillable = {f for f, t in tags_of.items() if families[f].reserve and t <= FILL_TAGS}

    chosen: dict[Split, list[Entry]] = {}
    base_families: dict[Split, int] = {}
    filled = 0
    for split in ("test", "dev"):
        of_split = [e for e in mine if e.split == split]
        main = [e for e in of_split if not families[e.family].reserve]
        target = planned[split][category]
        if sum(e.rank is None for e in main) > target:
            msg = f"({category}) {split}: more drawn instances than the {target} planned"
            raise LadderError(msg)
        drawn = [e for e in main if e.rank is None and available(e, items)]
        base_families[split] = len({e.family for e in drawn})
        got, a = _fill(drawn, _ranked(main), target, items)
        got, b = _fill(got, _ranked(e for e in of_split if e.family in fillable), target, items)
        filled += a + b
        chosen[split] = got

    test, dev = chosen["test"], chosen["dev"]
    target_test, target_dev = planned["test"][category], planned["dev"][category]
    reasons: list[str] = []
    if not disjoint:
        reasons.append("anchors not disjoint")
    if base_families["test"] < TEST_FAMILY_FLOOR:
        held = base_families["test"]
        reasons.append(f"{held} test families hold a drawn instance, under {TEST_FAMILY_FLOOR}")
    if len(test) < two_thirds(target_test):
        reasons.append(f"{len(test)} test instances, under two thirds of {target_test}")
    dev_short = base_families["dev"] < DEV_FAMILY_FLOOR or len(dev) < target_dev
    step: Step
    if reasons:
        step = "not assessed"
    elif len(test) < target_test:
        step = "reduced"
        reasons.append(f"{len(test)} of {target_test} test instances")
    elif filled:
        step = "filled"
    else:
        step = "feasible"
    sources = Counter(e.source for e in test)
    return Rung(
        category=category,
        step=step,
        reasons=tuple(reasons),
        dev_short=dev_short,
        test=tuple(e.id for e in test),
        dev=tuple(e.id for e in dev),
        drawn_test_families=base_families["test"],
        test_families=len({e.family for e in test}),
        dev_families=len({e.family for e in dev}),
        filled=filled,
        planned_test=target_test,
        by_source=tuple(sorted(sources.items())),
        by_country=tuple(sorted(Counter(e.country for e in test).items())),
        family_status=family_status(base_families["test"]),
        flag=dominance(category, sources),
    )
