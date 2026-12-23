"""The ``kg_sparql`` arm's query validator (EVAL_DESIGN sections 1 and 5; RESEARCH_NOTES Q3 and M2).

Pure functions over the query text, the :class:`~kglab.eval.kg_schema.Schema` of the ontology files and the
:class:`Terms` of the graph as built. Each failed check is a :class:`Failure`: the check's name and a message
written for the model, which the one retry is shown. The checks, in order:

* ``format``: the model's reply is a JSON object with one non-empty ``sparql`` string (checked by the arm);
* ``syntax``: pyoxigraph parses the query (with the predeclared prefixes); rdflib, which reads its structure
  for the checks below, must parse it too, or it is refused as unreadable;
* ``form``: ``SELECT`` or ``ASK`` only (an update does not parse as a query), no ``SERVICE``, no ``FROM`` or
  ``FROM NAMED`` (the store's default graph is the union of every graph and ``FROM`` is not applied, so any
  ``FROM`` names a graph the query does not read; ``GRAPH <iri> { ... }`` reads one graph);
* ``terms``: every IRI the query names exists in the graph as built (which holds the ontology and the
  vocabularies in their own graphs), XSD datatypes excepted; a predicate is a property of the graph and an
  ``rdf:type`` object a class of it;
* ``domain-range``: where a triple pattern's subject or object has a stated ``rdf:type`` in the query, that
  type is compatible (a subclass or a superclass) with the property's ``rdfs:domain`` or ``rdfs:range``; for a
  path, the first step's domain and the last step's range (``^p`` swaps them; ``*``, ``+``, ``?``, ``|`` and
  ``!`` are not checked). Also a literal object of a property whose values are resources, or a resource
  object of one whose values are literals (from the ontology's declarations and the graph's own values);
* ``limit``: a ``SELECT`` without aggregates (no ``GROUP BY`` and no aggregate in the projection, at the top
  level) needs ``LIMIT n`` with ``n <= 1000``; any ``LIMIT`` is at most 1000 and at least 1 (``LIMIT 0`` is
  empty whatever the graph holds, which must never pass as an admissible empty result);
* ``timeout`` and ``execution``: it runs within 10 s without an evaluation error (see :mod:`kglab.eval.kg`);
* ``admissibility`` (RESEARCH_NOTES Q3), only for an empty result: the checks ``terms`` and ``domain-range``
  hold (every class and property exists, domains and ranges are consistent), and in every required pattern
  (not under ``OPTIONAL``, ``MINUS``, ``NOT EXISTS`` or one branch of ``UNION``) a string literal object is a
  value the graph holds for that property, and an IRI subject or object has a type in the graph compatible
  with the property's domain or range (judged by its most specific types). A variable that a required
  ``VALUES`` block binds to IRIs only counts as those IRIs, and a variable that a required ``FILTER`` holds
  equal to string literals (``?id = "P1"``, ``?id IN ("P1", "P2")``) counts as those literals: at least one of
  them must be a value of the property. An empty result that fails it is not "no answer" but a failed check.

A message names only the query's own terms (variables, IRIs, literals), never prompt or question text.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

import pyoxigraph as ox
from rdflib.paths import AlternativePath, InvPath, MulPath, Path, SequencePath
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.term import BNode, Literal, URIRef, Variable

from kglab.eval.kg_schema import RDF_TYPE, XSD, Schema, compact
from kglab.namespaces import PREFIXES

CHECKS = (
    "format",
    "syntax",
    "form",
    "terms",
    "domain-range",
    "limit",
    "timeout",
    "execution",
    "admissibility",
)
MAX_LIMIT = 1000
STRING_TYPES = frozenset({XSD + "string", PREFIXES["rdf"] + "langString"})
_MAX_LISTED = 8
_MESSAGE_CHARS = 300
_TOP = frozenset({"Slice", "Project", "Distinct", "Reduced", "OrderBy", "Extend", "Filter"})


@dataclass(frozen=True)
class Failure:
    check: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "message": self.message}


@dataclass(frozen=True)
class Terms:
    """What the graph as built holds: every IRI, every property, every class, and which properties only ever
    take literal or only resource values. Built once per run by :meth:`from_store`."""

    iris: frozenset[str]
    predicates: frozenset[str]
    classes: frozenset[str]
    literal_valued: frozenset[str] = frozenset()  # every value a literal
    resource_valued: frozenset[str] = frozenset()  # every value an IRI or a blank node

    @classmethod
    def from_store(cls, store: ox.Store, schema: Schema) -> Terms:
        """Every IRI of every quad, with the schema's declared classes and properties added (a property the
        ontology declares exists even where no record uses it)."""
        iris: set[str] = set()
        predicates: set[str] = set()
        classes: set[str] = set()
        literal: set[str] = set()
        resource: set[str] = set()
        for q in store.quads_for_pattern(None, None, None, None):
            p = q.predicate.value
            predicates.add(p)
            for t in (q.subject, q.object, q.graph_name):
                if isinstance(t, ox.NamedNode):
                    iris.add(t.value)
            (literal if isinstance(q.object, ox.Literal) else resource).add(p)
            if p == RDF_TYPE and isinstance(q.object, ox.NamedNode):
                classes.add(q.object.value)
        predicates |= set(schema.properties)
        classes |= set(schema.classes)
        iris |= predicates | classes
        return cls(
            iris=frozenset(iris),
            predicates=frozenset(predicates),
            classes=frozenset(classes),
            literal_valued=frozenset(literal - resource),
            resource_valued=frozenset(resource - literal),
        )


@dataclass(frozen=True)
class Pattern:
    """One triple pattern; ``required`` is False under OPTIONAL, MINUS, NOT EXISTS or a UNION branch."""

    s: Any
    p: Any
    o: Any
    required: bool


@dataclass(frozen=True)
class Analysis:
    form: str  # SELECT, ASK, CONSTRUCT or DESCRIBE
    iris: frozenset[str]
    patterns: tuple[Pattern, ...]
    service: bool
    dataset: bool  # FROM or FROM NAMED
    aggregate: bool  # GROUP BY or an aggregate at the top level
    limit: int | None
    bound: Mapping[Variable, frozenset[URIRef]] = field(default_factory=dict)  # required VALUES of IRIs only
    # a required FILTER's equalities: each variable to the literal sets it must be one of (all of them hold)
    equals: Mapping[Variable, tuple[frozenset[Literal], ...]] = field(default_factory=dict)


class Lookup(Protocol):
    """What admissibility asks of the graph."""

    def occurs(self, predicate: str, value: Literal) -> bool:
        """Whether some node has ``value`` for ``predicate``."""
        ...

    def types(self, iri: str) -> frozenset[str]:
        """The node's ``rdf:type`` values in the graph."""
        ...


