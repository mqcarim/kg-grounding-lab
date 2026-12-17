"""The Links accessor and the tags derived from its log (D-022 F1, D-024 Q3 to Q5; FEASIBILITY.md 6)."""

from __future__ import annotations

import pytest

from kglab.build import IATI_REF_METHOD, SOURCE_METHOD, MentionRow
from kglab.feasibility import links as lk
from kglab.feasibility import tags
from kglab.feasibility.standins import Item
from kglab.organisations import Organisation, Registry
from kglab.tables import Tables

TABLES = Tables((), (), (), "")
REGISTRY = Registry(
    (
        Organisation("afdb", "African Development Bank", (), ("46002",), "afdb", ("afdb",)),
        Organisation("ida", "IDA", (), (), "world-bank", (), part_of="world-bank"),
    ),
    (),
    frozenset(),
)
GROUPS = frozenset({"afdb", "er/r-group"})


def _row(
    mention: str, project: str, role: str, record: str, exact: tuple[str, str] | None = None
) -> MentionRow:
    return MentionRow(mention, project, role, f"name {mention}", None, exact, record)


ROWS = [
    _row("p1-1", "p1", "lender", "r-a", ("afdb", IATI_REF_METHOD)),
    _row("p1-2", "p1", "cofinancier", "r-b"),  # resolver: afdb's cluster (Q4)
    _row("p2-1", "p2", "cofinancier", "r-c"),  # resolver: a merge group
    _row("p2-2", "p2", "implementing", "r-d"),  # resolver: unmerged
    _row("p3-1", "p3", "implementing", "r-e"),  # the resolver never saw it
    _row("p3-2", "p3", "lender", "r-f", ("ida", SOURCE_METHOD)),
]
RESOLVER = {"r-a": "er/r-wrong", "r-b": "afdb", "r-c": "er/r-group", "r-d": "er/r-single"}


def links() -> lk.Links:
    return lk.from_rows(
        TABLES,
        REGISTRY,
        rows=ROWS,
        resolver=RESOLVER,
        decisions={"wb-sector-AB": "dac5:31110", "wb-sector-LZ": "none", "wb-theme-1": "dac3:151"},
        pairs={"c-1": (("p1",), ("p2", "p9"))},
        merge_groups=GROUPS,
        shown={"c-2": (("p3",), ("p1",))},
    )


def need(found: lk.Links) -> tags.Requirement:
    return tags.derive(found.log, merge_groups=GROUPS, registry_ids=found.registry_ids)


def test_a_mention_carries_what_the_record_prints_and_no_link() -> None:
    found = links()
    assert [m.id for m in found.mentions("p1")] == ["p1-1", "p1-2"]
    assert not hasattr(found.mentions("p1")[0], "organisation")
    assert found.mentions("nowhere") == ()
    assert found.log == ()


def test_an_exact_rule_wins_over_the_resolver_as_in_the_build() -> None:
    found = links()
    assert found.organisation(found.mentions("p1")[0]) == "afdb"
    assert found.log == (lk.Lookup("exact", "afdb", "p1-1"),)


def test_every_read_is_logged_and_begin_empties_the_log() -> None:
    found = links()
    m = found.mentions("p2")[1]
    assert found.organisation(m) == "er/r-single"
    assert found.organisation(m) == "er/r-single"  # no cache: a second read is logged again
    assert found.log == (lk.Lookup("resolver", "er/r-single", "p2-2"),) * 2
    found.begin()
    assert not found.log


def test_a_mention_the_resolver_never_saw_is_unresolved_and_needs_nothing() -> None:
    found = links()
    assert found.organisation(found.mentions("p3")[0]) is None
    assert found.log == (lk.Lookup("unresolved", "p3-1"),)
    assert need(found) == tags.Requirement(frozenset({"none"}), frozenset())


def test_an_exact_link_or_a_parent_is_registry_exact_with_no_item() -> None:
    found = links()
    found.organisation(found.mentions("p3")[1])
    assert need(found) == tags.Requirement(frozenset({"registry-exact"}), frozenset())
    found.begin()
    assert found.part_of("ida") == "world-bank"
    assert found.log == (lk.Lookup("part-of", "ida"),)
    assert need(found) == tags.Requirement(frozenset({"registry-exact"}), frozenset())
    with pytest.raises(lk.LinksError):
        found.part_of("er/r-group")


