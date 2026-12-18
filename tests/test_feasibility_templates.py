"""The template pool's load checks (docs/FEASIBILITY.md section 2; D-022 F1, F2, F3)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from kglab import overlap, paths
from kglab.feasibility import frame_kinds
from kglab.feasibility import marker as mk
from kglab.feasibility import templates as tp
from kglab.namespaces import ER_GRAPH

GOLD = "SELECT ?project (COUNT(?a) AS ?answer) WHERE { ?a kgl:partOf ?project } GROUP BY ?project"
CANDIDATES = "SELECT ?project WHERE { ?a kgl:partOf ?project }"


F_FIELDS: dict[str, Any] = {  # a valid (f) template's own fields (D-027, A2)
    "absence": "absent-from-corpus",
    "answer": "absent",
    "document_patterns": ["disburs"],
    "answerable": "none",
    "answerable_reason": "a fixture",
    "neighbour": "none",
    "neighbour_reason": "a fixture",
}


E_TEMPLATE: dict[str, Any] = {  # a valid (e) template's own fields (D-027, A1.1)
    "id": "e-pad-lessons",
    "family": "e-pad-lessons",
    "frame": "Which lessons of earlier operations does the Project Appraisal Document {document} reflect?",
    "answer": "narrative",
    "fact_sheet": False,
    "python": None,
    "doc_type": "pad",
    "kind": "design-lessons",
}
E_SLOT = [{"name": "document", "type": "document", "surface": "reference"}]
E_CANDIDATES = "SELECT ?document WHERE { ?document a kgl:Document }"


def _toml(value: Any) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(f"'{x}'" for x in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return '"""' + str(value) + '"""' if "\n" in str(value) or '"' in str(value) else f'"{value}"'


def write(root: Path, category: str = "b", **changes: Any) -> Path:
    fields: dict[str, Any] = {
        "id": "b-activities",
        "family": "b-activities",
        "category": category,
        "frame": "How many activities does ADB report for its project {project}?",
        "answer": "count",
        "cap": 1,
        "fact_sheet": True,
        "python": "b_activities",
    }
    anchor = "project" if category == "f" else "adb-project"  # (f) reads its project's documents (A2.1)
    e = category == "e"
    slots = changes.pop("slots", E_SLOT if e else [{"name": "project", "type": anchor, "surface": "id"}])
    sparql = {
        "candidates": changes.pop("candidates", E_CANDIDATES if e else CANDIDATES),
        "gold": changes.pop("gold", None if e else GOLD),
    }
    sparql = {k: v for k, v in sparql.items() if v is not None}
    if category == "f":
        fields.update(F_FIELDS)
    if e:
        fields.update(E_TEMPLATE)
    fields.update(changes)
    fields = {k: v for k, v in fields.items() if v is not None}  # None leaves a field out
    lines = [f"{k} = {_toml(v)}" for k, v in fields.items()]
    for s in slots:
        lines += ["", "[[slots]]", *(f"{k} = {_toml(v)}" for k, v in s.items())]
    lines += ["", "[sparql]", *(f"{k} = {_toml(v)}" for k, v in sparql.items())]
    folder = root / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{fields['id']}.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def test_a_valid_template_loads(tmp_path: Path) -> None:
    t = tp.load(write(tmp_path))
    assert t.slots == (tp.Slot("project", "adb-project", "id"),)
    assert t.qualifier == ""
    assert tp.load_pool(tmp_path) == [t]


DAC_SLOT = [{"name": "project", "type": "concept:dac", "surface": "code"}]
THEME_SLOT = [{"name": "project", "type": "concept:theme", "surface": "code"}]
CROSS = "SELECT ?project (COUNT(?d) AS ?answer) WHERE { ?project skos:closeMatch ?d } GROUP BY ?project"
THEMES = "SELECT ?project (COUNT(?t) AS ?answer) WHERE { ?project kgl:hasTheme ?t } GROUP BY ?project"
IN_WB_SECTORS = (
    "SELECT ?project (COUNT(?c) AS ?answer) WHERE { ?c kgl:partOf ?project . ?c skos:inScheme kgv:wb-sector }"
    " GROUP BY ?project"
)


@pytest.mark.parametrize(
    ("changes", "qualifier"),
    [
        ({"slots": DAC_SLOT}, "d1/dac"),  # the slot type
        ({"slots": THEME_SLOT, "part": "d1", "side": "worldbank"}, "d1/worldbank"),  # typed and equal
        ({"gold": THEMES}, "d1/worldbank"),  # kgl:hasTheme
        ({"gold": IN_WB_SECTORS}, "d1/worldbank"),  # a scheme constant
        ({"gold": IN_WB_SECTORS.replace("kgv:wb-sector", "kgv:dac5")}, "d1/dac"),
        ({"slots": DAC_SLOT, "gold": CROSS}, "d2/cross"),  # reads a taxonomy match: both sides
        ({"slots": DAC_SLOT, "gold": CROSS, "part": "d2", "side": "cross"}, "d2/cross"),
    ],
)
def test_a_d_templates_part_and_side_are_computed(
    tmp_path: Path, changes: dict[str, Any], qualifier: str
) -> None:
    """D-027, B3: d2 if the gold query reads a taxonomy match, else d1 with the one side its slots, scheme
    constants and kgl:hasTheme give."""
    assert tp.load(write(tmp_path, "d", id="d-x", **changes)).qualifier == qualifier


def test_qualifier_joins_part_side_and_absence(tmp_path: Path) -> None:
    t = tp.load(write(tmp_path, "f", id="f-x"))
    assert t.qualifier == "absent-from-corpus"


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"category": "g"}, "category"),
        ({"answer": "list"}, "answer"),
        ({"answer": "absent"}, "only category"),
        ({"cap": 2}, "cap must be"),
        ({"answer": "set", "cap": 11}, "cap must be"),
        ({"frame": "How many activities does ADB report?"}, "placeholders"),
        ({"slots": [{"name": "project", "type": "galaxy", "surface": "id"}]}, "unknown type"),
        ({"slots": [{"name": "project", "type": "adb-project", "surface": "colour"}]}, "unknown surface"),
        (
            {"slots": [{"name": "project", "type": "adb-activity", "surface": "title"}]},
            "never printed by its title",
        ),
        ({"slots": [{"name": "project", "type": "year", "surface": "code"}]}, "no slot is an entity"),
        (
            {
                "frame": "How many projects does {publisher} report for {project}?",
                "slots": [
                    {"name": "publisher", "type": "publisher", "surface": "name"},
                    {"name": "project", "type": "project", "surface": "id"},
                ],
                "gold": (
                    "SELECT ?project ?publisher (COUNT(?a) AS ?answer) WHERE { ?a kgl:partOf ?project ; "
                    "kgl:reportedBy ?publisher } GROUP BY ?project ?publisher"
                ),
            },
            "needs a country slot",
        ),
        (
            {
                "frame": "{project} {other}",
                "slots": [
                    {"name": "project", "type": "project", "surface": "id"},
                    {"name": "other", "type": "project", "surface": "id"},
                ],
            },
            "does not project the slots",
        ),
        (
            {
                "slots": [
                    {"name": "project", "type": "project", "surface": "id"},
                    {"name": "project", "type": "project", "surface": "id"},
                ]
            },
            "share a name",
        ),
        ({"gold": 'SELECT ?project WHERE { ?project kgl:partOf "P1" }'}, "literal"),
        ({"gold": "SELECT WHERE {"}, "does not parse"),
        ({"gold": "SELECT ?project WHERE { GRAPH ?g { ?project kgl:partOf ?x } }"}, "GRAPH"),
        ({"gold": f"SELECT ?project WHERE {{ ?project kgl:partOf <{ER_GRAPH}> }}"}, "may not name"),
        ({"id": "other-name"}, "is not the file name"),
        ({"id": "x-activities", "family": "x-activities"}, "does not begin with its category, b-"),
    ],
)
def test_a_template_the_tool_cannot_count_is_refused(
    tmp_path: Path, changes: dict[str, Any], reason: str
) -> None:
    path = write(tmp_path, **changes)
    if changes.get("id") == "other-name":
        path = path.rename(path.with_name("b-activities.toml"))
    with pytest.raises(tp.TemplateError, match=reason):
        tp.load(path)


@pytest.mark.parametrize(
    ("category", "changes", "reason"),
    [
        ("f", {"id": "f-x", "absence": "not-published"}, "kind of absence is one of"),
        ("f", {"id": "f-x", "absence": None}, "kind of absence is one of"),
        ("b", {"neighbour": "the commitment"}, "only an \\(f\\) template has"),
        ("f", {"id": "f-x", "document_patterns": []}, "document_patterns, one or more"),
        ("f", {"id": "f-x", "document_patterns": None}, "document_patterns, one or more"),
        ("f", {"id": "f-x", "document_patterns": ["(disburs"]}, "does not compile"),
        (
            "f",
            {"id": "f-x", "slots": [{"name": "project", "type": "adb-project", "surface": "id"}]},
            "project slot",
        ),
        ("f", {"id": "f-x", "answerable": ""}, "names its answerable twin"),
        ("f", {"id": "f-x", "answerable_reason": ""}, "answerable_reason is given exactly"),
        ("f", {"id": "f-x", "answerable": "a-x"}, "answerable_reason is given exactly"),
        ("f", {"id": "f-x", "neighbour": ""}, "fair-reader test"),
        ("f", {"id": "f-x", "neighbour_reason": None}, "fair-reader test"),
        ("d", {"id": "d-x", "slots": DAC_SLOT, "part": "d2"}, "its part is d1"),
        ("d", {"id": "d-x", "slots": DAC_SLOT, "gold": CROSS, "part": "d1"}, "its part is d2"),
        ("d", {"id": "d-x", "slots": DAC_SLOT, "side": "worldbank"}, "its side is dac"),
        ("d", {"id": "d-x", "slots": DAC_SLOT, "gold": CROSS, "side": "dac"}, "its side is cross"),
        ("d", {"id": "d-x"}, "one side, not none"),
        ("d", {"id": "d-x", "slots": DAC_SLOT, "gold": THEMES}, "one side, not dac, worldbank"),
        ("d", {"id": "d-x", "gold": "SELECT WHERE {"}, "does not parse"),
        ("b", {"part": "d1"}, "only a \\(d\\) template"),
        ("c", {"id": "c-x", "side": "dac"}, "only a \\(d\\) template"),
        ("d", {"id": "d-x", "gold": CROSS, "slots": THEME_SLOT}, "sectors only"),
    ],
)
def test_category_rules(tmp_path: Path, category: str, changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(tp.TemplateError, match=reason):
        tp.load(write(tmp_path, category, **changes))


def test_a_template_in_the_wrong_folder_or_unreadable_is_refused(tmp_path: Path) -> None:
    path = write(tmp_path)
    moved = tmp_path / "c" / path.name
    moved.parent.mkdir()
    path.rename(moved)
    with pytest.raises(tp.TemplateError, match="lives in c/"):
        tp.load(moved)
    broken = tmp_path / "b" / "b-broken.toml"
    broken.write_text('id = "b-broken"\n', encoding="utf-8")
    with pytest.raises(tp.TemplateError, match="cannot be read"):
        tp.load(broken)


def test_the_pool_refuses_an_id_in_another_categorys_folder(tmp_path: Path) -> None:
    """The one way two files could share an id is refused: an id begins with its folder's category."""
    write(tmp_path)
    write(tmp_path, "c", answer="count")  # same id in another folder
    with pytest.raises(tp.TemplateError, match="does not begin with its category, c-"):
        tp.load_pool(tmp_path)


