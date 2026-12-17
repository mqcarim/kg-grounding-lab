"""The unverified layers stood in item by item (D-022 F1): attribution, strictness and the per-item store."""

from __future__ import annotations

import pyoxigraph as ox
import pytest

from kglab.feasibility import standins as si
from kglab.gold_dataset import GOLD_INFERRED, LINKS_EXACT
from kglab.namespaces import ER_GRAPH, GRAPH, KGL, KGV, ORGANISATION, PROJECT

ER = ox.NamedNode(str(ER_GRAPH))
ENRICH = ox.NamedNode(si.ENRICH_GRAPH)
SOURCE = ox.NamedNode(str(GRAPH["source-test"]))
SKOS = "http://www.w3.org/2004/02/skos/core#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
ENRICH_STANDIN = ox.NamedNode(si.STANDIN_GRAPH["enrich"])


def n(iri: object) -> ox.NamedNode:
    return ox.NamedNode(str(iri))


def v(term: object) -> str:
    assert isinstance(term, (ox.NamedNode, ox.BlankNode, ox.Literal))
    return term.value


def kgl(term: str) -> ox.NamedNode:
    return n(KGL[term])


MENTION_A, MENTION_B, MENTION_C = (n(f"https://example.org/mention/{x}") for x in "abc")
MINTED, REGISTRY = n(ORGANISATION["er/r-1"]), n(ORGANISATION["ministry-x"])


def _er_quads() -> list[ox.Quad]:
    return [
        ox.Quad(MENTION_A, kgl("resolvedTo"), MINTED, ER),
        ox.Quad(MENTION_A, kgl("matchMethod"), ox.Literal("er-splink-2"), ER),
        ox.Quad(MINTED, RDF_TYPE, kgl("Organisation"), ER),
        ox.Quad(MINTED, n(SKOS + "prefLabel"), ox.Literal("Agency"), ER),
        ox.Quad(MENTION_B, kgl("resolvedTo"), REGISTRY, ER),  # exact: gold already holds it
        ox.Quad(MENTION_C, kgl("resolvedTo"), REGISTRY, ER),  # by the resolver: stood in
        ox.Quad(MENTION_C, kgl("matchProbability"), ox.Literal("0.97"), ER),
    ]


def test_er_quads_go_to_the_organisation_they_are_about() -> None:
    exact = {ox.Triple(MENTION_B, kgl("resolvedTo"), REGISTRY)}
    items = si.er_items(_er_quads(), exact)
    assert set(items) == {si.Item("er", "er/r-1"), si.Item("er", "ministry-x")}
    assert len(items[si.Item("er", "er/r-1")]) == 4
    assert [q.subject for q in items[si.Item("er", "ministry-x")]] == [MENTION_C, MENTION_C]


def test_quads_outside_graph_er_are_ignored() -> None:
    quad = ox.Quad(MENTION_A, kgl("resolvedTo"), MINTED, SOURCE)
    assert si.er_items([quad], set()) == {}


def test_a_quad_about_no_organisation_is_refused() -> None:
    quad = ox.Quad(ox.BlankNode("x"), kgl("matchMethod"), ox.Literal("m"), ER)
    with pytest.raises(si.StandInError):
        si.er_items([quad], set())


def test_enrichment_items_are_the_decisions_links_included_non_links_empty() -> None:
    link = ox.Quad(n(KGV["wb-sector-AB"]), n(SKOS + "closeMatch"), n(KGV["dac3-311"]), ENRICH)
    broader = ox.Quad(n(KGV["dac5-31110"]), n(SKOS + "broader"), n(KGV["dac3-311"]), ENRICH)
    own = ox.Quad(ENRICH, RDF_TYPE, kgl("DerivedGraph"), ENRICH)
    items = si.enrich_items([link, broader, own], ["wb-sector-AB", "wb-theme-1"])
    assert items == {si.Item("enrich", "wb-sector-AB"): [link], si.Item("enrich", "wb-theme-1"): []}


