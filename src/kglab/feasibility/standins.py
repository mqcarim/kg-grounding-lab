"""The unverified layers, stood in by the AI proposals, item by item (D-022 F1; FEASIBILITY.md section 6).

The census counts what the owner's verdicts could unlock, so until they exist each unverified layer is stood
in by what the AI proposed, cut into the items a pack verifies:

* **er**: the resolver's links (``graph:er`` of the build, without the exact layer that the gold dataset
  already holds), one item per organisation. Each resolver cluster resolves all its mentions to one
  organisation and each organisation comes from one cluster, so an organisation names its cluster. A cluster
  of several records is a merge group (pack A). A pack B anchor is an item of its own (layer ``anchor``):
  the owner verifies its whole mention set, so it stands in with the same links and needs no pack A item.
* **enrich**: the D-014 decisions, one item per World Bank concept: its ``skos:closeMatch`` or
  ``skos:broadMatch`` quads from ``graph:enrich``, or none for a non-link (reading a non-link is still a
  lookup). The 13 ``skos:broader`` triples of ``graph:enrich`` are not D-014 decisions and are never stood in.
  A DAC concept that the gold dataset drops, because only a D-014 link reaches it (D-027, B4), is a *concept
  unit*: its own quads, from its code list's graph. A decision brings in the units of the concept it links
  to and of that concept's dropped category, so a unit that several decisions reach comes with any of them.
* **census**: every pair the census pack shows (D-018; D-026, R2), one item per pair. An AI-accepted pair
  stands in as a ``kgl:ProjectMatch`` for each pair of records the two units hold; a review pair or a near
  miss stands in as no match, with no quads, as a D-014 non-link does. Reading it is still a lookup.

:func:`store_for` gives the gold dataset with the quads of a set of items added and the rules run again into
the gold dataset's inferred graph, so a role or sector shortcut that a stood-in link implies is there too.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast, get_args

import pyoxigraph as ox
from rdflib.namespace import SKOS

from kglab import gold_dataset, materialise, paths
from kglab.gold_dataset import GOLD_INFERRED, LINKS_EXACT
from kglab.namespaces import ER_GRAPH, GRAPH, KGL, KGV, MATCH, ORGANISATION, PROJECT

if TYPE_CHECKING:
    from kglab.er.apply import Applied

Layer = Literal["er", "anchor", "enrich", "census"]
LAYERS = frozenset(get_args(Layer))
ENRICH_GRAPH = str(GRAPH["enrich"])
STANDIN_GRAPH = {"er": str(GRAPH["standin-er"]), "anchor": str(GRAPH["standin-er"]),
                 "enrich": str(GRAPH["standin-enrich"]), "census": str(GRAPH["standin-census"])}  # fmt: skip
_RESOLVED_TO = ox.NamedNode(str(KGL.resolvedTo))
_LINKS = frozenset({str(SKOS.closeMatch), str(SKOS.broadMatch)})
_BROADER = str(SKOS.broader)
_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")


class StandInError(ValueError):
    """A quad of an unverified layer that no item accounts for."""


@dataclass(frozen=True, order=True)
class Item:
    layer: Layer
    id: str  # er, anchor: an organisation's local id; enrich: a concept's local id; census: a pair id

    @classmethod
    def parse(cls, text: str) -> Item:
        """An item from its ``layer:id`` form."""
        layer, _, id_ = text.partition(":")
        if layer not in LAYERS or not id_:
            msg = f"{text!r} is not an item (layer:id)"
            raise ValueError(msg)
        return cls(cast("Layer", layer), id_)


@dataclass
class StandIns:
    quads: dict[Item, tuple[ox.Quad, ...]]
    merge_groups: frozenset[str]  # organisations whose cluster holds several records (pack A)
    concepts: dict[str, tuple[ox.Quad, ...]] = field(default_factory=dict)  # concept units, by DAC local id
    reaches: dict[Item, frozenset[str]] = field(default_factory=dict)  # a decision's concept units
    _cache: dict[frozenset[Item], ox.Store] = field(default_factory=dict, repr=False)

    def items(self, layer: Layer) -> list[Item]:
        return sorted(i for i in self.quads if i.layer == layer)

    def quads_of(self, item: Item) -> tuple[ox.Quad, ...]:
        """An item's quads. A pack B anchor (layer ``anchor``) verifies its organisation's whole mention set,
        so its stand-in is the same resolver links as the organisation's ``er`` item. A decision's quads
        include those of the concept units it reaches."""
        own = Item("er", item.id) if item.layer == "anchor" else item
        units = tuple(q for c in sorted(self.reaches.get(own, ())) for q in self.concepts[c])
        return self.quads[own] + units


def _local(iri: str, prefix: str) -> str:
    if not iri.startswith(prefix):
        msg = f"{iri} is not under {prefix}"
        raise StandInError(msg)
    return iri[len(prefix) :]


def er_items(build_quads: Iterable[ox.Quad], exact: set[ox.Triple]) -> dict[Item, list[ox.Quad]]:
    """The resolver's part of ``graph:er``, by the organisation each quad is about.

    A mention's quads (its link, method and probability) go to the organisation it resolves to; a minted
    organisation's own quads (type, labels) to itself. Quads the exact layer holds are gold, not stood in.
    """
    org_ns = str(ORGANISATION)
    er = [
        q
        for q in build_quads
        if isinstance(q.graph_name, ox.NamedNode) and q.graph_name.value == str(ER_GRAPH)
    ]
    rest = [q for q in er if ox.Triple(q.subject, q.predicate, q.object) not in exact]
    target = {q.subject: q.object for q in rest if q.predicate == _RESOLVED_TO}
    out: dict[Item, list[ox.Quad]] = defaultdict(list)
    for q in rest:
        about = target.get(q.subject, q.subject)
        if not isinstance(about, ox.NamedNode):
            msg = f"no organisation for {q}"
            raise StandInError(msg)
        out[Item("er", _local(about.value, org_ns))].append(q)
    return out


def enrich_items(build_quads: Iterable[ox.Quad], concepts: Iterable[str]) -> dict[Item, list[ox.Quad]]:
    """One item per D-014 decision (``concepts``, the decided ids): its link quads, or none for a non-link."""
    out: dict[Item, list[ox.Quad]] = {Item("enrich", c): [] for c in concepts}
    for q in build_quads:
        if not (isinstance(q.graph_name, ox.NamedNode) and q.graph_name.value == ENRICH_GRAPH):
            continue
        subject = q.subject.value if isinstance(q.subject, ox.NamedNode) else ""
        if q.predicate.value in _LINKS:
            item = Item("enrich", _local(subject, str(KGV)))
            if item not in out:
                msg = f"a link of {item.id}, which no D-014 decision names"
                raise StandInError(msg)
            out[item].append(q)
        elif q.predicate.value != _BROADER and subject != ENRICH_GRAPH:
            msg = f"an enrichment quad that is no decision: {q}"
            raise StandInError(msg)
    return out


def concept_units(build_quads: Iterable[ox.Quad]) -> dict[str, list[ox.Quad]]:
    """The quads the gold dataset drops (D-027, B4), by the DAC concept each is about: its subject if that is
    dropped, else its object."""
    kept = gold_dataset.body(list(build_quads))
    dropped = gold_dataset.unused_dac(kept)
    out: dict[str, list[ox.Quad]] = {_local(c, str(KGV)): [] for c in sorted(dropped)}
    for q in kept:
        about = next(
            (t.value for t in (q.subject, q.object) if isinstance(t, ox.NamedNode) and t.value in dropped),
            None,
        )
        if about is not None:
            out[_local(about, str(KGV))].append(q)
    return out


def reaches(
    decisions: Mapping[Item, Iterable[ox.Quad]], units: Mapping[str, Iterable[ox.Quad]]
) -> dict[Item, frozenset[str]]:
    """The concept units each decision reaches: the concept its link names, then up ``skos:broader`` while the
    concept above is a unit too. A unit no decision reaches is refused: nothing could stand it in."""
    up: dict[str, set[str]] = {c: set() for c in units}
    for c, qs in units.items():
        for q in qs:
            if q.predicate.value == _BROADER and q.subject == ox.NamedNode(str(KGV[c])):
                parent = _local(q.object.value, str(KGV)) if isinstance(q.object, ox.NamedNode) else ""
                if parent in units:
                    up[c].add(parent)
    out: dict[Item, frozenset[str]] = {}
    for item, qs in decisions.items():
        todo = [
            c
            for q in qs
            if q.predicate.value in _LINKS and isinstance(q.object, ox.NamedNode)
            and (c := _local(q.object.value, str(KGV))) in units
        ]  # fmt: skip
        seen: set[str] = set()
        while todo:
            c = todo.pop()
            if c not in seen:
                seen.add(c)
                todo.extend(up[c])
        if seen:
            out[item] = frozenset(seen)
    if lost := sorted(set(units) - {c for cs in out.values() for c in cs}):
        msg = f"the gold dataset drops {lost}, which no D-014 decision reaches"
        raise StandInError(msg)
    return out


def census_items(
    pairs: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]], shown: Iterable[str] = ()
) -> dict[Item, list[ox.Quad]]:
    """One item per pair the pack shows: an accepted pair's match for each pair of its two units' records
    (project local ids); a review pair or a near miss (``shown``) as no match."""
    out: dict[Item, list[ox.Quad]] = {Item("census", p): [] for p in shown}
    graph = ox.NamedNode(STANDIN_GRAPH["census"])
    for pair, (left, right) in sorted(pairs.items()):
        quads: list[ox.Quad] = []
        for a in sorted(left):
            for b in sorted(right):
                node = ox.NamedNode(
                    str(MATCH[f"{pair}-{hashlib.sha256(f'{a}|{b}'.encode()).hexdigest()[:12]}"])
                )
                quads += [
                    ox.Quad(node, _TYPE, ox.NamedNode(str(KGL.ProjectMatch)), graph),
                    ox.Quad(
                        node,
                        ox.NamedNode(str(KGL.matchDecision)),
                        ox.NamedNode(str(KGV["match-accepted"])),
                        graph,
                    ),
                    ox.Quad(
                        node, ox.NamedNode(str(KGL.matchedProject)), ox.NamedNode(str(PROJECT[a])), graph
                    ),
                    ox.Quad(
                        node, ox.NamedNode(str(KGL.matchedProject)), ox.NamedNode(str(PROJECT[b])), graph
                    ),
                ]
        out[Item("census", pair)] = quads
    return out


def assemble(  # noqa: PLR0913 - the pack's other pairs are keyword-only
    build_nquads: Path,
    gold: ox.Store,
    concepts: Iterable[str],
    pairs: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]],
    merge_groups: Iterable[str],
    *,
    shown: Iterable[str] = (),
) -> StandIns:
    """Every item of the three layers, from the build's N-Quads and the gold dataset it was made from."""
    build = ox.Store()
    build.bulk_load(path=str(build_nquads), format=ox.RdfFormat.N_QUADS)
    quads = list(build)
    exact = {
        ox.Triple(q.subject, q.predicate, q.object)
        for q in gold.quads_for_pattern(None, None, None, ox.NamedNode(LINKS_EXACT))
    }
    found: dict[Item, list[ox.Quad]] = {}
    found |= er_items(quads, exact)
    found |= enrich_items(quads, concepts)
    found |= census_items(pairs, shown)
    units = concept_units(quads)
    return assemble_items(found, frozenset(merge_groups), units, reaches(found, units))