MATCHES = "SELECT ?project ?answer WHERE { ?project kgl:correspondsTo ?answer }"
UNMATCHED = (
    "SELECT ?project WHERE { ?project a kgl:Project FILTER NOT EXISTS { ?project kgl:correspondsTo ?o } }"
)
OPTIONAL_MATCH = (
    "SELECT ?project ?answer WHERE { ?project a kgl:Project OPTIONAL { ?project kgl:correspondsTo ?answer } }"
)
MINUS_MATCH = "SELECT ?project WHERE { ?project a kgl:Project MINUS { ?m kgl:matchedProject ?project } }"
SET = {"answer": "set", "cap": 3, "frame": "Which records correspond to project {project}?"}


def test_a_template_that_reads_a_census_match_is_category_x(tmp_path: Path) -> None:
    """D-026 G-F4: cross-source questions stand apart from (a) to (f)."""
    assert tp.load(write(tmp_path, "x", id="x-matches", gold=MATCHES, **SET)).category == "x"
    with pytest.raises(tp.TemplateError, match="category x"):
        tp.load(write(tmp_path, "b", id="b-matches", gold=MATCHES, **SET))
    with pytest.raises(tp.TemplateError, match="reads kgl:correspondsTo"):
        tp.load(write(tmp_path, "x", id="x-plain", **SET))


