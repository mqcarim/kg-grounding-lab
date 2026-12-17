"""Tags and required items, derived from what an instance's Python twin read (D-022 F1; D-024 Q3 to Q5;
FEASIBILITY.md section 6).

:func:`derive` reads a :class:`~kglab.feasibility.links.Links` log, lookup by lookup:

* ``exact`` or ``part-of``: ``registry-exact``, no item (no owner verdict);
* ``resolver`` to a merge group: ``er-verified``, the group (pack A), a registry organisation's too (Q4);
* ``resolver`` to an unmerged organisation: ``er-verified``; no item in a set or count answer (Q3), its
  anchor (pack B) in a single answer (reading R1);
* ``mentions-of`` a registry organisation: ``registry-exact`` (its resolver links add their group);
* ``mentions-of`` any other organisation: ``er-verified``, the anchor (pack B; Q3, Q5), which covers that
  organisation's own links;
* ``decision``: ``enrich-verified``, the concept; ``match``: ``census-verified``, the pair;
* ``unresolved``, or no lookup at all: ``none``.

Reading R1 is the tool's, awaiting confirmation: Q3 makes a single unmerged answer the printed name (``none``)
and says a query through ``resolvedTo`` is never ``none``; a single answer read through ``resolvedTo`` that
lands on an unmerged organisation claims its identity, and only pack B verifies a single-record cluster.

Two guards catch a twin that reads less than its gold query. :func:`static_guard`: the link predicates in the
query imply tags the derived set must hold. The per-instance guard (:mod:`kglab.feasibility.instances`) runs
the query again on :func:`kglab.feasibility.standins.store_for` of the required items alone.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

from rdflib.namespace import ORG, SKOS
from rdflib.paths import Path
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.term import URIRef

from kglab.feasibility.links import Lookup
from kglab.feasibility.signature import ROLE_SHORTCUTS
from kglab.feasibility.standins import Item
from kglab.namespaces import KGL, PREFIXES

Tag = Literal["none", "registry-exact", "er-verified", "enrich-verified", "census-verified"]

_ORG_LINKS = frozenset({str(KGL.resolvedTo), *ROLE_SHORTCUTS})
# Each entry: predicates the query names, and the tags of which the derived set must hold at least one.
LINK_PREDICATES: tuple[tuple[frozenset[str], frozenset[Tag]], ...] = (
    (_ORG_LINKS, frozenset({"registry-exact", "er-verified"})),
    (frozenset({str(ORG.subOrganizationOf)}), frozenset({"registry-exact"})),
    (frozenset({str(SKOS.closeMatch), str(SKOS.broadMatch)}), frozenset({"enrich-verified"})),
    (frozenset({str(KGL.correspondsTo), str(KGL.matchedProject)}), frozenset({"census-verified"})),
)


class TagError(ValueError):
    """A twin that read less than its gold query."""


@dataclass(frozen=True)
class Requirement:
    tags: frozenset[Tag]
    items: frozenset[Item]

    @property
    def sorted_tags(self) -> list[str]:
        return sorted(self.tags)

    @property
    def sorted_items(self) -> list[str]:
        return [f"{i.layer}:{i.id}" for i in sorted(self.items)]


def derive(
    log: Iterable[Lookup], *, merge_groups: frozenset[str], registry_ids: frozenset[str]
) -> Requirement:
    """The tags and required items of one instance's log. A resolver link to an organisation outside the
    merge groups needs that organisation's anchor (pack B), whatever the answer type (D-026, G-org)."""
    log = list(log)
    tags: set[Tag] = set()
    items: set[Item] = set()
    anchors = {x.key for x in log if x.kind == "mentions-of" and x.key not in registry_ids}
    for x in log:
        if x.kind in ("exact", "part-of"):
            tags.add("registry-exact")
        elif x.kind == "mentions-of":
            if x.key in registry_ids:
                tags.add("registry-exact")
            else:
                tags.add("er-verified")
                items.add(Item("anchor", x.key))
        elif x.kind == "resolver":
            tags.add("er-verified")
            if x.key in anchors:
                continue  # pack B verifies the anchor's whole mention set
            items.add(Item("er", x.key) if x.key in merge_groups else Item("anchor", x.key))
        elif x.kind == "decision":
            tags.add("enrich-verified")
            items.add(Item("enrich", x.key))
        elif x.kind == "match":
            tags.add("census-verified")
            items.add(Item("census", x.key))
    return Requirement(frozenset(tags or {"none"}), frozenset(items))