def _short(text: str) -> str:
    first = " ".join(text.split())
    return first if len(first) <= _MESSAGE_CHARS else first[: _MESSAGE_CHARS - 1] + "…"


def _syntax_message(error: str) -> str:
    """pyoxigraph's message, shortened: its list of expected characters says nothing a model can use."""
    where, _, rest = error.partition(": expected ")
    if "Prefix not found" in rest:
        return f"{where}: a prefix that is not declared"
    return _short(error)


def parse_failure(text: str, prefixes: Mapping[str, str] = PREFIXES) -> Failure | None:
    """``syntax`` if pyoxigraph does not parse ``text`` as a query (an update never does), else None.

    The query is parsed on an empty store, so nothing is evaluated."""
    try:
        ox.Store().query(text, prefixes=dict(prefixes))
    except SyntaxError as exc:
        message = _syntax_message(str(exc))
        return Failure("syntax", f"the query does not parse (updates are not accepted): {message}")
    except (OSError, RuntimeError, ValueError) as exc:
        return Failure("syntax", f"the query cannot be prepared: {_short(str(exc))}")
    return None


def _steps(p: Any) -> Iterator[str]:
    if isinstance(p, URIRef):
        yield str(p)
    elif isinstance(p, Path):
        for name in ("args", "arg", "path"):
            inner = getattr(p, name, None)
            for q in inner if isinstance(inner, list | tuple) else (() if inner is None else (inner,)):
                yield from _steps(q)


