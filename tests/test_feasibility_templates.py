"""The template pool's load checks (docs/FEASIBILITY.md section 2; D-022 F1, F2, F3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from kglab.feasibility import templates as tp
from kglab.namespaces import ER_GRAPH

GOLD = "SELECT ?project (COUNT(?a) AS ?answer) WHERE { ?a kgl:partOf ?project } GROUP BY ?project"
CANDIDATES = "SELECT ?project WHERE { ?a kgl:partOf ?project }"


def _toml(value: Any) -> str:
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
    slots = changes.pop("slots", [{"name": "project", "type": "adb-project", "surface": "id"}])
    sparql = {"candidates": changes.pop("candidates", CANDIDATES), "gold": changes.pop("gold", GOLD)}
    fields.update(changes)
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


def test_qualifier_joins_part_side_and_absence(tmp_path: Path) -> None:
    t = tp.load(
        write(
            tmp_path,
            "d",
            id="d-x",
            part="d2",
            side="dac",
            slots=[{"name": "project", "type": "concept:dac", "surface": "code"}],
        )
    )
    assert t.qualifier == "d2/dac"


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
        ("f", {"id": "f-x", "answer": "absent"}, "kind of absence"),
        ("d", {"id": "d-x", "part": "d3", "side": "dac"}, "part, d1 or d2"),
        ("d", {"id": "d-x", "part": "d1", "side": "both"}, "side, dac or worldbank"),
        (
            "d",
            {
                "id": "d-x",
                "part": "d2",
                "side": "worldbank",
                "slots": [{"name": "project", "type": "concept:theme", "surface": "code"}],
            },
            "sectors only",
        ),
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
