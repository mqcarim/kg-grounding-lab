"""The ladder of D-022 F5, per category and scenario (FEASIBILITY.md section 8).

A scenario is a set of verified items (``layer:id``). An instance is available under it when every item it
needs is in it. Per category:

1. **Feasible:** at least 8 test and 2 dev families are counted (R6 below), both splits reach their planned
   counts from drawn instances alone, and the anchors are disjoint.
2. **Filled:** with those families, the short split is filled from the category's reserve instances (available
   ones, in reserve order), then from its reserve families whose tags are only ``none`` or ``registry-exact``
   (in their own deal order), up to the planned count.
3. **Reduced:** still short, but the test split holds two thirds of its planned count: the category runs at
   the number it reaches.
4. **Not assessed:** fewer than 8 test families are counted, or fewer than two thirds of the planned test
   questions are reached, or the anchors are not disjoint.

Readings ruled by D-026:

* **R6.** A family counts toward the floor of 8 test families (2 dev), and toward the family status, when it
  is a family of non-reserve templates and holds at least one instance in the selected set after the fill,
  drawn or from its own reserve. A family of reserve templates never counts; it qualifies for the fill only
  when the union of its placed instances' tags is within ``none`` and ``registry-exact``. The rung keeps both
  numbers: the families holding an available drawn instance, and the families counted.
* **R7.** The dev split never decides a category's test: dev families under 2, or dev instances under the
  planned count after the same fill, make the status "<step>, dev short". "Feasible" is never printed alone
  for such a category.
* **R11.** An instance carries the set of its records' publishers. A category is "source-dominated" when one
  publisher is among the publishers of more than 60% of its test instances; an instance with several
  publishers counts once for each. ``mixed`` (several publishers) and ``none`` (no record) are shown, and
  neither is a source for the test.

The table's family status is D-022's: "reached with margin" at 12 or more counted test families, "reached, no
margin" at 8 to 11, "short" below 8. (e) is flagged "source-dominated (by construction)" and its status is
"anchors eligible, gold pending", never "reached" (D-024, Q6).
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
MIXED, NO_SOURCE = "mixed", "none"  # shown beside the publishers; neither is a source for the test (R11)
DEV_SHORT = "dev short"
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
    sources: frozenset[str]  # its records' publishers; empty when it stands on no record (R11)
    country: str  # the study country (alpha-3) its split is decided by
    rank: int | None  # None: drawn; else its place in the reserve, or in its reserve families' deal
    anchors: tuple[str, ...] = ()  # its slot entities (ids), for the table's anchor counts
    touches_dev: bool = False  # a test answer that holds a dev-country entity (F2 asks for the count)
    printed_name: bool = False  # its single answer is an unmerged organisation's printed name (D-024, Q3)
    full_graph: str = ""  # a competency question's instance: "nothing", "equal" or "different" (R11)
    link_read: bool = False  # its gold query names a link predicate (R4's count, for (f))
    dropped: bool = False  # its template was dropped at the whitelist cap (R10): available in no scenario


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
    drawn_test_families: int  # holding an available drawn instance, before any fill
    test_families: int  # counted (R6): non-reserve families holding a selected instance; the floor reads this
    dev_families: int  # counted the same way
    filled: int  # instances added from the reserve and reserve families, both splits
    planned_test: int
    by_source: tuple[tuple[str, int], ...]  # test instances per publisher, and "mixed" and "none" (R11)
    by_country: tuple[tuple[str, int], ...]
    family_status: str
    flag: str  # "", "source-dominated" or "source-dominated (by construction)"

    @property
    def status(self) -> str:
        if self.category == DOCUMENT_CATEGORY:
            return PENDING
        step: str = self.step
        if step == "reduced":
            step = f"reduced: runs at {len(self.test)} of {self.planned_test}"
        return f"{step}, {DEV_SHORT}" if self.dev_short else step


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


def sources(entries: Iterable[Entry]) -> Counter[str]:
    """Instances per publisher (one with several counts once for each), with ``mixed`` and ``none`` (R11)."""
    out: Counter[str] = Counter()
    for e in entries:
        out.update(e.sources)
        if len(e.sources) > 1:
            out[MIXED] += 1
        elif not e.sources:
            out[NO_SOURCE] += 1
    return out


def dominance(category: str, publishers: Counter[str], total: int) -> str:
    """R11: one publisher among the publishers of more than 60% of the ``total`` test instances."""
    if category == DOCUMENT_CATEGORY:
        return "source-dominated (by construction)"
    shares = [n for p, n in publishers.items() if p not in (MIXED, NO_SOURCE)]
    if total and shares and max(shares) > DOMINANT_SHARE * total:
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
    counted: dict[Split, int] = {}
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
        counted[split] = len({e.family for e in got if not families[e.family].reserve})

    test, dev = chosen["test"], chosen["dev"]
    target_test, target_dev = planned["test"][category], planned["dev"][category]
    reasons: list[str] = []
    if not disjoint:
        reasons.append("anchors not disjoint")
    if counted["test"] < TEST_FAMILY_FLOOR:
        reasons.append(f"{counted['test']} test families counted, under {TEST_FAMILY_FLOOR}")
    if len(test) < two_thirds(target_test):
        reasons.append(f"{len(test)} test instances, under two thirds of {target_test}")
    dev_short = counted["dev"] < DEV_FAMILY_FLOOR or len(dev) < target_dev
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
    publishers = sources(test)
    return Rung(
        category=category,
        step=step,
        reasons=tuple(reasons),
        dev_short=dev_short,
        test=tuple(e.id for e in test),
        dev=tuple(e.id for e in dev),
        drawn_test_families=base_families["test"],
        test_families=counted["test"],
        dev_families=counted["dev"],
        filled=filled,
        planned_test=target_test,
        by_source=tuple(sorted(publishers.items())),
        by_country=tuple(sorted(Counter(e.country for e in test).items())),
        family_status=family_status(counted["test"]),
        flag=dominance(category, publishers, len(test)),
    )