def assemble_items(
    found: Mapping[Item, Iterable[ox.Quad]],
    groups: frozenset[str],
    units: Mapping[str, Iterable[ox.Quad]] | None = None,
    reached: Mapping[Item, frozenset[str]] | None = None,
) -> StandIns:
    """The items and concept units, each quad moved into its layer's stand-in graph."""

    def moved(layer: Layer, qs: Iterable[ox.Quad]) -> tuple[ox.Quad, ...]:
        g = ox.NamedNode(STANDIN_GRAPH[layer])
        return tuple(ox.Quad(q.subject, q.predicate, q.object, g) for q in qs)

    return StandIns(
        {item: moved(item.layer, qs) for item, qs in found.items()},
        groups,
        {c: moved("enrich", qs) for c, qs in (units or {}).items()},
        dict(reached or {}),
    )


def store_for(gold_quads: list[ox.Quad], standins: StandIns, items: Iterable[Item]) -> ox.Store:
    """The gold dataset with the items' quads and the rules run again into its inferred graph. Cached by the
    item set; the store is shared, so a caller must not change it."""
    key = frozenset(items)
    if key not in standins._cache:
        store = ox.Store()
        store.extend(gold_quads)
        for item in sorted(key):
            store.extend(standins.quads_of(item))
        materialise.materialise(store, into=GOLD_INFERRED)
        standins._cache[key] = store
    return standins._cache[key]


