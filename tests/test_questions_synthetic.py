"""The question set's selection, gold and row builders, on stand-in templates and a stand-in graph.

``test_questions.py`` reads the committed dev files and so needs the local data. These tests build every
input in memory (no census, no graph, no ``data/``), and replace the census machinery where a function calls
it, so what they check is the module's own logic: the counts against the table, the twin against the SPARQL
gold, the labels of an entity answer, and the files a split is written as.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pyoxigraph as ox
import pytest

from kglab import questions
from kglab.feasibility import answers, faudit, instances, ladder, marker, run, table, templates
from kglab.feasibility.templates import CROSS_SOURCE

DOC = ox.NamedNode("https://example.org/doc/1")
PROJECT = ox.NamedNode("https://example.org/project/1")


def _template(**over: Any) -> Any:
    base = {
        "id": "a-tpl",
        "category": "a",
        "slots": [SimpleNamespace(name="doc")],
        "gold": "SELECT ?answer WHERE {}",
        "python": "twin",
        "answer": "value",
        "datatype": "id",
        "unit": None,
        "absence": None,
        "answerable": None,
        "part": "p",
        "side": "s",
        "cq": "cq-1",
    }
    return SimpleNamespace(**(base | over))


def _outcome(**over: Any) -> Any:
    base = {
        "template": "a-tpl",
        "slots": (("doc", answers.term(DOC)),),
        "items": (),
        "answer_digest": "",
        "tags": ("none", "registry-exact"),
    }
    return SimpleNamespace(**(base | over))


class _Graph:
    """A layered graph that answers the gold query with ``rows`` and the labels query with ``labels``."""

    def __init__(self, rows: list[dict[str, Any]], labels: list[str]) -> None:
        self.rows, self.labels = rows, labels
        self.items: frozenset[Any] = frozenset()

    def query(self, text: str, items: Any, bound: Any = None) -> list[dict[str, Any]]:
        if text == questions.LABELS:
            return [{"l": ox.Literal(label)} for label in self.labels] + [{"l": PROJECT}]
        return self.rows


def _ctx(rows: list[dict[str, Any]], twin_answer: frozenset[str], labels: list[str] | None = None) -> Any:
    seen: dict[str, Any] = {"began": 0}

    class Links:
        def begin(self) -> None:
            seen["began"] += 1

    return SimpleNamespace(
        layered=_Graph(rows, labels or []),
        twins={"twin": lambda links, slots: SimpleNamespace(answer=twin_answer)},
        links=Links(),
        seen=seen,
        surfaces=None,
    )


@pytest.fixture
def gold_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(instances, "candidates", lambda template, ctx: [{"doc": DOC}])
    monkeypatch.setattr(
        answers, "of_rows", lambda rows: frozenset(answers.term(r["answer"]) for r in rows if r["answer"])
    )


# --- gold ------------------------------------------------------------------------------------------------


def test_an_e_instance_has_a_pending_narrative_gold(gold_env: None) -> None:
    gold = questions.gold(_template(category="e"), _outcome(), _ctx([], frozenset()))
    assert gold["type"] == "narrative" and gold["status"].startswith("pending")


def test_a_value_gold_carries_its_values_and_the_labels_of_an_entity_answer(gold_env: None) -> None:
    expected = frozenset({answers.term(PROJECT)})
    ctx = _ctx([{"answer": PROJECT}], expected, labels=["Road Project", "Road Project", "P1"])
    gold = questions.gold(_template(unit="USD"), _outcome(), ctx)
    assert gold == {
        "type": "value",
        "datatype": "id",
        "values": [answers.term(PROJECT)],
        "unit": "USD",
        "labels": {answers.term(PROJECT): ["P1", "Road Project"]},  # sorted, once each, literals only
    }
    assert ctx.seen["began"] == 1


def test_a_literal_answer_has_no_labels(gold_env: None) -> None:
    ctx = _ctx([{"answer": ox.Literal("hello")}], frozenset({"hello"}))
    gold = questions.gold(_template(datatype="text"), _outcome(), ctx)
    assert gold == {"type": "value", "datatype": "text", "values": ["hello"]}


def test_the_python_twin_must_agree_with_the_sparql_gold(gold_env: None) -> None:
    ctx = _ctx([{"answer": PROJECT}], frozenset({"something else"}))
    with pytest.raises(questions.QuestionError, match=r"SPARQL .* Python"):
        questions.gold(_template(), _outcome(), ctx)


def test_a_digest_that_differs_from_the_censuss_is_refused(gold_env: None) -> None:
    ctx = _ctx([{"answer": PROJECT}], frozenset({answers.term(PROJECT)}))
    with pytest.raises(questions.QuestionError, match="differs from the census"):
        questions.gold(_template(), _outcome(answer_digest="0" * 64), ctx)
    digest = instances.answer_digest(frozenset({answers.term(PROJECT)}))
    assert questions.gold(_template(), _outcome(answer_digest=digest), ctx)["values"] == [
        answers.term(PROJECT)
    ]


def test_an_absent_instance_is_gold_absence_and_must_have_no_answer(gold_env: None) -> None:
    template = _template(answer="absent", absence="no-record", answerable="twin-t")
    assert questions.gold(template, _outcome(), _ctx([], frozenset())) == {
        "type": "absent",
        "kind": "no-record",
        "twin": "twin-t",
    }
    ctx = _ctx([{"answer": PROJECT}], frozenset({answers.term(PROJECT)}))
    with pytest.raises(questions.QuestionError, match="an \\(f\\) instance with an answer"):
        questions.gold(template, _outcome(), ctx)


def test_a_binding_that_is_no_longer_a_candidate_is_refused(gold_env: None) -> None:
    with pytest.raises(questions.QuestionError, match="no longer a candidate"):
        questions.gold(
            _template(), _outcome(slots=(("doc", "https://example.org/other"),)), _ctx([], frozenset())
        )


def test_labels_are_empty_for_a_term_that_is_not_an_iri() -> None:
    ctx = _ctx([], frozenset(), labels=["x"])
    assert questions._labels(ctx, frozenset(), ox.Literal("x")) == []
    assert questions._labels(ctx, frozenset(), PROJECT) == ["x"]


# --- rows and files --------------------------------------------------------------------------------------


def _placed(item_id: str, category: str = "a") -> Any:
    return SimpleNamespace(
        id=item_id,
        split="dev",
        category=category,
        family=f"{category}-fam",
        outcome=_outcome(template="a-tpl"),
    )


def test_a_row_holds_the_question_as_an_arm_reads_it_and_its_gold(
    gold_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(faudit, "question", lambda t, slots, surfaces: f"Which project is {slots['doc']}?")
    template = _template()
    ctx = _ctx([{"answer": ox.Literal("v")}], frozenset({"v"}))
    got = questions.row(_placed("a|1"), {"a-tpl": template}, ctx)
    assert got["id"] == "a|1" and got["template"] == "a-tpl" and got["tags"] == ["none", "registry-exact"]
    assert got["question"] == f"Which project is {answers.term(DOC)}?"
    assert got["gold"]["values"] == ["v"]
    assert got["slots"] == {"doc": answers.term(DOC)}


def test_a_split_is_written_in_category_order_then_the_ladders(
    gold_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(faudit, "question", lambda t, slots, surfaces: "Q?")
    ctx = _ctx([{"answer": ox.Literal("v")}], frozenset({"v"}))
    selected = questions.Selected(
        "dev",
        {"b": (_placed("b|1", "b"),), "a": (_placed("a|2"), _placed("a|1")), "z": (_placed("z|1", "z"),)},
    )
    text = questions.materialise(selected, [_template()], ctx)
    assert [json.loads(x)["id"] for x in text.splitlines()] == ["a|2", "a|1", "b|1"]
    assert selected.count() == {"a": 2, "b": 1, "c": 0, "d": 0, "e": 0, "f": 0}


def test_the_dev_files_are_the_split_its_benchmark_sample_and_a_manifest_of_hashes(
    gold_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(faudit, "question", lambda t, slots, surfaces: "Q?")
    ctx = _ctx([{"answer": ox.Literal("v")}], frozenset({"v"}))
    selected = questions.Selected("dev", {"a": tuple(_placed(f"a|{n}") for n in range(40))})
    files = questions.dev_files(selected, [_template()], ctx)
    assert set(files) == {"dev.jsonl", "dev-bench.jsonl", "dev-manifest.json"}
    assert len(files["dev-bench.jsonl"].splitlines()) == questions.BENCH_SIZE
    body = json.loads(files["dev-manifest.json"])
    assert body["counts"]["a"] == 40 and body["split"] == "dev" and body["decision"] == "D-033"
    assert body["files"] == {
        "dev-bench.jsonl": questions.sha256(files["dev-bench.jsonl"]),
        "dev.jsonl": questions.sha256(files["dev.jsonl"]),
    }


def test_the_default_path_of_a_split_is_its_jsonl_file() -> None:
    assert questions.default_path("dev") == questions.QUESTIONS_DIR / "dev.jsonl"


def test_the_pool_is_the_marker_counted_templates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(templates, "load_pool", lambda: ["t1", "t2"])
    monkeypatch.setattr(marker, "counted", lambda pool: pool[:1])
    pool: Any = questions.load_pool()
    assert pool == ["t1"]


# --- selection -------------------------------------------------------------------------------------------


def _census(dev_cell: int = 0) -> tuple[Any, Any, Any]:
    family = SimpleNamespace(id="a-fam", category="a", signature="sig", templates=["a-tpl"])
    cross = SimpleNamespace(id="x-fam", category=CROSS_SOURCE, signature="x", templates=["x-tpl"])
    found = SimpleNamespace(
        families=[family, cross],
        family_split={"a-fam": "test"},
        reserve_families={"a-fam"},
        packb=SimpleNamespace(anchors=[SimpleNamespace(organisation="org")]),
        whitelist=SimpleNamespace(concepts=frozenset({"c"}), dropped=frozenset()),
        placed=[
            SimpleNamespace(id="a|1", category="a"),
            SimpleNamespace(id="x|1", category=CROSS_SOURCE),
        ],
        table={"categories": {c: {"S0": {"test": 1, "dev": dev_cell}} for c in questions.CATEGORIES}},
    )
    pool = [_template(), _template(id="x-tpl", category=CROSS_SOURCE)]
    world = SimpleNamespace(groups="g", pairs="p", planned="pl")
    return found, pool, world


def _ladder_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    seen: dict[str, Any] = {"climbs": []}
    monkeypatch.setattr(
        table,
        "pack_items",
        lambda groups, anchors, whitelist, pairs: (
            seen.update(anchors=anchors, whitelist=whitelist) or "packs"
        ),
    )
    monkeypatch.setattr(table, "scenarios", lambda packs: {"S0": f"items-of-{packs}"})
    monkeypatch.setattr(run, "_disjoint", lambda placed, by_id: ({"a": False}, None))
    monkeypatch.setattr(run, "_entries", lambda placed, by_id, dropped: "entries")

    def climb(c: str, entries: Any, rows: Any, items: Any, **kw: Any) -> Any:
        seen["climbs"].append((c, entries, items, kw["disjoint"], kw["planned"], sorted(rows)))
        return SimpleNamespace(test=["a|1"] if c == "a" else [], dev=[])

    monkeypatch.setattr(ladder, "climb", climb)
    return seen


def test_the_ladder_is_climbed_per_category_and_its_counts_must_match_the_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = _ladder_env(monkeypatch)
    found, pool, world = _census()
    for cell in found.table["categories"].values():
        cell["S0"]["test"] = 0
    found.table["categories"]["a"]["S0"]["test"] = 1
    got = questions.select(found, pool, world)
    assert set(got) == {"dev", "test"}
    assert [p.id for p in got["test"].by_category["a"]] == ["a|1"] and got["test"].by_category["b"] == ()
    assert got["dev"].count() == dict.fromkeys(questions.CATEGORIES, 0)
    assert seen["anchors"] == frozenset({"org"}) and seen["whitelist"] == frozenset({"c"})
    first = seen["climbs"][0]
    assert first[:5] == ("a", "entries", "items-of-packs", False, "pl")
    assert first[5] == ["a-fam"]  # the cross-source family has no ladder row
    assert [c[3] for c in seen["climbs"][1:]] == [True] * 5  # a category without an entry is disjoint


def test_a_ladder_that_gives_other_counts_than_the_table_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _ladder_env(monkeypatch)
    found, pool, world = _census(dev_cell=2)
    with pytest.raises(questions.QuestionError, match=r"\(a\) under S0: the ladder gives 1 test and 0 dev"):
        questions.select(found, pool, world)
