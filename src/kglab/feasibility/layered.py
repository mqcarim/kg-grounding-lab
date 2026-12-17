"""Every scenario's store in one: the gold dataset, each stood-in item in a graph of its own, and what the
rules infer from each item in a graph of its own (FEASIBILITY.md section 6, the per-instance guard).

The guard runs an instance's gold query again on the gold dataset with only its required items stood in.
Building and materialising a store per item set (:func:`kglab.feasibility.standins.store_for`) takes seconds
each, and the census has thousands of instances, so this module builds one store and lets a query choose its
default graph: the gold dataset (its triples in one graph, which is many times faster to read than its 500
graphs) and the graphs of the items it may read. Nothing is copied or inferred per query. So a gold query may
not use ``GRAPH``: its answer must not depend on which graph a triple sits in.

A DAC concept the gold dataset drops (D-027, B4) is a concept unit with graphs of its own, named as an
``enrich`` item of the concept's id would be, and a query with a decision stood in reads the units that
decision reaches. That is exact only if every inferred triple comes from one item or unit, with the gold
dataset: no rule joins two items. :func:`build` checks it on the data. Each rule's output over every item at
once, less its output over the gold dataset alone, must give every triple one owning item or unit (an
organisation it is about, a concept, a census match it states) or the build fails; and the union of all the
graphs must hold the same triples as the materialised store of every item (``store_for``). A test also holds
the two equal for item subsets.

A query with every item stood in (S4, the census's main run) reads that materialised store instead, with its
graphs as one default graph: the same triples, as :func:`build` checks, and a query whose triple pattern has a
constant object is planned badly over a default graph of some 2,000 named graphs (seconds, not milliseconds).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from kglab import gold_dataset, materialise, paths
from kglab.feasibility.standins import Item, StandInError, StandIns, store_for
from kglab.namespaces import GRAPH, KGL, KGV, ORGANISATION

Graph = ox.NamedNode | ox.BlankNode
Term = ox.NamedNode | ox.BlankNode | ox.Literal | ox.Triple
GOLD = ox.NamedNode(str(GRAPH["standin/gold"]))
_CORRESPONDS = ox.NamedNode(str(KGL.correspondsTo))
_MATCHED = ox.NamedNode(str(KGL.matchedProject))
TAXONOMY_LINKS = frozenset({"http://www.w3.org/2004/02/skos/core#closeMatch",
                            "http://www.w3.org/2004/02/skos/core#broadMatch"})  # fmt: skip
_WORLD_BANK_CONCEPTS = (str(KGV["wb-sector-"]), str(KGV["wb-theme-"]))
_DAC_CONCEPTS = (str(KGV["dac3-"]), str(KGV["dac5-"]))


def item_graph(item: Item) -> ox.NamedNode:
    return ox.NamedNode(str(GRAPH[f"standin/{item.layer}/{item.id}"]))


def inferred_graph(item: Item) -> ox.NamedNode:
    return ox.NamedNode(str(GRAPH[f"standin-inferred/{item.layer}/{item.id}"]))


def concept_unit(concept: str) -> Item:
    """The key of a concept unit's graphs (it is no item: no pack shows it)."""
    return Item("enrich", concept)


def _own(item: Item) -> Item:
    """The item whose quads stand in for this one: a pack B anchor reads its organisation's links."""
    return Item("er", item.id) if item.layer == "anchor" else item


@dataclass
class Layered:
    store: ox.Store
    items: frozenset[Item]  # the items with graphs (er, enrich, census)
    union: ox.Store | None = None  # the materialised store of every item, read when a query stands in all
    reaches: Mapping[Item, frozenset[str]] = field(default_factory=dict)  # a decision's concept units
    _graphs: dict[frozenset[Item], list[Graph]] = field(default_factory=dict, repr=False)

    def graphs_for(self, items: Iterable[Item]) -> list[Graph]:
        """The gold graph and the graphs of these items (an anchor's are its organisation's) and of the
        concept units they reach. Kept by item set: the list for every item is asked for once per binding."""
        owned = frozenset(_own(i) for i in items)
        if owned not in self._graphs:
            if unknown := sorted(owned - self.items):
                msg = f"no stand-in for {unknown}"
                raise StandInError(msg)
            units = {concept_unit(c) for i in owned for c in self.reaches.get(i, ())}
            pairs = ((item_graph(i), inferred_graph(i)) for i in sorted(owned | units))
            self._graphs[owned] = [GOLD, *(g for pair in pairs for g in pair)]
        return self._graphs[owned]

    def query(
        self, sparql: str, items: Iterable[Item], substitutions: Mapping[ox.Variable, Any] | None = None
    ) -> Any:
        """A gold query over the gold dataset with these items stood in, and no other."""
        gold_dataset.refuse(sparql)
        if gold_dataset.uses(sparql, "GRAPH"):
            msg = "a gold query may not use GRAPH (its answer must not depend on where a triple sits)"
            raise gold_dataset.GoldDatasetError(msg)
        items = frozenset(items)
        graphs = self.graphs_for(items)
        if self.union is not None and frozenset(_own(i) for i in items) == self.items:
            return self.union.query(
                sparql, use_default_graph_as_union=True, substitutions=dict(substitutions or {})
            )
        default: list[ox.NamedNode | ox.BlankNode | ox.DefaultGraph] = list(graphs)
        return self.store.query(
            sparql, default_graph=default, named_graphs=graphs, substitutions=dict(substitutions or {})
        )


