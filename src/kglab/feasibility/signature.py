"""A template's signature (D-022 F1, with D-024's Q1): what makes two templates one family.

Computed from rdflib's SPARQL algebra by this module's own extraction, never from rdflib's text, so a library
upgrade cannot change it silently. It holds:

* each predicate and property path, as full IRIs: a sequence path is expanded into its triples, an inverse
  step keeps its ``^``, alternatives are sorted, ``*``, ``+`` and ``?`` are kept, a variable predicate is
  ``?``;
* two classes (D-024, Q1), the only shortcuts that one rule builds from ``kgl:shortcutProperty``:
  ``class:role`` stands for the five role shortcuts and for the participation body they are built from
  (``hasParticipation``, ``participationRole`` with a role constant, ``orgMention``, ``resolvedTo``);
  ``class:date`` for the six date shortcuts and the milestone body (``hasMilestone``, ``milestoneType`` with a
  type constant, ``milestoneDate``). A body that is not complete keeps its predicates, with its constant
  written ``const:role`` or ``const:milestone``. Sector, theme, ``correspondsTo``, ``hasClassification`` and
  ``classifiedAs`` stay apart;
* the context of each: ``not`` inside NOT EXISTS, ``minus`` inside MINUS, ``opt`` inside OPTIONAL, ``exists``
  inside EXISTS;
* the constant IRIs in object position (a scheme, a code), with the same context;
* the aggregates, as a sorted tuple of operator and DISTINCT, with the depth of the subquery they are in (the
  SAMPLE rdflib adds for each grouped slot is left out);
* a superlative, ``max`` or ``min``: ORDER BY with LIMIT 1 and a MAX or MIN are one shape; ORDER BY with a
  longer LIMIT is ``top:max`` or ``top:min``, and with an OFFSET ``rank:max`` or ``rank:min``. Inside a
  subquery it carries the subquery's depth (``1:max``): it is then a step, not the answer's own ordering;
* the slot types and the answer type, and the category with its part, side or kind of absence.

The slot-only grouping every gold query needs (pyoxigraph substitutes projected variables only) is not in it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from rdflib.paths import AlternativePath, InvPath, MulPath, NegatedPath, SequencePath
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.term import BNode, Literal, URIRef, Variable

from kglab.namespaces import KGL, KGV, PREFIXES

ROLE = "class:role"
DATE = "class:date"
# The mappings of ontology/vocab/schemes.ttl (kgl:shortcutProperty). A test holds these equal to it, and a
# change to either changes family digests, so it is a decision, never an edit.
ROLE_SHORTCUTS = frozenset(
    str(KGL[n])
    for n in ("financedBy", "coFinancedBy", "hasBorrower", "implementedBy", "accountableOrganisation")
)
DATE_SHORTCUTS = frozenset(
    str(KGL[n])
    for n in (
        "approvalDate",
        "plannedStartDate",
        "actualStartDate",
        "plannedEndDate",
        "actualEndDate",
        "closingDate",
    )
)
ROLES = frozenset(
    str(KGV[f"role-{n}"]) for n in ("lender", "cofinancier", "borrower", "implementing", "accountable")
)
MILESTONES = frozenset(
    str(KGV[f"milestone-{n}"])
    for n in ("approval", "start-planned", "start-actual", "end-planned", "end-actual", "closing")
)
CLASSES: Mapping[str, str] = {**dict.fromkeys(ROLE_SHORTCUTS, ROLE), **dict.fromkeys(DATE_SHORTCUTS, DATE)}
CONSTANTS: Mapping[str, str] = {
    **dict.fromkeys(ROLES, "const:role"),
    **dict.fromkeys(MILESTONES, "const:milestone"),
}

Triple = tuple[Any, Any, Any]
# A rule body: ?x first ?n . ?n qualifier <one of constants> . ?n tail[0] ?m . ?m tail[1] ?y ...
Rule = tuple[URIRef, URIRef, frozenset[str], tuple[URIRef, ...]]
PARTICIPATION: Rule = (KGL.hasParticipation, KGL.participationRole, ROLES, (KGL.orgMention, KGL.resolvedTo))
MILESTONE: Rule = (KGL.hasMilestone, KGL.milestoneType, MILESTONES, (KGL.milestoneDate,))


class SignatureError(ValueError):
    """A gold query the signature cannot read (it does not parse, or it has no pattern)."""


@dataclass
class _Found:
    predicates: list[str] = field(default_factory=list)
    constants: list[str] = field(default_factory=list)
    aggregates: list[str] = field(default_factory=list)
    superlative: list[str] = field(default_factory=list)


def _path(p: Any) -> list[str]:  # noqa: PLR0911 - one return per path kind
    """A predicate or path as a list of steps (a sequence inside another path expands into several)."""
    if isinstance(p, Variable):
        return ["?"]
    if isinstance(p, URIRef):
        return [CLASSES.get(str(p), f"<{p}>")]
    if isinstance(p, SequencePath):
        return [step for arg in p.args for step in _path(arg)]
    if isinstance(p, AlternativePath):
        return ["(" + "|".join(sorted({"/".join(_path(a)) for a in p.args})) + ")"]
    if isinstance(p, InvPath):
        return ["^" + "/".join(_path(p.arg))]
    if isinstance(p, MulPath):
        return ["(" + "/".join(_path(p.path)) + ")" + str(p.mod)]
    if isinstance(p, NegatedPath):
        return ["!(" + "|".join(sorted({"/".join(_path(a)) for a in p.args})) + ")"]
    msg = f"unknown predicate or property path {p!r}"  # pragma: no cover - SPARQL's grammar allows no other
    raise SignatureError(msg)  # pragma: no cover


def _expand(s: Any, p: Any, o: Any) -> list[Triple]:
    """A triple with its sequence path expanded into a chain of triples through fresh nodes."""
    if not isinstance(p, SequencePath):
        return [(s, p, o)]
    nodes = [s, *(BNode() for _ in p.args[1:]), o]
    return [t for i, arg in enumerate(p.args) for t in _expand(nodes[i], arg, nodes[i + 1])]


def _take(rest: list[Triple], subject: Any, predicate: URIRef, objects: frozenset[str] | None) -> Any:
    """Remove the first triple of ``rest`` with this subject and predicate (and an object in ``objects``) and
    return its object, or None if there is none."""
    for t in rest:
        if t[0] == subject and t[1] == predicate and (objects is None or str(t[2]) in objects):
            rest.remove(t)
            return t[2]
    return None


def _bodies(rest: list[Triple], rule: Rule) -> int:
    """Remove each complete body of ``rule`` from ``rest`` and return how many there were.

    A partial body stays."""
    first, qualifier, constants, tail = rule
    count = 0
    for head in [t for t in rest if t[1] == first]:
        trial = [t for t in rest if t is not head]
        if _take(trial, head[2], qualifier, constants) is None:
            continue
        node = head[2]
        for predicate in tail:
            node = _take(trial, node, predicate, None)
            if node is None:
                break
        else:
            rest[:] = trial
            count += 1
    return count


def _bgp(triples: Iterable[Triple], ctx: str, found: _Found) -> None:
    rest = [t for s, p, o in triples for t in _expand(s, p, o)]
    for cls, rule in ((ROLE, PARTICIPATION), (DATE, MILESTONE)):
        found.predicates.extend([f"{ctx}{cls}"] * _bodies(rest, rule))
    for _s, p, o in rest:
        found.predicates.extend(f"{ctx}{step}" for step in _path(p))
        if isinstance(o, URIRef):
            found.constants.append(f"{ctx}{CONSTANTS.get(str(o), f'<{o}>')}")


def _walk(node: Any, ctx: str, depth: int, found: _Found) -> None:  # noqa: PLR0911, PLR0912 - one case per algebra node
    if isinstance(node, CompValue):
        name = node.name
        if name == "BGP":
            _bgp(node.triples, ctx, found)
            return
        if name == "Aggregate_Sample":  # rdflib's own, for each grouped (slot) variable in the projection
            return
        if name in ("Aggregate_Max", "Aggregate_Min"):
            found.superlative.append(_at(depth, "max" if name == "Aggregate_Max" else "min"))
            _walk(node.get("vars"), ctx, depth, found)
            return
        if name.startswith("Aggregate_"):
            found.aggregates.append(
                f"{depth}:{name.removeprefix('Aggregate_')}{':distinct' if node.get('distinct') else ''}"
            )
            _walk(node.get("vars"), ctx, depth, found)
            return
        if name == "ToMultiSet":  # a subquery
            _walk(node.p, ctx, depth + 1, found)
            return
        if name == "Builtin_NOTEXISTS":
            _walk(node.graph, ctx + "not:", depth, found)
            return
        if name == "Builtin_EXISTS":
            _walk(node.graph, ctx + "exists:", depth, found)
            return
        if name == "Minus":
            _walk(node.p1, ctx, depth, found)
            _walk(node.p2, ctx + "minus:", depth, found)
            return
        if name == "LeftJoin":
            _walk(node.p1, ctx, depth, found)
            _walk(node.p2, ctx + "opt:", depth, found)
            _walk(node.get("expr"), ctx + "opt:", depth, found)
            return
        if name == "Slice" and node.get("length") is not None:
            order = _order(node.p)
            if order:
                found.superlative.append(
                    _at(depth, _ranked(order, node.get("start") or 0, node.get("length")))
                )
        for key, value in node.items():
            if key == "_vars":
                continue
            _walk(value, ctx, depth, found)
    elif isinstance(node, list | tuple | set):
        for value in node:
            _walk(value, ctx, depth, found)


def _at(depth: int, superlative: str) -> str:
    return superlative if depth == 0 else f"{depth}:{superlative}"


def _ranked(order: str, start: int, length: int) -> str:
    """ORDER BY under a LIMIT: the top one is the superlative; a longer list or an offset is its own shape."""
    if start:
        return f"rank:{order}"
    return order if length == 1 else f"top:{order}"


def _order(node: Any) -> str:
    """The first ORDER BY under a LIMIT, if any, as the direction it orders in: ``max`` or ``min``."""
    while isinstance(node, CompValue):
        if node.name == "OrderBy":
            first = node.expr[0]
            return "max" if getattr(first, "order", None) == "DESC" else "min"
        node = node.get("p")
    return ""


@dataclass(frozen=True)
class Signature:
    text: str  # canonical JSON

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def signature(
    gold: str,
    *,
    category: str,
    slot_types: Iterable[str],
    answer: str,
    qualifier: str = "",
) -> Signature:
    """The signature of a gold query. ``qualifier`` is (d)'s part and side or (f)'s kind of absence."""
    try:
        query = prepareQuery(gold, initNs=PREFIXES)
    except Exception as exc:  # rdflib raises pyparsing's and its own errors
        msg = f"the gold query does not parse: {exc}"
        raise SignatureError(msg) from exc
    found = _Found()
    _walk(query.algebra, "", 0, found)
    if not found.predicates:
        msg = "the gold query has no triple pattern"
        raise SignatureError(msg)
    body = {
        "category": category,
        "qualifier": qualifier,
        "predicates": sorted(found.predicates),  # a multiset: two role shortcuts are not one
        "constants": sorted(found.constants),
        "aggregates": sorted(found.aggregates),
        "superlative": sorted(set(found.superlative)),
        "slots": sorted(slot_types),
        "answer": answer,
    }
    return Signature(json.dumps(body, sort_keys=True, separators=(",", ":")))


def document_signature(*, doc_type: str, kind: str, slot_types: Iterable[str]) -> Signature:
    """An (e) template's signature: its category, document type, frame kind and slot types (D-024, Q6); it
    has no gold query."""
    body = {"category": "e", "document_type": doc_type, "kind": kind, "slots": sorted(slot_types)}
    return Signature(json.dumps(body, sort_keys=True, separators=(",", ":")))


def literal_free(gold: str) -> bool:
    """True if the gold query names no literal in a triple pattern (a slot must never be written in)."""
    query = prepareQuery(gold, initNs=PREFIXES)
    hits: list[Any] = []

    def look(node: Any) -> None:
        if isinstance(node, CompValue):
            if node.name == "BGP":
                hits.extend(o for _s, _p, o in node.triples if isinstance(o, Literal))
            for value in node.values():
                look(value)
        elif isinstance(node, list | tuple):
            for value in node:
                look(value)

    look(query.algebra)
    return not hits