def merge_groups(clusters: Mapping[str, str], organisation_of: Mapping[str, str]) -> frozenset[str]:
    """The organisations whose cluster holds several records (a registry record counts): pack A's groups.

    ``clusters`` maps each record id to its cluster; ``organisation_of`` each mention record id to the
    organisation it resolves to. A cluster of registry records alone resolves no mention and is not a group.
    """
    size: dict[str, int] = defaultdict(int)
    for cluster in clusters.values():
        size[cluster] += 1
    return frozenset(org for record, org in organisation_of.items() if size[clusters[record]] > 1)


@dataclass(frozen=True)
class Sources:
    """Where the AI proposals are committed."""

    er_dir: Path = paths.REPO / "data" / "er"
    enrich_dir: Path = paths.REPO / "data" / "enrich"
    census_dir: Path = paths.REPO / "data" / "census"


@dataclass(frozen=True)
class Proposals:
    """The AI proposals as committed: the resolver's links, its merge groups, the D-014 labels by concept
    and the census pack's pairs with their units' records: the accepted ones (``pairs``) and the review pairs
    and near misses it also shows (``shown``, D-026 R2)."""

    applied: Applied
    merge_groups: frozenset[str]
    labels: dict[str, str]
    pairs: dict[str, tuple[tuple[str, ...], tuple[str, ...]]]
    shown: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = field(default_factory=dict)


