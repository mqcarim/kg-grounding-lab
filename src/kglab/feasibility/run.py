"""The census from evaluated instances to the files of ``data/feasibility/v1/`` (FEASIBILITY.md 1, 3, 7, 8).

The caller loads the world, splits the families and runs every candidate binding through the checks
(:mod:`kglab.feasibility.instances`); this module does the rest, in the order of FEASIBILITY.md section 7:

0. **The owner's (f) audit** (D-027, A2.4), once returned: a stated item, and each R9 sibling, gets the item
   ``audit:stated``, which no scenario holds (:func:`mark_stated`). It stays dealt and is never available.
1. **Pack B.** An anchor is eligible when a valid instance (on the S4 stand-ins) of (a) to (f) binds it in an
   organisation slot. The draw, its rounds and its 600-row cut are :mod:`kglab.feasibility.packb`'s. Every
   instance that needs an ``anchor`` item outside the drawn, uncut anchors is then discarded, whatever its
   slot: no pack can make it available (D-026, R8). The table counts the discards by kind and cause, and a
   sensitivity block deals them as unavailable instead.
2. **One binding, one instance** (D-026, R9). Among the survivors, a binding that two templates of one family
   give is kept by the template with the smallest SHA-256 of ``20261216|duplicate|<family>|<slot values>|
   <template id>``; the others are unplaced, naming it.
3. **The deal.** Each family's queue (by digest in passes over the countries), dealt per category and split
   to the planned counts, at most 8 per family drawn and reserve together, the rest beyond the cap (R3;
   :mod:`kglab.feasibility.allocate`). A family of reserve templates is dealt on its own, all of it reserve,
   for the ladder's second rung. Category x is dealt the same way with no planned count, outside every ladder.
   Then (e)'s replacements at gold-writing (D-027, A1.6), line by line in the file's order: a rejected anchor
   leaves the deal and its family's queue moves on (:func:`apply_replacements`).
4. **The whitelist.** The closure of the D-014 decisions the drawn and reserve instances of (a) to (f) need,
   capped at 110 (:mod:`kglab.feasibility.whitelist`). A dropped template keeps its instances: they need
   decisions off the whitelist, so no scenario makes them available, and the table shows it (R10).
5. **The checks after the deal.** ``disjoint`` per category over the placed instances (reviewer G5), and G7's
   rerun of every placed instance with NOT EXISTS, MINUS or OPTIONAL under each preset scenario.
6. **The table** (:mod:`kglab.feasibility.table`) under the packs: pack A the merge groups, pack B the drawn
   anchors, the enrichment pack the whitelist, the census pack every pair it shows (D-026, R2).

A family holds templates of one kind: all reserve or none (refused otherwise). A template crosses the
taxonomies when its gold query reads ``skos:closeMatch`` or ``skos:broadMatch``; it is a sector quantifier
when it also answers a set or a count (F3's "cross-taxonomy set and count templates").
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, cast

from kglab.feasibility import allocate, draw, faudit, instances, ladder, packb, table, tags
from kglab.feasibility import whitelist as wl
from kglab.feasibility.allocate import Family, Split
from kglab.feasibility.instances import Outcome, Rerun
from kglab.feasibility.templates import CATEGORIES, CROSS_SOURCE, GLOSSARY_TYPES, NO_TWIN, Template

ORGANISATION_SLOT = "organisation"
UNCAPPED = 10**9  # category x has no planned count: each family deals up to its cap
UZBEKISTAN = "UZB"  # where most census pairs sit: x's block states its share
Key = tuple[str, tuple[tuple[str, str], ...]]  # (template, slots)
QUANTIFIERS = frozenset({"set", "count"})
_ENRICH_PREDICATES = frozenset(
    p for preds, need in tags.LINK_PREDICATES if "enrich-verified" in need for p in preds
)
_LINK_PREDICATES = frozenset(p for preds, _ in tags.LINK_PREDICATES for p in preds)


class RunError(ValueError):
    """A pool or an outcome the census cannot place."""


@dataclass(frozen=True)
class Facts:
    """What the world says about one valid instance, beyond its outcome."""

    country: str  # the study country (alpha-3) of its queue lane
    sources: frozenset[str] = frozenset()  # its records' publishers (R11)
    touches_dev: bool = False
    printed_name: bool = False
    full_graph: str = ""  # a competency question's instance: "nothing", "equal" or "different" (R11)


@dataclass(frozen=True)
class Placed:
    outcome: Outcome
    family: str
    category: str
    split: Split
    facts: Facts
    rank: int | None  # None: drawn; otherwise its place in its pool's reserve

    @property
    def id(self) -> str:
        return allocate.instance_id(self.family, [v for _, v in self.outcome.slots])


@dataclass(frozen=True)
class Replacement:
    """One (e) anchor rejected at gold-writing time and replaced by its family's next (D-027, A1.6)."""

    document: str
    kind: str
    stratum: str
    reason: str  # one of frame_kinds.REPLACEMENT
    justification: str


