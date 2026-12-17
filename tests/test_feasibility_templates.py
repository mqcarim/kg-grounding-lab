"""The template pool's load checks (docs/FEASIBILITY.md section 2; D-022 F1, F2, F3)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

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
    slots = changes.pop("slots", [{"name": "project", "type": anchor, "surface": "id"}])
    sparql = {"candidates": changes.pop("candidates", CANDIDATES), "gold": changes.pop("gold", GOLD)}
    if category == "f":
        fields.update(F_FIELDS)
    fields.update(changes)
    fields = {k: v for k, v in fields.items() if v is not None}  # None leaves a field out
    lines = [f"{k} = {_toml(v)}" for k, v in fields.items()]
    for s in slots:
        lines += ["", "[[slots]]", *(f"{k} = {_toml(v)}" for k, v in s.items())]
    lines += ["", "[sparql]", *(f"{k} = {_toml(v)}" for k, v in sparql.items())]
    folder = root / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{fields['id']}.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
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
        ("c", {"side": "dac"}, "only a \\(d\\) template"),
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


def test_the_pool_refuses_duplicate_ids(tmp_path: Path) -> None:
    write(tmp_path)
    write(tmp_path, "c", answer="count")  # same id in another folder
    with pytest.raises(tp.TemplateError, match="duplicate template ids"):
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


def test_the_census_counts_no_template_before_the_pool_complete_marker(tmp_path: Path) -> None:
    """D-026 G6: the marker lists every template's file hash; the pool must match it."""
    pool = [tp.load(write(tmp_path))]
    assert tp.counted(pool, tmp_path) == []
    (tmp_path / tp.POOL_MARKER).write_text(tp.marker_text(pool), encoding="utf-8")
    assert tp.counted(pool, tmp_path) == pool
    write(tmp_path, frame="How many activities does ADB list for its project {project}?")
    with pytest.raises(tp.TemplateError, match=r"differs from POOL\.json"):
        tp.counted([tp.load(tmp_path / "b" / "b-activities.toml")], tmp_path)
    with pytest.raises(tp.TemplateError, match=r"differs from POOL\.json"):
        tp.counted([], tmp_path)


def test_the_committed_pool_holds_six_d1_families_on_each_side_and_six_d2() -> None:
    """D-027, B3, as the ruling counted the files: computed, so C3's condition rests on no typed label."""
    d = {(t.family, t.part, t.side) for t in tp.load_pool() if t.category == "d"}
    assert Counter((part, side) for _, part, side in d) == {
        ("d1", "dac"): 6,
        ("d1", "worldbank"): 6,
        ("d2", "cross"): 6,
    }


PROJECT_SLOT = [{"name": "project", "type": "project", "surface": "id"}]


def _pair(tmp_path: Path, **twin: Any) -> None:
    """An (f) template naming its answerable twin, and the twin, with any of the twin's fields changed."""
    write(tmp_path, "f", id="f-x", answerable="a-x", answerable_reason=None, candidates=CANDIDATES)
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
        ({"category": "e", "id": "a-x"}, "no \\(a\\) to \\(d\\) template"),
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
    assert set(first["first_lists"]) == set(pool)
    for tid, patterns in first["first_lists"].items():
        assert set(patterns) <= set(pool[tid].document_patterns), tid