def _iris(node: Any, found: set[str]) -> None:
    if isinstance(node, URIRef | Path):
        found.update(_steps(node))
    elif isinstance(node, CompValue):
        if node.name in ("Builtin_EXISTS", "Builtin_NOTEXISTS"):
            _iris(node.graph, found)
            return
        for value in node.values():
            _iris(value, found)
    elif isinstance(node, dict):
        for key, value in node.items():
            _iris(key, found)
            _iris(value, found)
    elif isinstance(node, list | tuple):
        for value in node:
            _iris(value, found)


def _patterns(node: Any, required: bool, out: list[Pattern], flags: dict[str, bool]) -> None:
    if isinstance(node, CompValue):
        name = node.name
        if name == "BGP":
            out.extend(Pattern(s, p, o, required) for s, p, o in node.triples)
            return
        if name == "Builtin_EXISTS":
            _patterns(node.graph, required, out, flags)
            return
        if name == "Builtin_NOTEXISTS":
            _patterns(node.graph, False, out, flags)
            return
        if name in ("LeftJoin", "Minus"):
            _patterns(node.p1, required, out, flags)
            _patterns(node.p2, False, out, flags)
            _patterns(node.get("expr"), required, out, flags)
            return
        if name == "Union":
            _patterns(node.p1, False, out, flags)
            _patterns(node.p2, False, out, flags)
            return
        if name == "ServiceGraphPattern":
            flags["service"] = True
        for value in node.values():
            _patterns(value, required, out, flags)
    elif isinstance(node, list | tuple):
        for value in node:
            _patterns(value, required, out, flags)


def _bindings(node: Any, required: bool, out: dict[Variable, set[URIRef]], mixed: set[Variable]) -> None:
    """The IRIs each variable is bound to by a ``VALUES`` block that is not optional (under ``OPTIONAL``,
    ``MINUS``, ``NOT EXISTS`` or a ``UNION`` branch); a variable bound to anything but an IRI is ``mixed``."""
    if isinstance(node, CompValue):
        name = node.name
        if name == "values":
            if required:
                for row in node.get("res") or ():
                    for var, value in row.items():
                        if isinstance(value, URIRef):
                            out.setdefault(var, set()).add(value)
                        else:
                            mixed.add(var)
            return
        if name in ("LeftJoin", "Minus"):
            _bindings(node.p1, required, out, mixed)
            _bindings(node.p2, False, out, mixed)
            return
        if name in ("Union", "Builtin_NOTEXISTS"):
            return
        for value in node.values():
            _bindings(value, required, out, mixed)
    elif isinstance(node, list | tuple):
        for value in node:
            _bindings(value, required, out, mixed)


def _equalities(expr: Any, out: dict[Variable, list[frozenset[Literal]]]) -> None:
    """``?v = "x"``, ``"x" = ?v`` and ``?v IN ("x", ...)`` of a filter expression, through ``&&`` only."""
    if not isinstance(expr, CompValue):
        return
    if expr.name == "ConditionalAndExpression":
        for part in [expr.expr, *(expr.other or [])]:
            _equalities(part, out)
    elif expr.name == "RelationalExpression":
        left, op, right = expr.expr, expr.op, expr.other
        if op == "=" and isinstance(right, Variable) and isinstance(left, Literal):
            left, right = right, left
        if op == "=" and isinstance(left, Variable) and isinstance(right, Literal):
            out.setdefault(left, []).append(frozenset({right}))
        elif (
            op == "IN" and isinstance(left, Variable) and right and all(isinstance(x, Literal) for x in right)
        ):
            out.setdefault(left, []).append(frozenset(right))


