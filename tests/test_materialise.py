"""Materialisation of inferences (the store has no reasoner)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pyoxigraph as ox
import pytest
import rdflib
from hypothesis import given
from hypothesis import strategies as st

from kglab import materialise, shacl
from kglab import store as store_mod
from kglab.namespaces import (
    ACTIVITY,
    INFERRED_GRAPH,
    KGL,
    KGV,
    MENTION,
    NODE,
    ORGANISATION,
    PREFIXES,
    PROJECT,
    PROV_GRAPH,
)
from tests._paths import FIXTURE

RDF_TYPE = PREFIXES["rdf"] + "type"
WB = str(PROJECT["wb-P000001"])
AFDB = str(PROJECT["iati-46002-XX-0001"])
GCF = str(PROJECT["iati-XM-DAC-47000-FP000"])


def _store() -> ox.Store:
    return store_mod.open_dataset(FIXTURE)


def _materialised() -> ox.Store:
    s = _store()
    materialise.materialise(s)
    return s


def _objects(store: ox.Store, s: str, p: str) -> set[str]:
    solutions = store.query(f"SELECT ?o WHERE {{ <{s}> <{p}> ?o }}", use_default_graph_as_union=True)
    assert isinstance(solutions, ox.QuerySolutions)
    return {sol["o"].value for sol in solutions}


def _subjects(store: ox.Store, p: str, o: str) -> set[str]:
    solutions = store.query(f"SELECT ?s WHERE {{ ?s <{p}> <{o}> }}", use_default_graph_as_union=True)
    assert isinstance(solutions, ox.QuerySolutions)
    return {sol["s"].value for sol in solutions}


def _quads(store: ox.Store) -> set[ox.Quad]:
    return set(store.quads_for_pattern(None, None, None, None))


def _inferred(store: ox.Store) -> set[ox.Quad]:
    return set(store.quads_for_pattern(None, None, None, ox.NamedNode(str(INFERRED_GRAPH))))


# ------------------------------------------------------------------------------------- what is derived


def test_role_shortcuts_follow_resolved_mentions() -> None:
    s = _materialised()
    assert _objects(s, WB, KGL.financedBy) == {str(ORGANISATION["world-bank"])}
    assert _objects(s, WB, KGL.hasBorrower) == {str(ORGANISATION["gov-kenya"])}
    assert _objects(s, WB, KGL.implementedBy) == {str(ORGANISATION["example-utility"])}
    assert _objects(s, AFDB, KGL.financedBy) == {str(ORGANISATION["afdb"])}
    assert _objects(s, AFDB, KGL.coFinancedBy) == {str(ORGANISATION["world-bank"])}
    assert _objects(s, GCF, KGL.accountableOrganisation) == {str(ORGANISATION["afdb"])}


def test_unresolved_mention_yields_no_shortcut() -> None:
    assert _objects(_materialised(), AFDB, KGL.implementedBy) == set()


def test_classification_shortcuts_respect_concept_class() -> None:
    s = _materialised()
    assert _objects(s, WB, KGL.hasSector) == {str(KGV["wb-sector-LT"])}
    assert _objects(s, WB, KGL.hasTheme) == {str(KGV["wb-theme-812"])}
    assert _objects(s, GCF, KGL.hasSector) == {str(KGV["dac5-14020"])}
    assert _objects(s, GCF, KGL.hasTheme) == {str(KGV["iati-policy-marker-7"])}


def test_marker_reported_as_not_targeted_is_not_a_theme() -> None:
    assert _objects(_materialised(), AFDB, KGL.hasTheme) == set()


def test_date_shortcuts_copy_milestones_without_fallback() -> None:
    s = _materialised()
    assert _objects(s, WB, KGL.approvalDate) == {"2021-06-30"}
    assert _objects(s, WB, KGL.closingDate) == {"2027-12-31"}
    assert _objects(s, AFDB, KGL.actualStartDate) == {"2012-03-01"}
    assert _objects(s, AFDB, KGL.plannedEndDate) == {"2017-12-31"}
    assert _objects(s, AFDB, KGL.actualEndDate) == {"2018-09-30"}
    # IATI reports start dates, never board approval: no approval date may be invented from them.
    assert _objects(s, AFDB, KGL.approvalDate) == set()
    assert _objects(s, GCF, KGL.approvalDate) == set()
    assert _objects(s, GCF, KGL.plannedStartDate) == {"2020-01-15"}


def test_corresponds_to_comes_from_accepted_matches_in_both_directions() -> None:
    s = _materialised()
    assert _objects(s, AFDB, KGL.correspondsTo) == {GCF}
    assert _objects(s, GCF, KGL.correspondsTo) == {AFDB}
    assert _objects(s, WB, KGL.correspondsTo) == set(), "a rejected match is never materialised"


def test_instances_get_their_superclass_types() -> None:
    s = _materialised()
    assert str(KGV["country-SOM"]) in _subjects(s, RDF_TYPE, "http://purl.org/dc/terms/Location")
    assert "http://www.w3.org/ns/prov#Entity" in _objects(s, WB, RDF_TYPE)
    assert "http://www.w3.org/ns/org#Organization" in _objects(s, str(ORGANISATION["afdb"]), RDF_TYPE)
    assert str(KGL.NamedGraph) in _objects(s, str(INFERRED_GRAPH), RDF_TYPE)


def test_every_labelled_node_gets_an_rdfs_label() -> None:
    s = _materialised()
    label = PREFIXES["rdfs"] + "label"
    assert _objects(s, WB, label) == {"Example Grid Extension Project (synthetic)"}
    assert _objects(s, str(ORGANISATION["gcf"]), label) == {"Green Climate Fund"}
    assert _objects(s, str(KGV["status-2"]), label) == {"Implementation"}


# ------------------------------------------------------------------------------------- how it is derived


def test_rerun_rebuilds_the_same_inferred_graph() -> None:
    s = _store()
    asserted = _quads(s)
    size = materialise.materialise(s)
    assert size == len(_inferred(s)) > 0
    first = _quads(s)
    assert materialise.materialise(s) == size
    assert _quads(s) == first
    assert asserted <= first


def test_rebuild_drops_stale_conclusions() -> None:
    """The inferred graph is rebuilt, not grown: withdrawing an input withdraws what it supported."""
    s = _materialised()
    assert _objects(s, WB, KGL.hasBorrower) == {str(ORGANISATION["gov-kenya"])}
    s.update(f"DELETE WHERE {{ GRAPH ?g {{ <{MENTION['wb-2']}> <{KGL.resolvedTo}> ?o }} }}")
    materialise.materialise(s)
    assert _objects(s, WB, KGL.hasBorrower) == set()


def test_inferred_triples_never_duplicate_asserted_ones() -> None:
    s = _materialised()
    inferred = ox.NamedNode(str(INFERRED_GRAPH))
    for q in _inferred(s):
        elsewhere = [
            x for x in s.quads_for_pattern(q.subject, q.predicate, q.object, None) if x.graph_name != inferred
        ]
        assert elsewhere == [], q


def test_run_is_recorded_in_the_provenance_graph() -> None:
    s = _materialised()
    digest = materialise.rules_sha256(materialise.rules())
    activity = f"{ACTIVITY}rules-{digest[:16]}"
    prov = ox.NamedNode(str(PROV_GRAPH))
    described = {
        (q.predicate.value, q.object.value)
        for q in s.quads_for_pattern(ox.NamedNode(str(INFERRED_GRAPH)), None, None, prov)
        if isinstance(q.object, ox.NamedNode)
    }
    assert described == {(RDF_TYPE, str(KGL.DerivedGraph)), (PREFIXES["prov"] + "wasGeneratedBy", activity)}
    assert _objects(s, activity, KGL.rulesSha256) == {digest}


def test_a_changed_rule_set_replaces_the_recorded_run(tmp_path: Path) -> None:
    s = _materialised()
    (tmp_path / "only.rq").write_text(
        "CONSTRUCT { ?s <urn:x> ?o } WHERE { ?s <urn:never> ?o }", encoding="utf-8"
    )
    materialise.materialise(s, tmp_path)
    prov = ox.NamedNode(str(PROV_GRAPH))
    rule_activity = ox.NamedNode(str(KGL.RuleActivity))
    assert len(list(s.quads_for_pattern(None, ox.NamedNode(RDF_TYPE), rule_activity, prov))) == 1
    assert _inferred(s) == set()


def test_materialised_store_conforms_and_every_graph_is_described() -> None:
    dumped = _materialised().dump(format=ox.RdfFormat.N_QUADS)
    assert dumped is not None
    ds = rdflib.Dataset()
    ds.parse(data=dumped.decode("utf-8"), format="nquads")
    report = shacl.validate_dataset(ds)
    assert report.results == (), report.summary()
    assert report.integrity == (), report.summary()


def test_rules_hash_covers_names_and_texts() -> None:
    a = [materialise.Rule("r", "CONSTRUCT {} WHERE {}")]
    assert materialise.rules_sha256(a) != materialise.rules_sha256(
        [materialise.Rule("s", "CONSTRUCT {} WHERE {}")]
    )
    assert materialise.rules_sha256(a) != materialise.rules_sha256(
        [materialise.Rule("r", "CONSTRUCT { } WHERE {}")]
    )
    assert len(materialise.rules_sha256(a)) == 64


_DATE_TYPES = {
    "approval": KGL.approvalDate,
    "start-planned": KGL.plannedStartDate,
    "start-actual": KGL.actualStartDate,
    "end-planned": KGL.plannedEndDate,
    "end-actual": KGL.actualEndDate,
    "closing": KGL.closingDate,
}


@given(
    milestones=st.dictionaries(
        st.sampled_from(sorted(_DATE_TYPES)), st.dates(dt.date(1990, 1, 1), dt.date(2040, 12, 31)), max_size=6
    )
)
def test_date_rule_matches_python_oracle(milestones: dict[str, dt.date]) -> None:
    """Each milestone type fills exactly its own shortcut, with exactly its own date."""
    s = ox.Store()
    store_mod.load_schema(s)
    graph = ox.NamedNode(f"{PREFIXES['graph']}src-prop")
    project = ox.NamedNode(f"{PROJECT}prop-1")
    s.add(ox.Quad(project, ox.NamedNode(RDF_TYPE), ox.NamedNode(str(KGL.Project)), graph))
    for kind, day in milestones.items():
        m = ox.NamedNode(f"{NODE}prop-1-milestone-{kind}")
        s.add(ox.Quad(project, ox.NamedNode(str(KGL.hasMilestone)), m, graph))
        s.add(ox.Quad(m, ox.NamedNode(str(KGL.milestoneType)), ox.NamedNode(f"{KGV}milestone-{kind}"), graph))
        literal = ox.Literal(day.isoformat(), datatype=ox.NamedNode(str(rdflib.XSD.date)))
        s.add(ox.Quad(m, ox.NamedNode(str(KGL.milestoneDate)), literal, graph))
    materialise.materialise(s)
    for kind, prop in _DATE_TYPES.items():
        expected = {milestones[kind].isoformat()} if kind in milestones else set()
        assert _objects(s, project.value, prop) == expected, kind


def test_every_rule_derives_something_on_the_fixture() -> None:
    """No vacuous rule: each one, run alone on the fixture, derives at least one new triple."""
    for rule in materialise.rules():
        s = _store()
        triples = s.query(rule.query, use_default_graph_as_union=True)
        assert isinstance(triples, ox.QueryTriples)
        new = [
            t
            for t in triples
            if next(iter(s.quads_for_pattern(t.subject, t.predicate, t.object, None)), None) is None
        ]
        assert new, f"rule {rule.name} derives nothing on the fixture"


def _rules_dir(tmp: Path, rules: dict[str, str]) -> Path:
    for name, body in rules.items():
        (tmp / f"{name}.rq").write_text(body, encoding="utf-8")
    return tmp


def _one_quad_store() -> ox.Store:
    s = ox.Store()
    s.add(ox.Quad(ox.NamedNode("urn:s"), ox.NamedNode("urn:p"), ox.NamedNode("urn:o"), ox.NamedNode("urn:g")))
    return s


def test_rules_run_to_a_fixpoint_when_one_rule_feeds_another(tmp_path: Path) -> None:
    # "0-second" sorts first but consumes what "1-first" derives, so a second round is required.
    rules = _rules_dir(
        tmp_path,
        {
            "0-second": "CONSTRUCT { ?s <urn:r> ?o } WHERE { ?s <urn:q> ?o }",
            "1-first": "CONSTRUCT { ?s <urn:q> ?o } WHERE { ?s <urn:p> ?o }",
        },
    )
    s = _one_quad_store()
    assert materialise.materialise(s, rules) == 2
    assert len(list(s.quads_for_pattern(None, ox.NamedNode("urn:r"), None, None))) == 1


def test_non_terminating_rules_are_reported(tmp_path: Path) -> None:
    rules = _rules_dir(tmp_path, {"grow": "CONSTRUCT { ?o <urn:p> [] } WHERE { ?s <urn:p> ?o }"})
    with pytest.raises(RuntimeError, match="fixpoint"):
        materialise.materialise(_one_quad_store(), rules)


def test_a_rule_that_is_not_a_construct_query_is_rejected(tmp_path: Path) -> None:
    rules = _rules_dir(tmp_path, {"select": "SELECT * WHERE { ?s ?p ?o }"})
    with pytest.raises(TypeError, match="not a CONSTRUCT"):
        materialise.materialise(_one_quad_store(), rules)
