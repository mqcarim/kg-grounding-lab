"""The kg_sparql prompt's parts: the schema text, the few-shot pool and its choice, the templates."""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from kglab.eval import EvalError, arms, fewshot, kg_schema, prompts
from kglab.eval.arms import Question
from kglab.eval.kg_sparql import TEMPLATES, KgSparql
from kglab.eval.prompts import MalformedAnswerError
from kglab.namespaces import KGL, PREFIXES
from tests._paths import REPO

DEV = REPO / "data" / "questions" / "v1" / "dev.jsonl"


@pytest.fixture(scope="module")
def schema() -> kg_schema.Schema:
    return kg_schema.load()


@pytest.fixture(scope="module")
def pool() -> fewshot.Pool:
    return fewshot.load_pool()


def test_the_schema_text_is_deterministic_and_compact(schema: kg_schema.Schema) -> None:
    text = kg_schema.schema_text(schema)
    assert text == kg_schema.schema_text(kg_schema.load())
    assert text.endswith("\n") and "\r" not in text
    assert len(text) < 16_000  # about 4,000 tokens at four characters a token
    terms = [line.split(" # ")[0] for line in text.splitlines()]  # without the property's comment
    for line in (
        "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>",
        "kgl:Country < dcterms:Location, skos:Concept",
        "kgl:locatedIn: kgl:Project -> dcterms:Location",
        "kgl:amount: kgl:Financing -> literal (xsd:decimal)",
        "kgl:financedBy: kgl:Project -> kgl:Organisation; shortcut, filled from kgv:role-lender",
        "kgl:approvalDate: kgl:Project -> literal; shortcut, filled from kgv:milestone-approval",
    ):
        assert line in terms, line
    assert "kgl:hasDocument: kgl:Project -> kgl:Document # A document about the project." in text.splitlines()
    assert (
        "kgl:partOfSourceProject: kgl:Project -> kgl:SourceProject # The project, as the source numbers it,"
        in text
    )
    assert not re.search(r"\(D-\d", text)  # no pointers into the decision log
    assert 'kgv:flow-type "Financial flow types": kgv:flow-commitment "Commitment"' in text
    assert "<http://www.w3.org/ns/org#subOrganizationOf>" in text  # not a predeclared prefix: written in full


def test_the_schema_reads_classes_properties_and_schemes(schema: kg_schema.Schema) -> None:
    ttl = (REPO / "ontology" / "kgl.ttl").read_text("utf-8")
    declared = sorted(str(KGL) + c for c in re.findall(r"^kgl:(\w+) a owl:Class", ttl, re.M))
    assert sorted(c for c in schema.classes if c.startswith(str(KGL))) == declared
    hs = schema.properties[str(KGL.hasStatus)]
    assert (hs.kind, hs.domain, hs.range) == ("object", str(KGL.Project), str(KGL.Status))
    assert schema.compatible([str(KGL.Country)], PREFIXES["skos"] + "Concept")
    assert schema.compatible([PREFIXES["skos"] + "Concept"], str(KGL.Sector))
    assert not schema.compatible([str(KGL.Country)], str(KGL.Project))
    document = [PREFIXES["prov"] + "Entity", "http://xmlns.com/foaf/0.1/Document", str(KGL.Document)]
    assert schema.most_specific(document) == {str(KGL.Document)}
    assert not schema.compatible(document, str(KGL.Project))  # prov:Entity is above both: it does not count
    assert schema.compatible(document, PREFIXES["prov"] + "Entity")
    vocab = "".join(p.read_text("utf-8") for p in sorted((REPO / "ontology" / "vocab").glob("*.ttl")))
    assert len(schema.schemes) == len(re.findall(r"^kgv:[\w-]+ a skos:ConceptScheme", vocab, re.M))
    assert schema.files == ("kgl.ttl", "geography.ttl", "mappings.ttl", "schemes.ttl")


def test_compact_writes_a_prefixed_name_only_where_one_reads() -> None:
    assert kg_schema.compact(str(KGL.Project)) == "kgl:Project"
    assert kg_schema.compact("https://w3id.org/kg-grounding-lab/id/organisation/er/r-1") == (
        "<https://w3id.org/kg-grounding-lab/id/organisation/er/r-1>"
    )
    assert kg_schema.compact("http://example.org/x") == "<http://example.org/x>"


def test_the_pool_holds_every_dev_question_with_a_gold_query_and_every_fixture(pool: fewshot.Pool) -> None:
    rows = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines()]
    with_gold = [r["id"] for r in rows if r["category"] != "e"]
    ids = [e.id for e in pool.examples]
    assert ids[: len(with_gold)] == with_gold
    assert ids[len(with_gold) :] == [f"cq:{p.stem}" for p in sorted((REPO / "tests" / "cq").glob("cq*.rq"))]
    first = pool.examples[0]
    assert first.question == rows[0]["question"]
    assert first.sparql.startswith("SELECT ?document ?answer WHERE { VALUES ?document { document:wds-")
    assert first.sparql.endswith("\nLIMIT 100")
    assert not any(line.startswith("PREFIX kgl:") for e in pool.examples for line in e.sparql.splitlines())
    cq15 = next(e for e in pool.examples if e.id == "cq:cq15-lending-windows")
    assert cq15.sparql.startswith("PREFIX org: <http://www.w3.org/ns/org#>")  # not predeclared: kept
    assert cq15.question.startswith("How many project records does each group lend to")
    assert pool.twins["f-wb-dac"] == {"a-dac-code"}
    assert "f-wb-dac" in pool.twins["a-dac-code"]