@pytest.mark.parametrize("gold", [UNMATCHED, OPTIONAL_MATCH, MINUS_MATCH])
def test_a_census_match_read_where_its_absence_decides_is_refused(tmp_path: Path, gold: str) -> None:
    """D-026 R2: no item verifies that a record corresponds to nothing."""
    with pytest.raises(tp.TemplateError, match="NOT EXISTS, MINUS or OPTIONAL"):
        tp.load(write(tmp_path, "x", id="x-negated", gold=gold, **SET))


def test_an_absent_answer_over_a_census_match_is_refused(tmp_path: Path) -> None:
    with pytest.raises(tp.TemplateError, match="absence of a census match"):
        tp.load(
            write(tmp_path, "f", id="f-matches", gold=MATCHES,
                  frame="Which records correspond to project {project}?")
        )  # fmt: skip


def test_the_committed_pool_holds_six_d1_families_on_each_side_and_six_d2() -> None:
    """D-027, B3, as the ruling counted the files: computed, so C3's condition rests on no typed label."""
    d = {(t.family, t.part, t.side) for t in tp.load_pool() if t.category == "d"}
    found = Counter((part, side) for _, part, side in d)
    gone = sum(t.startswith("d-") for t in mk.dropped())  # a drop the log records, after the marker (G6)
    assert set(found) <= {("d1", "dac"), ("d1", "worldbank"), ("d2", "cross")}
    assert all(n <= 6 for n in found.values())
    assert sum(found.values()) >= 18 - gone
    if not gone:
        assert found == {("d1", "dac"): 6, ("d1", "worldbank"): 6, ("d2", "cross"): 6}