def _triples(store: ox.Store) -> set[ox.Triple]:
    return {ox.Triple(q.subject, q.predicate, q.object) for q in store}


def _consequences(store: ox.Store, rule_set: list[materialise.Rule]) -> set[ox.Triple]:
    """Every triple a rule constructs over the store (a materialised store, so chains are included)."""
    out: set[ox.Triple] = set()
    for rule in rule_set:
        result = store.query(rule.query, use_default_graph_as_union=True)
        assert isinstance(result, ox.QueryTriples)
        out.update(result)
    return out


def _owners(standins: StandIns) -> tuple[dict[Term, set[Item]], dict[frozenset[Term], set[Item]]]:
    """Which item or concept unit each node belongs to (an organisation, a concept, a census match) and which
    item states that two projects correspond."""
    node: dict[Term, set[Item]] = defaultdict(set)
    pairs: dict[frozenset[Term], set[Item]] = defaultdict(set)
    for concept in standins.concepts:
        node[ox.NamedNode(str(KGV[concept]))].add(concept_unit(concept))
    for item, quads in standins.quads.items():
        if item.layer == "er":
            node[ox.NamedNode(str(ORGANISATION[item.id]))].add(item)
        elif item.layer == "enrich":
            node[ox.NamedNode(str(KGV[item.id]))].add(item)
        else:
            matched: dict[Term, set[Term]] = defaultdict(set)
            for q in quads:
                node[q.subject].add(item)
                if q.predicate == _MATCHED:
                    matched[q.subject].add(q.object)
            for projects in matched.values():
                pairs[frozenset(projects)].add(item)
    return node, pairs


def build(gold_quads: list[ox.Quad], standins: StandIns, rules_dir: Path = paths.RULES_DIR) -> Layered:
    """The layered store; fails if an inferred triple has no single owning item, if the union differs from
    the materialised store of every item, or if a predicate but the two matches links the taxonomies (R10)."""
    rule_set = materialise.rules(rules_dir)
    store = ox.Store()
    store.extend(ox.Quad(q.subject, q.predicate, q.object, GOLD) for q in gold_quads)
    from_gold = _consequences(store, rule_set)
    every = store_for(gold_quads, standins, standins.quads)
    from_all = _consequences(every, rule_set)
    if lost := from_gold - from_all:
        msg = f"standing items in removes {len(lost)} inferred triples (a rule that is not monotone)"
        raise StandInError(msg)
    node, pairs = _owners(standins)
    for item, quads in [
        *standins.quads.items(),
        *((concept_unit(c), qs) for c, qs in standins.concepts.items()),
    ]:
        g = item_graph(item)
        store.extend(ox.Quad(q.subject, q.predicate, q.object, g) for q in quads)
    for t in sorted(from_all - from_gold, key=str):
        owners = (
            pairs.get(frozenset({t.subject, t.object}), set())
            if t.predicate == _CORRESPONDS
            else node.get(t.subject, set()) | node.get(t.object, set())
        )
        if len(owners) != 1:
            msg = f"the inferred triple {t} has {len(owners)} owning items, not one"
            raise StandInError(msg)
        store.add(ox.Quad(t.subject, t.predicate, t.object, inferred_graph(next(iter(owners)))))
    if _triples(store) != _triples(every):
        msg = "the layered store does not hold the triples of the materialised store of every item"
        raise StandInError(msg)
    refuse_other_taxonomy_links(store)
    return Layered(store, frozenset(standins.quads), every, dict(standins.reaches))


def taxonomy_predicates(store: ox.Store) -> frozenset[str]:
    """Every predicate that links a World Bank concept and a DAC concept, either way round, in any graph of
    the store. R10 of D-026 reads a template as crossing the taxonomies when it reads ``skos:closeMatch`` or
    ``skos:broadMatch``; that reading holds only if no other predicate links the two."""
    wb = " || ".join(f'STRSTARTS(STR(?w), "{p}")' for p in _WORLD_BANK_CONCEPTS)
    dac = " || ".join(f'STRSTARTS(STR(?d), "{p}")' for p in _DAC_CONCEPTS)
    query = (
        "SELECT DISTINCT ?p WHERE { { ?w ?p ?d } UNION { ?d ?p ?w }"
        f" FILTER(isIRI(?w) && isIRI(?d) && ({wb}) && ({dac})) }}"
    )
    rows = store.query(query, use_default_graph_as_union=True)
    assert isinstance(rows, ox.QuerySolutions)
    return frozenset(str(r["p"].value) for r in rows)


def refuse_other_taxonomy_links(store: ox.Store) -> None:
    """R10's test, run on every census: no predicate but the two matches links the taxonomies."""
    if other := sorted(taxonomy_predicates(store) - TAXONOMY_LINKS):
        msg = (
            f"a World Bank concept and a DAC concept are linked by {other}, not only by the two matches (R10)"
        )
        raise StandInError(msg)
