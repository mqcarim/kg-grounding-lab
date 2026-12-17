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


def test_an_e_document_prints_its_reference_and_check_1_reads_its_id() -> None:
    """D-027, A1.1: the reference adds the projects and the date; the id alone must name one document."""
    assert surfaces.PRINTED["reference"] == surfaces.PRINTED["id"]