def proposals(units: Mapping[str, tuple[str, ...]], sources: Sources = Sources()) -> Proposals:
    """The committed proposals; ``units`` maps a census unit id to its records' local ids."""
    from kglab.er import apply as er_apply  # noqa: PLC0415 (the resolver package is heavy to import)
    from kglab.er.io import read_jsonl  # noqa: PLC0415

    applied = er_apply.load(sources.er_dir)
    if applied is None:
        msg = f"no resolver output in {sources.er_dir}"
        raise StandInError(msg)
    clusters = {str(r["record_id"]): str(r["cluster"]) for r in read_jsonl(sources.er_dir / "clusters.jsonl")}
    groups = merge_groups(clusters, {r: res.organisation for r, res in applied.resolutions.items()})
    labels = {str(r["concept"]): str(r["label"]) for r in read_jsonl(sources.enrich_dir / "links.jsonl")}
    candidates = {str(r["pair"]): r for r in read_jsonl(sources.census_dir / "candidates.jsonl")}
    decided = {str(r["pair"]): str(r["decision"]) for r in read_jsonl(sources.census_dir / "labels.jsonl")}
    summary = json.loads((sources.census_dir / "summary.json").read_text(encoding="utf-8"))
    accepted = sorted(p for p, d in decided.items() if d == "accepted")
    others = sorted(
        {p for p, d in decided.items() if d == "review"} | set(summary["near_misses"]) - set(accepted)
    )

    def records(p: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        return units[str(candidates[p]["left"])], units[str(candidates[p]["right"])]

    return Proposals(
        applied, groups, labels, {p: records(p) for p in accepted}, {p: records(p) for p in others}
    )


def load(
    build_nquads: Path, gold: ox.Store, units: Mapping[str, tuple[str, ...]], sources: Sources = Sources()
) -> StandIns:
    """The stand-ins from the committed files; ``units`` maps a census unit id to its records' local ids."""
    p = proposals(units, sources)
    return assemble(build_nquads, gold, sorted(p.labels), p.pairs, p.merge_groups, shown=p.shown)
