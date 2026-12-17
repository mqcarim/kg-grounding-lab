"""The census from evaluated instances to the files of ``data/feasibility/v1/`` (FEASIBILITY.md 1, 3, 7, 8).

The caller loads the world, splits the families and runs every candidate binding through the checks
(:mod:`kglab.feasibility.instances`); this module does the rest, in the order of FEASIBILITY.md section 7:

1. **Pack B.** An anchor is eligible when a valid instance (on the S4 stand-ins) binds it in an organisation
   slot. The draw, its rounds and its 600-row cut are :mod:`kglab.feasibility.packb`'s. Every instance that
   needs an ``anchor`` item that was not drawn is then discarded: no pack can make it available.
2. **The deal.** Each family's queue (by digest in passes over the countries), dealt per category and split
   to the planned counts, at most 8 per family, the rest the reserve (:mod:`kglab.feasibility.allocate`). A
   family of reserve templates is dealt on its own, all of it reserve, for the ladder's second rung. Two
   templates of one family that bind the same slot values ask one question: the first template by id keeps it.
3. **The whitelist.** The closure of the D-014 decisions the drawn and reserve instances need, capped at 110
   (:mod:`kglab.feasibility.whitelist`). A dropped template keeps its instances: they need decisions off the
   whitelist, so no scenario makes them available, and the table shows it.
4. **The table** (:mod:`kglab.feasibility.table`) under the packs: pack A the merge groups, pack B the drawn
   anchors, the enrichment pack the whitelist, the census pack every pair it shows (D-026, R2).

A family holds templates of one kind: all reserve or none (refused otherwise). A template crosses the
taxonomies when its gold query reads ``skos:closeMatch`` or ``skos:broadMatch``; it is a sector quantifier
when it also answers a set or a count (F3's "cross-taxonomy set and count templates").
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from kglab.feasibility import allocate, draw, instances, ladder, packb, table, tags
from kglab.feasibility import whitelist as wl
from kglab.feasibility.allocate import Family, Split
from kglab.feasibility.instances import Outcome
from kglab.feasibility.templates import CATEGORIES, Template

ORGANISATION_SLOT = "organisation"
QUANTIFIERS = frozenset({"set", "count"})
_ENRICH_PREDICATES = frozenset(
    p for preds, need in tags.LINK_PREDICATES if "enrich-verified" in need for p in preds
)


class RunError(ValueError):
    """A pool or an outcome the census cannot place."""


@dataclass(frozen=True)
class Facts:
    """What the world says about one valid instance, beyond its outcome."""

    country: str  # the study country (alpha-3) of its queue lane
    source: str  # the publisher of its anchor, or "mixed"
    touches_dev: bool = False
    printed_name: bool = False
    full_graph: bool = False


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
    lost_to_unmerged: Mapping[str, int] = field(default_factory=dict)
    answerable_twins: Mapping[str, int] = field(default_factory=dict)
    planned: Mapping[Split, Mapping[str, int]] = field(default_factory=lambda: allocate.PLANNED)


@dataclass(frozen=True)
class Census:
    families: list[Family]
    family_split: dict[str, Split]
    reserve_families: frozenset[str]
    outcomes: dict[str, list[Outcome]]  # by template, every binding
    placed: list[Placed]  # drawn and reserve instances
    discarded: dict[str, int]  # by category: instances that need an anchor that was not drawn
    packb: packb.PackB
    whitelist: wl.Whitelist
    orphaned: tuple[str, ...]  # drawn anchors left with no instance available under S4
    table: dict[str, Any]
    unplaced: dict[tuple[str, tuple[tuple[str, str], ...]], str] = field(
        default_factory=dict
    )  # why, by binding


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


def crosses(template: Template) -> bool:
    return bool(tags.predicates(template.gold) & _ENRICH_PREDICATES)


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


def census(
    pool: Sequence[Template],
    families: Sequence[Family],
    outcomes: Mapping[str, list[Outcome]],
    facts: Callable[[Template, Outcome], Facts],
    world: World,
) -> Census:
    """Everything after the checks, in the order of FEASIBILITY.md section 7."""
    by_id = {t.id: t for t in pool}
    split_of = allocate.split_families(families)
    reserve = _reserve_families(families, by_id)
    family_of = {t: f.id for f in families for t in f.templates}

    drawn_b = packb.draw(
        world.clusters,
        eligible=eligible_anchors(pool, outcomes),
        dev_countries=world.dev_countries,
        test_countries=world.test_countries,
        rows=world.rows,
    )
    anchors = frozenset(a.organisation for a in drawn_b.anchors)
    cut = frozenset(a.organisation for a in drawn_b.cut)
    by_family: dict[str, list[tuple[Outcome, Facts]]] = defaultdict(list)
    seen: dict[tuple[str, tuple[tuple[str, str], ...]], str] = {}
    unplaced: dict[tuple[str, tuple[tuple[str, str], ...]], str] = {}
    discarded: dict[str, int] = defaultdict(int)
    cut_cost: dict[str, int] = defaultdict(int)
    for t in sorted(pool, key=lambda t: t.id):
        for o in outcomes.get(t.id, ()):
            if not o.ok:
                continue
            key = (family_of[t.id], o.slots)
            if key in seen:  # two templates of one family with one binding ask one question
                unplaced[t.id, o.slots] = f"the same question as {seen[key]}"
                continue
            seen[key] = t.id
            needs = set(_items(o, "anchor"))
            if not needs <= anchors:
                discarded[t.category] += 1
                cut_cost[t.category] += bool(needs & cut)
                unplaced[t.id, o.slots] = "its anchor was cut" if needs & cut else "its anchor was not drawn"
                continue
            by_family[family_of[t.id]].append((o, facts(t, o)))

    order = allocate.family_order(families)
    placed: list[Placed] = []
    for c in CATEGORIES:
        for split in ("dev", "test"):
            mine = [f.id for f in order if f.category == c and split_of[f.id] == split]
            main = [f for f in mine if f not in reserve]
            spare = [f for f in mine if f in reserve]
            placed += _deal(c, split, main, by_family, world.planned[split][c])
            placed += _deal(c, split, spare, by_family, 0)
    dealt = {(p.outcome.template, p.outcome.slots) for p in placed}
    for f, members in by_family.items():
        for o, _ in members:
            if (o.template, o.slots) not in dealt:
                unplaced[o.template, o.slots] = f"beyond the cap of {allocate.FAMILY_CAP} in family {f}"

    digests = {f.id: allocate.digest_of(f) for f in families}
    needed: dict[str, set[str]] = defaultdict(set)
    for p in placed:
        needed[p.outcome.template].update(_items(p.outcome, "enrich"))
    crossings = [
        wl.Crossing(
            t.id,
            digests[family_of[t.id]],
            frozenset(needed[t.id]),
            crosses(t) and t.answer in QUANTIFIERS,
        )
        for t in pool
        if t.id in needed
    ]
    found = wl.whitelist(crossings, world.sectors, world.fallback)

    packs = table.pack_items(
        groups=world.groups, anchors=anchors, whitelist=found.concepts, pairs=world.pairs
    )
    s4 = table.scenarios(packs)["S4"]
    available = {p.id for p in placed if set(p.outcome.items) <= s4}
    covered = {a for p in placed if p.id in available for a in _items(p.outcome, "anchor")}
    orphaned = tuple(a.organisation for a in drawn_b.anchors if a.organisation not in covered)

    entries = [
        ladder.Entry(
            id=p.id,
            family=p.family,
            category=p.category,
            split=p.split,
            items=frozenset(p.outcome.items),
            tags=frozenset(p.outcome.tags),
            source=p.facts.source,
            country=p.facts.country,
            rank=p.rank,
            anchors=tuple(v for _, v in p.outcome.slots),
            touches_dev=p.facts.touches_dev,
            printed_name=p.facts.printed_name,
            full_graph=p.facts.full_graph,
        )
        for p in placed
    ]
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
    }
    inputs = table.Inputs(
        packs=packs,
        packb=drawn_b,
        concept_split=world.concept_split,
        lost_to_unmerged=world.lost_to_unmerged,
        cut_cost=dict(cut_cost),
        answerable_twins=world.answerable_twins,
        cqs=world.cqs,
    )
    return Census(
        families=list(families),
        family_split=split_of,
        reserve_families=reserve,
        outcomes={k: list(v) for k, v in outcomes.items()},
        placed=placed,
        discarded=dict(discarded),
        packb=drawn_b,
        whitelist=found,
        orphaned=orphaned,
        table=table.build(entries, rows, inputs, planned=world.planned),
        unplaced=unplaced,
    )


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