def _filters(node: Any, required: bool, out: dict[Variable, list[frozenset[Literal]]]) -> None:
    """The equalities of every ``FILTER`` that is not optional (see :func:`_bindings`)."""
    if isinstance(node, CompValue):
        name = node.name
        if name == "Filter":
            if required:
                _equalities(node.expr, out)
            _filters(node.p, required, out)
            return
        if name in ("LeftJoin", "Minus"):
            _filters(node.p1, required, out)
            _filters(node.p2, False, out)
            return
        if name in ("Union", "Builtin_NOTEXISTS", "Builtin_EXISTS"):
            return
        for value in node.values():
            _filters(value, required, out)
    elif isinstance(node, list | tuple):
        for value in node:
            _filters(value, required, out)


def _aggregate(root: CompValue) -> bool:
    node = root.get("p")
    while isinstance(node, CompValue):
        if node.name in ("AggregateJoin", "Group"):
            return True
        if node.name not in _TOP:
            return False
        node = node.get("p")
    return False


def _limit(root: CompValue) -> int | None:
    node = root.get("p")
    if isinstance(node, CompValue) and node.name == "Slice":
        length = node.get("length")
        return int(length) if length is not None else None
    return None


class UnreadableQueryError(ValueError):
    """The query parses for the store but not for the validator's reader (rdflib)."""


def analyse(text: str, prefixes: Mapping[str, str] = PREFIXES) -> Analysis:
    """The structure the checks read. Raises :class:`UnreadableQueryError` if rdflib cannot read it."""
    try:
        root = prepareQuery(text, initNs=dict(prefixes)).algebra
    except Exception as exc:
        raise UnreadableQueryError(_short(str(exc))) from None
    form = root.name.removesuffix("Query").upper()
    iris: set[str] = set()
    _iris(root, iris)
    patterns: list[Pattern] = []
    flags = {"service": False}
    _patterns(root, True, patterns, flags)
    bound: dict[Variable, set[URIRef]] = {}
    mixed: set[Variable] = set()
    _bindings(root, True, bound, mixed)
    equals: dict[Variable, list[frozenset[Literal]]] = {}
    _filters(root, True, equals)
    return Analysis(
        form=form,
        iris=frozenset(iris),
        patterns=tuple(patterns),
        service=flags["service"],
        dataset=bool(root.get("datasetClause")),
        aggregate=_aggregate(root),
        limit=_limit(root),
        bound={v: frozenset(iris) for v, iris in sorted(bound.items()) if v not in mixed},
        equals={v: tuple(sets) for v, sets in sorted(equals.items())},
    )


def show(term: Any) -> str:
    """A query term as the messages write it."""
    if isinstance(term, Path):
        return _show_path(term)
    if isinstance(term, Variable):
        return f"?{term}"
    if isinstance(term, URIRef):
        return compact(str(term))
    if isinstance(term, Literal):
        return term.n3()
    return "[]" if isinstance(term, BNode) else str(term)


def _show_path(term: Path) -> str:
    if isinstance(term, InvPath):
        return "^" + show(term.arg)
    if isinstance(term, SequencePath):
        return "/".join(show(a) for a in term.args)
    if isinstance(term, AlternativePath):
        return "(" + "|".join(show(a) for a in term.args) + ")"
    if isinstance(term, MulPath):
        return show(term.path) + str(term.mod)
    return " ".join(compact(s) for s in _steps(term))


def _listed(items: Iterable[str]) -> str:
    items = sorted(set(items))
    more = f" and {len(items) - _MAX_LISTED} more" if len(items) > _MAX_LISTED else ""
    return ", ".join(items[:_MAX_LISTED]) + more