def _steps(p: Any) -> Iterable[str]:
    """Every IRI in a predicate or property path."""
    if isinstance(p, URIRef):
        yield str(p)
    elif isinstance(p, Path):
        for name in ("args", "arg", "path"):
            inner = getattr(p, name, None)
            for q in inner if isinstance(inner, list | tuple) else (() if inner is None else (inner,)):
                yield from _steps(q)


def predicates(gold: str) -> frozenset[str]:
    """Every IRI the query uses as a predicate, inside paths, EXISTS and subqueries too."""
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, CompValue):
            if node.name == "BGP":
                for _s, p, _o in node.triples:
                    found.update(_steps(p))
            if node.name in ("Builtin_EXISTS", "Builtin_NOTEXISTS"):
                walk(node.graph)  # rdflib keeps the translated group as an attribute, the parsed one as a key
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list | tuple):
            for value in node:
                walk(value)

    walk(prepareQuery(gold, initNs=PREFIXES).algebra)
    return frozenset(found)


def iris(gold: str) -> frozenset[str]:
    """Every IRI the query names, by any prefix it or the lab declares: in triples and paths, VALUES, filters,
    EXISTS and subqueries."""
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, URIRef | Path):
            found.update(_steps(node))
        elif isinstance(node, CompValue):
            if node.name in ("Builtin_EXISTS", "Builtin_NOTEXISTS"):
                walk(node.graph)
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list | tuple):
            for value in node:
                walk(value)

    walk(prepareQuery(gold, initNs=PREFIXES).algebra)
    return frozenset(found)


def negated_predicates(gold: str) -> frozenset[str]:
    """Every IRI the query uses as a predicate inside NOT EXISTS, MINUS or OPTIONAL: where its absence, not
    its presence, can decide the answer."""
    found: set[str] = set()

    def walk(node: Any, negated: bool) -> None:
        if isinstance(node, CompValue):
            if node.name == "BGP" and negated:
                for _s, p, _o in node.triples:
                    found.update(_steps(p))
            if node.name == "Builtin_NOTEXISTS":
                walk(node.graph, True)
                return
            if node.name == "Builtin_EXISTS":
                walk(node.graph, negated)
                return
            if node.name in ("Minus", "LeftJoin"):
                walk(node.p1, negated)
                walk(node.p2, True)
                if node.name == "LeftJoin":
                    walk(node.get("expr"), negated)
                return
            for value in node.values():
                walk(value, negated)
        elif isinstance(node, list | tuple):
            for value in node:
                walk(value, negated)

    walk(prepareQuery(gold, initNs=PREFIXES).algebra, False)
    return frozenset(found)


NEGATIONS = frozenset({"Builtin_NOTEXISTS", "Minus", "LeftJoin"})  # NOT EXISTS, MINUS, OPTIONAL


def negates(gold: str) -> bool:
    """Whether the query holds NOT EXISTS, MINUS or OPTIONAL: an answer that a stand-in outside the instance's
    own items could change (D-026, reviewer G7)."""

    def walk(node: Any) -> bool:
        if isinstance(node, CompValue):
            return node.name in NEGATIONS or any(walk(v) for v in node.values())
        if isinstance(node, list | tuple):
            return any(walk(v) for v in node)
        return False

    return walk(prepareQuery(gold, initNs=PREFIXES).algebra)


def minimum(gold: str) -> list[frozenset[Tag]]:
    """The tag alternatives the query's link predicates imply: the derived tags must meet each."""
    named = predicates(gold)
    return [need for preds, need in LINK_PREDICATES if named & preds]


def static_guard(gold: str, requirement: Requirement) -> None:
    """Fail if the twin's tags miss a layer that the gold query's predicates read."""
    for need in minimum(gold):
        if not requirement.tags & need:
            msg = f"the gold query reads a link layer ({' or '.join(sorted(need))}) its twin never looked up"
            raise TagError(msg)
