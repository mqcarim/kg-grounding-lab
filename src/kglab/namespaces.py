"""Namespaces and prefixes: the single source of truth for every IRI the lab mints or reuses.

Instance IRIs are flat and typed by namespace (``project:wb-P000001``, ``organisation:world-bank``), so
they read well in SPARQL, including SPARQL written by a language model: no escaped slashes, and the prefix
says what kind of thing the node is.
"""

from __future__ import annotations

from rdflib import Namespace

BASE = "https://mqcarim.github.io/kg-grounding-lab/"
ID = BASE + "id/"

KGL = Namespace(BASE + "ont#")  # ontology terms
KGV = Namespace(BASE + "vocab/")  # controlled-vocabulary concepts and schemes
KGS = Namespace(BASE + "shapes#")  # SHACL shapes

PROJECT = Namespace(ID + "project/")
SOURCE_PROJECT = Namespace(ID + "source-project/")  # a source's own project number (ADB, D-017)
ORGANISATION = Namespace(ID + "organisation/")
MENTION = Namespace(ID + "mention/")
NODE = Namespace(ID + "node/")  # qualified nodes: participations, financings, classifications, milestones
DOCUMENT = Namespace(ID + "document/")
CHUNK = Namespace(ID + "chunk/")
MATCH = Namespace(ID + "match/")
SRCFILE = Namespace(ID + "file/")
GRAPH = Namespace(ID + "graph/")
ACTIVITY = Namespace(ID + "activity/")

PROV_GRAPH = GRAPH["prov"]
INFERRED_GRAPH = GRAPH["inferred"]
ER_GRAPH = GRAPH["er"]
ENRICH_GRAPH = GRAPH["enrich"]  # World Bank sectors and themes linked to DAC codes (D-014)
ONTOLOGY_GRAPH = GRAPH["ontology"]

PREFIXES: dict[str, str] = {
    "kgl": str(KGL),
    "kgv": str(KGV),
    "project": str(PROJECT),
    "sourceproject": str(SOURCE_PROJECT),
    "organisation": str(ORGANISATION),
    "mention": str(MENTION),
    "node": str(NODE),
    "document": str(DOCUMENT),
    "chunk": str(CHUNK),
    "match": str(MATCH),
    "srcfile": str(SRCFILE),
    "graph": str(GRAPH),
    "activity": str(ACTIVITY),
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "prov": "http://www.w3.org/ns/prov#",
}


def sparql_prologue(prefixes: dict[str, str] = PREFIXES) -> str:
    """``PREFIX`` declarations for every canonical prefix, one per line, in a stable order."""
    return "".join(f"PREFIX {name}: <{iri}>\n" for name, iri in prefixes.items())


def turtle_prefixes(prefixes: dict[str, str] = PREFIXES) -> str:
    """``@prefix`` declarations for every canonical prefix, one per line, in a stable order."""
    return "".join(f"@prefix {name}: <{iri}> .\n" for name, iri in prefixes.items())