PROJECT_SLOT = [{"name": "project", "type": "project", "surface": "id"}]


def _pair(tmp_path: Path, **twin: Any) -> None:
    """An (f) template naming its answerable twin, and the twin, with any of the twin's fields changed."""
    named = twin.pop("named", "a-x")
    write(tmp_path, "f", id="f-x", answerable=named, answerable_reason=None, candidates=CANDIDATES)
    fields = {"id": "a-x", "answer": "value", "gold": GOLD, "cap": 1, "slots": PROJECT_SLOT} | twin
    write(tmp_path, str(fields.pop("category", "a")), **fields)


def test_an_f_template_and_its_answerable_twin_share_slots_frame_and_signature(tmp_path: Path) -> None:
    """D-027, A2.7: they differ in category, kind and answer type only (the twin answers, (f) abstains)."""
    _pair(tmp_path)
    write(tmp_path, "f", id="f-y")  # answerable "none", with its reason: no twin to check
    f = next(t for t in tp.load_pool(tmp_path) if t.id == "f-x")
    assert (f.answerable, f.neighbour, f.document_patterns) == ("a-x", "none", ("disburs",))


@pytest.mark.parametrize(
    ("twin", "reason"),
    [
        ({"frame": "How many activities are there in {project}?"}, "another frame"),
        ({"slots": [{"name": "project", "type": "adb-project", "surface": "id"}]}, "other slots"),
        ({"gold": GOLD.replace("COUNT(?a)", "COUNT(DISTINCT ?a)")}, "another gold query signature"),
        (
            {"named": "e-x", "category": "e", "id": "e-x", "family": "e-x", "slots": E_SLOT, "gold": None}
            | {"answer": "narrative", "cap": 1},
            "no \\(a\\) to \\(d\\) template",
        ),
        ({"id": "a-y"}, "no \\(a\\) to \\(d\\) template"),
    ],
)
def test_a_twin_that_differs_or_is_missing_is_refused(
    tmp_path: Path, twin: dict[str, Any], reason: str
) -> None:
    _pair(tmp_path, **twin)
    with pytest.raises(tp.TemplateError, match=reason):
        tp.load_pool(tmp_path)


