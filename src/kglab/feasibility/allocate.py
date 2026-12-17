"""Families and the instance draw (D-022 F2 and F7; FEASIBILITY.md sections 3 and 7).

* **Families.** Templates with one signature form one family. A pool that gives one signature two family
  names, or one family name two signatures, is refused. Within each category, families are ordered by the
  digest of ``20261216|family|<signature>`` (the signature's canonical JSON); the first max(2, ceil(F/5)) are
  dev, the rest test.
* **A family's queue.** Its instances, ordered within each country by the digest of
  ``20261216|instance|<family>|<slot values>`` (the normalised values in slot order, joined by ``|``), then
  taken in passes over the countries in code order, one per country per pass.
* **The deal.** Across a category's families of one split, in family order, one instance per family per turn
  until the planned count of EVAL_DESIGN section 2; a family that holds 8 drops out. Dealing then goes on the
  same way, and what it deals is the reserve, in that order: a family never holds more than 8 instances, drawn
  and reserve together (reading R3, the tool's: the ladder fills from the reserve, and the cap must hold there
  too).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from kglab.feasibility.draw import digest, ordered
from kglab.feasibility.templates import CATEGORIES, CROSS_SOURCE, Template

Split = Literal["dev", "test"]
PLANNED: dict[Split, dict[str, int]] = {
    "test": {"a": 40, "b": 60, "c": 40, "d": 60, "e": 40, "f": 40},
    "dev": {"a": 10, "b": 14, "c": 12, "d": 14, "e": 10, "f": 10},
}
FAMILY_CAP = 8
DEV_SHARE = 5  # the first max(2, ceil(F / 5)) families of a category are dev
DEV_MINIMUM = 2


class AllocationError(ValueError):
    """A pool the draw cannot use: a signature under two family names, or a family with two signatures."""


@dataclass(frozen=True)
class Family:
    id: str
    category: str
    signature: str  # canonical JSON
    templates: tuple[str, ...]  # template ids, sorted


def families(pool: Iterable[Template], signature_of: Callable[[Template], str]) -> list[Family]:
    """The pool's families, by id; refuses a signature under two names or a name with two signatures."""
    by_name: dict[str, list[Template]] = defaultdict(list)
    for t in pool:
        by_name[t.family].append(t)
    out: list[Family] = []
    owner: dict[str, str] = {}
    for name, members in sorted(by_name.items()):
        signatures = {signature_of(t) for t in members}
        categories = {t.category for t in members}
        if len(signatures) != 1 or len(categories) != 1:
            msg = (
                f"family {name!r} has {len(signatures)} signatures and {len(categories)} categories, not one"
            )
            raise AllocationError(msg)
        (sig,) = signatures
        if sig in owner:
            msg = f"families {owner[sig]!r} and {name!r} share one signature"
            raise AllocationError(msg)
        owner[sig] = name
        out.append(Family(name, categories.pop(), sig, tuple(sorted(t.id for t in members))))
    return out


def family_order(found: Iterable[Family]) -> list[Family]:
    """Families in draw order: by category, cross-source (x) last, then by the digest of their signature."""
    by_category: dict[str, list[Family]] = defaultdict(list)
    for f in found:
        by_category[f.category].append(f)
    return [
        f
        for c in (*CATEGORIES, CROSS_SOURCE)
        for f in ordered("family", by_category[c], lambda f: f.signature)
    ]


def dev_count(families_in_category: int) -> int:
    return max(DEV_MINIMUM, math.ceil(families_in_category / DEV_SHARE)) if families_in_category else 0


def split_families(found: Iterable[Family]) -> dict[str, Split]:
    """Each family's split: within its category, the first max(2, ceil(F/5)) in draw order are dev."""
    order = family_order(found)
    out: dict[str, Split] = {}
    for c in (*CATEGORIES, CROSS_SOURCE):
        mine = [f for f in order if f.category == c]
        dev = dev_count(len(mine))
        for i, f in enumerate(mine):
            out[f.id] = "dev" if i < dev else "test"
    return out


def instance_id(family: str, values: Sequence[str]) -> str:
    return "|".join([family, *values])


def queue[T](family: str, instances: Iterable[T], values: Callable[[T], Sequence[str]],
             country: Callable[[T], str]) -> list[T]:  # fmt: skip
    """A family's instances in draw order: by digest within each country, in passes over the countries."""
    by_country: dict[str, list[T]] = defaultdict(list)
    for i in instances:
        by_country[country(i)].append(i)
    lanes = [
        ordered("instance", by_country[c], lambda i: instance_id(family, values(i)))
        for c in sorted(by_country)
    ]
    return [lane[k] for k in range(max(map(len, lanes), default=0)) for lane in lanes if k < len(lane)]


@dataclass(frozen=True)
class Deal[T]:
    drawn: dict[str, list[T]]  # by family, in draw order
    reserve: list[tuple[str, T]]  # (family, instance), in reserve order
    planned: int

    @property
    def count(self) -> int:
        return sum(map(len, self.drawn.values()))


def deal[T](
    queues: Mapping[str, Sequence[T]], order: Sequence[str], planned: int, cap: int = FAMILY_CAP
) -> Deal[T]:
    """One instance per family per turn, in family order, until ``planned``; then the reserve, the same way.
    A family that holds ``cap`` instances, drawn and reserve together, drops out."""
    drawn: dict[str, list[T]] = {f: [] for f in order}
    reserve: list[tuple[str, T]] = []
    taken = dict.fromkeys(order, 0)
    while True:
        moved = False
        for f in order:
            if taken[f] >= min(cap, len(queues.get(f, ()))):
                continue
            item = queues[f][taken[f]]
            taken[f] += 1
            moved = True
            if sum(map(len, drawn.values())) < planned:
                drawn[f].append(item)
            else:
                reserve.append((f, item))
        if not moved:
            return Deal(drawn, reserve, planned)


def digest_of(family: Family) -> str:
    return digest("family", family.signature)
