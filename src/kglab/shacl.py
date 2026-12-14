"""SHACL validation with structured, totally ordered, serialisable results.

The data is validated as the union of all its graphs, together with the ontology and the lab's controlled
vocabularies (so that ``sh:class`` follows ``rdfs:subClassOf``). No inference is run: the store has no
reasoner, and inferences are materialised explicitly (see :mod:`kglab.materialise`).

Two dataset-level integrity checks run alongside SHACL, because SHACL cannot see graph names:

* the default graph is empty (every triple's provenance is its named graph);
* every named graph except ``graph:prov`` is described in ``graph:prov`` as an assertion, derived or schema
  graph (provenance closure).

Integrity problems always fail validation; the violation threshold does not apply to them.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass
from functools import cache
from typing import Literal, cast

import rdflib
from pyshacl import validate as _pyshacl_validate
from rdflib.namespace import RDF, SH

from kglab import paths
from kglab.namespaces import KGL, PROV_GRAPH

Severity = Literal["Violation", "Warning", "Info"]
Triple = tuple[rdflib.term.Node, rdflib.term.Node, rdflib.term.Node]

DESCRIBED_GRAPH_TYPES = (KGL.AssertionGraph, KGL.DerivedGraph, KGL.SchemaGraph)


@dataclass(frozen=True, order=True)
class ShaclResult:
    """One SHACL result. Field order is the sort order, so a report's order is total and reproducible."""

    severity: Severity
    key: str
    """Local name of the SPARQL constraint, else of the source shape: identifies which rule fired."""
    focus: str
    path: str
    """The result path: an IRI, ``^IRI`` for an inverse path, or empty for a node-level constraint."""
    component: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    results: tuple[ShaclResult, ...] = ()
    integrity: tuple[str, ...] = ()
    """Dataset-level problems (default-graph triples, undescribed graphs). Each one fails validation."""

    @property
    def violations(self) -> tuple[ShaclResult, ...]:
        return tuple(r for r in self.results if r.severity == "Violation")

    @property
    def warnings(self) -> tuple[ShaclResult, ...]:
        return tuple(r for r in self.results if r.severity == "Warning")

    def passes(self, max_violations: int) -> bool:
        if max_violations < 0:
            msg = "max_violations must be non-negative"
            raise ValueError(msg)
        return not self.integrity and len(self.violations) <= max_violations

    def summary(self) -> str:
        """Counts per (severity, constraint), the first example of each, and any integrity problems."""
        counts = Counter((r.severity, r.key) for r in self.results)
        lines = [f"{len(self.violations)} violation(s), {len(self.warnings)} warning(s)"]
        lines += [f"  {sev:<9} {key:<40} x{n}" for (sev, key), n in sorted(counts.items())]
        first: dict[tuple[str, str], ShaclResult] = {}
        for r in self.results:
            first.setdefault((r.severity, r.key), r)
        lines += [
            f"  e.g. {r.key}: " + " ".join(part for part in (r.focus, r.path, r.message) if part)
            for r in first.values()
        ]
        lines += [f"  integrity: {problem}" for problem in self.integrity]
        return "\n".join(lines)

    def to_json(self) -> str:
        """Canonical JSON (sorted keys, LF, UTF-8 safe): the replayable record of a validation run."""
        payload = {
            "violations": len(self.violations),
            "warnings": len(self.warnings),
            "integrity": list(self.integrity),
            "results": [asdict(r) for r in self.results],
        }
        return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _local(term: rdflib.term.Node | None) -> str:
    text = str(term) if term is not None else ""
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _node_text(term: rdflib.term.Node | None) -> str:
    """Stable text for a node: blank-node ids are random, so all blank nodes print the same."""
    if term is None:
        return ""
    return "_:blank" if isinstance(term, rdflib.BNode) else str(term)