def form_failures(a: Analysis) -> list[Failure]:
    out = []
    if a.form not in ("SELECT", "ASK"):
        out.append(Failure("form", f"a {a.form} query is not run: write a SELECT or an ASK query"))
    if a.service:
        out.append(Failure("form", "SERVICE is not allowed: the graph is queried offline"))
    if a.dataset:
        out.append(
            Failure(
                "form",
                "FROM and FROM NAMED are not allowed: the default graph is already the union of every"
                " graph; use GRAPH <iri> { ... } to read one graph",
            )
        )
    return out


def term_failures(a: Analysis, terms: Terms) -> list[Failure]:
    out = []
    unknown = {i for i in a.iris if i not in terms.iris and not i.startswith(XSD)}
    if unknown:
        out.append(Failure("terms", "not in the graph: " + _listed(compact(i) for i in unknown)))
    not_properties = {
        s for p in a.patterns for s in _steps(p.p) if s not in unknown and s not in terms.predicates
    }
    if not_properties:
        out.append(
            Failure("terms", "used as a property but not one: " + _listed(map(compact, not_properties)))
        )
    not_classes = {
        str(p.o)
        for p in a.patterns
        if isinstance(p.p, URIRef)
        and str(p.p) == RDF_TYPE
        and isinstance(p.o, URIRef)
        and str(p.o) not in unknown
        and str(p.o) not in terms.classes
    }
    if not_classes:
        out.append(Failure("terms", "used as a class but not one: " + _listed(map(compact, not_classes))))
    return out


def _ends(p: Any) -> tuple[tuple[str, str] | None, tuple[str, str] | None]:
    """(property, "domain" or "range") constraining the subject, and the object, of a predicate or path."""
    if isinstance(p, URIRef):
        return (str(p), "domain"), (str(p), "range")
    if isinstance(p, InvPath) and isinstance(p.arg, URIRef):
        return (str(p.arg), "range"), (str(p.arg), "domain")
    if isinstance(p, SequencePath) and p.args:
        return _ends(p.args[0])[0], _ends(p.args[-1])[1]
    return None, None


def stated_types(a: Analysis) -> dict[Any, frozenset[str]]:
    """Each subject's ``rdf:type`` classes as the query states them."""
    found: dict[Any, set[str]] = {}
    for p in a.patterns:
        if isinstance(p.p, URIRef) and str(p.p) == RDF_TYPE and isinstance(p.o, URIRef):
            found.setdefault(p.s, set()).add(str(p.o))
    return {k: frozenset(v) for k, v in found.items()}


def _expected(schema: Schema, end: tuple[str, str] | None) -> str | None:
    if end is None or end[0] not in schema.properties:
        return None
    prop = schema.properties[end[0]]
    return prop.domain if end[1] == "domain" else prop.range


def _literal_valued(schema: Schema, terms: Terms, prop: str) -> bool | None:
    """True if the property's values are literals, False if resources, None if mixed or unknown."""
    declared = schema.properties.get(prop)
    if declared is not None and declared.kind in ("object", "datatype"):
        return declared.kind == "datatype"
    if prop in terms.literal_valued:
        return True
    if prop in terms.resource_valued:
        return False
    return None


def domain_range_failures(a: Analysis, schema: Schema, terms: Terms) -> list[Failure]:
    out: list[str] = []
    types = stated_types(a)
    for p in a.patterns:
        first, last = _ends(p.p)
        dom = _expected(schema, first)
        if p.s in types and dom is not None and not schema.compatible(types[p.s], dom):
            stated = ", ".join(sorted(compact(t) for t in types[p.s]))
            out.append(f"{show(p.s)} is stated to be a {stated}, but {show(p.p)} applies to {compact(dom)}")
        rng = _expected(schema, last)
        if p.o in types and rng is not None:
            stated = ", ".join(sorted(compact(t) for t in types[p.o]))
            if rng.startswith(XSD):
                out.append(
                    f"the values of {show(p.p)} are literals, but {show(p.o)} is stated to be a {stated}"
                )
            elif not schema.compatible(types[p.o], rng):
                out.append(f"{show(p.o)} is stated to be a {stated}, but {show(p.p)} leads to {compact(rng)}")
        if last is not None and last[1] == "range":
            kind = _literal_valued(schema, terms, last[0])
            if kind is False and isinstance(p.o, Literal):
                out.append(
                    f"{show(p.p)} leads to resources, never to a literal such as {show(p.o)};"
                    " match a label (skos:prefLabel, skos:notation, dcterms:identifier) instead"
                )
            elif kind is True and isinstance(p.o, URIRef):
                out.append(f"{show(p.p)} takes literal values, never a resource such as {show(p.o)}")
    return [Failure("domain-range", m) for m in dict.fromkeys(out)]


