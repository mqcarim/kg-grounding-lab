"""The kg_sparql validator: pure checks over the query, the ontology's schema and the graph's terms."""

from __future__ import annotations

import pytest
from rdflib.term import Literal

from kglab import materialise
from kglab import store as store_mod
from kglab.eval import fewshot, kg_schema
from kglab.eval.sparql_check import (
    Terms,
    UnreadableQueryError,
    admissibility_failures,
    analyse,
    parse_failure,
    static_failures,
)
from kglab.namespaces import KGL
from tests._paths import FIXTURE


@pytest.fixture(scope="module")
def schema() -> kg_schema.Schema:
    return kg_schema.load()


@pytest.fixture(scope="module")
def terms(schema: kg_schema.Schema) -> Terms:
    s = store_mod.open_dataset(FIXTURE)
    materialise.materialise(s)
    return Terms.from_store(s, schema)


def _checks(text: str, schema: kg_schema.Schema, terms: Terms) -> list[tuple[str, str]]:
    return [(f.check, f.message) for f in static_failures(analyse(text), schema, terms)]


class FakeLookup:
    def __init__(self, values: set[tuple[str, str]], types: dict[str, frozenset[str]]) -> None:
        self.values, self._types = values, types

    def occurs(self, predicate: str, value: Literal) -> bool:
        return (predicate, str(value)) in self.values

    def types(self, iri: str) -> frozenset[str]:
        return self._types.get(iri, frozenset())


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("SELECT ?x WHERE { ?x ?p }", "does not parse"),
        ("INSERT DATA { <http://e/a> <http://e/b> <http://e/c> }", "updates are not accepted"),
        ("SELECT ?x WHERE { ?x a nope:Thing } LIMIT 1", "a prefix that is not declared"),
    ],
)
def test_a_query_that_does_not_parse_fails_syntax(text: str, match: str) -> None:
    failure = parse_failure(text)
    assert failure is not None
    assert failure.check == "syntax"
    assert match in failure.message
    assert len(failure.message) < 400


def test_a_query_that_parses_has_no_syntax_failure() -> None:
    assert parse_failure("SELECT ?p WHERE { ?p a kgl:Project } LIMIT 5") is None
    assert parse_failure("PREFIX kgl: <http://other/> ASK { ?p a kgl:Project }") is None  # redeclared


def test_the_reader_refusal_is_an_error_of_its_own() -> None:
    with pytest.raises(UnreadableQueryError):
        analyse("SELECT ?x WHERE { ?x ?p }")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", "a CONSTRUCT query is not run"),
        ("DESCRIBE <http://e/x>", "a DESCRIBE query is not run"),
        ("SELECT ?s WHERE { SERVICE <http://e/sparql> { ?s ?p ?o } } LIMIT 1", "SERVICE is not allowed"),
        ("SELECT ?s FROM <http://e/g> WHERE { ?s ?p ?o } LIMIT 1", "FROM and FROM NAMED are not allowed"),
        ("SELECT ?s FROM NAMED <http://e/g> WHERE { ?s ?p ?o } LIMIT 1", "FROM and FROM NAMED are not"),
    ],
)
def test_only_select_and_ask_without_service_or_from(
    text: str, message: str, schema: kg_schema.Schema, terms: Terms
) -> None:
    found = _checks(text, schema, terms)
    assert found[0][0] == "form"
    assert message in found[0][1]


def test_every_iri_must_be_in_the_graph(schema: kg_schema.Schema, terms: Terms) -> None:
    found = _checks("SELECT ?p WHERE { ?p kgl:hasProjectStatus kgv:status-99 } LIMIT 5", schema, terms)
    assert found == [("terms", "not in the graph: kgl:hasProjectStatus, kgv:status-99")]
    assert _checks("SELECT ?p WHERE { ?p a kgl:locatedIn } LIMIT 5", schema, terms) == [
        ("terms", "used as a class but not one: kgl:locatedIn")
    ]
    assert _checks("SELECT ?p WHERE { ?p kgl:Project ?x } LIMIT 5", schema, terms) == [
        ("terms", "used as a property but not one: kgl:Project")
    ]
    # XSD datatypes and casts are allowed; so are the graph's own instances and reused terms
    ok = (
        "SELECT ?p WHERE { ?p kgl:hasFinancing ?f . ?f kgl:amount ?a ."
        ' FILTER(xsd:decimal(?a) > 1) ?p dcterms:identifier "P000001" } LIMIT 5'
    )
    assert _checks(ok, schema, terms) == []