@dataclass(frozen=True)
class World:
    """The inputs besides the pool and its outcomes."""

    clusters: Sequence[packb.Cluster]
    rows: Mapping[str, int]  # pack B rows per cluster organisation
    dev_countries: frozenset[str]  # alpha-3
    test_countries: frozenset[str]
    groups: frozenset[str]  # the merge groups (pack A)
    pairs: frozenset[str]  # every census-pack pair: accepted, review and near miss (D-026, R2)
    sectors: frozenset[str]  # every World Bank sector concept with a D-014 decision
    fallback: frozenset[str]  # decisions labelled at a DAC category or group
    cqs: tuple[str, ...] = ()
    concept_split: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    replacements: Sequence[Replacement] = ()  # (e)'s, written at gold-writing time (D-027, A1.6)
    audit_pack: Sequence[faudit.Item] = ()  # (f)'s, drawn after the first counted census (D-027, A2.4)
    audit_verdicts: Mapping[str, faudit.Verdict] = field(default_factory=dict)
    planned: Mapping[Split, Mapping[str, int]] = field(default_factory=lambda: allocate.PLANNED)


@dataclass(frozen=True)
class Census:
    families: list[Family]
    family_split: dict[str, Split]
    reserve_families: frozenset[str]
    outcomes: dict[str, list[Outcome]]  # by template, every binding
    placed: list[Placed]  # drawn and reserve instances
    discarded: dict[str, int]  # by category: instances that need an anchor outside the drawn, uncut ones (R8)
    packb: packb.PackB
    whitelist: wl.Whitelist
    orphaned: tuple[str, ...]  # drawn anchors left with no instance available under S4
    table: dict[str, Any]
    unplaced: dict[Key, str] = field(default_factory=dict)  # why, by binding


def rules() -> dict[str, Any]:
    """The rules as constants, for ``design.json``."""
    return {
        "family_cap": allocate.FAMILY_CAP,
        "dev_families": f"max({allocate.DEV_MINIMUM}, ceil(F / {allocate.DEV_SHARE}))",
        "pack_b": {
            "min_mentions": packb.MIN_MENTIONS,
            "row_cap": packb.ROW_CAP,
            "extra_round_countries": packb.EXTRA_ROUND_COUNTRIES,
        },
        "whitelist_cap": wl.CAP,
        "ladder": {
            "test_family_floor": ladder.TEST_FAMILY_FLOOR,
            "dev_family_floor": ladder.DEV_FAMILY_FLOOR,
            "margin_families": ladder.MARGIN_FAMILIES,
            "dominant_share": ladder.DOMINANT_SHARE,
            "reduced_at": "ceil(2 * planned / 3)",
            "fill_tags": sorted(ladder.FILL_TAGS),
        },
        "scenarios": {s: list(p) for s, p in table.SCENARIOS.items()},
        "pack_minutes": {p: list(m) for p, m in table.PACK_MINUTES.items()},
    }