def test_an_undecided_link_or_a_stray_enrichment_quad_is_refused() -> None:
    link = ox.Quad(n(KGV["wb-sector-ZZ"]), n(SKOS + "broadMatch"), n(KGV["dac3-311"]), ENRICH)
    with pytest.raises(si.StandInError, match="no D-014 decision"):
        si.enrich_items([link], ["wb-sector-AB"])
    stray = ox.Quad(n(KGV["wb-sector-AB"]), n(SKOS + "exactMatch"), n(KGV["dac3-311"]), ENRICH)
    with pytest.raises(si.StandInError, match="no decision"):
        si.enrich_items([stray], ["wb-sector-AB"])


CODELIST = ox.NamedNode(str(GRAPH["codelist-test"]))


def _dac_build() -> list[ox.Quad]:
    """A record classified under 31110 (category 311, kept); 11220 and its category 112 only linked."""
    broader, label = n(SKOS + "broader"), n(SKOS + "prefLabel")
    record = ox.Quad(
        n("https://example.org/classification/1"), kgl("classifiedAs"), n(KGV["dac5-31110"]), SOURCE
    )
    return [
        record,
        ox.Quad(n(KGV["dac5-31110"]), broader, n(KGV["dac3-311"]), CODELIST),
        ox.Quad(n(KGV["dac3-311"]), label, ox.Literal("Agriculture"), CODELIST),
        ox.Quad(n(KGV["dac5-11220"]), label, ox.Literal("Primary education"), CODELIST),
        ox.Quad(n(KGV["dac5-11220"]), broader, n(KGV["dac3-112"]), CODELIST),
        ox.Quad(n(KGV["dac3-112"]), label, ox.Literal("Basic education"), CODELIST),
        ox.Quad(n(KGV["wb-sector-AB"]), n(SKOS + "closeMatch"), n(KGV["dac5-11220"]), ENRICH),
        ox.Quad(n(KGV["wb-theme-1"]), n(SKOS + "broadMatch"), n(KGV["dac3-112"]), ENRICH),
        ox.Quad(n(KGV["wb-theme-2"]), n(SKOS + "closeMatch"), n(KGV["dac5-31110"]), ENRICH),
    ]


def test_each_dropped_dac_concept_is_a_unit_of_its_own_quads_and_decisions_reach_it_up_its_category() -> None:
    """D-027, B4: the quads the gold dataset drops, by concept; a decision reaches its target and the
    target's dropped category; a used code and its category are no unit; enrichment quads are not a unit's."""
    quads = _dac_build()
    units = si.concept_units(quads)
    assert {c: [v(q.object) for q in qs] for c, qs in units.items()} == {
        "dac3-112": ["Basic education"],
        "dac5-11220": ["Primary education", str(KGV["dac3-112"])],
    }
    found = si.enrich_items(quads, ["wb-sector-AB", "wb-theme-1", "wb-theme-2"])
    assert si.reaches(found, units) == {
        si.Item("enrich", "wb-sector-AB"): frozenset({"dac5-11220", "dac3-112"}),
        si.Item("enrich", "wb-theme-1"): frozenset({"dac3-112"}),
    }
    stand = si.assemble_items(found, frozenset(), units, si.reaches(found, units))
    ab = stand.quads_of(si.Item("enrich", "wb-sector-AB"))
    assert len(ab) == 4
    assert {q.graph_name for q in ab} == {ENRICH_STANDIN}
    assert stand.quads_of(si.Item("enrich", "wb-theme-2")) == stand.quads[si.Item("enrich", "wb-theme-2")]


def test_a_dropped_dac_concept_that_no_decision_reaches_is_refused() -> None:
    quads = [q for q in _dac_build() if v(q.subject) != str(KGV["wb-theme-1"])]
    quads = [q for q in quads if v(q.subject) != str(KGV["wb-sector-AB"])]
    units = si.concept_units(quads)
    with pytest.raises(si.StandInError, match="no D-014 decision reaches"):
        si.reaches(si.enrich_items(quads, ["wb-theme-2"]), units)


def test_a_census_pair_matches_every_record_of_one_unit_with_every_record_of_the_other() -> None:
    items = si.census_items({"c-1": (("iati-adb-1", "iati-adb-2"), ("wb-P1",))})
    quads = items[si.Item("census", "c-1")]
    matched = sorted(v(q.object) for q in quads if q.predicate == kgl("matchedProject"))
    assert matched == sorted(
        [str(PROJECT["iati-adb-1"]), str(PROJECT["iati-adb-2"])] + [str(PROJECT["wb-P1"])] * 2
    )
    assert sum(1 for q in quads if q.predicate == RDF_TYPE) == 2


