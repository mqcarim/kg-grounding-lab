"""The gold dataset: the graph gold answers are computed on, which never reads the systems under test (D-022).

Gold must not read what the pipeline inferred or guessed. The store's ``graph:er`` holds the resolver's
links, ``graph:enrich`` the frozen D-014 enrichment links (and 13 ``skos:broader`` triples that are not D-014
decisions), and ``graph:inferred`` the role shortcuts, which are built from ``graph:er``'s ``resolvedTo``
links. The gold dataset holds none of the three. It holds:

* every source, code-list and schema graph of the build, and the provenance graph without the descriptions of
  the excluded graphs and the activities that produced only them;
* ``graph:gold-links-exact``, the link layer the tag ``registry-exact`` reads: the organisation registry, its
  sub-organisation triples and the exact crosswalk links, **regenerated** by the builder's exact rules from
  the tables and the registry (a build with no resolver, no enrichment and no documents), and checked against
  the build's ``graph:er`` so the two cannot drift;
* ``graph:gold-inferred``, the inferences of ``ontology/rules`` over the graphs above only.

It drops the DAC concepts no record is classified under, unless one is the category of a code a record is
classified under (D-027, B4). The builder defines such a concept in its code list's graph only because a
D-014 link reaches it, so it is enrichment output: the enrichment stand-in brings it back with the decisions
that reach it.

Later link layers (``er-verified``, ``enrich-verified``, ``census-verified``) come from the owner's verdicts
(``gold-links``, D-020) and are added beside the exact one. Gold SPARQL runs through :func:`query`, which
refuses a query that names an excluded graph, so a gold query that tries to reach one fails loudly rather than
returning nothing.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard

import pyoxigraph as ox
import rdflib
from rdflib.namespace import ORG

from kglab import build, materialise, paths
from kglab.namespaces import (
    ACTIVITY,
    ENRICH_GRAPH,
    ER_GRAPH,
    GRAPH,
    INFERRED_GRAPH,
    KGL,
    KGV,
    PREFIXES,
    PROV_GRAPH,
)
from kglab.organisations import Registry
from kglab.store import canonical_nquads, load_schema
from kglab.tables import Tables

EXCLUDED: frozenset[str] = frozenset({str(ER_GRAPH), str(ENRICH_GRAPH), str(INFERRED_GRAPH)})
LINKS_EXACT = str(GRAPH["gold-links-exact"])
GOLD_INFERRED = str(GRAPH["gold-inferred"])
EXACT_METHODS: tuple[str, ...] = (build.IATI_REF_METHOD, build.SOURCE_METHOD)
SUMMARY_FILE = paths.REPO / "data" / "feasibility" / "v1" / "gold-dataset.json"

_RDF_TYPE = ox.NamedNode(PREFIXES["rdf"] + "type")
_GENERATED_BY = ox.NamedNode(PREFIXES["prov"] + "wasGeneratedBy")
_RESOLVED_TO = ox.NamedNode(str(KGL.resolvedTo))
_METHOD = ox.NamedNode(str(KGL.matchMethod))
_SUB_ORG = ox.NamedNode(str(ORG.subOrganizationOf))
_ORGANISATION = ox.NamedNode(str(KGL.Organisation))
_CLASSIFIED_AS = ox.NamedNode(str(KGL.classifiedAs))
_BROADER = ox.NamedNode(PREFIXES["skos"] + "broader")
DAC_PREFIXES: tuple[str, ...] = (str(KGV["dac3-"]), str(KGV["dac5-"]))


class GoldDatasetError(Exception):
    """The inputs disagree (a stale graph, a drifted link layer), or a query would reach an excluded graph."""


@dataclass(frozen=True)
class GoldDataset:
    store: ox.Store
    summary: dict[str, Any]


def _graph_of(quad: ox.Quad) -> str:
    g = quad.graph_name
    return g.value if isinstance(g, ox.NamedNode) else ""


def exact_layer(tables: Tables, registry: Registry, manifest: dict[str, dict[str, object]]) -> rdflib.Graph:
    """The registry and the exact crosswalk links, as the builder's exact rules write them (no resolver)."""
    ds, _ = build.build(tables, registry, manifest)
    return ds.graph(rdflib.URIRef(str(ER_GRAPH)))


def _layer_quads(layer: rdflib.Graph) -> list[ox.Quad]:
    """The layer's triples in ``graph:gold-links-exact``, read through a store so that literals take the
    store's canonical form (a stored ``"1.0"^^xsd:decimal`` reads back as ``"1"``), as the build's do."""
    staging = ox.Store()
    staging.load(
        layer.serialize(format="nt").encode(), ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(LINKS_EXACT)
    )
    return sorted(staging, key=str)


def body(quads: list[ox.Quad]) -> list[ox.Quad]:
    """The build's quads but the excluded graphs and the provenance graph."""
    return [q for q in quads if _graph_of(q) not in EXCLUDED and _graph_of(q) != str(PROV_GRAPH)]


def _dac(term: object) -> TypeGuard[ox.NamedNode]:
    return isinstance(term, ox.NamedNode) and term.value.startswith(DAC_PREFIXES)


