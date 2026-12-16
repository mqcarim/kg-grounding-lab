"""The signature of a template (D-022 F1, as normalised after the design review): what makes one family."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from rdflib import RDF, Graph

from kglab.feasibility.signature import (
    DATE_SHORTCUTS,
    MILESTONES,
    ROLE_SHORTCUTS,
    ROLES,
    SignatureError,
    literal_free,
    signature,
)
from kglab.namespaces import KGL

K = "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>\nPREFIX kgv: <https://w3id.org/kg-grounding-lab/vocab/>\n"
A = "<https://w3id.org/kg-grounding-lab/ont#a>"
Q = "<https://w3id.org/kg-grounding-lab/ont#q>"


def sig(query: str, answer: str = "count", **kw: Any) -> str:
    return signature(K + query, category="b", slot_types=["project"], answer=answer, **kw).text


def body(query: str, **kw: Any) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(sig(query, **kw))
    return result


GROUPED = "SELECT ?p (COUNT(?c) AS ?n) WHERE {{ {} }} GROUP BY ?p"


def test_a_sequence_path_and_its_two_triple_form_are_one_shape() -> None:
    assert sig(GROUPED.format("?p kgl:a ?b . ?b kgl:q ?c")) == sig(GROUPED.format("?p kgl:a/kgl:q ?c"))


def test_negation_optional_and_minus_change_the_shape() -> None:
    plain = sig(GROUPED.format("?p kgl:a ?b . ?b kgl:q ?c"))
    negated = sig(GROUPED.format("?p kgl:a ?c FILTER NOT EXISTS { ?c kgl:q ?d }"))
    optional = sig(GROUPED.format("?p kgl:a ?c OPTIONAL { ?c kgl:q ?d }"))
    minus = sig(GROUPED.format("?p kgl:a ?c MINUS { ?c kgl:q ?d }"))
    exists = sig(GROUPED.format("?p kgl:a ?c FILTER EXISTS { ?c kgl:q ?d }"))
    assert len({plain, negated, optional, minus, exists}) == 5
    assert f"not:{Q}" in body(GROUPED.format("?p kgl:a ?c FILTER NOT EXISTS { ?c kgl:q ?d }"))["predicates"]


def test_paths_keep_inverse_modifiers_and_sorted_alternatives() -> None:
    assert body(GROUPED.format("?p ^kgl:a ?c"))["predicates"] == [f"^{A}"]
    assert body(GROUPED.format("?p kgl:a* ?c"))["predicates"] == [f"({A})*"]
    assert body(GROUPED.format("?p kgl:q|kgl:a ?c")) == body(GROUPED.format("?p kgl:a|kgl:q ?c"))
    assert body(GROUPED.format("?p !kgl:a ?c"))["predicates"] == [f"!({A})"]
    assert body(GROUPED.format("?p ?any ?c"))["predicates"] == ["?"]
    assert body(GROUPED.format("?p (kgl:a/kgl:q)* ?c"))["predicates"] == [f"({A}/{Q})*"]
    assert body(GROUPED.format("?p kgl:a|kgl:a ?c"))["predicates"] == [f"({A})"]


def test_constants_in_object_position_are_part_of_the_shape() -> None:
    dac = body(GROUPED.format("?p kgl:a kgv:dac-purpose ; kgl:q ?c"))
    sector = body(GROUPED.format("?p kgl:a kgv:wb-sector ; kgl:q ?c"))
    assert dac != sector
    assert dac["constants"] == ["<https://w3id.org/kg-grounding-lab/vocab/dac-purpose>"]


def test_aggregates_keep_distinct_and_nesting_and_ignore_the_slot_grouping() -> None:
    count = body(GROUPED.format("?p kgl:a ?c"))
    distinct = body("SELECT ?p (COUNT(DISTINCT ?c) AS ?n) WHERE { ?p kgl:a ?c } GROUP BY ?p")
    assert count["aggregates"] == ["0:Count"]  # rdflib's SAMPLE for ?p is left out
    assert distinct["aggregates"] == ["0:Count:distinct"]
    nested = body(
        "SELECT ?p (AVG(?n) AS ?m) WHERE { { SELECT ?p ?b (COUNT(?c) AS ?n) "
        "WHERE { ?p kgl:a ?b . ?b kgl:q ?c } GROUP BY ?p ?b } } GROUP BY ?p"
    )
    assert sorted(nested["aggregates"]) == ["0:Avg", "1:Count"]  # the depth of the subquery


def test_order_by_with_limit_one_and_max_are_one_superlative() -> None:
    top = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } ORDER BY DESC(?x) LIMIT 1", answer="value")
    most = body("SELECT ?p (MAX(?x) AS ?m) WHERE { ?p kgl:a ?x } GROUP BY ?p", answer="value")
    least = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } ORDER BY ?x LIMIT 1", answer="value")
    assert top == most
    assert top["superlative"] == ["max"]
    assert least["superlative"] == ["min"]
    unlimited = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } ORDER BY DESC(?x)", answer="value")
    assert unlimited["superlative"] == []
    unordered = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } LIMIT 1", answer="value")
    assert unordered["superlative"] == []
    inner = (
        "SELECT ?p (AVG(?n) AS ?m) WHERE {{ {{ SELECT ?p ?b {} WHERE {{ ?p kgl:a ?b . ?b kgl:q ?c }} {} "
        "}} }} GROUP BY ?p"
    )
    inner_max = body(inner.format("(MAX(?c) AS ?n)", "GROUP BY ?p ?b"), answer="value")
    inner_top = body(inner.format("(?c AS ?n)", "ORDER BY DESC(?c) LIMIT 1"), answer="value")
    assert (
        inner_max["superlative"] == inner_top["superlative"] == ["1:max"]
    )  # a step, not the answer's ordering
    assert inner_max != most
    top3 = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } ORDER BY DESC(?x) LIMIT 3", answer="set")
    second = body("SELECT ?p ?x WHERE { ?p kgl:a ?x } ORDER BY ?x LIMIT 1 OFFSET 1", answer="value")
    assert top3["superlative"] == ["top:max"]
    assert second["superlative"] == ["rank:min"]


ROLE_BODY = (
    "?p kgl:hasParticipation ?part . ?part kgl:participationRole kgv:role-{} ; kgl:orgMention ?m . "
    "?m kgl:resolvedTo ?o"
)
MILESTONE_BODY = "?p kgl:hasMilestone ?ms . ?ms kgl:milestoneType kgv:milestone-{} ; kgl:milestoneDate ?d"


def test_the_role_shortcuts_and_their_rule_body_are_one_class() -> None:
    """D-024 Q1: every role shortcut, and the participation body it is built from, is ``class:role``."""
    shapes = {
        sig(f"SELECT ?p ?o WHERE {{ ?p kgl:{n} ?o }}", answer="set") for n in ("implementedBy", "financedBy")
    }
    shapes.add(sig(f"SELECT ?p ?o WHERE {{ {ROLE_BODY.format('cofinancier')} }}", answer="set"))
    shapes.add(sig(f"SELECT ?p ?o WHERE {{ {ROLE_BODY.format('lender')} }}", answer="set"))
    path = "?p kgl:hasParticipation ?part . ?part kgl:participationRole kgv:role-borrower ; "
    shapes.add(sig(f"SELECT ?p ?o WHERE {{ {path} kgl:orgMention/kgl:resolvedTo ?o }}", answer="set"))
    assert len(shapes) == 1
    assert json.loads(shapes.pop())["predicates"] == ["class:role"]


def test_the_date_shortcuts_and_their_rule_body_are_one_class() -> None:
    shapes = {
        sig(f"SELECT ?p ?d WHERE {{ ?p kgl:{n} ?d }}", answer="value")
        for n in ("approvalDate", "closingDate")
    }
    shapes.add(sig(f"SELECT ?p ?d WHERE {{ {MILESTONE_BODY.format('end-actual')} }}", answer="value"))
    assert len(shapes) == 1
    assert json.loads(shapes.pop())["predicates"] == ["class:date"]


def test_a_partial_body_keeps_its_predicates_with_its_constant_as_a_class() -> None:
    """A participation read for the printed name (no ``resolvedTo``) is not a role shortcut."""
    named = (
        "?p kgl:hasParticipation ?part . ?part kgl:participationRole kgv:role-{} ; kgl:orgMention ?m . "
        "?m kgl:mentionName ?o"
    )
    lender = body(f"SELECT ?p ?o WHERE {{ {named.format('lender')} }}", answer="set")
    assert lender == body(f"SELECT ?p ?o WHERE {{ {named.format('borrower')} }}", answer="set")
    assert "class:role" not in lender["predicates"]
    assert f"<{KGL.mentionName}>" in lender["predicates"]
    assert lender["constants"] == ["const:role"]
    milestone = body(
        "SELECT ?p ?t WHERE { ?p kgl:hasMilestone ?ms . ?ms kgl:milestoneType kgv:milestone-approval }"
    )
    assert milestone["constants"] == ["const:milestone"]
    assert "class:date" not in milestone["predicates"]
    any_role = body(
        "SELECT ?p ?o WHERE { ?p kgl:hasParticipation ?part . ?part kgl:participationRole ?r ; "
        "kgl:orgMention/kgl:resolvedTo ?o }",
        answer="set",
    )
    assert "class:role" not in any_role["predicates"]  # a variable role is no rule body


def test_a_body_is_one_only_if_its_chain_connects() -> None:
    """A sequence path is expanded through fresh nodes: ``resolvedTo`` must hang off the mention, not the
    participation."""
    loose = body(
        "SELECT ?p ?o WHERE { ?p kgl:hasParticipation ?part . ?part kgl:participationRole kgv:role-lender ; "
        "kgl:orgMention/kgl:mentionName ?n ; kgl:resolvedTo ?o }",
        answer="set",
    )
    assert "class:role" not in loose["predicates"]


def test_two_role_bodies_are_two_and_differ_from_one() -> None:
    one = sig(f"SELECT ?p ?o WHERE {{ {ROLE_BODY.format('lender')} }}", answer="set")
    two = sig(
        "SELECT ?p ?o WHERE { ?p kgl:financedBy ?o ; kgl:hasParticipation ?x . ?x kgl:participationRole "
        "kgv:role-borrower ; kgl:orgMention ?y . ?y kgl:resolvedTo ?b }",
        answer="set",
    )
    assert one != two
    assert json.loads(two)["predicates"] == ["class:role", "class:role"]


def test_sector_theme_and_classification_stay_apart() -> None:
    names = ("hasSector", "hasTheme", "correspondsTo", "hasClassification", "classifiedAs")
    assert len({sig(f"SELECT ?p ?o WHERE {{ ?p kgl:{n} ?o }}", answer="set") for n in names}) == len(names)


def test_the_class_map_is_the_ontology_s_shortcut_mappings() -> None:
    """A change to schemes.ttl must be a decision about the signature too."""
    g = Graph()
    g.parse(Path(__file__).resolve().parents[1] / "ontology" / "vocab" / "schemes.ttl")
    declared = {
        kind: ({str(s) for s in g.subjects(RDF.type, KGL[kind]) if (s, KGL.shortcutProperty, None) in g})
        for kind in ("OrganisationRole", "MilestoneType")
    }
    shortcuts = {
        kind: {str(o) for s in g.subjects(RDF.type, KGL[kind]) for o in g.objects(s, KGL.shortcutProperty)}
        for kind in ("OrganisationRole", "MilestoneType")
    }
    assert declared == {"OrganisationRole": ROLES, "MilestoneType": MILESTONES}
    assert shortcuts == {"OrganisationRole": ROLE_SHORTCUTS, "MilestoneType": DATE_SHORTCUTS}


def test_the_category_qualifier_slots_and_answer_are_part_of_it() -> None:
    q = GROUPED.format("?p kgl:a ?c")
    base = signature(K + q, category="d", slot_types=["concept"], answer="count")
    assert base != signature(K + q, category="d", slot_types=["concept"], answer="count", qualifier="d2/dac")
    assert base != signature(K + q, category="c", slot_types=["concept"], answer="count")
    assert base != signature(K + q, category="d", slot_types=["country"], answer="count")
    assert base != signature(K + q, category="d", slot_types=["concept"], answer="set")
    assert signature(K + q, category="d", slot_types=["a", "b"], answer="count") == signature(
        K + q, category="d", slot_types=["b", "a"], answer="count"
    )
    assert len(base.digest) == 64


def test_a_query_that_does_not_parse_or_has_no_pattern_is_refused() -> None:
    with pytest.raises(SignatureError, match="does not parse"):
        sig("SELECT WHERE {")
    with pytest.raises(SignatureError, match="no triple pattern"):
        sig("SELECT ?x WHERE { BIND(1 AS ?x) }")


def test_literal_free() -> None:
    assert literal_free(K + "SELECT ?p WHERE { ?p kgl:a ?c }")
    assert not literal_free(K + 'SELECT ?p WHERE { ?p kgl:a "P123" }')
