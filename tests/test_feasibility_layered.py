"""One store for every scenario (FEASIBILITY.md section 6): equal to a materialised store per item set, and
refusing what would make it differ."""

from __future__ import annotations

import itertools
import shutil
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import gold_dataset, materialise, paths
from kglab.feasibility import layered
from kglab.feasibility import standins as si
from kglab.namespaces import ER_GRAPH, GRAPH, KGL, KGV, ORGANISATION, PROJECT

ER = ox.NamedNode(str(ER_GRAPH))
SOURCE = ox.NamedNode(str(GRAPH["source-test"]))
PREF_LABEL = ox.NamedNode("http://www.w3.org/2004/02/skos/core#prefLabel")
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
ENRICH = ox.NamedNode(si.ENRICH_GRAPH)
ALL = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"
SKOS = "http://www.w3.org/2004/02/skos/core#"
CODELIST = ox.NamedNode(str(GRAPH["codelist-test"]))


def n(iri: object) -> ox.NamedNode:
    return ox.NamedNode(str(iri))


def kgl(term: str) -> ox.NamedNode:
    return n(KGL[term])


def _participation(project: str, mention: str, role: str = "lender") -> list[ox.Quad]:
    part = n(f"https://example.org/part/{project}-{mention}")
    return [
        ox.Quad(n(PROJECT[project]), kgl("hasParticipation"), part, SOURCE),
        ox.Quad(part, kgl("participationRole"), n(KGV[f"role-{role}"]), SOURCE),
        ox.Quad(part, kgl("orgMention"), n(f"https://example.org/mention/{mention}"), SOURCE),
    ]


def _fixture() -> tuple[list[ox.Quad], si.StandIns]:
    gold = [
        *_participation("wb-P1", "a"),
        *_participation("wb-P2", "b", "cofinancier"),
        *_participation("iati-adb-1", "c"),
        ox.Quad(n(KGV["role-lender"]), kgl("shortcutProperty"), kgl("financedBy"), SOURCE),
        ox.Quad(n(KGV["role-cofinancier"]), kgl("shortcutProperty"), kgl("coFinancedBy"), SOURCE),
    ]
    one, two = n(ORGANISATION["er/r-1"]), n(ORGANISATION["er/r-2"])
    found: dict[si.Item, list[ox.Quad]] = {
        si.Item("er", "er/r-1"): [
            ox.Quad(n("https://example.org/mention/a"), kgl("resolvedTo"), one, ER),
            ox.Quad(one, RDF_TYPE, kgl("Organisation"), ER),
            ox.Quad(one, PREF_LABEL, ox.Literal("Agency one"), ER),
        ],
        si.Item("er", "er/r-2"): [
            ox.Quad(n("https://example.org/mention/b"), kgl("resolvedTo"), two, ER),
            ox.Quad(n("https://example.org/mention/c"), kgl("resolvedTo"), two, ER),
        ],
        si.Item("enrich", "wb-sector-AB"): [
            ox.Quad(n(KGV["wb-sector-AB"]), n(SKOS + "closeMatch"), n(KGV["dac5-11220"]), ENRICH)
        ],
        si.Item("enrich", "wb-theme-1"): [
            ox.Quad(n(KGV["wb-theme-1"]), n(SKOS + "broadMatch"), n(KGV["dac3-112"]), ENRICH)
        ],
        **si.census_items({"c-1": (("iati-adb-1",), ("wb-P1", "wb-P2"))}),
    }
    units = {  # dropped from gold (D-027, B4): AB reaches both, theme-1 the category only
        "dac5-11220": [
            ox.Quad(n(KGV["dac5-11220"]), PREF_LABEL, ox.Literal("Primary education"), CODELIST),
            ox.Quad(n(KGV["dac5-11220"]), n(SKOS + "broader"), n(KGV["dac3-112"]), CODELIST),
        ],
        "dac3-112": [ox.Quad(n(KGV["dac3-112"]), PREF_LABEL, ox.Literal("Basic education"), CODELIST)],
    }
    stand = si.assemble_items(found, frozenset({"er/r-2"}), units, si.reaches(found, units))
    store = ox.Store()
    store.extend(gold)
    materialise.materialise(store, into=gold_dataset.GOLD_INFERRED)
    return list(store), stand


def _triples(quads: object) -> set[tuple[object, object, object]]:
    assert isinstance(quads, ox.QueryTriples | ox.Store)
    return {(t.subject, t.predicate, t.object) for t in quads}


def test_every_item_set_reads_what_its_own_materialised_store_holds() -> None:
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    items = sorted(stand.quads)
    for k in range(len(items) + 1):
        for subset in itertools.combinations(items, k):
            assert _triples(store.query(ALL, subset)) == _triples(si.store_for(gold, stand, subset)), subset


def test_what_an_item_implies_sits_in_its_own_inferred_graph() -> None:
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    by_graph = {
        q.graph_name: (q.subject, q.predicate, q.object)
        for q in store.store
        if q.predicate in (kgl("financedBy"), kgl("coFinancedBy"), kgl("correspondsTo"))
    }
    assert set(by_graph) == {
        layered.inferred_graph(si.Item("er", "er/r-1")),
        layered.inferred_graph(si.Item("er", "er/r-2")),
        layered.inferred_graph(si.Item("census", "c-1")),
    }