def test_terms_holds_the_graph_and_the_declared_schema(schema: kg_schema.Schema, terms: Terms) -> None:
    assert str(KGL.Project) in terms.classes
    assert "http://purl.org/dc/terms/identifier" in terms.predicates
    assert str(KGL.page) in terms.predicates  # declared, used or not
    assert "http://purl.org/dc/terms/identifier" in terms.literal_valued
    assert str(KGL.hasStatus) in terms.resource_valued


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "SELECT ?s WHERE { ?c a kgl:Country ; kgl:hasStatus ?s } LIMIT 5",
            "?c is stated to be a kgl:Country, but kgl:hasStatus applies to kgl:Project",
        ),
        (
            "SELECT ?p WHERE { ?p kgl:locatedIn ?r . ?r a kgl:Status } LIMIT 5",
            "?r is stated to be a kgl:Status, but kgl:locatedIn leads to dcterms:Location",
        ),
        (
            "SELECT ?p WHERE { ?p kgl:amount ?a . ?a a kgl:Currency } LIMIT 5",
            "the values of kgl:amount are literals, but ?a is stated to be a kgl:Currency",
        ),
        (
            'SELECT ?p WHERE { ?p kgl:hasStatus "Active" } LIMIT 5',
            'kgl:hasStatus leads to resources, never to a literal such as "Active"; match a label'
            " (skos:prefLabel, skos:notation, dcterms:identifier) instead",
        ),
        (
            "SELECT ?p WHERE { ?p kgl:closingDate kgv:status-2 } LIMIT 5",
            "kgl:closingDate takes literal values, never a resource such as kgv:status-2",
        ),
        (
            "SELECT ?c WHERE { ?c a kgl:Country ; kgl:hasStatus/skos:prefLabel ?s } LIMIT 5",
            "?c is stated to be a kgl:Country, but kgl:hasStatus/skos:prefLabel applies to kgl:Project",
        ),
        (
            "SELECT ?c WHERE { ?c a kgl:Country ; ^kgl:hasStatus ?p } LIMIT 5",
            "?c is stated to be a kgl:Country, but ^kgl:hasStatus applies to kgl:Status",
        ),
    ],
)
def test_domain_and_range_against_stated_types(
    text: str, message: str, schema: kg_schema.Schema, terms: Terms
) -> None:
    found = _checks(text, schema, terms)
    assert found == [("domain-range", message)]


def test_compatible_types_pass(schema: kg_schema.Schema, terms: Terms) -> None:
    ok = [
        "SELECT ?p WHERE { ?p a kgl:Project ; kgl:hasStatus ?s . ?s a skos:Concept } LIMIT 5",  # a superclass
        "SELECT ?p WHERE { ?p kgl:locatedIn ?c . ?c a kgl:Country } LIMIT 5",  # a subclass of the range
        "SELECT ?p WHERE { ?p a prov:Entity ; kgl:hasSector ?s } LIMIT 5",
        "SELECT ?p WHERE { ?p kgl:hasSector/skos:broader* ?s } LIMIT 5",  # * is not checked
    ]
    for text in ok:
        assert _checks(text, schema, terms) == [], text


@pytest.mark.parametrize(
    ("text", "failed"),
    [
        ("SELECT ?p WHERE { ?p a kgl:Project }", True),
        ("SELECT ?p WHERE { ?p a kgl:Project } LIMIT 1000", False),
        ("SELECT ?p WHERE { ?p a kgl:Project } LIMIT 1001", True),
        ("SELECT ?p WHERE { ?p a kgl:Project } LIMIT 0", True),  # empty whatever the graph holds
        ("SELECT ?p WHERE { ?p a kgl:Project } LIMIT 1", False),
        ("SELECT (COUNT(?p) AS ?n) WHERE { ?p a kgl:Project }", False),
        ("SELECT ?c (COUNT(?p) AS ?n) WHERE { ?p kgl:locatedIn ?c } GROUP BY ?c ORDER BY ?c", False),
        ("SELECT ?c (COUNT(?p) AS ?n) WHERE { ?p kgl:locatedIn ?c } GROUP BY ?c LIMIT 5000", True),
        ("SELECT ?p WHERE { { SELECT ?p WHERE { ?p a kgl:Project } LIMIT 5 } }", True),  # the top level
        ("ASK { ?p a kgl:Project }", False),
    ],
)
def test_the_limit_rule(text: str, failed: bool, schema: kg_schema.Schema, terms: Terms) -> None:
    assert any(check == "limit" for check, _ in _checks(text, schema, terms)) is failed