def test_a_review_pair_or_near_miss_is_an_item_that_stands_in_as_no_match() -> None:
    """D-026 R2: the census pack's items are every pair it shows; only an accepted pair carries quads."""
    items = si.census_items({"c-1": (("iati-adb-1",), ("wb-P1",))}, shown=["c-2"])
    assert set(items) == {si.Item("census", "c-1"), si.Item("census", "c-2")}
    assert items[si.Item("census", "c-2")] == []
    assert items[si.Item("census", "c-1")]


def test_merge_groups_count_registry_records_in_the_cluster() -> None:
    clusters = {"r-1": "c1", "r-2": "c1", "r-3": "c3", "r-reg": "c4", "r-4": "c4", "r-5": "c5", "r-6": "c5"}
    organisation_of = {"r-1": "er/r-1", "r-2": "er/r-1", "r-3": "er/r-3", "r-4": "ministry-x"}
    assert si.merge_groups(clusters, organisation_of) == frozenset({"er/r-1", "ministry-x"})


def _participation(project: str, mention: ox.NamedNode) -> list[ox.Quad]:
    part = n(f"https://example.org/part/{project}")
    return [
        ox.Quad(n(PROJECT[project]), kgl("hasParticipation"), part, SOURCE),
        ox.Quad(part, kgl("participationRole"), n(KGV["role-lender"]), SOURCE),
        ox.Quad(part, kgl("orgMention"), mention, SOURCE),
        ox.Quad(n(KGV["role-lender"]), kgl("shortcutProperty"), kgl("financedBy"), SOURCE),
    ]


def test_the_store_for_items_holds_only_their_links_and_what_the_rules_derive_from_them() -> None:
    gold = _participation("wb-P1", MENTION_A) + _participation("wb-P2", MENTION_C)
    exact = ox.Quad(MENTION_B, kgl("resolvedTo"), REGISTRY, n(LINKS_EXACT))
    stand = si.assemble_items(
        {
            si.Item("er", "er/r-1"): [ox.Quad(MENTION_A, kgl("resolvedTo"), MINTED, ER)],
            si.Item("er", "ministry-x"): [ox.Quad(MENTION_C, kgl("resolvedTo"), REGISTRY, ER)],
        },
        frozenset({"er/r-1"}),
    )
    financed = (kgl("financedBy"),)

    def lenders(store: ox.Store) -> set[tuple[str, str]]:
        return {(v(q.subject), v(q.object)) for q in store.quads_for_pattern(None, *financed, None, None)}

    bare = si.store_for([*gold, exact], stand, [])
    assert lenders(bare) == set()
    one = si.store_for([*gold, exact], stand, [si.Item("er", "er/r-1")])
    assert lenders(one) == {(str(PROJECT["wb-P1"]), MINTED.value)}
    assert all(v(q.graph_name) == GOLD_INFERRED for q in one.quads_for_pattern(None, *financed, None, None))
    both = si.store_for([*gold, exact], stand, stand.quads)
    assert lenders(both) == {(str(PROJECT["wb-P1"]), MINTED.value), (str(PROJECT["wb-P2"]), REGISTRY.value)}
    assert si.store_for([*gold, exact], stand, [si.Item("er", "er/r-1")]) is one  # cached
    anchor = si.store_for([*gold, exact], stand, [si.Item("anchor", "er/r-1")])
    assert lenders(anchor) == lenders(one)  # a pack B anchor stands in with its organisation's links
    graphs = {v(q.graph_name) for q in both.quads_for_pattern(MENTION_A, kgl("resolvedTo"), None, None)}
    assert graphs == {si.STANDIN_GRAPH["er"]}


def test_an_item_parses_from_its_layer_and_id() -> None:
    assert si.Item.parse("anchor:er/r-1") == si.Item("anchor", "er/r-1")
    assert si.Item.parse("census:c-1:x") == si.Item("census", "c-1:x")  # the first colon splits
    for bad in ("organisation:er/r-1", "er:", "er"):
        with pytest.raises(ValueError, match="is not an item"):
            si.Item.parse(bad)