def test_a_concept_unit_comes_with_any_decision_that_reaches_it_and_owns_what_it_implies() -> None:
    """D-027, B4: a dropped DAC concept is read only with a decision that reaches it, and its label, which the
    rules infer from the unit alone, sits in the unit's own inferred graph."""
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    label = "SELECT ?l WHERE { ?c <http://www.w3.org/2000/01/rdf-schema#label> ?l }"

    def labels(*items: si.Item) -> set[str]:
        rows = store.query(label, items)
        return {r["l"].value for r in rows}

    assert labels() == set()
    assert labels(si.Item("enrich", "wb-theme-1")) == {"Basic education"}
    assert labels(si.Item("enrich", "wb-sector-AB")) == {"Basic education", "Primary education"}
    graphs = {
        q.graph_name
        for q in store.store
        if q.predicate.value.endswith("#label") and q.subject.value.startswith(str(KGV["dac"]))
    }
    assert graphs == {layered.inferred_graph(layered.concept_unit(c)) for c in ("dac5-11220", "dac3-112")}


def test_an_anchor_reads_its_organisations_links_and_an_unknown_item_is_refused() -> None:
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    anchor = store.query(ALL, [si.Item("anchor", "er/r-1")])
    assert _triples(anchor) == _triples(store.query(ALL, [si.Item("er", "er/r-1")]))
    with pytest.raises(si.StandInError, match="no stand-in"):
        store.graphs_for([si.Item("er", "er/r-9")])


def test_a_gold_query_may_not_choose_its_graph_or_name_an_excluded_one() -> None:
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    with pytest.raises(gold_dataset.GoldDatasetError, match="GRAPH"):
        store.query("SELECT ?s WHERE { GRAPH ?g { ?s ?p ?o } }", [])
    with pytest.raises(gold_dataset.GoldDatasetError, match="may not name"):
        store.query(f"SELECT ?s WHERE {{ ?s ?p <{ER_GRAPH}> }}", [])
    assert list(store.query('SELECT ?s WHERE { ?s ?p "GRAPH" }', [])) == []  # a string is not the keyword


def test_substitutions_bind_a_slot() -> None:
    gold, stand = _fixture()
    store = layered.build(gold, stand)
    query = f"SELECT ?p ?o WHERE {{ ?p <{KGL.financedBy}> ?o }}"
    bound = {ox.Variable("p"): n(PROJECT["iati-adb-1"])}
    rows = list(store.query(query, [si.Item("er", "er/r-2")], bound))
    assert [r["o"] for r in rows] == [n(ORGANISATION["er/r-2"])]
    assert list(store.query(query, [], bound)) == []


def _rules_with(tmp_path: Path, name: str, text: str) -> Path:
    rules = tmp_path / "rules"
    shutil.copytree(paths.RULES_DIR, rules)
    (rules / f"{name}.rq").write_text(text, encoding="utf-8")
    return rules


def test_a_rule_that_joins_two_items_is_refused(tmp_path: Path) -> None:
    gold, stand = _fixture()
    rule = f"""CONSTRUCT {{ ?a <{KGL.sameAgencyAs}> ?b }}
WHERE {{ ?m <{KGL.resolvedTo}> ?a . ?n <{KGL.resolvedTo}> ?b . FILTER (?a != ?b) }}"""
    with pytest.raises(si.StandInError, match="2 owning items"):
        layered.build(gold, stand, _rules_with(tmp_path, "zz-join", rule))


def test_a_rule_that_stops_holding_when_an_item_is_added_is_refused(tmp_path: Path) -> None:
    gold, stand = _fixture()
    rule = f"""CONSTRUCT {{ ?m <{KGL.unresolved}> true }}
WHERE {{ ?x <{KGL.orgMention}> ?m FILTER NOT EXISTS {{ ?m <{KGL.resolvedTo}> ?o }} }}"""
    with pytest.raises(si.StandInError, match="not monotone"):
        layered.build(gold, stand, _rules_with(tmp_path, "zz-negation", rule))


def test_only_the_two_matches_may_link_a_world_bank_concept_and_a_dac_concept() -> None:
    """D-026 R10: a template crosses the taxonomies when it reads closeMatch or broadMatch, so no other
    predicate may link them; the census runs this over the gold dataset with every stand-in."""
    store = ox.Store()
    g = ox.NamedNode("https://example.org/g")
    wb, dac = ox.NamedNode(str(KGV["wb-sector-AB"])), ox.NamedNode(str(KGV["dac3-311"]))
    close = ox.NamedNode("http://www.w3.org/2004/02/skos/core#closeMatch")
    store.add(ox.Quad(wb, close, dac, g))
    store.add(ox.Quad(wb, ox.NamedNode(str(KGL.label)), ox.Literal("dac3-311"), g))  # a literal: no link
    assert layered.taxonomy_predicates(store) == {str(close.value)}
    layered.refuse_other_taxonomy_links(store)
    store.add(ox.Quad(dac, ox.NamedNode("http://www.w3.org/2004/02/skos/core#related"), wb, g))  # reversed
    with pytest.raises(si.StandInError, match="skos/core#related"):
        layered.refuse_other_taxonomy_links(store)


def test_the_layered_store_refuses_another_predicate_between_the_taxonomies() -> None:
    gold, stand = _fixture()
    related = ox.NamedNode("http://www.w3.org/2004/02/skos/core#related")
    wb, dac = ox.NamedNode(str(KGV["wb-sector-AB"])), ox.NamedNode(str(KGV["dac3-311"]))
    with pytest.raises(si.StandInError, match="R10"):
        layered.build([*gold, ox.Quad(wb, related, dac, ox.DefaultGraph())], stand)