def test_admissibility_needs_constants_the_graph_holds(schema: kg_schema.Schema, terms: Terms) -> None:
    ident = "http://purl.org/dc/terms/identifier"
    project = "https://w3id.org/kg-grounding-lab/id/project/wb-P000001"
    lookup = FakeLookup({(ident, "P000001")}, {project: frozenset({str(KGL.Project)})})

    def failures(text: str) -> list[str]:
        return [f.message for f in admissibility_failures(analyse(text), schema, terms, lookup)]

    held = 'SELECT ?a WHERE { ?p dcterms:identifier "P000001" ; kgl:hasFinancing ?f . ?f kgl:amount ?a }'
    held += " LIMIT 5"
    assert failures(held) == []
    misspelt = held.replace("P000001", "P00001")
    assert failures(misspelt) == [
        "the query returned no rows, which cannot be read as no answer: no node has"
        ' "P00001" as its dcterms:identifier; check the constant\'s spelling and form'
    ]
    optional = 'SELECT ?p WHERE { ?p a kgl:Project OPTIONAL { ?p dcterms:identifier "nope" } } LIMIT 5'
    assert failures(optional) == []  # only required patterns
    wrong_type = "SELECT ?r WHERE { project:wb-P000001 kgl:inRegion ?r } LIMIT 5"
    assert failures(wrong_type) == [
        "the query returned no rows, which cannot be read as no answer: project:wb-P000001 is a kgl:Project,"
        " but kgl:inRegion applies to kgl:Country"
    ]
    absent = "SELECT ?d WHERE { project:wb-P000001 kgl:approvalDate ?d } LIMIT 5"
    assert failures(absent) == []  # a missing value is the absence an empty result may report
    unknown = "SELECT ?d WHERE { ?p kgl:approvedOn ?d } LIMIT 5"
    assert "not in the graph: kgl:approvedOn" in failures(unknown)[0]
    filtered = 'SELECT ?p WHERE { ?p dcterms:identifier ?id FILTER(?id = "P00001") } LIMIT 5'
    assert failures(filtered) == [
        "the query returned no rows, which cannot be read as no answer: no node has"
        ' "P00001" as its dcterms:identifier (the FILTER on ?id); check the constant\'s spelling and form'
    ]
    assert failures(filtered.replace("P00001", "P000001")) == []
    either = 'SELECT ?p WHERE { ?p dcterms:identifier ?id FILTER(?id IN ("P00001", "P000001")) } LIMIT 5'
    assert failures(either) == []  # one of them is held
    reversed_ = 'SELECT ?p WHERE { ?p dcterms:identifier ?id FILTER("nope" = ?id && ?p != ?id) } LIMIT 5'
    assert len(failures(reversed_)) == 1
    optional = "SELECT ?p WHERE { ?p a kgl:Project"
    optional += ' OPTIONAL { ?p dcterms:identifier ?id FILTER(?id = "x") } } LIMIT 5'
    assert failures(optional) == []
    alternatives = 'SELECT ?p WHERE { ?p dcterms:identifier ?id FILTER(?id = "x" || ?id = "y") } LIMIT 5'
    assert failures(alternatives) == []  # an OR is not read


def test_admissibility_reads_values_and_most_specific_types(schema: kg_schema.Schema, terms: Terms) -> None:
    project = "https://w3id.org/kg-grounding-lab/id/project/wb-P000001"
    document = "https://w3id.org/kg-grounding-lab/id/document/wds-1"
    prov_entity = "http://www.w3.org/ns/prov#Entity"
    lookup = FakeLookup(
        set(),
        {
            project: frozenset({str(KGL.Project), prov_entity}),
            document: frozenset({str(KGL.Document), prov_entity}),
        },
    )

    def failures(text: str) -> list[str]:  # the type messages (document:wds-1 is not in the fixture graph)
        found = [
            f.message.split(": ", 1)[1] for f in admissibility_failures(analyse(text), schema, terms, lookup)
        ]
        return [m for m in found if " is a " in m]

    # prov:Entity is a superclass of both kgl:Document and kgl:Project: it does not make the document fit
    reversed_ = "SELECT ?p WHERE { document:wds-1 kgl:hasDocument ?p } LIMIT 5"
    assert failures(reversed_) == [
        "document:wds-1 is a kgl:Document, but kgl:hasDocument applies to kgl:Project"
    ]
    assert failures("SELECT ?d WHERE { project:wb-P000001 kgl:hasDocument ?d } LIMIT 5") == []
    # a variable that a required VALUES block binds to IRIs counts as those IRIs
    bound = "SELECT ?p WHERE { VALUES ?d { document:wds-1 } ?d kgl:hasDocument ?p } LIMIT 5"
    assert failures(bound) == [
        "document:wds-1 (the value of ?d) is a kgl:Document, but kgl:hasDocument applies to kgl:Project"
    ]
    optional = "SELECT ?p WHERE { ?d kgl:hasDocument ?p OPTIONAL { VALUES ?d { document:wds-1 } } } LIMIT 5"
    assert failures(optional) == []  # an optional VALUES binds nothing for sure
    mixed = 'SELECT ?p WHERE { VALUES ?d { document:wds-1 "x" } ?d kgl:hasDocument ?p } LIMIT 5'
    assert failures(mixed) == []  # not IRIs only: not read as constants


def test_every_fixture_example_passes_the_static_checks(schema: kg_schema.Schema, terms: Terms) -> None:
    """The competency questions are written for the fixture, so every check applies, terms included."""
    for e in fewshot.cq_examples():
        assert parse_failure(e.sparql) is None, e.id
        assert _checks(e.sparql, schema, terms) == [], e.id


def test_every_dev_example_passes_the_checks_needing_no_instance(
    schema: kg_schema.Schema, terms: Terms
) -> None:
    """The dev examples name instances of the graph as built, which the fixture lacks; every other check
    holds. (On the graph as built, each example's rows give its question's gold answer: checked locally.)"""
    for e in fewshot.dev_examples():
        assert parse_failure(e.sparql) is None, e.id
        found = [c for c in _checks(e.sparql, schema, terms) if not c[1].startswith("not in the graph")]
        assert found == [], (e.id, found)