def used_dac(quads: list[ox.Quad]) -> frozenset[str]:
    """The DAC concepts a record is classified under, and the category (``skos:broader``) of each."""
    used = {q.object.value for q in quads if q.predicate == _CLASSIFIED_AS and _dac(q.object)}
    categories = {
        q.object.value
        for q in quads
        if q.predicate == _BROADER and _dac(q.object) and isinstance(q.subject, ox.NamedNode)
        and q.subject.value in used
    }  # fmt: skip
    return frozenset(used | categories)


def unused_dac(quads: list[ox.Quad]) -> frozenset[str]:
    """Every DAC concept the quads name that :func:`used_dac` does not give (D-027, B4)."""
    named = {t.value for q in quads for t in (q.subject, q.object) if _dac(t)}
    return frozenset(named - used_dac(quads))


def _check_layer(layer: list[ox.Quad], er: set[ox.Triple]) -> None:
    """The regenerated layer holds exact links only, all of them in the build's ``graph:er``, and every exact
    link there is in the layer."""
    triples = {ox.Triple(q.subject, q.predicate, q.object) for q in layer}
    if other := sorted(
        {q.object.value for q in layer if q.predicate == _METHOD and isinstance(q.object, ox.Literal)}
        - set(EXACT_METHODS)
    ):
        msg = f"the exact layer holds links of other methods: {other}"
        raise GoldDatasetError(msg)
    if missing := triples - er:
        first = sorted(map(str, missing))[0]
        msg = f"{len(missing)} regenerated triple(s) are not in the build's graph:er, e.g. {first}"
        raise GoldDatasetError(msg)
    exact = {
        t.subject
        for t in er
        if t.predicate == _METHOD and isinstance(t.object, ox.Literal) and t.object.value in EXACT_METHODS
    }
    built = {t for t in er if t.predicate == _RESOLVED_TO and t.subject in exact}
    if extra := built - triples:
        first = sorted(map(str, extra))[0]
        msg = f"{len(extra)} exact link(s) of the build's graph:er were not regenerated, e.g. {first}"
        raise GoldDatasetError(msg)


def _kept_provenance(quads: list[ox.Quad]) -> list[ox.Quad]:
    """The provenance graph without the excluded graphs' descriptions and the activities only they used."""
    prov = [q for q in quads if _graph_of(q) == str(PROV_GRAPH)]
    generated: dict[str, set[str]] = {}
    for q in prov:
        if (
            q.predicate == _GENERATED_BY
            and isinstance(q.subject, ox.NamedNode)
            and isinstance(q.object, ox.NamedNode)
        ):
            generated.setdefault(q.object.value, set()).add(q.subject.value)
    only_excluded = {a for a, graphs in generated.items() if graphs <= EXCLUDED}
    dropped = EXCLUDED | only_excluded
    return [q for q in prov if not (isinstance(q.subject, ox.NamedNode) and q.subject.value in dropped)]


def assemble(kg_nquads: Path, layer: rdflib.Graph) -> GoldDataset:
    """The gold dataset from the build's N-Quads and the regenerated exact layer, with its inferences."""
    full = ox.Store()
    full.bulk_load(path=str(kg_nquads), format=ox.RdfFormat.N_QUADS)
    quads = list(full)
    excluded = Counter(_graph_of(q) for q in quads if _graph_of(q) in EXCLUDED)
    er = {ox.Triple(q.subject, q.predicate, q.object) for q in quads if _graph_of(q) == str(ER_GRAPH)}
    links = _layer_quads(layer)
    _check_layer(links, er)

    kept = body(quads)
    unused = unused_dac(kept)

    def names_unused(q: ox.Quad) -> bool:
        return any(isinstance(t, ox.NamedNode) and t.value in unused for t in (q.subject, q.object))

    dropped = [q for q in kept if names_unused(q)]
    store = ox.Store()
    load_schema(store)
    store.extend(q for q in kept if not names_unused(q))
    store.extend(_kept_provenance(quads))
    store.extend(links)
    layer_sha = hashlib.sha256(b"".join(sorted(str(q).encode() + b"\n" for q in links))).hexdigest()
    prov, graph = ox.NamedNode(str(PROV_GRAPH)), ox.NamedNode(LINKS_EXACT)
    activity = ox.NamedNode(f"{ACTIVITY}gold-exact-{layer_sha[:16]}")
    store.extend(
        [
            ox.Quad(graph, _RDF_TYPE, ox.NamedNode(str(KGL.DerivedGraph)), prov),
            ox.Quad(graph, _GENERATED_BY, activity, prov),
            ox.Quad(activity, _RDF_TYPE, ox.NamedNode(str(KGL.EntityResolutionActivity)), prov),
        ]
    )
    inferred = materialise.materialise(store, into=GOLD_INFERRED)
    unreachable(store)
    only_used_dac(store)
    methods = Counter(
        q.object.value for q in links if q.predicate == _METHOD and isinstance(q.object, ox.Literal)
    )
    summary: dict[str, Any] = {
        "decision": "D-022",
        "kg_nquads_sha256": hashlib.sha256(kg_nquads.read_bytes()).hexdigest(),
        "excluded_quads": {g.removeprefix(str(GRAPH)): excluded.get(g, 0) for g in sorted(EXCLUDED)},
        "exact_links": {m: methods.get(m, 0) for m in EXACT_METHODS},
        "registry_organisations": sum(
            1 for q in links if q.predicate == _RDF_TYPE and q.object == _ORGANISATION
        ),
        "sub_organisation_triples": sum(1 for q in links if q.predicate == _SUB_ORG),
        "unused_dac_concepts_dropped": {
            p.removeprefix(str(KGV)).rstrip("-"): sum(1 for c in unused if c.startswith(p))
            for p in DAC_PREFIXES
        },
        "unused_dac_quads_dropped": len(dropped),
        "link_layer_quads": len(links),
        "gold_inferred_quads": inferred,
        "rules_sha256": materialise.rules_sha256(materialise.rules()),
        "gold_quads": len(store),
        "gold_nquads_sha256": hashlib.sha256(canonical_nquads(store)).hexdigest(),
    }
    return GoldDataset(store, summary)


