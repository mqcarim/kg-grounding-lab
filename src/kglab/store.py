"""Building the query store: data plus the ontology and controlled vocabularies, each in its own graph.

Every graph the store holds is described in the provenance graph (``graph:prov``). The schema graphs are
described here, as each file is loaded, by the SHA-256 of the file and the IRI of the ontology or
vocabulary it holds.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pyoxigraph as ox

from kglab import paths
from kglab.namespaces import GRAPH, KGL, KGV, ONTOLOGY_GRAPH, PREFIXES, PROV_GRAPH

ONTOLOGY_IRI = str(KGL).rstrip("#")
_RDF_TYPE = ox.NamedNode(PREFIXES["rdf"] + "type")
_DERIVED_FROM = ox.NamedNode(PREFIXES["prov"] + "wasDerivedFrom")


def vocab_graph(path: Path) -> str:
    """The named graph a vocabulary file is loaded into (``graph:vocab-<stem>``)."""
    return f"{GRAPH}vocab-{path.stem}"


def _describe_schema_graph(store: ox.Store, graph: str, source_iri: str, path: Path) -> None:
    prov = ox.NamedNode(str(PROV_GRAPH))
    g = ox.NamedNode(graph)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    store.extend(
        [
            ox.Quad(g, _RDF_TYPE, ox.NamedNode(str(KGL.SchemaGraph)), prov),
            ox.Quad(g, _DERIVED_FROM, ox.NamedNode(source_iri), prov),
            ox.Quad(g, ox.NamedNode(str(KGL.sha256)), ox.Literal(digest), prov),
        ]
    )


def load_schema(store: ox.Store) -> None:
    """Load the ontology and the lab's vocabularies, each into its own described graph."""
    store.load(
        path=str(paths.ONTOLOGY_FILE), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(str(ONTOLOGY_GRAPH))
    )
    _describe_schema_graph(store, str(ONTOLOGY_GRAPH), ONTOLOGY_IRI, paths.ONTOLOGY_FILE)
    for f in paths.vocab_files():
        graph = vocab_graph(f)
        store.load(path=str(f), format=ox.RdfFormat.TURTLE, to_graph=ox.NamedNode(graph))
        _describe_schema_graph(store, graph, f"{KGV}{f.stem}", f)


def open_dataset(trig: Path) -> ox.Store:
    """An in-memory store with the schema and one TriG dataset loaded (no materialisation)."""
    store = ox.Store()
    load_schema(store)
    store.load(path=str(trig), format=ox.RdfFormat.TRIG)
    return store


def canonical_nquads(store: ox.Store) -> bytes:
    """Every quad of the store as N-Quads, one per line, lines sorted: the same bytes on every run.

    ``kglab all`` records the SHA-256 of these bytes in the build report, and ``kglab site`` publishes these
    bytes only when they hash to that value.
    """
    raw = store.dump(format=ox.RdfFormat.N_QUADS) or b""
    lines = sorted(raw.decode("utf-8").splitlines())
    return ("\n".join(lines) + "\n").encode("utf-8")
