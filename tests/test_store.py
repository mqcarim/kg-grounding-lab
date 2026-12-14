"""The query store: schema graphs are loaded one per file and each is described in the provenance graph."""

from __future__ import annotations

import hashlib

import pyoxigraph as ox
import rdflib

from kglab import paths
from kglab import store as store_mod
from kglab.namespaces import GRAPH, KGL, KGV, ONTOLOGY_GRAPH, PREFIXES, PROV_GRAPH

RDF_TYPE = ox.NamedNode(PREFIXES["rdf"] + "type")


def _described(store: ox.Store, graph: str) -> dict[str, str]:
    prov = ox.NamedNode(str(PROV_GRAPH))
    return {
        q.predicate.value: str(q.object)
        if not isinstance(q.object, ox.NamedNode | ox.Literal)
        else q.object.value
        for q in store.quads_for_pattern(ox.NamedNode(graph), None, None, prov)
    }


def test_each_schema_file_gets_its_own_described_graph() -> None:
    s = ox.Store()
    store_mod.load_schema(s)
    expected = {str(ONTOLOGY_GRAPH): (store_mod.ONTOLOGY_IRI, paths.ONTOLOGY_FILE)}
    expected |= {store_mod.vocab_graph(f): (f"{KGV}{f.stem}", f) for f in paths.vocab_files()}
    assert {g.value for g in s.named_graphs()} == {*expected, str(PROV_GRAPH)}
    for graph, (source, path) in expected.items():
        assert len(list(s.quads_for_pattern(None, None, None, ox.NamedNode(graph)))) > 0, graph
        assert _described(s, graph) == {
            str(RDF_TYPE.value): str(KGL.SchemaGraph),
            PREFIXES["prov"] + "wasDerivedFrom": source,
            str(KGL.sha256): hashlib.sha256(path.read_bytes()).hexdigest(),
        }


def test_vocab_graph_names() -> None:
    assert store_mod.vocab_graph(paths.VOCAB_DIR / "schemes.ttl") == f"{GRAPH}vocab-schemes"


def test_each_schema_file_declares_the_iri_it_is_described_by() -> None:
    """The prov:wasDerivedFrom IRI of each schema graph is the owl:Ontology IRI declared in its file."""
    files = {store_mod.ONTOLOGY_IRI: paths.ONTOLOGY_FILE} | {f"{KGV}{f.stem}": f for f in paths.vocab_files()}
    for iri, path in files.items():
        g = rdflib.Graph()
        g.parse(path)
        assert (rdflib.URIRef(iri), rdflib.RDF.type, rdflib.OWL.Ontology) in g, path.name


def test_loading_the_schema_twice_changes_nothing() -> None:
    s = ox.Store()
    store_mod.load_schema(s)
    first = set(s.quads_for_pattern(None, None, None, None))
    store_mod.load_schema(s)
    assert set(s.quads_for_pattern(None, None, None, None)) == first