def test_each_f_template_holds_its_committed_first_pattern_list() -> None:
    """D-027, A2.2: patterns may only grow; the first lists are committed before the first document check."""
    first = json.loads((tp.TEMPLATES_DIR / "f" / "patterns-first.json").read_text(encoding="utf-8"))
    pool = {t.id: t for t in tp.load_pool() if t.category == "f"}
    assert set(first["first_lists"]) - mk.dropped() == set(pool)  # a template leaves only by a logged drop
    for tid, patterns in first["first_lists"].items():
        if tid in pool:  # one the log drops is gone, its first list with it
            assert set(patterns) <= set(pool[tid].document_patterns), tid


# Plain wordings of each (f) template's field, written for the test (never read from the corpus): the
# committed patterns must find every one (D-027, A2.2, widened before the marker after the method audit and
# again, to the fields' bare stems, after its re-audit, and once more after the third audit).
PLAIN_WORDINGS = {
    "f-active-actual-end": [
        "The project ended in June 2019.",
        "End date: 2019-06-30",
        "The project concluded in 2018.",
        "Actual end: 2019",
        "Completion was in 2017.",
        "The grant was terminated in 2016.",
        "It closed in 2019.",
        "The project finished in June 2019.",
        "End: 2019-06-30",
        "It ran until June 2019.",
        "It came to an end in 2019.",
        "The project was cancelled in 2018.",
        "Project closure: June 2019",
        "The credit expired in 2020.",
        "Implemented from 2015 through 2019.",
        "Implementation period: 2015-2019.",
        "Duration: March 2015 to June 2019.",
        "The project closes in 2019.",
        "The project concludes in 2019.",
    ],
    "f-wb-actual-start": [
        "The project started in March 2015.",
        "Implementation began on 1 July 2016.",
        "Start date: 2015-03-01",
        "Works commenced in May.",
        "Implementation started in 2014.",
        "The loan became effective in 2015.",
        "The project started March 2015.",
        "Started: 2015",
        "Project start: 2015-03-01",
        "Actual start 2015-03-01",
        "The operation was launched in 2015.",
        "The loan was declared effective on 3 May 2015.",
        "Effectiveness: 3 May 2015",
        "Implementation begins in 2016.",
        "Beginning in 2017, the project will finance roads.",
        "Implementation period: 2015-2019.",
        "Under implementation since 2015.",
        "The project ran from 2015 to 2019.",
        "Roads, 2015-2019.",
        "The beginning of implementation was in 2015.",
    ],
    "f-wb-planned-start": [
        "It is scheduled to start in 2016.",
        "Expected start date: 2016-01-01",
        "It is planned to begin in 2017.",
        "The start date is 2016.",
        "Expected effectiveness: May 2016.",
        "The project will start in January 2017.",
        "Works will begin in 2017.",
        "It is to commence in 2017.",
        "It is due to start in 2016.",
        "Envisaged start: 2016",
        "Implementation begins in 2017.",
        "Duration: March 2015 to June 2019.",
        "Works will run from 2017 until 2021.",
    ],
    "f-wb-disbursement": [
        "It disbursed EUR 5.2 million.",
        "It disbursed 5.2 million.",
        "USD 12.5 million was disbursed.",
        "Total disbursement: 4,300,000",
    ],
    "f-iati-esf-risk": [
        "Environmental and social risk rating: Moderate",
        "E&S risk classification: High",
        "Category: B",
        "A Category B project.",
        "E and S categorisation: A",
        "Environmental category: B",
        "Categorised B (2014 ESP).",
        "The project is categorized A.",
        "Category FI",
        "Category I-2",
        "Environmental classification: B",
        "The project is classified as high risk.",
        "The project is rated high risk.",
        "Risk: Substantial",
        "Cat. B",
        "Environmental risk: B",
        "The risk is rated Moderate.",
        "Category 1 project.",
        "Cat B",
        "Environmental rating: B",
        "ESS rating: Substantial",
    ],
    "f-wb-dac": ["Sector code 14030", "OECD purpose 14030", "DAC code 14030", "CRS purpose code 14030"],
    "f-iati-board-approval": [
        "The Board approved the grant on 3 May 2016.",
        "Approval date: 2016-05-03",
        "Board date: 12 June 2018",
        "The Board endorsed the proposal in March 2018.",
        "Authorised by the Board on 1 May 2018.",
    ],
}


