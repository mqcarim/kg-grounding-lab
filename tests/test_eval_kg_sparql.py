"""The kg_sparql arm through the runner: generate, at most one retry, verbalise; each call cached apart."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pyoxigraph as ox
import pytest

from kglab import materialise
from kglab import store as store_mod
from kglab.eval import EvalError, bench, context, fewshot, kg_schema, kg_sparql, prompts
from kglab.eval.cache import Cache
from kglab.eval.kg import Execution, KnowledgeGraph
from kglab.eval.kg_sparql import ABSTAIN, KgSparql, table
from kglab.eval.runner import RunResult, RunSpec, item_path, run
from kglab.eval.sparql_check import Failure, analyse, static_failures
from kglab.namespaces import KGL
from tests._eval_fake import OPTIONS, FakeOllama, KgScript, stage_of
from tests._paths import FIXTURE

SHA = "f" * 64
STATUS = "What is the current status of project P000001?"
DISBURSED = "What is the disbursed amount of P000001?"
NO_LIMIT = 'SELECT ?status WHERE { ?p dcterms:identifier "P000001" ; kgl:hasStatus/skos:prefLabel ?status . }'
GOOD_STATUS = NO_LIMIT + " LIMIT 10"
EMPTY = (
    'SELECT ?amt WHERE { ?p dcterms:identifier "P000001" ; kgl:hasFinancing ?f .'
    " ?f kgl:flowType kgv:flow-disbursement ; kgl:amount ?amt . } LIMIT 10"
)
MISSPELT = (
    'SELECT ?amt WHERE { ?p dcterms:identifier "P0000001" ; kgl:hasFinancing ?f . ?f kgl:amount ?amt . }'
)
MISSPELT += " LIMIT 10"


@pytest.fixture(scope="module")
def schema() -> kg_schema.Schema:
    return kg_schema.load()


@pytest.fixture(scope="module")
def graph(schema: kg_schema.Schema) -> KnowledgeGraph:
    s = store_mod.open_dataset(FIXTURE)
    materialise.materialise(s)
    return KnowledgeGraph(store=s, sha256=SHA, schema=schema)


@pytest.fixture(scope="module")
def pool() -> fewshot.Pool:
    return fewshot.load_pool()


@pytest.fixture
def arm(schema: kg_schema.Schema, pool: fewshot.Pool, graph: KnowledgeGraph) -> KgSparql:
    return KgSparql(schema=schema, pool=pool, corpus_manifest_sha=SHA, open_graph=lambda: graph)


def _questions(path: Path, *questions: tuple[str, str, str]) -> Path:
    rows = [
        {"id": qid, "split": "dev", "category": cat, "family": f"{cat}-fam", "template": "t", "question": q}
        for qid, cat, q in questions
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _spec(tmp_path: Path, questions: Path, **kw: Any) -> RunSpec:
    base: dict[str, Any] = {
        "run_id": "kg-1",
        "split": "dev",
        "arm": "kg_sparql",
        "model": "qwen3:8b",
        "questions": questions,
        "root": tmp_path / "runs",
        "options": OPTIONS,
        "repeat": 1,
    }
    return RunSpec(**(base | kw))


def _run(spec: RunSpec, fake: FakeOllama, arm: KgSparql, tmp_path: Path) -> RunResult:
    return run(spec, client=fake.client(), repo_root=tmp_path, arm=arm)


def _item(result: RunResult, n: int = 0) -> dict[str, Any]:
    path = item_path(result.run_dir, result.items[n].key)
    body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return body


def _record(spec: RunSpec, key: str) -> Any:
    record = Cache(spec.root, spec.run_id).get(key)
    assert record is not None
    return record


def test_a_valid_query_is_run_and_its_result_verbalised(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [GOOD_STATUS]}, {STATUS: ["Implementation"]})
    fake = FakeOllama(answer=script)
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    result = _run(spec, fake, arm, tmp_path)
    assert [s for s, _ in script.seen] == ["generate", "verbalise"]
    assert (result.called, result.cached) == (2, 0)
    item = result.items[0]
    assert (item.status, item.answer) == ("ok", {**ABSTAIN, "answer": ["Implementation"], "abstain": False})
    generate, verbalise = (_record(spec, k) for k in item.calls)
    assert generate.fields.params["stage"] == "generate"
    assert generate.fields.params["format_sha256"] == prompts.SPARQL_SCHEMA_SHA
    assert len(generate.fields.params["examples"]) == fewshot.K
    assert generate.answer == {"sparql": GOOD_STATUS}
    assert generate.fields.corpus_manifest_sha == SHA
    assert verbalise.fields.params["stage"] == "verbalise"
    assert verbalise.fields.params["format_sha256"] == prompts.SCHEMA_SHA
    assert set(verbalise.fields.params) >= {"query_sha256", "rows_sha256"}
    # the verbaliser sees the rows, labelled, and the question
    rows_shown = script.seen[1][1][1]["content"]
    assert "?status\nImplementation\n(1 row(s))" in rows_shown
    assert script.seen[1][1][0]["content"] == prompts.template_text("instruction")
    body = _item(result)
    assert body["status"] == "ok"
    assert body["calls"] == list(item.calls)
    assert body["validity"] == {
        "valid": True,
        "retried": False,
        "first_failed": [],
        "failed": [],
        "empty": False,
    }
    first = body["steps"][0]
    assert (first["stage"], first["form"], first["rows"], first["valid"]) == ("generate", "SELECT", 1, True)
    assert first["query_chars"] == len(GOOD_STATUS)
    assert len(body["timings"]["execution_ns"]) == 1
    manifest = result.manifest
    assert manifest["counts"]["invalid"] == 0
    assert manifest["validity"]["valid"] == 1
    assert manifest["corpus_manifest_sha"] == SHA


def test_a_failed_check_gets_one_retry_shown_its_message(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [NO_LIMIT, GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    assert [s for s, _ in script.seen] == ["generate", "retry", "verbalise"]
    retry = script.seen[1][1]
    assert [m["role"] for m in retry] == ["system", "user", "assistant", "user"]
    assert json.loads(retry[2]["content"]) == {"sparql": NO_LIMIT}
    assert retry[3]["content"].startswith("The query failed a check: [limit] a SELECT without aggregates")
    retry_record = _record(spec, result.items[0].calls[1])
    assert retry_record.fields.params["stage"] == "retry"
    assert retry_record.fields.params["previous"] == result.items[0].calls[0]
    assert len(retry_record.fields.params["feedback_sha256"]) == 64
    validity = result.manifest["validity"]
    assert (validity["valid"], validity["retried"], validity["valid_after_retry"]) == (1, 1, 1)
    assert validity["first_failed_checks"] == {"limit": 1}
    assert validity["failed_checks"] == {}


def test_two_failures_make_the_item_invalid_and_skip_the_verbaliser(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [NO_LIMIT, "SELECT ?x WHERE { ?x kgl:noSuchProperty ?y } LIMIT 5"]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "b", STATUS)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    assert [s for s, _ in script.seen] == ["generate", "retry"]
    assert (result.items[0].status, result.items[0].answer) == ("invalid", None)
    assert result.manifest["counts"]["invalid"] == 1
    validity = result.manifest["validity"]
    assert validity["failed_checks"] == {"terms": 1}
    assert validity["by_category"] == {"b": {"items": 1, "valid": 0, "invalid": 1, "rate": 0.0}}
    floor = {"categories": ["a", "b", "c", "d"], "items": 1, "valid": 0, "invalid": 1, "rate": 0.0}
    assert validity["floor"] == floor
    failed = _item(result)["steps"][1]["failed"]
    assert failed == [{"check": "terms", "message": "not in the graph: kgl:noSuchProperty"}]


def test_a_valid_empty_admissible_result_is_an_abstention_without_a_verbaliser(
    tmp_path: Path, arm: KgSparql
) -> None:
    script = KgScript({DISBURSED: [EMPTY]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "f", DISBURSED)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    assert [s for s, _ in script.seen] == ["generate"]
    assert (result.items[0].status, result.items[0].answer) == ("ok", ABSTAIN)
    steps = _item(result)["steps"]
    assert steps[0]["empty"] is True
    assert steps[-1] == {
        "stage": "verbalise",
        "called": False,
        "why": "the query is valid, its result empty and admissible: an abstention",
    }
    assert result.manifest["validity"]["valid_and_empty"] == 1
    assert result.manifest["validity"]["floor"]["items"] == 0  # (f) is not in the floor


def test_an_inadmissible_empty_result_fails_validation(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({DISBURSED: [MISSPELT, MISSPELT]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "f", DISBURSED)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    assert result.items[0].status == "invalid"
    retry = script.seen[1][1][-1]["content"]
    assert "[admissibility] the query returned no rows" in retry
    assert 'no node has "P0000001" as its dcterms:identifier' in retry
    assert result.manifest["validity"]["failed_checks"] == {"admissibility": 1}


def test_a_reply_that_is_not_json_is_retried_without_an_assistant_turn(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [None, GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    retry = script.seen[1][1]
    assert [m["role"] for m in retry] == ["system", "user", "user"]
    assert "[format]" in retry[-1]["content"]
    assert _record(spec, result.items[0].calls[0]).status == "malformed"
    assert result.items[0].status == "ok"
    assert _item(result)["validity"]["first_failed"] == ["format"]


def test_a_crashed_run_resumes_without_repeating_a_call(tmp_path: Path, arm: KgSparql) -> None:
    questions = _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS), ("q2", "f", DISBURSED))
    spec = _spec(tmp_path, questions, repeat=2)
    script = KgScript({STATUS: [NO_LIMIT, GOOD_STATUS], DISBURSED: [EMPTY]})
    with pytest.raises(ConnectionResetError):
        _run(spec, FakeOllama(answer=script, fail_after=2), arm, tmp_path)
    assert [s for s, _ in script.seen] == ["generate", "retry"]
    fake = FakeOllama(answer=script)
    result = _run(spec, fake, arm, tmp_path)
    # q1 r0: verbalise; q1 r1: generate, retry, verbalise; q2 r0 and r1: generate
    assert [stage_of(c["messages"]) for c in fake.chats] == [
        "verbalise",
        "generate",
        "retry",
        "verbalise",
        "generate",
        "generate",
    ]
    assert (result.called, result.cached) == (6, 2)
    items = sorted(p.read_bytes() for p in (spec.root / spec.run_id / "items").rglob("*.json"))
    assert len(items) == 4
    again = FakeOllama(answer=script)
    rerun = _run(spec, again, arm, tmp_path)
    assert again.chats == []
    assert (rerun.called, rerun.cached) == (0, 8)
    assert sorted(p.read_bytes() for p in (spec.root / spec.run_id / "items").rglob("*.json")) == items
    assert rerun.manifest["validity"]["items"] == 4


def test_a_timeout_is_a_failed_check(tmp_path: Path, arm: KgSparql, graph: KnowledgeGraph) -> None:
    class Slow(KnowledgeGraph):
        def execute(self, text: str, *, timeout_s: float, row_cap: int = 1000) -> Execution:
            return Execution(timed_out=True, elapsed_ns=int(timeout_s * 1e9))

    slow = Slow(store=graph.store, sha256=SHA, schema=graph.schema)
    arm.open_graph = lambda: slow
    script = KgScript({STATUS: [GOOD_STATUS, GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    assert result.items[0].status == "invalid"
    assert "[timeout] the query did not finish within 10 s" in script.seen[1][1][-1]["content"]
    assert result.manifest["validity"]["failed_checks"] == {"timeout": 1}


def test_the_query_runs_with_a_real_timeout(graph: KnowledgeGraph) -> None:
    heavy = "SELECT (COUNT(*) AS ?n) WHERE { ?a ?p ?b . ?c ?q ?d }"  # about a second on the fixture
    assert graph.execute(heavy, timeout_s=0.001).timed_out
    done = graph.execute("ASK { ?s ?p ?o }", timeout_s=10)
    assert (done.timed_out, done.boolean, done.empty) == (False, True, False)
    capped = graph.execute("SELECT ?s WHERE { ?s ?p ?o }", timeout_s=10, row_cap=3)
    assert (len(capped.rows), capped.truncated) == (3, True)


def test_the_run_manifest_hashes_the_arm_config_and_holds_no_text(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [NO_LIMIT, GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    result = _run(spec, FakeOllama(answer=script), arm, tmp_path)
    config = result.manifest["arm"]["config"]
    assert config["few_shot"]["k"] == fewshot.K
    assert config["few_shot"]["pool_sha256"] == arm.pool.sha256
    assert config["verbaliser"] == {"rows_shown": 50, "cell_chars": 200, "source_chars": context.SOURCE_CHARS}
    assert config["limit"]["max"] == 1000
    assert config["timeout_s"] == 10.0
    assert config["retries"] == 1
    assert set(config["templates"]) == {
        "instruction",
        "kg_sparql_generate",
        "kg_sparql_retry",
        "kg_sparql_verbalise",
    }
    assert len(config["schema_text_sha256"]) == 64
    assert set(result.manifest["prompt_templates"]) == set(config["templates"])
    for path in result.run_dir.rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert "current status of project" not in text  # no question text
        assert "This step writes" not in text and "Prefixes (declared" not in text  # no prompt text


def test_another_arm_config_is_another_run(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)))
    _run(spec, FakeOllama(answer=script), arm, tmp_path)
    arm.rows_shown = 10
    with pytest.raises(EvalError, match=r"exists with other settings \(arm\)"):
        _run(spec, FakeOllama(answer=script), arm, tmp_path)


def test_bench_sums_an_items_calls(tmp_path: Path, arm: KgSparql) -> None:
    script = KgScript({STATUS: [NO_LIMIT, GOOD_STATUS]})
    spec = _spec(tmp_path, _questions(tmp_path / "q.jsonl", ("q1", "a", STATUS)), repeat=2)
    _, body = bench.bench(spec, client=FakeOllama(answer=script).client(), repo_root=tmp_path, arm=arm)
    row = body["items"][0]
    assert row["calls"] == 3
    assert row["prompt_eval_count"] == 360
    assert row["latency_s"] == pytest.approx(6.0, abs=0.01)
    assert body["totals"]["invalid"] == 0
    assert body["agreement"]["same_answer"] == 1


def test_the_table_shows_labels_counts_and_cuts(graph: KnowledgeGraph) -> None:
    ex = graph.execute(
        "SELECT ?c ?n WHERE { ?c a kgl:Country ; kgl:iso3166Alpha3 ?n } ORDER BY ?n LIMIT 1000", timeout_s=10
    )
    text = table(ex, graph, rows_shown=2, cell_chars=200)
    lines = text.splitlines()
    assert lines[0] == "?c | ?n"
    assert lines[1].startswith("country-") and "[" in lines[1]
    assert lines[-1] == f"({len(ex.rows)} row(s), the first 2 shown)"
    assert len(lines) == 4
    short = table(ex, graph, rows_shown=1, cell_chars=12)
    assert len(short.splitlines()[1].split(" | ")[0]) == 12
    assert table(Execution(boolean=False), graph, rows_shown=5, cell_chars=5) == "ASK result: false"
    unbound = Execution(variables=("x",), rows=((None,),))
    assert unbound.empty
    assert table(unbound, graph, rows_shown=5, cell_chars=5) == "?x\n-\n(1 row(s))"


def test_the_table_keeps_to_the_shared_context_budget(graph: KnowledgeGraph) -> None:
    ex = graph.execute(
        "SELECT ?c ?n WHERE { ?c a kgl:Country ; kgl:iso3166Alpha3 ?n } ORDER BY ?n LIMIT 1000", timeout_s=10
    )
    full = table(ex, graph, rows_shown=50, cell_chars=200)
    assert len(full) <= context.SOURCE_CHARS
    small = table(ex, graph, rows_shown=50, cell_chars=200, budget=300)
    lines = small.splitlines()
    assert len(small) <= 300
    shown = len(lines) - 2
    assert 1 <= shown < 50
    assert lines[-1] == f"({len(ex.rows)} row(s), the first {shown} shown)"
    assert lines[1:-1] == full.splitlines()[1 : 1 + shown]  # whole rows, in order


def test_the_open_store_must_match_the_build_report(tmp_path: Path, schema: kg_schema.Schema) -> None:
    folder = tmp_path / "store"
    writer = ox.Store(str(folder))
    writer.add(ox.Quad(ox.NamedNode("http://e/s"), ox.NamedNode("http://e/p"), ox.Literal("o")))
    writer.flush()
    del writer
    report = tmp_path / "build-report.json"
    report.write_text(json.dumps({"store_nquads_sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(EvalError, match="rebuild with `kglab all`"):
        KnowledgeGraph.open(schema, folder, report)
    with pytest.raises(EvalError, match="no store at"):
        KnowledgeGraph.open(schema, tmp_path / "none", report)
    reader = ox.Store.read_only(str(folder))
    report.write_text(
        json.dumps({"store_nquads_sha256": hashlib.sha256(store_mod.canonical_nquads(reader)).hexdigest()}),
        encoding="utf-8",
    )
    del reader
    opened = KnowledgeGraph.open(schema, folder, report)
    assert opened.terms.predicates >= {"http://e/p"}
    report.write_text("{}", encoding="utf-8")
    with pytest.raises(EvalError, match="no store_nquads_sha256"):
        KnowledgeGraph.open(schema, folder, report)


# ------------------------------------------------------------------------------------- retry hints (D-034)


def test_similarity_and_nearest_ties_in_order() -> None:
    assert kg_sparql.similarity("kgl:hasSector", "kgl:HASSECTOR") == 1.0
    assert kg_sparql.similarity("kgl:abc", "kgl:xyz") == 0.0
    names = [str(KGL) + n for n in ("hasB", "hasA", "hasSafeguardCategory")]
    assert kg_sparql.nearest(str(KGL) + "hasC", names, 2) == ["kgl:hasA", "kgl:hasB"]
    assert kg_sparql.nearest(str(KGL) + "eaCategory", names, 1) == ["kgl:hasSafeguardCategory"]


def test_hints_name_the_nearest_terms_the_schema_text_shows(
    schema: kg_schema.Schema, graph: KnowledgeGraph
) -> None:
    query = "SELECT ?s WHERE { ?p a kgl:Projet ; kgl:hasSectr ?s ; kgl:hasSector project:wb-P000000 } LIMIT 5"
    a = analyse(query)
    shown = kg_sparql.shown_terms(kg_schema.schema_text(schema))
    found = static_failures(a, schema, graph.terms)
    lines = kg_sparql.hints(tuple(found), a, schema, graph.terms, shown)
    assert lines[0].startswith("kgl:hasSectr is not a property; the nearest are kgl:hasSector")
    assert lines[1].startswith("kgl:Projet is not a class; the nearest are kgl:Project")
    assert len(lines) == 2  # an unknown instance gets no hint of its own
    offered = {t for line in lines for t in line.split("are ", 1)[1].split(", ")}
    assert len(offered) == 2 * kg_sparql.NEAREST and offered <= shown
    assert "kgl:Project" in shown and "dcterms:title" not in shown  # the text, not every schema term


def test_hints_give_a_named_propertys_pattern_domain_and_range(
    schema: kg_schema.Schema, graph: KnowledgeGraph
) -> None:
    shown = kg_sparql.shown_terms(kg_schema.schema_text(schema))
    query = "SELECT ?s WHERE { document:wds-1 kgl:hasSector ?s } LIMIT 5"
    failure = Failure(
        "admissibility",
        "the query returned no rows, which cannot be read as no answer: document:wds-1 is a kgl:Document,"
        " but kgl:hasSector applies to kgl:Project",
    )
    declared = schema.properties[str(KGL) + "hasSector"]
    domain, target = (kg_schema.compact(t or "") for t in (declared.domain, declared.range))
    pattern = f"in document:wds-1 kgl:hasSector ?s: kgl:hasSector goes from {domain} to {target}"
    assert kg_sparql.hints((failure,), analyse(query), schema, graph.terms, shown) == [pattern]
    other = Failure("limit", "a SELECT without aggregates must end with LIMIT n, with n at most 1000")
    assert kg_sparql.hints((other,), analyse(query), schema, graph.terms, shown) == []  # no property named


def test_the_retry_message_keeps_the_checks_whole_and_hint_lines_within_the_cap(
    schema: kg_schema.Schema, graph: KnowledgeGraph
) -> None:
    shown = kg_sparql.shown_terms(kg_schema.schema_text(schema))
    misused = " ; ".join(f"kgl:notAProperty{i} ?o{i}" for i in range(20))
    a = analyse(f"SELECT * WHERE {{ ?p {misused} }} LIMIT 5")
    failures = tuple(static_failures(a, schema, graph.terms))
    lines = kg_sparql.hints(failures, a, schema, graph.terms, shown)
    message = kg_sparql.feedback(failures, lines)
    assert len(lines) == 20 and len(message) <= kg_sparql.MESSAGE_CHARS
    assert message.startswith(kg_sparql.feedback(failures)) and message.count("\n") < 20
    long = Failure("terms", "x" * 700)
    assert kg_sparql.feedback((long,), ["h"]) == f"[terms] {'x' * 700}"  # the check's message is never cut
    assert kg_sparql.hints((), a, schema, graph.terms, shown) == []
    assert (
        kg_sparql.hints((Failure("format", kg_sparql.FORMAT_MESSAGE),), None, schema, graph.terms, shown)
        == []
    )
    assert kg_sparql.feedback((Failure("limit", "x"),), ["h1", "h2", "h1"]) == "[limit] x\nh1\nh2"