def test_a_merge_group_needs_its_group() -> None:
    found = links()
    found.organisation(found.mentions("p2")[0])
    assert need(found) == tags.Requirement(frozenset({"er-verified"}), frozenset({Item("er", "er/r-group")}))


def test_an_unmerged_organisation_needs_its_anchor_whatever_the_answer() -> None:
    """D-026 G-org: the line of D-024 Q3 "unmerged members need nothing" is amended."""
    found = links()
    found.organisation(found.mentions("p2")[1])
    assert need(found) == tags.Requirement(
        frozenset({"er-verified"}), frozenset({Item("anchor", "er/r-single")})
    )


def test_a_registry_organisations_mentions_add_its_group_only_where_the_resolver_reached_it() -> None:
    found = links()
    lenders = found.mentions_of("afdb", role="lender")
    assert [m.id for m in lenders] == ["p1-1"]
    assert need(found) == tags.Requirement(frozenset({"registry-exact"}), frozenset())
    found.begin()
    every = found.mentions_of("afdb")
    assert [m.id for m in every] == ["p1-1", "p1-2"]
    assert need(found) == tags.Requirement(
        frozenset({"registry-exact", "er-verified"}), frozenset({Item("er", "afdb")})
    )
    found.begin()
    assert found.mentions_of("afdb", projects=["p2"]) == ()
    assert need(found).items == frozenset()


def test_any_other_organisations_mentions_need_its_anchor_which_covers_its_group() -> None:
    found = links()
    assert [m.id for m in found.mentions_of("er/r-group")] == ["p2-1"]
    assert need(found) == tags.Requirement(
        frozenset({"er-verified"}), frozenset({Item("anchor", "er/r-group")})
    )
    with pytest.raises(lk.LinksError, match="no link resolves"):
        found.mentions_of("er/r-nobody")


def test_a_registry_organisation_no_link_reaches_has_no_mentions_and_is_no_error() -> None:
    registry = Registry(
        (*REGISTRY.organisations, Organisation("ebrd", "EBRD", (), (), "ebrd", ())), (), frozenset()
    )
    found = lk.from_rows(
        TABLES, registry, rows=ROWS, resolver=RESOLVER, decisions={}, pairs={}, merge_groups=GROUPS
    )
    assert "ebrd" not in found.known
    assert found.mentions_of("ebrd") == ()
    assert need(found) == tags.Requirement(frozenset({"registry-exact"}), frozenset())


def test_a_decision_is_a_lookup_whether_a_link_or_a_non_link() -> None:
    found = links()
    assert found.decision("wb-sector-AB") == ("closeMatch", "dac5-31110")
    assert found.decision("wb-sector-LZ") is None
    assert found.decision("wb-theme-1") == ("broadMatch", "dac3-151")
    assert need(found) == tags.Requirement(
        frozenset({"enrich-verified"}),
        frozenset(
            {Item("enrich", "wb-sector-AB"), Item("enrich", "wb-sector-LZ"), Item("enrich", "wb-theme-1")}
        ),
    )
    with pytest.raises(lk.LinksError, match="no D-014 decision"):
        found.decision("wb-sector-ZZ")


def test_a_reverse_lookup_reads_every_decision_of_its_taxonomy() -> None:
    found = links()
    assert found.decisions("wb-sector-") == {
        "wb-sector-AB": ("closeMatch", "dac5-31110"),
        "wb-sector-LZ": None,
    }
    assert {x.key for x in found.log} == {"wb-sector-AB", "wb-sector-LZ"}


def test_a_match_reads_the_accepted_pairs_either_way_round() -> None:
    found = links()
    assert found.matches("p9") == ("p1",)
    assert need(found) == tags.Requirement(frozenset({"census-verified"}), frozenset({Item("census", "c-1")}))


def test_every_pair_the_census_pack_shows_is_logged_and_only_an_accepted_one_matches() -> None:
    """D-026 R2: p3's only pair is a review pair or near miss, so "p3 matches nothing" needs its verdict."""
    found = links()
    assert found.matches("p1") == ("p2", "p9")
    assert {x.key for x in found.log} == {"c-1", "c-2"}
    found.begin()
    assert found.matches("p3") == ()
    assert need(found) == tags.Requirement(frozenset({"census-verified"}), frozenset({Item("census", "c-2")}))


GOLD = """PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX org: <http://www.w3.org/ns/org#>
SELECT ?p WHERE {{ {body} }}"""