def limit_failures(a: Analysis) -> list[Failure]:
    if a.form != "SELECT":
        return []
    if a.limit is not None and a.limit > MAX_LIMIT:
        return [Failure("limit", f"LIMIT {a.limit} is over {MAX_LIMIT}")]
    if a.limit is not None and a.limit < 1:
        return [
            Failure("limit", f"LIMIT {a.limit} returns no row whatever the graph holds; use LIMIT 1 or more")
        ]
    if a.limit is None and not a.aggregate:
        return [
            Failure("limit", f"a SELECT without aggregates must end with LIMIT n, with n at most {MAX_LIMIT}")
        ]
    return []


def static_failures(a: Analysis, schema: Schema, terms: Terms) -> list[Failure]:
    """Every check that needs no execution: form, terms, domain and range, LIMIT. Terms are checked only
    when the form is allowed, and domain and range only when every term exists."""
    form = form_failures(a)
    if form:
        return form
    found = term_failures(a, terms)
    if not found:
        found = domain_range_failures(a, schema, terms)
    return found + limit_failures(a)


def _string_literal(term: Any) -> bool:
    return isinstance(term, Literal) and (term.datatype is None or str(term.datatype) in STRING_TYPES)


def admissibility_failures(a: Analysis, schema: Schema, terms: Terms, lookup: Lookup) -> list[Failure]:
    """Why an empty result is not "no answer" (RESEARCH_NOTES Q3), or nothing if it is."""
    out = [f.message for f in term_failures(a, terms) + domain_range_failures(a, schema, terms)]
    for p in a.patterns:
        if not p.required or not isinstance(p.p, URIRef):
            continue
        prop = str(p.p)
        if _string_literal(p.o) and not lookup.occurs(prop, p.o):
            out.append(
                f"no node has {show(p.o)} as its {compact(prop)}; check the constant's spelling and form"
            )
        if isinstance(p.o, Variable):
            for allowed in a.equals.get(p.o, ()):
                strings = sorted(lit for lit in allowed if _string_literal(lit))
                if (
                    strings
                    and len(strings) == len(allowed)
                    and not any(lookup.occurs(prop, s) for s in strings)
                ):
                    shown = ", ".join(show(s) for s in strings)
                    out.append(
                        f"no node has {shown} as its {compact(prop)} (the FILTER on {show(p.o)}); check the"
                        " constant's spelling and form"
                    )
        declared = schema.properties.get(prop)
        if declared is None:
            continue
        for term, expected, word in ((p.s, declared.domain, "applies to"), (p.o, declared.range, "leads to")):
            if expected is None or expected.startswith(XSD):
                continue
            nodes = sorted(a.bound.get(term, ())) if isinstance(term, Variable) else [term]
            for node in nodes:
                if not isinstance(node, URIRef):
                    continue
                found = lookup.types(str(node))
                if found and not schema.compatible(found, expected):
                    kinds = ", ".join(sorted(compact(t) for t in schema.most_specific(found)))
                    via = f" (the value of {show(term)})" if node is not term else ""
                    out.append(
                        f"{show(node)}{via} is a {kinds}, but {compact(prop)} {word} {compact(expected)}"
                    )
    return [
        Failure("admissibility", "the query returned no rows, which cannot be read as no answer: " + m)
        for m in dict.fromkeys(out)
    ]