def design_text(e_frame_kinds: Mapping[str, Any], inputs: Mapping[str, str]) -> str:
    """``design.json``: the seed, (e)'s frame kinds (frozen by D-025), the planned counts, the rules and the
    SHA-256 of every input file."""
    payload = {
        "seed": draw.SEED,
        "e_frame_kinds": e_frame_kinds,
        "planned": allocate.PLANNED,
        "rules": rules(),
        "inputs": dict(sorted(inputs.items())),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def evaluate_pool(
    pool: Sequence[Template], families: Sequence[Family], context: instances.Context
) -> dict[str, list[Outcome]]:
    """Every candidate binding of every template through the checks, on its family's side."""
    split_of = allocate.split_families(families)
    family_of = {t: f.id for f in families for t in f.templates}
    return {
        t.id: [
            instances.evaluate(t, b, split_of[family_of[t.id]], context)
            for b in instances.candidates(t, context)
        ]
        for t in pool
    }


def _reads(template: Template, predicates: frozenset[str]) -> bool:
    """Whether the gold query reads one of these predicates; (e) has no gold query and reads none."""
    return bool(template.gold) and bool(tags.predicates(template.gold) & predicates)


def crosses(template: Template) -> bool:
    return _reads(template, _ENRICH_PREDICATES)


def _items(o: Outcome, layer: str) -> list[str]:
    return [i.split(":", 1)[1] for i in o.items if i.split(":", 1)[0] == layer]


def eligible_anchors(templates: Iterable[Template], outcomes: Mapping[str, list[Outcome]]) -> frozenset[str]:
    """Organisations a valid instance binds in an organisation slot."""
    out: set[str] = set()
    for t in templates:
        names = {s.name for s in t.slots if s.type == ORGANISATION_SLOT}
        for o in outcomes.get(t.id, ()):
            if o.ok:
                out.update(v for k, v in o.slots if k in names)
    return frozenset(out)


def _reserve_families(found: Iterable[Family], by_id: Mapping[str, Template]) -> frozenset[str]:
    out = set()
    for f in found:
        kinds = {by_id[t].reserve for t in f.templates}
        if len(kinds) != 1:
            msg = f"family {f.id!r} mixes reserve and planned templates"
            raise RunError(msg)
        if kinds == {True}:
            out.add(f.id)
    return frozenset(out)


def _deal(
    category: str,
    split: Split,
    families: Sequence[str],
    pool: Mapping[str, list[tuple[Outcome, Facts]]],
    planned: int,
) -> list[Placed]:
    queues = {
        f: allocate.queue(f, pool.get(f, []), lambda i: [v for _, v in i[0].slots], lambda i: i[1].country)
        for f in families
    }
    dealt = allocate.deal(queues, families, planned)
    out = [Placed(o, f, category, split, facts, None) for f in families for o, facts in dealt.drawn[f]]
    out += [Placed(o, f, category, split, facts, k) for k, (f, (o, facts)) in enumerate(dealt.reserve)]
    return out


def _org_values(t: Template, o: Outcome) -> set[str]:
    names = {s.name for s in t.slots if s.type == ORGANISATION_SLOT}
    return {v for k, v in o.slots if k in names}


def entity_anchors(t: Template, o: Outcome) -> frozenset[str]:
    """The entities an instance's slots anchor, for ``disjoint`` (EVAL_DESIGN 2; D-026, reviewer G5): glossary
    slots are exempt, and so is a concept beside a country slot, which follows the country (F2)."""
    beside_country = any(s.type == "country" for s in t.slots)
    values = dict(o.slots)
    return frozenset(
        f"{s.type}:{values[s.name]}"
        for s in t.slots
        if s.type not in GLOSSARY_TYPES and not (s.type.startswith("concept:") and beside_country)
    )


def duplicate_digest(family: str, slots: tuple[tuple[str, str], ...], template: str) -> str:
    """R9's choice: the SHA-256 of ``20261216|duplicate|<family>|<slot values>|<template id>``."""
    return draw.digest("duplicate", "|".join([family, *(v for _, v in slots), template]))


@dataclass
class _Choice:
    kept: list[tuple[Template, Outcome]]
    unplaced: dict[Key, str]
    duplicates: dict[str, dict[str, int]]  # by category: bindings in several templates, and those that differ


def _choose(found: Iterable[tuple[Template, Outcome]], family_of: Mapping[str, str]) -> _Choice:
    """R9: one binding in one family is one instance; the template with the smallest duplicate digest keeps
    it, chosen per binding. The others are unplaced, naming the winner; a binding whose answers or tag sets
    differ across its templates is counted, never resolved."""
    groups: dict[Key, list[tuple[Template, Outcome]]] = defaultdict(list)
    for t, o in found:
        groups[family_of[t.id], o.slots].append((t, o))
    kept: list[tuple[Template, Outcome]] = []
    unplaced: dict[Key, str] = {}
    duplicates: dict[str, dict[str, int]] = defaultdict(lambda: {"bindings": 0, "differing": 0})
    for (family, slots), members in groups.items():
        winner = min(members, key=lambda m: duplicate_digest(family, slots, m[0].id))
        kept.append(winner)
        if len(members) == 1:
            continue
        category = winner[0].category
        duplicates[category]["bindings"] += 1
        answers_ = {o.answer_digest for _, o in members}
        tag_sets = {o.tags for _, o in members}
        duplicates[category]["differing"] += len(answers_) > 1 or len(tag_sets) > 1
        for t, o in members:
            if t is not winner[0]:
                unplaced[t.id, o.slots] = f"the same question as {winner[0].id}"
    return _Choice(kept, unplaced, {c: dict(v) for c, v in sorted(duplicates.items())})


def _deal_all(
    families: Sequence[Family],
    split_of: Mapping[str, Split],
    reserve: frozenset[str],
    by_family: Mapping[str, list[tuple[Outcome, Facts]]],
    planned: Mapping[Split, Mapping[str, int]],
) -> list[Placed]:
    """Every category's deal, per split: its main families to the planned count, then its reserve families
    whole to the reserve. The cross-source families (x) have no planned count: each holds up to its cap."""
    order = allocate.family_order(families)
    out: list[Placed] = []
    for c in (*CATEGORIES, CROSS_SOURCE):
        for split in ("dev", "test"):
            mine = [f.id for f in order if f.category == c and split_of[f.id] == split]
            main = [f for f in mine if f not in reserve]
            spare = [f for f in mine if f in reserve]
            target = UNCAPPED if c == CROSS_SOURCE else planned[split][c]
            out += _deal(c, split, main, by_family, target)
            out += _deal(c, split, spare, by_family, 0)
    return out


def _by_family(
    kept: Iterable[tuple[Template, Outcome]], family_of: Mapping[str, str], facts_of: Mapping[Key, Facts]
) -> dict[str, list[tuple[Outcome, Facts]]]:
    out: dict[str, list[tuple[Outcome, Facts]]] = defaultdict(list)
    for t, o in kept:
        out[family_of[t.id]].append((o, facts_of[t.id, o.slots]))
    return out


def _entries(
    placed: Iterable[Placed], by_id: Mapping[str, Template], dropped: Iterable[str]
) -> list[ladder.Entry]:
    gone = frozenset(dropped)
    return [
        ladder.Entry(
            id=p.id,
            family=p.family,
            category=p.category,
            split=p.split,
            items=frozenset(p.outcome.items),
            tags=frozenset(p.outcome.tags),
            sources=p.facts.sources,
            country=p.facts.country,
            rank=p.rank,
            anchors=tuple(v for _, v in p.outcome.slots),
            touches_dev=p.facts.touches_dev,
            printed_name=p.facts.printed_name,
            full_graph=p.facts.full_graph,
            link_read=_reads(by_id[p.outcome.template], _LINK_PREDICATES),
            dropped=p.outcome.template in gone,
        )
        for p in placed
        if p.category != CROSS_SOURCE
    ]


def _disjoint(placed: Iterable[Placed], by_id: Mapping[str, Template]) -> tuple[dict[str, bool], list[str]]:
    """Per category, whether no entity anchor of its placed instances also anchors a placed instance of the
    other split, anywhere in the pool; and the entities that anchor both (D-026, reviewer G5)."""
    every = list(placed)
    anchors = {p.id: entity_anchors(by_id[p.outcome.template], p.outcome) for p in every}
    seen: dict[Split, set[str]] = {"dev": set(), "test": set()}
    for p in every:
        seen[p.split] |= anchors[p.id]
    both = seen["dev"] & seen["test"]
    out = {
        c: not any(anchors[p.id] & both for p in every if p.category == c)
        for c in (*CATEGORIES, CROSS_SOURCE)
    }
    return out, sorted(both)


def _rerun_negations(
    placed: Iterable[Placed], by_id: Mapping[str, Template], items: Mapping[str, frozenset[str]], rerun: Rerun
) -> None:
    """G7: each placed instance whose gold query holds NOT EXISTS, MINUS or OPTIONAL, under every preset
    scenario in which it is available, must give the answer it gave with every item stood in."""
    negating: dict[str, bool] = {}
    failed: list[str] = []
    for p in placed:
        t = by_id[p.outcome.template]
        if t.id not in negating:
            negating[t.id] = bool(t.gold) and tags.negates(t.gold)  # (e) has no gold query
        if not negating[t.id]:
            continue
        for s, scenario in items.items():
            if (
                set(p.outcome.items) <= scenario
                and rerun(t, p.outcome.slots, scenario) != p.outcome.answer_digest
            ):
                failed.append(f"{t.id} at {', '.join(v for _, v in p.outcome.slots)} under {s}")
    if failed:
        msg = (
            f"{len(failed)} instances with NOT EXISTS, MINUS or OPTIONAL answer otherwise under a scenario"
            f" than with every item stood in (D-026, G7): {'; '.join(failed[:5])}"
        )
        raise RunError(msg)


def _cross_block(placed: Iterable[Placed], families: Iterable[Family], split_of: Mapping[str, Split],
                 s4: frozenset[str]) -> dict[str, Any]:  # fmt: skip
    """Category x's own block (D-026, G-F4): outside every ladder, floor and deal of (a) to (f)."""
    mine = [p for p in placed if p.category == CROSS_SOURCE]
    fams = [f for f in families if f.category == CROSS_SOURCE]
    if not fams:
        return {}
    available = [p for p in mine if set(p.outcome.items) <= s4]
    lanes = Counter(p.facts.country for p in available)
    return {
        "families": {
            "dev": sum(split_of[f.id] == "dev" for f in fams),
            "test": sum(split_of[f.id] == "test" for f in fams),
        },
        "instances": {
            "dev": sum(p.split == "dev" for p in mine),
            "test": sum(p.split == "test" for p in mine),
        },
        "available_s4": len(available),
        "anchors_s4": len({v for p in available for _, v in p.outcome.slots}),
        "census_pairs_s4": len({i for p in available for i in _items(p.outcome, "census")}),
        "by_lane_s4": dict(sorted(lanes.items())),
        "uzbekistan_s4": lanes.get(UZBEKISTAN, 0),
    }


def census(  # noqa: PLR0913, PLR0915 - section 7, in its order
    pool: Sequence[Template],
    families: Sequence[Family],
    outcomes: Mapping[str, list[Outcome]],
    facts: Callable[[Template, Outcome], Facts],
    world: World,
    *,
    rerun: Rerun | None = None,
) -> Census:
    """Everything after the checks, in the order of FEASIBILITY.md section 7."""
    by_id = {t.id: t for t in pool}
    split_of = allocate.split_families(families)
    reserve = _reserve_families(families, by_id)
    family_of = {t: f.id for f in families for t in f.templates}
    outcomes = mark_stated(by_id, family_of, outcomes, world.audit_verdicts)

    drawn_b = packb.draw(
        world.clusters,
        eligible=eligible_anchors([t for t in pool if t.category != CROSS_SOURCE], outcomes),
        dev_countries=world.dev_countries,
        test_countries=world.test_countries,
        rows=world.rows,
    )
    anchors = frozenset(a.organisation for a in drawn_b.anchors)
    cut = frozenset(a.organisation for a in drawn_b.cut)

    valid = [(t, o) for t in sorted(pool, key=lambda t: t.id) for o in outcomes.get(t.id, ()) if o.ok]
    facts_of = {(t.id, o.slots): facts(t, o) for t, o in valid}
    unplaced: dict[Key, str] = {}
    discards: dict[str, dict[str, dict[str, int]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(int))
    )
    outside: dict[str, dict[str, int]] = defaultdict(lambda: {"instances": 0, "survive": 0})
    kept: list[tuple[Template, Outcome]] = []
    for t, o in valid:  # R8, then R1's count
        needs = set(_items(o, "anchor"))
        if needs - {v for _, v in o.slots}:
            outside[t.category]["instances"] += 1
            outside[t.category]["survive"] += needs <= anchors
        if needs <= anchors:
            kept.append((t, o))
            continue
        missing = needs - anchors
        kind = "organisation slot" if missing & _org_values(t, o) else "other"
        why = "cut" if missing & cut else "not drawn"
        discards[t.category][kind][why] += 1
        unplaced[t.id, o.slots] = "its anchor was cut" if why == "cut" else "its anchor was not drawn"

    chosen = _choose(kept, family_of)  # R9, after the discard
    unplaced |= chosen.unplaced
    by_family = _by_family(chosen.kept, family_of, facts_of)
    placed = _deal_all(families, split_of, reserve, by_family, world.planned)
    dealt = {(p.outcome.template, p.outcome.slots) for p in placed}
    beyond: dict[str, int] = defaultdict(int)
    for t, o in chosen.kept:
        if (t.id, o.slots) not in dealt:
            unplaced[t.id, o.slots] = f"beyond the cap of {allocate.FAMILY_CAP} in family {family_of[t.id]}"
            beyond[t.category] += 1

    rows = {
        f.id: ladder.FamilyRow(
            f.id,
            f.category,
            split_of[f.id],
            f.id in reserve,
            f.signature,
            by_id[f.templates[0]].part,
            by_id[f.templates[0]].side,
            by_id[f.templates[0]].absence,
            by_id[f.templates[0]].cq,
        )
        for f in families
        if f.category != CROSS_SOURCE
    }

    def selected(now: Sequence[Placed]) -> frozenset[str]:
        return e_selected(now, by_id, rows, world.planned)

    dealt_placed = placed
    placed, rejected = apply_replacements(placed, by_id, world.replacements, selected)
    unplaced |= rejected

    digests = {f.id: allocate.digest_of(f) for f in families}
    needed: dict[str, set[str]] = defaultdict(set)
    for p in placed:
        if p.category != CROSS_SOURCE:
            needed[p.outcome.template].update(_items(p.outcome, "enrich"))
    crossings = [
        wl.Crossing(
            t.id, digests[family_of[t.id]], frozenset(needed[t.id]), crosses(t) and t.answer in QUANTIFIERS
        )
        for t in pool
        if t.id in needed
    ]
    try:
        found = wl.whitelist(crossings, world.sectors, world.fallback)
    except wl.WhitelistError as exc:
        raise RunError(str(exc)) from exc

    packs = table.pack_items(
        groups=world.groups, anchors=anchors, whitelist=found.concepts, pairs=world.pairs
    )
    items = table.scenarios(packs)
    s4 = items["S4"]
    confirmatory = [p for p in placed if p.category != CROSS_SOURCE]
    covered = {a for p in confirmatory if set(p.outcome.items) <= s4 for a in _items(p.outcome, "anchor")}
    orphaned = tuple(a.organisation for a in drawn_b.anchors if a.organisation not in covered)
    disjoint, in_both = _disjoint(placed, by_id)
    if rerun is not None:
        _rerun_negations(placed, by_id, items, rerun)

    # R8's sensitivity: the same pool had the discarded instances been dealt and left unavailable
    every = _choose(valid, family_of)
    alternative, _ = apply_replacements(
        _deal_all(families, split_of, reserve, _by_family(every.kept, family_of, facts_of), world.planned),
        by_id,
        world.replacements,
        selected,
    )
    sensitivity = table.statuses(
        _entries(alternative, by_id, found.dropped), rows, items, disjoint, world.planned
    )
    lost = {c: sum(v["organisation slot"].values()) for c, v in discards.items() if "organisation slot" in v}
    inputs = table.Inputs(
        packs=packs,
        packb=drawn_b,
        concept_split=world.concept_split,
        lost_to_unmerged=lost,
        cut_cost={c: sum(k.get("cut", 0) for k in v.values()) for c, v in discards.items()},
        f_families=f_families(pool, families, outcomes, placed),
        late_failures=late_failures(pool, outcomes),
        e_families=e_families(pool, families, outcomes, dealt_placed, world.replacements),
        e_replacements=e_replacements(world.replacements),
        f_audit=f_audit(placed, valid, world.audit_pack, world.audit_verdicts),
        cqs=world.cqs,
        discards={c: {k: dict(w) for k, w in v.items()} for c, v in discards.items()},
        sensitivity=sensitivity,
        duplicates=chosen.duplicates,
        outside_slots={c: dict(v) for c, v in outside.items()},
        beyond_cap=dict(beyond),
        disjoint=disjoint,
        in_both_splits=tuple(in_both),
        cross=_cross_block(placed, families, split_of, s4),
    )
    return Census(
        families=list(families),
        family_split=split_of,
        reserve_families=reserve,
        outcomes={k: list(v) for k, v in outcomes.items()},
        placed=placed,
        discarded={c: sum(sum(w.values()) for w in v.values()) for c, v in discards.items()},
        packb=drawn_b,
        whitelist=found,
        orphaned=orphaned,
        table=table.build(_entries(placed, by_id, found.dropped), rows, inputs, planned=world.planned),
        unplaced=unplaced,
    )


# ------------------------------------------------------------------------------- (e), (f) and the late checks

_CLEAR = frozenset({None, "study-country", "split", "full-graph"})  # past (f)'s two document checks


def f_families(
    pool: Sequence[Template], families: Sequence[Family], outcomes: Mapping[str, list[Outcome]],
    placed: Sequence[Placed],
) -> dict[str, dict[str, Any]]:  # fmt: skip
    """Per (f) family (D-027, A2.7): its kind; its bindings pending the document check, hit and clear; its
    twins, their valid instances and whether their family is dev; the publishers of either side's placed
    instances."""
    by_id = {t.id: t for t in pool}
    family_of = {t: f.id for f in families for t in f.templates}
    split_of = allocate.split_families(families)
    sources: dict[str, set[str]] = defaultdict(set)
    for p in placed:
        sources[p.family].update(p.facts.sources)
    out: dict[str, dict[str, Any]] = {}
    for f in families:
        if f.category != "f":
            continue
        seen = [o.failed for t in f.templates for o in outcomes.get(t, ())]
        twins = sorted({by_id[t].answerable for t in f.templates} - {NO_TWIN})
        twin_families = sorted({family_of[t] for t in twins if t in family_of})
        out[f.id] = {
            "kind": by_id[f.templates[0]].absence,
            "pending": seen.count("local-document"),
            "hit": seen.count("document"),
            "clear": sum(x in _CLEAR for x in seen),
            "twins": twins or [NO_TWIN],
            "twin_instances": sum(o.ok for t in twins for o in outcomes.get(t, ())),
            "twin_family_dev": [t for t in twin_families if split_of[t] == "dev"],
            "publishers": {
                "f": sorted(sources[f.id]),
                "twin": sorted(set().union(*(sources[t] for t in twin_families))),
            },
        }
    return out


def late_failures(
    pool: Sequence[Template], outcomes: Mapping[str, list[Outcome]]
) -> dict[str, dict[str, int]]:
    """Per category, the bindings that fail ``study-country`` apart from those on the wrong side (D-027,
    B1)."""
    out: dict[str, dict[str, int]] = {}
    for c in CATEGORIES:
        seen = [o.failed for t in pool if t.category == c for o in outcomes.get(t.id, ())]
        out[c] = {"study-country": seen.count("study-country"), "split": seen.count("split")}
    return out


def e_families(
    pool: Sequence[Template], families: Sequence[Family], outcomes: Mapping[str, list[Outcome]],
    placed: Sequence[Placed], replacements: Sequence[Replacement],
) -> dict[str, dict[str, Any]]:  # fmt: skip
    """Per (e) family (D-027, A1.5 and A1.6): its anchors eligible, drawn and in reserve as first dealt, its
    replacements, and whether it is thin: more of its anchors replaced than its reserve held, so it keeps
    fewer drawn than it was dealt."""
    by_id = {t.id: t for t in pool}
    out: dict[str, dict[str, Any]] = {}
    for f in families:
        if f.category != "e":
            continue
        t = by_id[f.templates[0]]
        mine = [p for p in placed if p.family == f.id]
        reserve = sum(p.rank is not None for p in mine)
        family_rejected = sum(1 for r in replacements if r.kind == t.kind and r.document in _documents(mine))
        out[f.id] = {
            "doc_type": t.doc_type,
            "kind": t.kind,
            "eligible": sum(o.ok for x in f.templates for o in outcomes.get(x, ())),
            "drawn": len(mine) - reserve,
            "reserve": reserve,
            "replaced": family_rejected,
            "thin": family_rejected > reserve,
        }
    return out


def _document_of(t: Template, o: Outcome) -> str:
    documents = [v for s, (_, v) in zip(t.slots, o.slots, strict=True) if s.type == "document"]
    if len(documents) != 1:
        msg = f"{t.id}: an (e) instance has one document slot (D-027, A1.1)"
        raise RunError(msg)
    return documents[0]


def e_selected(
    placed: Sequence[Placed],
    by_id: Mapping[str, Template],
    rows: Mapping[str, ladder.FamilyRow],
    planned: Mapping[Split, Mapping[str, int]],
) -> frozenset[str]:
    """The (e) instances the ladder selects, drawn and filled, in both splits: the anchors a gold-writer is
    given. An (e) instance needs no verified item, so every scenario selects the same ones (D-027, A1.6)."""
    mine = [p for p in placed if p.category == "e"]  # the ladder reads only its category: parse no other
    rung = ladder.climb("e", _entries(mine, by_id, ()), rows, (), planned=planned)
    return frozenset((*rung.test, *rung.dev))


def apply_replacements(
    placed: Sequence[Placed],
    by_id: Mapping[str, Template],
    replacements: Sequence[Replacement],
    selected: Callable[[Sequence[Placed]], frozenset[str]],
) -> tuple[list[Placed], dict[Key, str]]:
    """D-027, A1.6, line by line in the file's order. A line rejects an (e) instance of its kind and document
    that the ladder selects as the lines before it leave the deal (``selected``): the anchors a gold-writer is
    given. A drawn one leaves the deal, never offered again, and the family's next instance in its own queue
    (its reserve instance of lowest rank) is drawn in its place; one the ladder's fill took from the reserve
    leaves the deal, and the fill moves on in rank order. Nothing is dealt anew, so the cap still covers every
    anchor the family is ever offered; a family with fewer drawn than it was dealt is thin, and with no
    instance it counts toward no floor. A line for an anchor never offered, for one not selected (an order
    skipped) or for one rejected before stops the census. Returns the placed instances, and the rejected ones
    with their reason."""
    out: list[Placed | None] = list(placed)
    where = {
        (by_id[p.outcome.template].kind, _document_of(by_id[p.outcome.template], p.outcome)): i
        for i, p in enumerate(placed)
        if p.category == "e"
    }
    if len(where) != sum(p.category == "e" for p in placed):  # A1.2's strata keep a document to one type
        msg = "(e) two placed instances share a kind and a document; a line could not tell them apart"
        raise RunError(msg)
    rejected: dict[Key, str] = {}
    for r in replacements:
        i = where.get((r.kind, r.document))
        if i is None:
            msg = f"(e) replacement of an anchor the census never offered: {r.document}, {r.kind} (A1.6)"
            raise RunError(msg)
        p = out[i]
        if p is None:
            msg = f"(e) {r.document}, {r.kind} is rejected twice (D-027, A1.6)"
            raise RunError(msg)
        if p.id not in selected([q for q in out if q is not None]):
            msg = (
                f"(e) {r.document}, {r.kind} is not among the anchors the ladder selects (drawn, or filled"
                " from the reserve): a line rejects only an anchor the gold-writer was given, so no order is"
                " skipped (D-027, A1.6)"
            )
            raise RunError(msg)
        spare = [(q.rank, j) for j, q in enumerate(out) if q and q.family == p.family and q.rank is not None]
        out[i] = None
        rejected[p.outcome.template, p.outcome.slots] = f"replaced at gold-writing: {r.reason} (D-027, A1.6)"
        if p.rank is None and spare:  # a drawn anchor: its family's next is drawn in its place
            nxt = min(spare)[1]
            out[nxt] = replace(cast(Placed, out[nxt]), rank=None)
    return [p for p in out if p is not None], rejected


def _item_id(t: Template, o: Outcome) -> str:
    try:
        return faudit.item_of(t, dict(o.slots)).id
    except faudit.AuditError as exc:
        raise RunError(str(exc)) from exc


def mark_stated(
    by_id: Mapping[str, Template], family_of: Mapping[str, str], outcomes: Mapping[str, list[Outcome]],
    verdicts: Mapping[str, faudit.Verdict],
) -> dict[str, list[Outcome]]:  # fmt: skip
    """D-027, A2.4: a stated (f) item, and every other template's binding of its family and slot values
    (R9's siblings), gets the item ``audit:stated``, which no scenario holds. It is dealt as usual and never
    available, so the ladder's usual fill takes its place and no sibling returns it as the same question."""
    errors = faudit.gold_errors(verdicts)
    stated = {
        (family_of[t], o.slots)
        for t, found in outcomes.items()
        if by_id[t].category == "f"
        for o in found
        if o.ok and _item_id(by_id[t], o) in errors
    }
    return {
        t: [
            replace(o, items=(*o.items, faudit.STATED_ITEM))
            if o.ok and (family_of[t], o.slots) in stated
            else o
            for o in found
        ]
        for t, found in outcomes.items()
    }


def f_audit(
    placed: Sequence[Placed], valid: Sequence[tuple[Template, Outcome]], pack: Sequence[faudit.Item],
    verdicts: Mapping[str, faudit.Verdict],
) -> dict[str, Any]:  # fmt: skip
    """The owner's audit beside every (f) result (D-027, A2.4); empty until the pack is drawn. A placed (f)
    instance, drawn or reserve, outside the pack is not audited; a pack item with no valid (f) instance now
    is stale."""
    if not pack:
        return {}
    by_key = {(t.id, o.slots): t for t, o in valid}
    placed_ids = [
        _item_id(by_key[p.outcome.template, p.outcome.slots], p.outcome) for p in placed if p.category == "f"
    ]
    instances_ = {_item_id(t, o) for t, o in valid if t.category == "f"}
    return faudit.report(pack, verdicts, placed_ids, [i.id for i in pack if i.id not in instances_])


def _documents(placed: Iterable[Placed]) -> frozenset[str]:
    return frozenset(v for p in placed for _, v in p.outcome.slots)


def e_replacements(replacements: Sequence[Replacement]) -> dict[str, dict[str, int]]:
    """(e)'s replacements per kind and per stratum, as the table prints them (D-027, A1.6)."""
    return {
        "by_kind": dict(sorted(Counter(r.kind for r in replacements).items())),
        "by_stratum": dict(sorted(Counter(r.stratum for r in replacements).items())),
    }


# ------------------------------------------------------------------------------------------------ the files


def families_jsonl(c: Census) -> str:
    family_tags: dict[str, set[str]] = defaultdict(set)
    for p in c.placed:
        family_tags[p.family].update(p.outcome.tags)
    rows = [
        {
            "id": f.id,
            "category": f.category,
            "signature": f.signature,
            "split": c.family_split[f.id],
            "reserve": f.id in c.reserve_families,
            "templates": list(f.templates),
            "tags": sorted(family_tags[f.id]),
        }
        for f in allocate.family_order(c.families)
    ]
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)


