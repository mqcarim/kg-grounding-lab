"""Check 1 (FEASIBILITY.md section 4): a printed surface names exactly one entity of its type."""

from __future__ import annotations

import pyoxigraph as ox

from kglab.feasibility import surfaces
from kglab.feasibility.templates import ENTITY_TYPES, GLOSSARY_TYPES

ORG = "https://w3id.org/kg-grounding-lab/id/organisation/"
SKOS = "http://www.w3.org/2004/02/skos/core#"
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
ORGANISATION = ox.NamedNode("https://w3id.org/kg-grounding-lab/ont#Organisation")


def _store() -> ox.Store:
    store = ox.Store()
    for org, pref, alts in (
        ("a", "Ministry of Water", ()),
        ("b", "Water  Ministry", ("ministry of water ",)),  # another's name, folded, as a short form
        ("c", "Roads Agency", ()),
        ("d", "Energy Board", ()),
        ("d", "Board of Energy", ()),  # two names: which one prints is undecided
    ):
        node = ox.NamedNode(ORG + org)
        store.add(ox.Quad(node, TYPE, ORGANISATION))
        store.add(ox.Quad(node, ox.NamedNode(SKOS + "prefLabel"), ox.Literal(pref)))
        for alt in alts:
            store.add(ox.Quad(node, ox.NamedNode(SKOS + "altLabel"), ox.Literal(alt)))
    return store


def _surfaces() -> surfaces.Surfaces:
    store = _store()
    return surfaces.Surfaces(store.query)  # type: ignore[arg-type]


def test_every_slot_type_has_a_universe_or_is_a_literal() -> None:
    assert set(surfaces.UNIVERSES) == (ENTITY_TYPES | GLOSSARY_TYPES) - surfaces.LITERAL_TYPES


def test_a_name_another_entity_also_carries_is_not_unique() -> None:
    found = _surfaces()
    assert not found.unique("organisation", "name", "a")  # b's short form folds to a's name
    assert found.unique("organisation", "name", "b")
    assert found.unique("organisation", "name", "c")


def test_an_entity_with_no_or_several_printed_values_fails() -> None:
    found = _surfaces()
    assert found.printed("organisation", "name", "d") is None
    assert not found.unique("organisation", "name", "d")
    assert not found.unique("organisation", "name", "nobody")
    assert found.printed("organisation", "name", "c") == "Roads Agency"


def test_a_year_is_unique_by_construction_and_folding_ignores_case_and_spacing() -> None:
    found = _surfaces()
    assert found.unique("year", "id", "2019")
    assert surfaces.fold("  Water\tMINISTRY ") == "water ministry"


KGL = "https://w3id.org/kg-grounding-lab/ont#"
DCT = "http://purl.org/dc/terms/"
DOC = "https://w3id.org/kg-grounding-lab/id/document/"
PROJECT = "https://w3id.org/kg-grounding-lab/id/project/"


def _documents() -> surfaces.Surfaces:
    store = ox.Store()

    def add(s: str, p: str, o: ox.NamedNode | ox.Literal) -> None:
        store.add(ox.Quad(ox.NamedNode(s), ox.NamedNode(p), o))

    for doc, ident, projects, dates in (
        ("d1", "wds-1", ("P2", "P1"), ("2015-03-01",)),  # a document of two projects
        ("d2", "wds-2", ("P3",), ()),  # no date
        ("d3", "wds-3", ("P4",), ("2015-01-01", "2016-01-01")),  # two dates
        ("d4", "wds-4", (), ("2015-01-01",)),  # no project
        ("d5", "wds-5", ("P5",), ("2015-01-01",)),
        ("d6", "WDS-5", ("P6",), ("2015-01-01",)),  # its id folds to d5's
    ):
        add(DOC + doc, str(TYPE.value), ox.NamedNode(KGL + "Document"))
        add(DOC + doc, DCT + "identifier", ox.Literal(ident))
        for project in projects:
            add(PROJECT + project, KGL + "hasDocument", ox.NamedNode(DOC + doc))
            add(PROJECT + project, DCT + "identifier", ox.Literal(project))
        for date in dates:
            add(
                DOC + doc,
                DCT + "issued",
                ox.Literal(date, datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#date")),
            )
    return surfaces.Surfaces(store.query)  # type: ignore[arg-type]


def test_an_e_document_prints_its_reference_and_check_1_reads_its_id() -> None:
    """D-027, A1.1: the reference is the id with the project ids and the date; check 1 reads the id alone."""
    assert surfaces.PRINTED["reference"] == surfaces.PRINTED["id"]
    found = _documents()
    assert found.printed("document", "reference", "d1") == "wds-1 (projects P1, P2; 2015-03-01)"
    assert found.unique("document", "reference", "d1")
    assert found.printed("document", "reference", "d2") == "wds-2 (project P3)"
    assert found.unique("document", "reference", "d2")
    for no_reference in ("d3", "d4"):
        assert found.printed("document", "reference", no_reference) is None
        assert not found.unique("document", "reference", no_reference)
    assert found.printed("document", "reference", "d5") == "wds-5 (project P5; 2015-01-01)"
    assert not found.unique("document", "reference", "d5")  # the id is d6's too, folded
    assert found.printed("document", "id", "d1") == "wds-1"  # the id surface stays bare
    assert found.unique("document", "id", "d3")
