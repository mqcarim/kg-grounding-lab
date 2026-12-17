"""Instances and their checks (FEASIBILITY.md section 4) on a fixture world: three projects in a dev and a
test country, three organisations the resolver made and one exact link."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import gold_dataset, materialise
from kglab.build import SOURCE_METHOD, MentionRow
from kglab.feasibility import doccheck, layered, surfaces, tags
from kglab.feasibility import headings as hd
from kglab.feasibility import instances as fi
from kglab.feasibility import links as lk
from kglab.feasibility import standins as si
from kglab.feasibility import templates as tp
from kglab.feasibility.answers import TwinAnswer
from kglab.feasibility.instances import FullGraph, FullGraphFlag
from kglab.feasibility.split import concept_side
from kglab.namespaces import DOCUMENT, ER_GRAPH, GRAPH, KGL, KGV, ORGANISATION, PROJECT
from kglab.organisations import Organisation, Registry
from kglab.tables import Tables

SRC, ER = ox.NamedNode(str(GRAPH["source-test"])), ox.NamedNode(str(ER_GRAPH))
EXACT = ox.NamedNode(gold_dataset.LINKS_EXACT)
SKOS, DCT = "http://www.w3.org/2004/02/skos/core#", "http://purl.org/dc/terms/"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
#: project, country, title, mentions (id, role, name, organisation, exact)
WORLD = [
    ("wb-P1", "KEN", "Water One", [("a", "lender", "IBRD", "world-bank", True),
                                   ("b", "cofinancier", "Fund 2", "er/r-2", False),
                                   ("c", "implementing", "Agency 1", "er/r-1", False)]),
    ("wb-P2", "UGA", "Water One", [("d", "cofinancier", "Fund Two", "er/r-2", False),
                                   ("e", "implementing", "Agency 3", "er/r-3", False)]),
    ("wb-P3", "UGA", "Roads", [("f", "implementing", "Agency One", "er/r-1", False)]),
]  # fmt: skip
LABELS = {"er/r-1": "Agency One", "er/r-2": "Fund Two", "er/r-3": "Agency Three", "world-bank": "World Bank"}


def n(iri: object) -> ox.NamedNode:
    return ox.NamedNode(str(iri))


def kgl(term: str) -> ox.NamedNode:
    return n(KGL[term])


def mention(m: str) -> ox.NamedNode:
    return n(f"https://w3id.org/kg-grounding-lab/id/mention/{m}")


def _world() -> tuple[list[ox.Quad], si.StandIns, list[MentionRow]]:
    gold: list[ox.Quad] = []
    rows: list[MentionRow] = []
    er: dict[si.Item, list[ox.Quad]] = {}
    for role in ("lender", "cofinancier", "implementing"):
        prop = {"lender": "financedBy", "cofinancier": "coFinancedBy", "implementing": "implementedBy"}[role]
        gold.append(ox.Quad(n(KGV[f"role-{role}"]), kgl("shortcutProperty"), kgl(prop), SRC))
    for country, label in (("KEN", "Kenya"), ("UGA", "Uganda")):
        c = n(KGV[f"country-{country}"])
        gold += [
            ox.Quad(c, RDF_TYPE, kgl("Country"), SRC),
            ox.Quad(c, n(SKOS + "prefLabel"), ox.Literal(label), SRC),
        ]
    for project, country, title, mentions in WORLD:
        p = n(PROJECT[project])
        gold += [
            ox.Quad(p, RDF_TYPE, kgl("Project"), SRC),
            ox.Quad(p, n(DCT + "identifier"), ox.Literal(project.removeprefix("wb-")), SRC),
            ox.Quad(p, n(DCT + "title"), ox.Literal(title), SRC),
            ox.Quad(p, kgl("locatedIn"), n(KGV[f"country-{country}"]), SRC),
        ]
        for m, role, name, org, exact in mentions:
            part = n(f"https://example.org/part/{m}")
            gold += [
                ox.Quad(p, kgl("hasParticipation"), part, SRC),
                ox.Quad(part, kgl("participationRole"), n(KGV[f"role-{role}"]), SRC),
                ox.Quad(part, kgl("orgMention"), mention(m), SRC),
                ox.Quad(mention(m), kgl("mentionName"), ox.Literal(name), SRC),
            ]
            link = ox.Quad(mention(m), kgl("resolvedTo"), n(ORGANISATION[org]), EXACT if exact else ER)
            if exact:
                gold.append(link)
            else:
                er.setdefault(si.Item("er", org), []).append(link)
            rows.append(
                MentionRow(m, project, role, name, None, (org, SOURCE_METHOD) if exact else None, f"r-{m}")
            )
    for org, label in LABELS.items():
        quads = [ox.Quad(n(ORGANISATION[org]), RDF_TYPE, kgl("Organisation"), ER),
                 ox.Quad(n(ORGANISATION[org]), n(SKOS + "prefLabel"), ox.Literal(label), ER)]  # fmt: skip
        if org == "world-bank":
            gold += [ox.Quad(q.subject, q.predicate, q.object, EXACT) for q in quads]
        else:
            er[si.Item("er", org)] += quads
    store = ox.Store()
    store.extend(gold)
    materialise.materialise(store, into=gold_dataset.GOLD_INFERRED)
    return list(store), si.assemble_items(er, frozenset({"er/r-1", "er/r-2"})), rows


REGISTRY = Registry(
    (Organisation("world-bank", "World Bank", (), (), "world-bank", ("worldbank",)),), (), frozenset()
)
SIDES = fi.Sides(
    frozenset({"KEN"}),
    {"wb-P1": "dev", "wb-P2": "test", "wb-P3": "test"},
    frozenset(),
    {},
    {},
    {"er/r-1": "both", "er/r-2": "both", "er/r-3": "test", "world-bank": "both"},
    frozenset({"KEN", "UGA"}),
)


NO_DOCUMENTS = doccheck.DocumentCheck(frozenset(), {}, {}, {})


def _context(twins: Mapping[str, fi.Twin], full_graph: fi.FullGraph | None = None) -> fi.Context:
    gold, stand, rows = _world()
    store = layered.build(gold, stand)
    every = frozenset(stand.quads)
    links = lk.from_rows(
        Tables((), (), (), ""),
        REGISTRY,
        rows=rows,
        resolver={f"r-{m}": org for _p, _c, _t, ms in WORLD for m, _r, _n, org, exact in ms if not exact},
        decisions={},
        pairs={},
        merge_groups=stand.merge_groups,
    )
    found = surfaces.Surfaces(lambda q: store.query(q, every))
    return fi.Context(store, links, found, SIDES, twins, every, full_graph, NO_DOCUMENTS)


HEAD = "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>\n"
COFINANCIERS = HEAD + "SELECT ?project ?answer WHERE { ?project kgl:coFinancedBy ?answer }"
PROJECTS = HEAD + "SELECT ?project WHERE { ?project a kgl:Project }"


F_FIELDS = """document_patterns = ['co-financ']
answerable = "none"
answerable_reason = "a fixture"
neighbour = "none"
neighbour_reason = "a fixture"
"""


def template(tmp_path: Path, name: str, **changes: object) -> tp.Template:
    data: dict[str, object] = {
        "category": "b",
        "frame": "Which organisations co-finance project {project}?",
        "answer": "set",
        "cap": 3,
        "python": "cofinanciers",
        "surface": "id",
        "gold": COFINANCIERS,
        "candidates": PROJECTS,
        "superlative": "",
    } | changes
    folder = tmp_path / str(data["category"])
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.toml"
    path.write_text(
        f'''id = "{name}"
family = "{name}"
category = "{data["category"]}"
absence = "{"absent-from-corpus" if data["category"] == "f" else ""}"
cq = "{data.get("cq", "")}"
frame = "{data["frame"]}"
answer = "{data["answer"]}"
superlative = "{data["superlative"]}"
cap = {data["cap"]}
fact_sheet = true
python = "{data["python"]}"
{F_FIELDS if data["category"] == "f" else ""}

[[slots]]
name = "project"
type = "project"
surface = "{data["surface"]}"

[sparql]
candidates = """{data["candidates"]}"""
gold = """{data["gold"]}"""
''',
        encoding="utf-8",
    )
    return tp.load(path)


def cofinanciers(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = {links.organisation(m) for m in links.mentions(slots["project"]) if m.role == "cofinancier"}
    return TwinAnswer(frozenset(o for o in found if o is not None))


def outcomes(t: tp.Template, ctx: fi.Context, family_side: str = "dev") -> dict[str, fi.Outcome]:
    return {
        dict(o.slots)["project"]: o
        for o in (fi.evaluate(t, b, family_side, ctx) for b in fi.candidates(t, ctx))  # type: ignore[arg-type]
    }


def test_an_instance_passes_every_check_and_carries_its_tags_and_items(tmp_path: Path) -> None:
    ctx = _context({"cofinanciers": cofinanciers})
    found = outcomes(template(tmp_path, "b-cofinanciers"), ctx)
    assert found["wb-P1"] == fi.Outcome(
        "b-cofinanciers", (("project", "wb-P1"),), None, ("er-verified",), ("er:er/r-2",)
    )
    assert found["wb-P2"].failed == "split"  # a test project in a dev family
    assert found["wb-P3"].failed == "answer"  # no co-financier
    assert outcomes(template(tmp_path, "b-cofinanciers"), ctx, "test")["wb-P2"].ok


def test_a_title_two_projects_share_fails_the_surface_check(tmp_path: Path) -> None:
    ctx = _context({"cofinanciers": cofinanciers})
    found = outcomes(template(tmp_path, "b-by-title", surface="title"), ctx)
    assert found["wb-P1"].failed == "surface"
    assert found["wb-P2"].failed == "surface"


def test_a_twin_that_disagrees_or_reads_less_than_its_query_fails(tmp_path: Path) -> None:
    def wrong(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(cofinanciers(links, slots).answer | {"er/r-9"})

    def blind(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(frozenset({"er/r-2"}))  # the right answer, with no lookup

    def registry_only(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        links.mentions_of("world-bank")  # a lookup, but not of the link the answer needs
        return TwinAnswer(frozenset({"er/r-2"}))

    ctx = _context({"wrong": wrong, "blind": blind, "registry_only": registry_only})
    assert outcomes(template(tmp_path, "b-wrong", python="wrong"), ctx)["wb-P1"].failed == "agree"
    assert outcomes(template(tmp_path, "b-blind", python="blind"), ctx)["wb-P1"].failed == "guard"
    assert outcomes(template(tmp_path, "b-reg", python="registry_only"), ctx)["wb-P1"].failed == "guard"
    with pytest.raises(fi.InstanceError, match="no Python twin"):
        outcomes(template(tmp_path, "b-missing", python="missing"), ctx)


def test_a_cap_a_whole_population_a_tie_and_two_currencies_fail(tmp_path: Path) -> None:
    def whole(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        answer = cofinanciers(links, slots).answer
        return TwinAnswer(answer, population=answer)

    def tied(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(cofinanciers(links, slots).answer, tie=True)

    def mixed(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(cofinanciers(links, slots).answer, currencies=frozenset({"USD", "EUR"}))

    ctx = _context({"cofinanciers": cofinanciers, "whole": whole, "tied": tied, "mixed": mixed})
    implementers = (
        HEAD + "SELECT ?project ?answer WHERE { ?project kgl:implementedBy|kgl:coFinancedBy ?answer }"
    )
    assert outcomes(template(tmp_path, "b-cap", cap=1, gold=implementers), ctx)["wb-P1"].failed == "answer"
    assert outcomes(template(tmp_path, "b-whole", python="whole"), ctx)["wb-P1"].failed == "population"
    found = outcomes(
        template(tmp_path, "b-tied", python="tied", answer="value", cap=1, superlative="max"), ctx
    )
    assert found["wb-P1"].failed == "tie-currency"
    assert outcomes(template(tmp_path, "b-tied-plain", python="tied"), ctx)["wb-P1"].ok  # no superlative
    found = outcomes(template(tmp_path, "b-sum", python="mixed", answer="sum", cap=1), ctx)
    assert found["wb-P1"].failed == "tie-currency"


def test_an_organisation_spanning_both_sides_never_fills_an_aggregates_slot() -> None:
    t = tp.Template(
        "b-x", "b-x", "b", "", "", "", "", False, "{org} {country}", "count", "", "", "", 1, True, "x",
        (tp.Slot("org", "organisation", "name"), tp.Slot("country", "country", "name")),
        "", "", Path("b-x.toml"),
    )  # fmt: skip
    assert not fi.side(t, {"org": "er/r-1", "country": "country-UGA"}, SIDES, "test")
    value = replace(t, answer="value")
    assert fi.side(value, {"org": "er/r-1", "country": "country-UGA"}, SIDES, "test")
    assert not fi.side(
        value, {"org": "er/r-1", "country": "country-KEN"}, SIDES, "test"
    )  # beside a test country only
    assert not fi.side(value, {"org": "er/r-1", "country": "country-KEN"}, SIDES, "dev")
    alone = replace(value, slots=(tp.Slot("org", "organisation", "name"),), frame="{org}")
    assert not fi.side(alone, {"org": "er/r-1"}, SIDES, "test")  # no test country to scope it
    assert fi.side(alone, {"org": "er/r-3"}, SIDES, "test")
    # a country outside the study has no side: the study-country check fails it first (D-027, B1)
    third = replace(t, answer="value", slots=(tp.Slot("org", "organisation", "name"), *t.slots[1:]))
    assert fi.in_study(third, {"org": "er/r-3", "country": "country-UGA"}, SIDES.study_countries)
    assert fi.side(third, {"org": "er/r-3", "country": "country-UGA"}, SIDES, "test")
    assert not fi.in_study(third, {"org": "er/r-3", "country": "country-TZA"}, SIDES.study_countries)
    assert fi.in_study(alone, {"org": "er/r-1"}, SIDES.study_countries)  # no country slot: nothing to fail
    with pytest.raises(fi.InstanceError, match="not a study country"):
        fi.side(third, {"org": "er/r-3", "country": "country-TZA"}, SIDES, "dev")


def test_a_concept_follows_its_country_or_splits_by_its_digest() -> None:
    t = tp.Template(
        "c-x", "c-x", "c", "", "", "", "", False, "{sector}", "count", "", "", "", 1, True, "x",
        (tp.Slot("sector", "concept:sector", "name"),), "", "", Path("c-x.toml"),
    )  # fmt: skip
    assert fi.side(t, {"sector": "wb-sector-AB"}, SIDES, concept_side("wb-sector", "AB"))
    assert fi.concept_scheme("dac5-31110") == ("dac5", "31110")
    with pytest.raises(fi.InstanceError):
        fi.concept_scheme("country-KEN")


def test_an_absence_holds_on_bare_gold_on_the_stand_ins_and_on_the_full_graph(tmp_path: Path) -> None:
    def none(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return cofinanciers(links, slots)

    def empty(_query: str, _bound: object, _gold: frozenset[str]) -> FullGraphFlag:
        return "nothing"

    def not_empty(_query: str, _bound: object, _gold: frozenset[str]) -> FullGraphFlag:
        return "different"

    for flag, expected in ((empty, None), (not_empty, "full-graph")):
        ctx = _context({"none": none}, flag)
        t = template(tmp_path, "f-none", category="f", answer="absent", cap=1, python="none")
        found = outcomes(t, ctx, "test")
        assert found["wb-P3"].failed == expected
        assert found["wb-P2"].failed == "answer"  # it has a co-financier
    no_path = _context({"none": none})
    assert (
        outcomes(
            template(tmp_path, "f-none", category="f", answer="absent", cap=1, python="none"), no_path, "test"
        )["wb-P3"].failed
        == "full-graph"
    )


def test_an_absence_fails_where_its_anchors_documents_may_state_it(tmp_path: Path) -> None:
    """D-027, A2: a local document fails first, unread; then the patterns over the anchor's open text."""

    def none(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return cofinanciers(links, slots)

    def empty(_query: str, _bound: object, _gold: frozenset[str]) -> FullGraphFlag:
        return "nothing"

    t = template(tmp_path, "f-none", category="f", answer="absent", cap=1, python="none")
    ctx = _context({"none": none}, empty)
    stated = {"wb-P3": ("Its CO-FINANCING was agreed.",)}  # a pattern ignores case
    for check, expected in (
        (doccheck.DocumentCheck(frozenset({"wb-P3"}), stated, {}, {}), "local-document"),
        (doccheck.DocumentCheck(frozenset(), stated, {}, {}), "document"),
        (doccheck.DocumentCheck(frozenset(), {"wb-P3": ("Nothing on that.",)}, {}, {}), None),
        (
            doccheck.DocumentCheck(frozenset(), {}, {}, {"f-none": frozenset({("wb-P3", "wds-1", "c")})}),
            "document",
        ),
    ):
        found = outcomes(t, replace(ctx, document_check=check), "test")
        assert found["wb-P3"].failed == expected
        assert found["wb-P2"].failed == "answer"  # the checks before come first
    with pytest.raises(fi.InstanceError, match="document checks"):
        outcomes(t, replace(ctx, document_check=None), "test")
    b = template(tmp_path, "b-cofinanciers")
    assert outcomes(b, replace(_context({"cofinanciers": cofinanciers}), document_check=None))["wb-P1"].ok
    order = fi.CHECKS
    assert order.index("guard") + 1 == order.index("local-document") == order.index("document") - 1
    assert order.index("document") + 1 == order.index("study-country")


def test_a_candidates_row_must_bind_every_slot(tmp_path: Path) -> None:
    ctx = _context({"cofinanciers": cofinanciers})
    t = template(
        tmp_path,
        "b-unbound",
        candidates=HEAD + "SELECT ?project WHERE { OPTIONAL { ?x kgl:nothing ?project } }",
    )
    with pytest.raises(fi.InstanceError, match="does not bind"):
        fi.candidates(t, ctx)


UNRESOLVED = (
    HEAD
    + """SELECT ?project ?answer WHERE {
  ?project kgl:hasParticipation ?x . ?x kgl:orgMention ?answer FILTER NOT EXISTS { ?answer kgl:resolvedTo ?o }
}"""
)


def test_an_absence_must_hold_on_the_bare_gold_dataset_for_each_side(tmp_path: Path) -> None:
    def silent(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(frozenset())

    def unresolved(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(
            frozenset(m.id for m in links.mentions(slots["project"]) if links.organisation(m) is None)
        )

    ctx = _context({"silent": silent, "unresolved": unresolved}, flag("nothing"))
    # The query finds unresolved mentions on bare gold only; the twin says nothing anywhere.
    found = outcomes(template(tmp_path, "f-sparql", category="f", answer="absent", cap=1, python="silent",
                              gold=UNRESOLVED), ctx, "test")  # fmt: skip
    assert found["wb-P3"].failed == "answer"
    # The twin finds them on bare gold only; the query asks for something that never holds.
    never = HEAD + "SELECT ?project ?answer WHERE { ?project kgl:nothing ?answer }"
    found = outcomes(template(tmp_path, "f-python", category="f", answer="absent", cap=1, python="unresolved",
                              gold=never), ctx, "test")  # fmt: skip
    assert found["wb-P3"].failed == "answer"


def test_a_sum_needs_exactly_one_currency_and_at_most_one_measure(tmp_path: Path) -> None:
    def summed(currencies: frozenset[str], measures: frozenset[str]) -> fi.Twin:
        def twin(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
            return TwinAnswer(cofinanciers(links, slots).answer, currencies=currencies, measures=measures)

        return twin

    usd, two = frozenset({"USD"}), frozenset({"commitment", "disbursement"})
    ctx = _context({"none": summed(frozenset(), frozenset()), "one": summed(usd, frozenset({"commitment"})),
                    "two": summed(usd, two)})  # fmt: skip
    for name, expected in (("none", "tie-currency"), ("one", None), ("two", "tie-currency")):
        found = outcomes(template(tmp_path, f"b-sum-{name}", python=name, answer="sum", cap=1), ctx)
        assert found["wb-P1"].failed == expected, name


def test_a_count_of_the_whole_population_fails_by_its_members(tmp_path: Path) -> None:
    def counted(whole: bool) -> fi.Twin:
        def twin(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
            answer = cofinanciers(links, slots).answer
            members = frozenset({"wb-P1"})
            return TwinAnswer(answer, members=members, population=members if whole else members | {"wb-P2"})

        return twin

    ctx = _context({"whole": counted(True), "part": counted(False)})
    assert outcomes(template(tmp_path, "b-whole-count", python="whole"), ctx)["wb-P1"].failed == "population"
    assert outcomes(template(tmp_path, "b-part-count", python="part"), ctx)["wb-P1"].ok


def test_a_record_naming_both_sides_anchors_test_questions_beside_a_test_country() -> None:
    sides = replace(SIDES, mixed=frozenset({"wb-P1"}))
    assert sides.of("project", "wb-P1") == "both"
    assert sides.of("project", "wb-P2") == "test"
    assert sides.of("country", "country-KEN") == "dev"
    with pytest.raises(fi.InstanceError, match="no side"):
        sides.of("year", "2019")
    with pytest.raises(fi.InstanceError, match="not a study country"):
        sides.of("country", "country-TZA")


class _Printed:
    """Every slot value prints uniquely: the test is about the checks after the surface."""

    def unique(self, _type: str, _surface: str, _value: str) -> bool:
        return True


def test_a_country_outside_the_study_fails_its_own_check_just_before_the_split() -> None:
    """D-027, B1: on either side; a study country goes on to the split, which places it."""
    ctx = replace(_context({"cofinanciers": cofinanciers}), surfaces=_Printed())  # type: ignore[arg-type]
    gold = HEAD + "SELECT ?project ?country ?answer WHERE { ?project kgl:coFinancedBy ?answer }"
    t = tp.Template(
        "b-x", "b-x", "b", "", "", "", "", False, "{project} {country}", "set", "", "", "", 3, True,
        "cofinanciers", (tp.Slot("project", "project", "id"), tp.Slot("country", "country", "name")), "",
        gold, Path("b-x.toml"),
    )  # fmt: skip

    def failed(country: str, family_side: str) -> str | None:
        binding = {"project": n(PROJECT["wb-P1"]), "country": n(KGV[f"country-{country}"])}
        return fi.evaluate(t, binding, family_side, ctx).failed  # type: ignore[arg-type]

    assert failed("TZA", "dev") == failed("TZA", "test") == "study-country"
    assert failed("KEN", "dev") is None
    assert failed("UGA", "dev") == "split"
    assert fi.CHECKS.index("study-country") == fi.CHECKS.index("split") - 1


def test_an_answer_touches_the_dev_side_through_any_entity_not_on_the_test_side_alone() -> None:
    assert fi.touches_dev(frozenset({"er/r-2"}), SIDES)  # spans both sides
    assert fi.touches_dev(frozenset({"wb-P1"}), SIDES)  # a dev record
    assert fi.touches_dev(frozenset({"country-KEN"}), SIDES)  # a dev country
    assert not fi.touches_dev(frozenset({"er/r-3", "wb-P2", "country-UGA", "1500"}), SIDES)
    mixed = fi.Sides(frozenset(), {"wb-P9": "test"}, frozenset({"wb-P9"}), {}, {}, {}, frozenset())
    assert fi.touches_dev(frozenset({"wb-P9"}), mixed)


def test_a_test_instance_records_whether_it_touches_dev_and_a_cq_whether_the_full_graph_answers(
    tmp_path: Path,
) -> None:
    ctx = _context({"cofinanciers": cofinanciers}, flag("equal"))  # the full graph gives the gold answer
    plain = template(tmp_path, "b-cofinanciers")
    assert outcomes(plain, ctx, "test")["wb-P2"].touches_dev  # its co-financier spans both sides
    assert not outcomes(plain, ctx, "dev")["wb-P1"].touches_dev  # dev instances are not counted
    assert outcomes(plain, ctx, "test")["wb-P2"].full_graph == ""  # no competency question
    cq = template(tmp_path, "b-cq", cq="CQ02")
    assert outcomes(cq, ctx, "test")["wb-P2"].full_graph == "equal"
    for found in ("nothing", "different"):  # R11: only "equal" makes a full-graph instance
        assert (
            outcomes(cq, _context({"cofinanciers": cofinanciers}, flag(found)), "test")["wb-P2"].full_graph
            == found
        )
    assert outcomes(cq, _context({"cofinanciers": cofinanciers}), "test")["wb-P2"].full_graph == ""


def flag(value: FullGraphFlag) -> FullGraph:
    def path(_query: str, _bound: object, _gold: frozenset[str]) -> FullGraphFlag:
        return value

    return path


IMPLEMENTERS = HEAD + "SELECT ?project ?answer WHERE { ?project kgl:implementedBy ?answer }"
IMPLEMENTER_COUNT = HEAD + (
    "SELECT ?project (COUNT(DISTINCT ?o) AS ?answer)"
    " WHERE { ?project kgl:implementedBy ?o } GROUP BY ?project"
)


def implementers(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = {links.organisation(m) for m in links.mentions(slots["project"]) if m.role == "implementing"}
    return TwinAnswer(frozenset(o for o in found if o is not None))


def implementer_count(links: lk.Links, slots: Mapping[str, str]) -> TwinAnswer:
    members = implementers(links, slots).answer
    return TwinAnswer(frozenset({str(len(members))}) if members else frozenset(), members=members)


def test_a_set_or_count_through_resolved_to_with_an_unmerged_member_needs_its_anchor(tmp_path: Path) -> None:
    """D-026 G-org: wb-P2's implementer er/r-3 is a one-record cluster. Before D-026 its set and its count
    named no item, so the per-instance rerun dropped its link and both failed ``guard``; now they need
    ``anchor:er/r-3`` and pass."""
    ctx = _context({"implementers": implementers, "implementer_count": implementer_count})
    as_set = template(tmp_path, "b-implementers", gold=IMPLEMENTERS, python="implementers")
    as_count = template(
        tmp_path, "c-implementer-count", category="c", answer="count", cap=1, gold=IMPLEMENTER_COUNT,
        python="implementer_count", frame="How many organisations implement project {project}?",
    )  # fmt: skip
    for t in (as_set, as_count):
        found = outcomes(t, ctx, family_side="test")["wb-P2"]
        assert found.failed is None, t.id
        assert found.items == ("anchor:er/r-3",)
        assert found.tags == ("er-verified",)


def test_the_rerun_of_g7_gives_an_instances_answer_with_its_items_and_another_without(tmp_path: Path) -> None:
    ctx = _context({"cofinanciers": cofinanciers})
    t = template(tmp_path, "b-cofinanciers")
    found = outcomes(t, ctx)["wb-P1"]
    assert found.answer_digest == fi.answer_digest(frozenset({"er/r-2"}))
    rerun = fi.rerunner(ctx)
    every = frozenset(f"{i.layer}:{i.id}" for i in ctx.every)
    assert rerun(t, found.slots, every) == found.answer_digest
    assert rerun(t, found.slots, frozenset(found.items)) == found.answer_digest
    assert (
        rerun(t, found.slots, frozenset({"enrich:nothing-stands-in"})) != found.answer_digest
    )  # no stand-in: ignored
    assert (
        rerun(t, found.slots, frozenset({"anchor:er/r-2"})) == found.answer_digest
    )  # an anchor reads its er graph


def test_negates_finds_not_exists_minus_and_optional() -> None:
    head = "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ontology#> SELECT ?p WHERE "
    assert not tags.negates(head + "{ ?p kgl:a ?o }")
    assert tags.negates(head + "{ ?p kgl:a ?o FILTER NOT EXISTS { ?p kgl:b ?x } }")
    assert tags.negates(head + "{ ?p kgl:a ?o MINUS { ?p kgl:b ?x } }")
    assert tags.negates(head + "{ ?p kgl:a ?o OPTIONAL { ?p kgl:b ?x } }")
    assert not tags.negates(head + "{ ?p kgl:a ?o FILTER EXISTS { ?p kgl:b ?x } }")


class _Documents:
    """A store whose candidates are two documents: the (e) tests are about the checks, not the query."""

    def query(self, _query: str, _items: object, _bound: object = None) -> list[dict[str, ox.NamedNode]]:
        return [{"document": n(DOCUMENT[d])} for d in ("wds-1", "wds-2")]


E = tp.Template(
    "e-pid-x", "e-pid-x", "e", "", "", "", "", False, "{document}", "narrative", "", "", "", 1, False, "",
    (tp.Slot("document", "document", "reference"),), "SELECT ?document WHERE {}", "", Path("e-pid-x.toml"),
    doc_type="pid", kind="context-problem",
)  # fmt: skip
PID_STRATUM = hd.Stratum("pid", frozenset({"context-problem"}), frozenset({"context-problem"}), "", "")
STRATA = {"wds-1": PID_STRATUM, "wds-2": PID_STRATUM, "wds-3": replace(PID_STRATUM, doc_type="pad")}


def test_an_e_binding_is_checked_by_surface_heading_and_split_only() -> None:
    """D-027, A1.3: no gold query, no twin; an instance is an eligible anchor tagged none."""
    found = {"wds-1": frozenset({"context-problem"}), "wds-2": frozenset({"context-problem"})}
    sides = replace(SIDES, documents={"wds-1": "dev", "wds-2": "test"})
    stubs: dict[str, object] = {"layered": _Documents(), "surfaces": _Printed()}
    ctx = replace(_context({}), sides=sides, kinds=hd.Kinds(STRATA, found), **stubs)  # type: ignore[arg-type]
    bindings = fi.candidates(E, ctx)
    out = {dict(o.slots)["document"]: o for o in (fi.evaluate(E, b, "dev", ctx) for b in bindings)}
    assert out["wds-1"] == fi.Outcome("e-pid-x", (("document", "wds-1"),), None, ("none",))
    assert out["wds-2"] == fi.Outcome("e-pid-x", (("document", "wds-2"),), "split", ("none",))
    no_heading = replace(ctx, kinds=hd.Kinds(STRATA, {"wds-1": frozenset({"safeguards-design"})}))
    assert fi.evaluate(E, bindings[0], "dev", no_heading).failed == "heading"

    class _Unprinted(_Printed):
        def unique(self, _type: str, _surface: str, _value: str) -> bool:
            return False

    assert fi.evaluate(E, bindings[0], "dev", replace(ctx, surfaces=_Unprinted())).failed == "surface"  # type: ignore[arg-type]
    assert fi.CHECKS.index("surface") + 1 == fi.CHECKS.index("heading")


def test_an_e_template_stops_the_run_unless_its_candidates_are_its_stratum() -> None:
    """D-027, A1.2: repeated at every run; any difference is an error."""
    ctx = replace(_context({}), layered=_Documents(), kinds=hd.Kinds(STRATA, {}))  # type: ignore[arg-type]
    assert len(fi.candidates(E, ctx)) == 2
    for strata in ({"wds-1": PID_STRATUM}, STRATA | {"wds-4": PID_STRATUM}):
        with pytest.raises(fi.InstanceError, match="not the documents of its stratum"):
            fi.candidates(E, replace(ctx, kinds=hd.Kinds(strata, {})))
    with pytest.raises(fi.InstanceError, match="strata and the heading check"):
        fi.candidates(E, replace(ctx, kinds=None))
    with pytest.raises(fi.InstanceError, match="strata and the heading check"):
        fi.evaluate(E, {"document": n(DOCUMENT["wds-1"])}, "dev", replace(ctx, kinds=None))