def instances_jsonl(c: Census, family_of: Mapping[str, str]) -> str:
    """Every binding the checks saw: the failed check, or for an instance its split, tags, items and rank."""
    placed = {(p.outcome.template, p.outcome.slots): p for p in c.placed}
    rows = []
    for template in sorted(c.outcomes):
        for o in c.outcomes[template]:
            p = placed.get((o.template, o.slots))
            row: dict[str, Any] = {
                "template": o.template,
                "family": family_of[o.template],
                "slots": dict(o.slots),
                "failed": o.failed,
                "tags": list(o.tags),
                "items": list(o.items),
            }
            if p is not None:
                row |= {
                    "split": p.split,
                    "drawn": p.rank is None,
                    "reserve_rank": p.rank,
                    "country": p.facts.country,
                }
            elif o.ok:
                row["unplaced"] = c.unplaced[o.template, o.slots]
            if faudit.STATED_ITEM in o.items:  # dealt, never available: it has left (f) (D-027, A2.4)
                row["stated_in_audit"] = True
            rows.append(row)
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)


def anchors_json(c: Census, *, dev: Sequence[str], test: Sequence[str]) -> str:
    pb = c.packb
    body = {
        "dev_countries": list(dev),
        "test_countries": list(test),
        "pack_b": {
            "frame": pb.frame,
            "frame_several": pb.frame_several,
            "rows": pb.rows,
            "anchors": [
                {
                    "organisation": a.organisation,
                    "country": a.country,
                    "several": a.several,
                    "round": a.round,
                    "rows": a.rows,
                }
                for a in pb.anchors
            ],
            "cut": [a.organisation for a in pb.cut],
            "orphaned": list(c.orphaned),
        },
        "concept_split": c.table["reports"]["concept_split"],
    }
    return json.dumps(body, indent=2, sort_keys=True) + "\n"


def whitelist_json(c: Census) -> str:
    w = c.whitelist
    body = {"cap": wl.CAP, "count": len(w.concepts), "concepts": list(w.concepts), "dropped": list(w.dropped),
            "fixed": w.fixed}  # fmt: skip
    return json.dumps(body, indent=2, sort_keys=True) + "\n"


def files(c: Census, *, dev: Sequence[str], test: Sequence[str]) -> dict[str, str]:
    """Every file the census writes, by name."""
    family_of = {t: f.id for f in c.families for t in f.templates}
    return {
        "families.jsonl": families_jsonl(c),
        "instances.jsonl": instances_jsonl(c, family_of),
        "anchors.json": anchors_json(c, dev=dev, test=test),
        "whitelist.json": whitelist_json(c),
        "table.json": table.dump(c.table),
        "TABLE.md": table.markdown(c.table),
    }
