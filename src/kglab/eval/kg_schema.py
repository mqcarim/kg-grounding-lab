"""The schema the ``kg_sparql`` arm shows the model and checks its queries against.

:func:`load` reads ``ontology/kgl.ttl`` and the SKOS vocabularies (``ontology/vocab/*.ttl``) into a
:class:`Schema`: the classes with their superclasses, the properties with their kind, domain and range (and,
for the shortcut layer of ONTOLOGY R2, the role or milestone type each shortcut is filled from), and the
concept schemes with their concepts. :func:`schema_text` writes it as the compact text of the prompt. Both are
deterministic: every list is sorted, so the same files give the same bytes, and the text's SHA-256 goes into
the arm's config.

An IRI is written with one of the predeclared prefixes (:data:`kglab.namespaces.PREFIXES`, the prefixes a
query may use without declaring them) when its local part is a plain name, and in full (``<...>``) otherwise,
so every term the text shows can be pasted into a query as it is.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import pyoxigraph as ox

from kglab import paths
from kglab.namespaces import KGL, PREFIXES

RDF_TYPE = PREFIXES["rdf"] + "type"
XSD = PREFIXES["xsd"]
_PLAIN_LOCAL = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_DECISION_REF = re.compile(r"\s*\(D-\d{3}\)")  # "(D-017)": a pointer into the decision log, not schema
_SCHEMA_QUERIES = {
    "classes": """SELECT ?c ?super WHERE {
        ?c a owl:Class . FILTER(isIRI(?c))
        OPTIONAL { ?c rdfs:subClassOf ?super . FILTER(isIRI(?super)) }
    }""",
    "properties": """SELECT ?p ?kind ?domain ?range WHERE {
        VALUES ?kind { owl:ObjectProperty owl:DatatypeProperty owl:AnnotationProperty }
        ?p a ?kind .
        OPTIONAL { ?p rdfs:domain ?domain . FILTER(isIRI(?domain)) }
        OPTIONAL { ?p rdfs:range ?range . FILTER(isIRI(?range)) }
    }""",
    "shortcuts": "SELECT ?p ?from WHERE { ?from kgl:shortcutProperty ?p }",
    "comments": """SELECT ?p ?comment WHERE {
        VALUES ?kind { owl:ObjectProperty owl:DatatypeProperty owl:AnnotationProperty }
        ?p a ?kind ; rdfs:comment ?comment . FILTER(lang(?comment) = "en" || lang(?comment) = "")
    }""",
    "schemes": """SELECT ?s ?label WHERE {
        ?s a skos:ConceptScheme . OPTIONAL { ?s skos:prefLabel ?label }
    }""",
    "concepts": """SELECT ?s ?c ?label WHERE {
        ?c skos:inScheme ?s . OPTIONAL { ?c skos:prefLabel ?label }
    }""",
}
KINDS = {
    PREFIXES["owl"] + "ObjectProperty": "object",
    PREFIXES["owl"] + "DatatypeProperty": "datatype",
    PREFIXES["owl"] + "AnnotationProperty": "annotation",
}


def compact(iri: str, prefixes: Mapping[str, str] = PREFIXES) -> str:
    """``kgl:Project`` for an IRI under a predeclared prefix with a plain local name, else ``<iri>``."""
    best = ""
    for name, ns in prefixes.items():
        if iri.startswith(ns) and len(ns) > len(prefixes.get(best, "")):
            local = iri[len(ns) :]
            if _PLAIN_LOCAL.fullmatch(local):
                best = name
    return f"{best}:{iri[len(prefixes[best]) :]}" if best else f"<{iri}>"


@dataclass(frozen=True)
class Property:
    iri: str
    kind: str  # object, datatype or annotation
    domain: str | None
    range: str | None
    shortcut_from: tuple[str, ...] = ()  # the roles or milestone types it is filled from (ONTOLOGY R2)
    comment: str = ""  # its rdfs:comment, without references to the lab's decision log


@dataclass(frozen=True)
class Scheme:
    iri: str
    label: str
    concepts: tuple[tuple[str, str], ...]  # (iri, prefLabel), sorted by IRI


@dataclass(frozen=True)
class Schema:
    classes: Mapping[str, tuple[str, ...]]  # class -> its direct superclasses, sorted
    properties: Mapping[str, Property]
    schemes: tuple[Scheme, ...]
    files: tuple[str, ...] = field(default=())  # the file names read, in order

    @cached_property
    def _closure(self) -> dict[str, frozenset[str]]:
        out: dict[str, frozenset[str]] = {}

        def up(c: str, seen: frozenset[str]) -> frozenset[str]:
            if c in out:
                return out[c]
            found = {c}
            for s in self.classes.get(c, ()):
                if s not in seen:
                    found |= up(s, seen | {c})
            out[c] = frozenset(found)
            return out[c]

        for c in self.classes:
            up(c, frozenset())
        return out

    def supers(self, cls: str) -> frozenset[str]:
        """``cls`` and every class it is a subclass of (reflexive, transitive)."""
        return self._closure.get(cls, frozenset({cls}))

    def most_specific(self, types: Iterable[str]) -> frozenset[str]:
        """``types`` without any that is a superclass of another of them: a node typed ``prov:Entity`` and
        ``kgl:Document`` is a ``kgl:Document``."""
        given = frozenset(types)
        return frozenset(t for t in given if not any(o != t and t in self.supers(o) for o in given))

    def compatible(self, types: Iterable[str], expected: str) -> bool:
        """Whether a node of ``types`` can be an instance of ``expected``: one of its most specific types is a
        subclass of the other or a superclass of it (a node stated to be a ``skos:Concept`` only may be a
        ``kgl:Sector``; a ``kgl:Country`` is never a ``kgl:Project``). Only the most specific types count, so
        a broad type that a node also carries (``prov:Entity``, a superclass of both ``kgl:Document`` and
        ``kgl:Project``) does not make a document fit a property of projects."""
        return any(
            expected in self.supers(t) or t in self.supers(expected) for t in self.most_specific(types)
        )


def _value(term: object) -> str | None:
    return term.value if isinstance(term, ox.NamedNode | ox.Literal) else None


def load(files: Sequence[Path] | None = None) -> Schema:
    """The schema of the ontology and the vocabularies (by default ``kgl.ttl`` then ``vocab/*.ttl``)."""
    files = list(files) if files is not None else [paths.ONTOLOGY_FILE, *paths.vocab_files()]
    store = ox.Store()
    for f in files:
        store.load(path=str(f), format=ox.RdfFormat.TURTLE)

    def rows(name: str) -> list[ox.QuerySolution]:
        result = store.query(_SCHEMA_QUERIES[name], prefixes=PREFIXES)
        assert isinstance(result, ox.QuerySolutions)
        return list(result)

    supers: dict[str, set[str]] = {}
    for r in rows("classes"):
        c = _value(r["c"])
        assert c is not None
        supers.setdefault(c, set())
        if (s := _value(r["super"])) is not None:
            supers[c].add(s)
    shortcuts: dict[str, set[str]] = {}
    for r in rows("shortcuts"):
        p, source = _value(r["p"]), _value(r["from"])
        if p is not None and source is not None:
            shortcuts.setdefault(p, set()).add(source)
    comments: dict[str, str] = {}
    for r in rows("comments"):
        p, text = _value(r["p"]), _value(r["comment"])
        if p is not None and text is not None:
            text = _DECISION_REF.sub("", " ".join(text.split()))
            comments[p] = min(comments.get(p, text), text)  # the same text whatever the row order
    props: dict[str, Property] = {}
    for r in rows("properties"):
        p, kind = _value(r["p"]), _value(r["kind"])
        assert p is not None and kind is not None
        props[p] = Property(
            iri=p,
            kind=KINDS[kind],
            domain=_value(r["domain"]),
            range=_value(r["range"]),
            shortcut_from=tuple(sorted(shortcuts.get(p, ()))),
            comment=comments.get(p, ""),
        )
    labels = {_value(r["s"]): _value(r["label"]) or "" for r in rows("schemes")}
    members: dict[str, dict[str, str]] = {str(s): {} for s in labels}
    for r in rows("concepts"):
        s, c = _value(r["s"]), _value(r["c"])
        if s in members and c is not None:
            members[s][c] = _value(r["label"]) or ""
    schemes = tuple(
        Scheme(str(s), labels[s], tuple(sorted(members[str(s)].items()))) for s in sorted(map(str, labels))
    )
    return Schema(
        classes={c: tuple(sorted(s)) for c, s in sorted(supers.items())},
        properties=dict(sorted(props.items())),
        schemes=schemes,
        files=tuple(f.name for f in files),
    )


def _range_text(p: Property) -> str:
    if p.range is None:
        return "literal" if p.kind == "datatype" else "any"
    if p.range.startswith(XSD):
        return f"literal ({compact(p.range)})"
    return compact(p.range)


def schema_text(schema: Schema, prefixes: Mapping[str, str] = PREFIXES) -> str:
    """The schema as the prompt shows it: prefixes, classes, properties, concept schemes. Deterministic."""
    lines = ["Prefixes (declared for you):"]
    lines += [f"PREFIX {name}: <{iri}>" for name, iri in prefixes.items()]
    lines += ["", "Classes (A < B: every A is a B):"]
    for c, sup in schema.classes.items():
        if c.startswith(str(KGL)):
            lines.append(compact(c) + (" < " + ", ".join(compact(s) for s in sup) if sup else ""))
    lines += ["", "Properties (subject class -> object class or literal; after # what it means):"]
    for p in schema.properties.values():
        if p.kind == "annotation" and not p.iri.startswith(str(KGL)):
            continue
        domain = compact(p.domain) if p.domain else "any"
        text = f"{compact(p.iri)}: {domain} -> {_range_text(p)}"
        if p.shortcut_from:
            text += "; shortcut, filled from " + ", ".join(compact(s) for s in p.shortcut_from)
        if p.comment:
            text += " # " + p.comment
        lines.append(text)
    lines += ["", "Concept schemes (a concept links to its scheme by skos:inScheme):"]
    for s in schema.schemes:
        head = f'{compact(s.iri)} "{s.label}"'
        if s.concepts:
            head += ": " + ", ".join(f'{compact(c)} "{label}"' for c, label in s.concepts)
        lines.append(head)
    return "\n".join(lines) + "\n"