def test_each_f_templates_patterns_find_the_plain_wordings_of_its_field() -> None:
    pool = {t.id: t for t in tp.load_pool() if t.category == "f"}
    assert set(PLAIN_WORDINGS) - mk.dropped() == set(pool)
    for tid, sentences in PLAIN_WORDINGS.items():
        if tid not in pool:
            continue
        found = [frame_kinds.compiled(p) for p in pool[tid].document_patterns]
        missed = [s for s in sentences if not any(rx.search(s) for rx in found)]
        assert not missed, (tid, missed)


# --------------------------------------------------------------------------------------------------- (e)


def test_an_e_template_loads_with_its_pair_and_a_signature_of_its_own(tmp_path: Path) -> None:
    """D-027, A1.1: no gold, no twin; the signature is category, document type, kind and slot types."""
    t = tp.load(write(tmp_path, "e"))
    assert (t.doc_type, t.kind, t.answer, t.gold, t.python) == ("pad", "design-lessons", "narrative", "", "")
    assert t.slots == (tp.Slot("document", "document", "reference"),)
    other = tp.load(write(tmp_path, "e", id="e-pad-risks", family="e-pad-risks", kind="appraisal-risks"))
    assert json.loads(tp.signature_text(t)) == {
        "category": "e",
        "document_type": "pad",
        "kind": "design-lessons",
        "slots": ["document"],
    }
    assert tp.signature_text(other) != tp.signature_text(t)
    assert len(tp.E_PAIRS) == 25


E_PAD = [{"name": "document", "type": "document", "surface": "id"}]