def _path_text(results: rdflib.Graph, path: rdflib.term.Node | None) -> str:
    if path is None:
        return ""
    if isinstance(path, rdflib.URIRef):
        return str(path)
    inverse = results.value(path, SH.inversePath)
    if isinstance(inverse, rdflib.URIRef):
        return f"^{inverse}"
    return "complex-path"


@cache
def _schema_triples() -> tuple[Triple, ...]:
    g = rdflib.Graph()
    g.parse(paths.ONTOLOGY_FILE)
    for f in paths.vocab_files():
        g.parse(f)
    return tuple(g)


@cache
def _shape_triples() -> tuple[Triple, ...]:
    g = rdflib.Graph()
    g.parse(paths.SHAPES_FILE)
    return tuple(g)


def shapes_graph() -> rdflib.Graph:
    """A fresh copy of the lab's shapes (pySHACL may modify the graphs it is given)."""
    g = rdflib.Graph()
    for t in _shape_triples():
        g.add(t)
    return g


def union_graph(ds: rdflib.Dataset) -> rdflib.Graph:
    """All triples of all graphs (named and default) plus the schema, as one new graph."""
    g = rdflib.Graph()
    for s, p, o, _ in ds.quads():
        g.add((s, p, o))
    for t in _schema_triples():
        g.add(t)
    return g


def validate_graph(data: rdflib.Graph, shapes: rdflib.Graph | None = None) -> ValidationReport:
    """Validate one graph (not modified). ``shapes`` overrides the lab's shapes (the shape mutation check)."""
    _conforms, results_graph, _text = _pyshacl_validate(
        data,
        shacl_graph=shapes_graph() if shapes is None else shapes,
        inference="none",
        abort_on_first=False,
        allow_warnings=True,
        meta_shacl=False,
        advanced=False,
        inplace=False,
    )
    if not isinstance(results_graph, rdflib.Graph):
        msg = "pySHACL returned no results graph"
        raise TypeError(msg)
    results = []
    for node in results_graph.subjects(RDF.type, SH.ValidationResult):
        source = results_graph.value(node, SH.sourceConstraint) or results_graph.value(node, SH.sourceShape)
        results.append(
            ShaclResult(
                severity=cast(Severity, _local(results_graph.value(node, SH.resultSeverity))),
                key=_local(source) if isinstance(source, rdflib.URIRef) else "anonymous-shape",
                focus=_node_text(results_graph.value(node, SH.focusNode)),
                path=_path_text(results_graph, results_graph.value(node, SH.resultPath)),
                component=_local(results_graph.value(node, SH.sourceConstraintComponent)),
                message=str(results_graph.value(node, SH.resultMessage) or ""),
            )
        )
    return ValidationReport(results=tuple(sorted(set(results))))


def default_graph_triples(ds: rdflib.Dataset) -> int:
    """Number of triples in the default graph. Must be 0: every triple carries provenance via its graph."""
    return len(ds.default_graph)


def undescribed_graphs(ds: rdflib.Dataset) -> list[str]:
    """Non-empty named graphs (except graph:prov) that the provenance graph does not describe."""
    prov = ds.graph(PROV_GRAPH)
    out = []
    for g in ds.graphs():
        name = g.identifier
        if name in (PROV_GRAPH, ds.default_graph.identifier) or len(g) == 0:
            continue
        if not any((name, RDF.type, t) in prov for t in DESCRIBED_GRAPH_TYPES):
            out.append(str(name))
    return sorted(out)


def validate_dataset(ds: rdflib.Dataset, shapes: rdflib.Graph | None = None) -> ValidationReport:
    report = validate_graph(union_graph(ds), shapes)
    integrity = []
    if n := default_graph_triples(ds):
        integrity.append(f"{n} triple(s) in the default graph (every triple must be in a named graph)")
    integrity += [f"graph {g} is not described in the provenance graph" for g in undescribed_graphs(ds)]
    return ValidationReport(results=report.results, integrity=tuple(integrity))