def unreachable(store: ox.Store) -> None:
    """Fail if the store holds, or its provenance describes, any excluded graph."""
    if held := sorted(
        g.value for g in store.named_graphs() if isinstance(g, ox.NamedNode) and g.value in EXCLUDED
    ):
        msg = f"the gold dataset holds {held}"
        raise GoldDatasetError(msg)
    prov = ox.NamedNode(str(PROV_GRAPH))
    for g in sorted(EXCLUDED):
        if next(iter(store.quads_for_pattern(ox.NamedNode(g), None, None, prov)), None) is not None:
            msg = f"the gold dataset's provenance describes {g}"
            raise GoldDatasetError(msg)


def only_used_dac(store: ox.Store) -> None:
    """Fail if the store names a DAC concept that no record is classified under and that is the category of
    no code a record is classified under (D-027, B4)."""
    if unused := sorted(unused_dac(list(store))):
        msg = f"the gold dataset names {len(unused)} DAC concept(s) no record uses, e.g. {unused[0]}"
        raise GoldDatasetError(msg)


_PREFIX = re.compile(r"(?i)\bPREFIX\s+([A-Za-z][\w.-]*)?:\s*<([^>]*)>")
_IRI = re.compile(r"<([^>\s]*)>")
_STRING = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
_TERM = re.compile(r"[?$]\w+|[\w-]*:[\w.-]*")  # variables and prefixed names
_FORBIDDEN = re.compile(r"(?i)\b(SERVICE|BASE|LOAD|INSERT|DELETE|CLEAR|DROP|CREATE|COPY|MOVE|ADD|WITH)\b")


def _named_iris(sparql: str) -> set[str]:
    """Every IRI the query names, written in full or as a prefixed name of a prefix it declares."""
    text = _STRING.sub('""', sparql)
    named = set(_IRI.findall(text))
    body = _IRI.sub("<>", _PREFIX.sub("", text))
    for prefix, iri in _PREFIX.findall(text):
        local = re.compile(rf"(?<![\w:-]){re.escape(prefix)}:([\w.-]*)")
        named |= {iri + m for m in local.findall(body)}
    return named


def uses(sparql: str, keyword: str) -> bool:
    """True if the query uses a keyword outside its strings, IRIs, prefixed names and variables."""
    bare = _TERM.sub(" ", _IRI.sub(" ", _STRING.sub(" ", sparql)))
    return re.search(rf"(?i)\b{re.escape(keyword)}\b", bare) is not None


def refuse(sparql: str) -> None:
    """Refuse a gold query that names an excluded graph, a remote service, a base IRI (a relative IRI could
    resolve to an excluded graph) or an update keyword."""
    if m := _FORBIDDEN.search(_TERM.sub(" ", _IRI.sub(" ", _STRING.sub(" ", sparql)))):
        msg = f"a gold query may not use {m.group(1).upper()}"
        raise GoldDatasetError(msg)
    if reached := sorted(i for i in _named_iris(sparql) if i in EXCLUDED):
        msg = f"a gold query may not name {reached}"
        raise GoldDatasetError(msg)


def query(store: ox.Store, sparql: str) -> Any:
    """Run a read-only gold query over every graph of the store, after :func:`refuse`."""
    refuse(sparql)
    return store.query(sparql, use_default_graph_as_union=True)


def build_gold(
    kg_nquads: Path,
    report: dict[str, Any],
    tables: Tables,
    registry: Registry,
    manifest: dict[str, dict[str, object]],
) -> GoldDataset:
    """The gold dataset of the current build, refusing a graph file the build report does not describe."""
    digest = hashlib.sha256(kg_nquads.read_bytes()).hexdigest()
    if digest != report.get("kg_nquads_sha256"):
        msg = f"{kg_nquads.name} is not the graph the build report describes; run `kglab all --offline`"
        raise GoldDatasetError(msg)
    return assemble(kg_nquads, exact_layer(tables, registry, manifest))


def summary_text(summary: dict[str, Any]) -> str:
    return json.dumps(summary, indent=2, sort_keys=True) + "\n"