@pytest.mark.parametrize(
    ("body", "minimum"),
    [
        ("?p kgl:hasStatus ?s", []),
        ("?p kgl:coFinancedBy ?o", [{"registry-exact", "er-verified"}]),
        ("?p kgl:hasParticipation/kgl:orgMention/kgl:resolvedTo ?o", [{"registry-exact", "er-verified"}]),
        ("?o org:subOrganizationOf ?p", [{"registry-exact"}]),
        (
            "?p kgl:hasSector ?s FILTER EXISTS { ?s skos:closeMatch|skos:broadMatch ?d }",
            [{"enrich-verified"}],
        ),
        ("?p kgl:x ?q FILTER NOT EXISTS { ?p ^kgl:correspondsTo ?r }", [{"census-verified"}]),
        (
            "{ SELECT ?p WHERE { ?p kgl:implementedBy ?o } } MINUS { ?p (skos:broadMatch)* ?z }",
            [{"registry-exact", "er-verified"}, {"enrich-verified"}],
        ),
    ],
)
def test_the_link_predicates_of_a_gold_query_imply_a_minimum(body: str, minimum: list[set[str]]) -> None:
    assert tags.minimum(GOLD.format(body=body)) == [frozenset(m) for m in minimum]


def test_the_static_guard_fails_a_twin_that_never_looked_up_a_layer_its_query_reads() -> None:
    gold = GOLD.format(body="?p kgl:hasSector/skos:closeMatch ?d")
    with pytest.raises(tags.TagError, match="enrich-verified"):
        tags.static_guard(gold, tags.Requirement(frozenset({"none"}), frozenset()))
    tags.static_guard(gold, tags.Requirement(frozenset({"enrich-verified"}), frozenset()))
    tags.static_guard(
        GOLD.format(body="?p kgl:hasStatus ?s"), tags.Requirement(frozenset({"none"}), frozenset())
    )


def test_a_requirement_prints_sorted() -> None:
    r = tags.Requirement(
        frozenset({"er-verified", "census-verified"}), frozenset({Item("er", "b"), Item("anchor", "a")})
    )
    assert r.sorted_tags == ["census-verified", "er-verified"]
    assert r.sorted_items == ["anchor:a", "er:b"]


def test_a_scenario_view_keeps_the_exact_links_and_only_its_items_stand_ins() -> None:
    full = links()
    bare = full.only(())
    p1, p2 = bare.mentions("p1"), bare.mentions("p2")
    assert bare.organisation(p1[0]) == "afdb"  # exact
    assert bare.organisation(p1[1]) is None  # a resolver link, not stood in
    assert bare.decision("wb-sector-AB") is None  # unverified: absent, as a non-link is
    assert bare.matches("p1") == ()
    assert {x.key for x in bare.log if x.kind == "match"} == {
        "c-1",
        "c-2",
    }  # an unverified pair: logged, no match
    assert bare.mentions_of("er/r-group") == ()  # known to the full accessor: no error
    some = full.only([Item("er", "er/r-group"), Item("enrich", "wb-sector-AB"), Item("census", "c-1")])
    assert some.organisation(p2[0]) == "er/r-group"
    assert some.organisation(p2[1]) is None
    assert some.decision("wb-sector-AB") == ("closeMatch", "dac5-31110")
    assert some.matches("p1") == ("p2", "p9")
    assert full.only([Item("anchor", "er/r-single")]).organisation(p2[1]) == "er/r-single"
    shown = full.only([Item("census", "c-1"), Item("census", "c-2")])
    assert shown.matches("p3") == ()  # a shown pair stays no match, even when its item is present


def test_iris_finds_every_iri_wherever_the_query_names_it() -> None:
    """D-027, B3 reads a (d) template's side from the IRIs its gold query names, by any declared prefix."""
    q = (
        "SELECT ?x WHERE { ?x skos:inScheme kgv:dac5 ; (kgl:hasTheme/skos:broader)* ?t ."
        " VALUES ?t { kgv:t-1 } FILTER(?x != kgv:wb-sector) FILTER NOT EXISTS { ?x kgl:partOf kgv:dac3 } }"
    )
    kgv, kgl = "https://w3id.org/kg-grounding-lab/vocab/", "https://w3id.org/kg-grounding-lab/ont#"
    assert tags.iris(q) >= {f"{kgv}dac5", f"{kgv}t-1", f"{kgv}wb-sector", f"{kgv}dac3", f"{kgl}hasTheme"}
    assert f"{kgl}partOf" in tags.iris(q)
