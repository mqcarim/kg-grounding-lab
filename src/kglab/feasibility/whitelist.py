"""The enrichment whitelist: the D-014 decisions the instances cross (D-022 F3; FEASIBILITY.md section 7).

* **The closure.** Every D-014 decision any instance needs, in dev and in test, reserve instances included and
  non-links included.
* **All 62 sectors.** Cross-taxonomy set and count templates quantify over World Bank sectors only, so every
  sector decision is on the whitelist as soon as one such template has an instance.
* **The 19 fallback links** (a label at the DAC category or group level: basis ``category`` or ``group``) are
  always on it, as D-020 says.
* **The cap.** Above 110, theme-crossing templates are dropped, the one whose family digest is highest first
  (ties by template id), and the closure is taken again, until it fits or no theme-crossing template is left.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

CAP = 110
SECTOR_PREFIX = "wb-sector-"
THEME_PREFIX = "wb-theme-"
FALLBACK_BASES = frozenset({"category", "group"})


@dataclass(frozen=True)
class Crossing:
    """What one template's instances need from the enrichment layer."""

    template: str
    family_digest: str
    concepts: frozenset[str]  # the D-014 decisions its instances need (every split, reserve included)
    sector_quantifier: bool  # a cross-taxonomy set or count template with an instance

    @property
    def crosses_themes(self) -> bool:
        return any(c.startswith(THEME_PREFIX) for c in self.concepts)


@dataclass(frozen=True)
class Whitelist:
    concepts: tuple[str, ...]  # sorted
    dropped: tuple[str, ...]  # templates dropped to meet the cap, in the order dropped
    fixed: int  # the decisions on it whatever is dropped (sectors when they are all in, and the fallbacks)

    @property
    def over_cap(self) -> bool:
        return len(self.concepts) > CAP


def fallbacks(bases: Mapping[str, str]) -> frozenset[str]:
    """The decisions labelled at a DAC category or group (``bases``: concept to its basis)."""
    return frozenset(c for c, b in bases.items() if b in FALLBACK_BASES)


def closure(crossings: Iterable[Crossing], sectors: Iterable[str], fallback: Iterable[str]) -> frozenset[str]:
    found = list(crossings)
    out = set(fallback).union(*(c.concepts for c in found))
    if any(c.sector_quantifier for c in found):
        out |= set(sectors)
    return frozenset(out)


def whitelist(
    crossings: Iterable[Crossing], sectors: Iterable[str], fallback: Iterable[str], cap: int = CAP
) -> Whitelist:
    """The closure, cut to the cap by dropping theme-crossing templates, highest family digest first."""
    kept = sorted(crossings, key=lambda c: c.template)
    sectors, fallback = frozenset(sectors), frozenset(fallback)
    dropped: list[str] = []
    found = closure(kept, sectors, fallback)
    while len(found) > cap:
        themed = [c for c in kept if c.crosses_themes]
        if not themed:
            break
        worst = max(themed, key=lambda c: (c.family_digest, c.template))
        kept.remove(worst)
        dropped.append(worst.template)
        found = closure(kept, sectors, fallback)
    fixed = fallback | (sectors if any(c.sector_quantifier for c in kept) else frozenset())
    return Whitelist(tuple(sorted(found)), tuple(dropped), len(fixed))