def test_a_two_slot_gold_query_is_bound_by_one_values_row() -> None:
    slots = (("country", "country"), ("sector", "concept:sector"))
    t = fewshot.Template("c-x", "c-x", "c", slots, "SELECT ?answer WHERE { ?p ?q ?r }", None)
    assert fewshot.bind(t, {"country": "country-KAZ", "sector": "wb-sector-AL"}) == (
        "SELECT ?answer WHERE { VALUES (?country ?sector) { (kgv:country-KAZ kgv:wb-sector-AL) } ?p ?q ?r }"
    )
    with pytest.raises(EvalError, match="has no namespace"):
        fewshot.slot_term("year", "2019")
    assert fewshot.slot_term("project", "er/r-1") == "<https://w3id.org/kg-grounding-lab/id/project/er/r-1>"


def test_no_example_comes_from_the_asked_family_or_its_twin(pool: fewshot.Pool) -> None:
    rows = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines()]
    chosen_sets = set()
    for r in rows:
        chosen = pool.choose(r["id"], r["family"])
        assert len(chosen) == fewshot.K
        families = [e.family for e in chosen]
        assert len(set(families)) == fewshot.K  # one per family
        assert not set(families) & pool.excluded(r["family"]), r["id"]
        assert pool.choose(r["id"], r["family"]) == chosen  # deterministic
        chosen_sets.add(tuple(e.id for e in chosen))
    assert len(chosen_sets) > len(rows) // 2  # questions get different examples
    assert pool.excluded("f-wb-dac") == {"f-wb-dac", "a-dac-code"}
    used = Counter(e.id.startswith("cq:") for s in chosen_sets for e in pool.examples if e.id in s)
    assert used[True] and used[False]  # both kinds are drawn


def test_the_generation_prompt_holds_the_instruction_schema_examples_and_question(
    schema: kg_schema.Schema, pool: fewshot.Pool
) -> None:
    arm = KgSparql(schema=schema, pool=pool, corpus_manifest_sha="f" * 64, open_graph=lambda: None)  # type: ignore[arg-type, return-value]
    q = Question("a-project-status|x", "dev", "a", "a-project-status", "a-project-status", "What is {it}?")
    messages, sha, ids = arm.generation(q)
    assert messages[0] == {"role": "system", "content": prompts.template_text("instruction")}
    user = messages[1]["content"]
    assert user.startswith("This step writes a query")
    assert kg_schema.schema_text(schema) in user
    assert user.rstrip().endswith("Question: What is {it}?")  # a brace in a question is kept
    assert '{"sparql": "<the query>"}' in user
    assert all(f"Question: {e.question}" in user for e in pool.examples if e.id in ids)
    assert len(ids) == fewshot.K and not any(i.startswith("a-project-status|") for i in ids)
    assert arm.generation(q) == (messages, sha, ids)
    assert set(arm.template_shas()) == set(TEMPLATES)


def test_fill_slots_fills_each_slot_once_in_one_pass() -> None:
    assert prompts.fill_slots("{a} and {b} {c}", {"a": "{b}", "b": "x"}) == "{b} and x {c}"
    with pytest.raises(EvalError, match=r"\{a\} exactly once"):
        prompts.fill_slots("{a}{a}", {"a": "x"})
    with pytest.raises(EvalError, match=r"\{b\} exactly once"):
        prompts.fill_slots("{a}", {"a": "x", "b": "y"})


def test_the_kg_sparql_templates_are_lf_and_hold_their_slots() -> None:
    for name, slots in (
        ("kg_sparql_generate", ("schema", "examples", "question")),
        ("kg_sparql_retry", ("error",)),
        ("kg_sparql_verbalise", ("rows", "question")),
    ):
        text = prompts.template_text(name)
        for slot in slots:
            assert text.count("{" + slot + "}") == 1, (name, slot)


@pytest.mark.parametrize(
    ("content", "match"),
    [
        ("SELECT", "not JSON"),
        ('["x"]', "not a JSON object"),
        ('{"sparql": "SELECT", "note": "x"}', "not exactly one field"),
        ('{"sparql": "  "}', "not a non-empty string"),
        ('{"sparql": 3}', "not a non-empty string"),
    ],
)
def test_a_generation_reply_must_be_one_sparql_string(content: str, match: str) -> None:
    with pytest.raises(MalformedAnswerError, match=match):
        prompts.parse_sparql(content)


def test_a_good_generation_reply_parses() -> None:
    assert prompts.parse_sparql('{"sparql": "ASK {}"}') == {"sparql": "ASK {}"}
    assert prompts.SPARQL_SCHEMA["required"] == ["sparql"]


def test_the_arm_builds_from_the_repository_without_opening_the_store() -> None:
    arm = arms.get("kg_sparql")
    assert isinstance(arm, KgSparql)
    report = json.loads((REPO / "data" / "build" / "build-report.json").read_text(encoding="utf-8"))
    assert arm.corpus_manifest_sha == report["store_nquads_sha256"]
    assert arm._graph is None  # opened on the first question, once a run
    assert arm.multi_call
    assert arm.statuses == ("ok", "malformed", "refused", "invalid")
    assert arms.config_sha(arm) == arms.config_sha(arms.get("kg_sparql"))


def test_a_template_is_never_shown_the_fixture_it_was_written_from(pool: fewshot.Pool) -> None:
    templates = fewshot.read_templates()
    named = {t.family: t.cq for t in templates.values() if t.cq}
    assert len(named) == 14
    for family, cq in named.items():
        fixture = {f for f in pool.excluded(family) if f.startswith("cq:")}
        assert len(fixture) == 1 and fixture.pop().startswith(f"cq:{cq.lower()}-"), family
        for n in range(40):  # whatever the question id, the hash order never reaches it
            chosen = pool.choose(f"{family}|probe-{n}", family)
            assert not any(e.id.startswith(f"cq:{cq.lower()}-") for e in chosen)