@pytest.mark.parametrize(
    ("category", "changes", "reason"),
    [
        ("e", {"kind": "achievement"}, "not a pair of D-025's list"),
        ("e", {"doc_type": "icr", "kind": "design-lessons"}, "not a pair of D-025's list"),
        ("e", {"kind": None}, "names its doc_type and kind"),
        ("e", {"gold": GOLD.replace("?project", "?document")}, "no gold query and no Python twin"),
        ("e", {"python": "b_activities"}, "no gold query and no Python twin"),
        ("e", {"slots": E_PAD}, "one slot, a document printed by its reference"),
        ("e", {"slots": [*E_SLOT, {"name": "x", "type": "year", "surface": "id"}]}, "placeholders"),
        ("e", {"fact_sheet": True}, "fact_sheet = false"),
        ("e", {"answer": "value"}, "only category \\(e\\) has the answer 'narrative'"),
        ("b", {"answer": "narrative"}, "only category \\(e\\) has the answer 'narrative'"),
        ("e", {"candidates": "SELECT ?project WHERE { ?project a kgl:Project }"}, "not the slot 'document'"),
        ("e", {"candidates": "SELECT ?document WHERE {"}, "does not parse"),
        ("e", {"candidates": f"SELECT ?document WHERE {{ ?document kgl:x <{ER_GRAPH}> }}"}, "may not name"),
        ("b", {"doc_type": "pad"}, "only an \\(e\\) template has"),
        ("b", {"python": None}, "only \\(e\\) has neither"),
        ("b", {"slots": [{"name": "project", "type": "project", "surface": "reference"}]}, "only a document"),
    ],
)
def test_e_rules(tmp_path: Path, category: str, changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(tp.TemplateError, match=reason):
        tp.load(write(tmp_path, category, **changes))


def test_two_e_templates_may_not_share_a_pair(tmp_path: Path) -> None:
    write(tmp_path, "e")
    write(tmp_path, "e", id="e-again", family="e-again")
    with pytest.raises(tp.TemplateError, match="share a pair"):
        tp.load_pool(tmp_path)


def test_every_e_pair_is_written_or_dropped_once(tmp_path: Path) -> None:
    """D-027, A1.5: the marker needs a file or a listed drop, with its log line, for each of the 25 pairs."""
    pool = [tp.load(write(tmp_path, "e"))]
    rest = dict.fromkeys(tp.E_PAIRS - {("pad", "design-lessons")}, "no binding passed")
    tp.check_e_pairs(pool, rest)
    with pytest.raises(tp.TemplateError, match="neither written nor listed"):
        tp.check_e_pairs(pool, dict(list(rest.items())[1:]))
    with pytest.raises(tp.TemplateError, match="both written and dropped"):
        tp.check_e_pairs(pool, rest | {("pad", "design-lessons"): "x"})
    path = tmp_path / "dropped.json"
    assert tp.e_dropped(path) == {}
    row = {"doc_type": "pad", "kind": "design-lessons", "reason": tp.NO_ANCHOR, "log": "no binding passed"}
    path.write_text(json.dumps({"dropped": [row]}), encoding="utf-8")
    assert tp.e_dropped(path) == {("pad", "design-lessons"): "no binding passed"}
    for bad in ([row, row], [row | {"reason": "too few"}], [row | {"kind": "achievement"}]):
        path.write_text(json.dumps({"dropped": bad}), encoding="utf-8")
        with pytest.raises(tp.TemplateError, match="dropped once"):
            tp.e_dropped(path)


def test_the_leak_check_reads_every_b_and_e_template_and_the_drop_list() -> None:
    """D-027: ``kglab overlap`` covers the (b) and (e) files, which name documents, and e/dropped.json."""
    if not (paths.REPO / ".git").exists():
        pytest.skip("not a git checkout (the mutation runner's copy): git decides what overlap reads")
    read = overlap.tracked_files().texts
    files = [t.path for t in tp.load_pool() if t.category in ("b", "e")] + [tp.E_DROPPED]
    names = [p.relative_to(paths.REPO).as_posix() for p in files]
    assert len(names) > 25
    assert all(n in read for n in names)
    pool, listed = tp.load_pool(), tp.e_dropped()
    gone = sum(t.startswith("e-") for t in mk.dropped())
    written = {(t.doc_type, t.kind) for t in pool if t.category == "e"}
    assert not written & set(listed)
    assert len(tp.E_PAIRS - written - set(listed)) == gone  # a pair leaves after the marker by a logged drop


@pytest.mark.parametrize("cq", ["CQ05", "CQ06", "CQ12"])
def test_a_fixture_only_competency_question_is_carried_by_no_template(tmp_path: Path, cq: str) -> None:
    """D-027, A3: CQ05, CQ06 and CQ12 stay fixture tests in tests/cq/."""
    with pytest.raises(tp.TemplateError, match=f"{cq} is a fixture test only"):
        tp.load(write(tmp_path, cq=cq))
    assert tp.load(write(tmp_path, cq="CQ13")).cq == "CQ13"
