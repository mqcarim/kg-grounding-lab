"""The hybrid_ppr arm: linking, personalised PageRank, facts, the shared budget, and a run through the runner.

Every graph, label and text here is made up: a small synthetic graph in a temporary pyoxigraph store and the
retrieval tests' synthetic corpus, embedder and reranker. No test reads the store as built or a World Bank
document.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pyoxigraph as ox
import pytest

from kglab.eval import EvalError, arms, canonical, context, kg_schema, prompts, sha256_text
from kglab.eval.cache import Cache
from kglab.eval.hybrid_ppr import (
    EDGE_EXCLUDED,
    FACT_EXCLUDED,
    ID_PREDICATES,
    LABEL_PREDICATES,
    NONE_SHOWN,
    Adjacency,
    HybridPpr,
    Linker,
    corpus_sha,
    facts,
    normalise,
    ppr,
    predicate_name,
    seeds_of,
    source_blocks,
    split_budget,
)
from kglab.eval.kg import KnowledgeGraph
from kglab.eval.runner import RunSpec, item_path, run
from kglab.namespaces import PREFIXES, turtle_prefixes
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import Corpus
from kglab.retrieval.search import Retriever
from tests._eval_fake import OPTIONS, FakeOllama
from tests._retrieval_fake import fake_embed, fake_rerank, synthetic_corpus

GRAPH_SHA = "a" * 64
ID = "https://w3id.org/kg-grounding-lab/id/"
KGV = PREFIXES["kgv"]
P1, P2 = f"{ID}project/wb-P900001", f"{ID}project/wb-P900002"
DOC = f"{ID}document/wds-900001"
ZED, CANAL, WORKS = f"{KGV}country-ZZA", f"{KGV}wb-sector-XX", f"{KGV}wb-sector-XA"

TRIG = """
graph:prov {
    graph:src-test a kgl:AssertionGraph ; prov:wasDerivedFrom srcfile:test .
}
graph:codelists-test {
    kgv:country a skos:ConceptScheme ; skos:prefLabel "Countries"@en .
    kgv:country-ZZA a skos:Concept ; skos:inScheme kgv:country ; skos:prefLabel "Zedland"@en ;
        kgl:iso3166Alpha2 "ZA" ; kgl:iso3166Alpha3 "ZZA" .
    kgv:wb-sector-XX a skos:Concept ; skos:prefLabel "Canal"@en ; skos:notation "XX" .
    kgv:wb-sector-XA a skos:Concept ; skos:prefLabel "Canal Works"@en ; skos:notation "XA" ;
        skos:broader kgv:wb-sector-XX .
    kgv:status-2 a skos:Concept ; skos:prefLabel "Active"@en .
    kgv:currency-ZZZ a skos:Concept ; skos:prefLabel "Zed crown"@en ; skos:notation "ZZZ" .
    organisation:world-bank a kgl:Organisation ; skos:prefLabel "Example Lender"@en .
}
graph:src-test {
    project:wb-P900001 a kgl:Project ; dcterms:identifier "P900001" ;
        dcterms:title "Synthetic Feeder Project"@en ;
        kgl:locatedIn kgv:country-ZZA ; kgl:hasStatus kgv:status-2 ; kgl:reportedBy organisation:world-bank ;
        kgl:hasClassification node:wb-P900001-classification-1 ; kgl:hasDocument document:wds-900001 ;
        kgl:hasFinancing node:wb-P900001-financing-1 .
    node:wb-P900001-classification-1 a kgl:Classification ; kgl:classifiedAs kgv:wb-sector-XA ;
        kgl:sharePercent 100.0 .
    node:wb-P900001-financing-1 a kgl:Financing ; kgl:amount 5000000.00 ; kgl:currency kgv:currency-ZZZ .
    document:wds-900001 a kgl:Document ; dcterms:identifier "wds-900001" ; dcterms:title "Synthetic note"@en ;
        dcterms:license <https://example.org/terms> ; kgl:sha256 "0000" .
    project:wb-P900002 a kgl:Project ; dcterms:identifier "P900002" ;
        dcterms:title "Synthetic Pump Project"@en ;
        kgl:locatedIn kgv:country-ZZA ; kgl:hasStatus kgv:status-2 ; kgl:reportedBy organisation:world-bank .
    project:wb-P900002 kgl:correspondsTo project:wb-P900002 .
}
graph:inferred {
    project:wb-P900001 kgl:locatedIn kgv:country-ZZA ; kgl:hasSector kgv:wb-sector-XA .
}
"""


def _store(folder: Path) -> ox.Store:
    store = ox.Store(str(folder))
    store.load((turtle_prefixes() + TRIG).encode("utf-8"), format=ox.RdfFormat.TRIG)
    return store


@pytest.fixture(scope="module")
def graph(tmp_path_factory: pytest.TempPathFactory) -> KnowledgeGraph:
    store = _store(tmp_path_factory.mktemp("store") / "store")
    return KnowledgeGraph(store=store, sha256=GRAPH_SHA, schema=kg_schema.load())


@pytest.fixture(scope="module")
def adjacency(graph: KnowledgeGraph) -> Adjacency:
    return Adjacency.from_store(graph.store)


@pytest.fixture(scope="module")
def linker(graph: KnowledgeGraph, adjacency: Adjacency) -> Linker:
    return Linker.from_store(graph.store, adjacency.nodes)


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Corpus:
    return synthetic_corpus(tmp_path_factory.mktemp("chunks"))


def _retriever(corpus: Corpus) -> Retriever:
    vectors = fake_embed([corpus.indexed_text(i, headers=True) for i in range(len(corpus))])
    return Retriever(corpus, RetrievalConfig(), vectors, fake_embed, fake_rerank)


def _arm(graph: KnowledgeGraph, corpus: Corpus, **kw: Any) -> HybridPpr:
    return HybridPpr(
        graph_sha=GRAPH_SHA, open_graph=lambda: graph, open_retriever=lambda: _retriever(corpus), **kw
    )


def _question(text: str, qid: str = "q1") -> arms.Question:
    return arms.Question(qid, "dev", "a", "a-fam", "t", text)


def _spans(question: str, links: Any) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    return [(question[link.start : link.end], link.rules, link.nodes) for link in links]


# ------------------------------------------------------------------------------------------------- linking


def test_normalise_maps_each_character_back_to_the_question() -> None:
    text, starts, ends = normalise("  \uff30900001  in\tCANAL ", fold=True)
    assert text == "p900001 in canal"
    assert (starts[0], ends[0]) == (2, 3)  # the full-width P
    assert text[8:10] == "in" and (starts[8], ends[9]) == (11, 13)
    assert normalise("Cafe\u0301", fold=False)[0] == "Café"  # NFKC composes the accent
    assert normalise("Cafe\u0301", fold=False)[2][-1] == 5  # and keeps it with its letter


def test_identifiers_and_iri_local_parts_link_case_sensitively(linker: Linker) -> None:
    q = "Is P900001 (document wds-900001) in ZA, or in za, ZAZ or ZA-1?"
    assert _spans(q, linker.link(q)) == [
        ("P900001", ("identifier",), (P1,)),
        ("wds-900001", ("identifier", "iri"), (DOC,)),
        ("ZA", ("identifier",), (ZED,)),
    ]


def test_labels_link_case_insensitively_as_whole_words(linker: Linker) -> None:
    q = "Which projects in zedland are under CANAL   works, or canals, or Zedlanders?"
    assert _spans(q, linker.link(q)) == [
        ("zedland", ("label",), (ZED,)),
        ("CANAL   works", ("label",), (WORKS,)),  # the longer label; "Canal" inside it is dropped
    ]


def test_an_overlapping_shorter_match_is_dropped_and_a_separate_one_kept(linker: Linker) -> None:
    q = "Canal Works and Canal"
    found = linker.link(q)
    assert _spans(q, found) == [
        ("Canal Works", ("label",), (WORKS,)),
        ("Canal", ("label",), (CANAL,)),
    ]
    assert seeds_of(found) == tuple(sorted((WORKS, CANAL)))


def test_short_labels_do_not_link_and_ambiguous_names_link_nothing() -> None:
    names = [("n:a", LABEL_PREDICATES[0], "Dam"), ("n:b", LABEL_PREDICATES[0], "Dams")]
    names += [(f"n:{i}", LABEL_PREDICATES[0], "Water Supply") for i in range(4)]
    names += [("n:x", ID_PREDICATES[1], "7"), ("n:y", ID_PREDICATES[1], "77")]
    linker = Linker.build(names, [], max_senses=3)
    q = "Dam, Dams, Water Supply, 7 and 77"
    found = linker.link(q)
    assert _spans(q, found) == [
        ("Dams", ("label",), ("n:b",)),
        ("Water Supply", ("label",), ()),
        ("77", ("identifier",), ("n:y",)),
    ]
    assert found[1].senses == 4  # recorded, linked to none, its span still taken
    assert seeds_of(found) == ("n:b", "n:y")


def test_the_linker_reads_every_name_predicate_of_the_question_set() -> None:
    from kglab.questions import LABELS  # noqa: PLC0415 - the census machinery; only this test needs it

    values = LABELS.split("VALUES ?p {")[1].split("}")[0].split()
    full = {PREFIXES[v.split(":")[0]] + v.split(":")[1] for v in values}
    assert full <= set(ID_PREDICATES) | set(LABEL_PREDICATES)


# --------------------------------------------------------------------------------------- the graph and PPR


def test_the_adjacency_keeps_instance_edges_both_ways_and_drops_the_rest(adjacency: Adjacency) -> None:
    nodes = adjacency.nodes
    assert list(nodes) == sorted(nodes)
    assert not any(n.startswith(f"{ID}graph/") or n.endswith("#Project") for n in nodes)  # no types
    assert f"{KGV}status-2" not in nodes and f"{KGV}currency-ZZZ" not in nodes  # code-list hubs
    assert f"{KGV}country" not in nodes  # skos:inScheme
    assert "https://example.org/terms" not in nodes  # the licence
    assert P2 in nodes  # its self-loop is dropped, its other edges kept

    def neighbours(iri: str) -> list[str]:
        i = adjacency.position(iri)
        assert i is not None
        return [nodes[j] for j in adjacency.indices[adjacency.indptr[i] : adjacency.indptr[i + 1]]]

    # locatedIn is asserted in two graphs: one edge; hasSector is inferred: an edge of its own
    assert neighbours(ZED) == [P1, P2]
    assert neighbours(WORKS) == sorted([CANAL, f"{ID}node/wb-P900001-classification-1", P1])
    assert neighbours(CANAL) == [WORKS]  # skos:broader is kept, both ways
    assert int(adjacency.degree.sum()) == 2 * adjacency.triples


def _triangle(*extra: tuple[str, str, str]) -> Adjacency:
    return Adjacency.build([("a", "p", "b"), ("b", "p", "c"), ("c", "p", "a"), *extra])


def test_ppr_matches_the_hand_computed_vector_of_a_triangle() -> None:
    d = 0.85
    ranking = ppr(_triangle(), ["a"], damping=d)
    expected = np.array([(2 - d) / (2 + d), d / (2 + d), d / (2 + d)])  # solved by hand
    assert np.abs(ranking.scores - expected).max() < 1e-9
    assert abs(ranking.scores.sum() - 1) < 1e-12
    assert ranking.delta < 1e-10 and ranking.iterations < 100


def test_ppr_matches_a_direct_solve_and_gives_dangling_scores_back_to_the_seeds() -> None:
    adjacency = _triangle(("c", "p", "d"))
    ranking = ppr(adjacency, ["a", "z"], max_iterations=500)  # z has no edge
    assert ranking.nodes == ("a", "b", "c", "d", "z")
    n, d = 5, 0.85
    w = np.zeros((n, n))
    for i in range(4):
        for j in adjacency.indices[adjacency.indptr[i] : adjacency.indptr[i + 1]]:
            w[j, i] += 1 / adjacency.degree[i]
    p = np.array([0.5, 0, 0, 0, 0.5])
    w[:, 4] = p  # the score z holds goes back to the seeds
    expected = np.linalg.solve(np.eye(n) - d * w, (1 - d) * p)
    assert np.abs(ranking.scores - expected).max() < 1e-9
    assert abs(ranking.scores.sum() - 1) < 1e-12
    assert abs(ranking.score("z") - (1 - d) / (2 - d)) < 1e-9  # by hand: r_z = (1 - d) / 2 + d r_z / 2
    assert ranking.score("unknown") == 0.0


def test_ppr_stops_at_the_iteration_cap_and_ranks_ties_by_iri() -> None:
    capped = ppr(Adjacency.build([("a", "p", "b")]), ["a"], max_iterations=5)  # bipartite: slow
    assert capped.iterations == 5 and capped.delta > 1e-10
    ranking = ppr(_triangle(), ["a"])
    assert [n for n, _ in ranking.top(2)] == ["a", "b"]  # b and c tie; b first
    assert ranking.top(10)[0][0] == "a" and len(ranking.top(10)) == 3


def test_no_seed_ranks_nothing() -> None:
    ranking = ppr(_triangle(), [])
    assert ranking.top(5) == () and ranking.iterations == 0


# -------------------------------------------------------------------------------------------------- facts


def test_facts_are_the_top_nodes_triples_ranked_and_written_like_the_verbaliser(
    graph: KnowledgeGraph, adjacency: Adjacency
) -> None:
    ranking = ppr(adjacency, [P1])
    top = [n for n, _ in ranking.top(3)]
    lines, candidates = facts(graph, ranking, top)
    assert top[0] == P1
    assert lines[0].startswith("wb-P900001 | ")
    assert "wb-P900001 | kgl:locatedIn | country-ZZA [Zedland]" in lines
    assert "wb-P900001 | kgl:hasStatus | status-2 [Active]" in lines  # not an edge
    assert len(lines) == len(set(lines)) and candidates >= len(lines)
    assert not any("rdf:type" in line or "dcterms:license" in line or "kgl:sha256" in line for line in lines)
    assert not any("prov:" in line for line in lines)
    subjects = [line.split(" | ")[0] for line in lines]
    assert subjects[: subjects.count(subjects[0])] == [subjects[0]] * subjects.count(subjects[0])


def test_the_excluded_predicates_and_names() -> None:
    assert FACT_EXCLUDED < EDGE_EXCLUDED
    assert PREFIXES["rdf"] + "type" in FACT_EXCLUDED
    assert PREFIXES["kgl"] + "currency" in EDGE_EXCLUDED - FACT_EXCLUDED
    assert PREFIXES["skos"] + "broader" not in EDGE_EXCLUDED
    assert predicate_name(PREFIXES["kgl"] + "hasDocument") == "kgl:hasDocument"
    assert predicate_name("https://example.org/p") == "https://example.org/p"


# ------------------------------------------------------------------------------------------------- budget


def test_the_budget_split_gives_each_side_its_share_and_the_other_what_it_leaves() -> None:
    fact_lines = [f"f{i:02d}".ljust(9, ".") for i in range(20)]  # 10 characters a line with its joiner
    blocks = source_blocks((f"u{i}", "x" * 17) for i in range(10))  # 21 characters, 23 with the joiner
    shown_facts, shown_blocks = split_budget(fact_lines, blocks, fact_share=0.5, budget=100)
    assert (len(shown_facts), len(shown_blocks)) == (5, 2)
    assert context.size(shown_facts) + context.size(shown_blocks, "\n\n") <= 100
    # the passages' unused room goes back to the facts
    few_blocks = blocks[:1]
    shown_facts, shown_blocks = split_budget(fact_lines, few_blocks, fact_share=0.5, budget=100)
    assert (len(shown_facts), len(shown_blocks)) == (7, 1)
    # the facts' unused room goes to the passages
    shown_facts, shown_blocks = split_budget(fact_lines[:1], blocks, fact_share=0.5, budget=100)
    assert (len(shown_facts), len(shown_blocks)) == (1, 3)
    # no facts: the passages get the whole budget; a share of 1: the facts may take it all
    assert split_budget([], blocks, budget=100) == ((), tuple(blocks[:4]))
    assert split_budget(fact_lines, blocks, fact_share=1.0, budget=100)[1] == ()  # no 1-character scrap
    # a passage longer than its side's room is cut to it when the side has its whole share
    long_block = source_blocks([("u-long", "y" * 80)])
    shown_facts, shown_blocks = split_budget(fact_lines, long_block, fact_share=0.5, budget=100)
    assert len(shown_blocks[0]) == 51 and shown_blocks[0].endswith(context.ELLIPSIS)
    assert len(shown_facts) == 5


# ------------------------------------------------------------------------------------------------ the arm


def test_the_passages_come_from_the_run_file_and_a_resume_reuses_it(
    graph: KnowledgeGraph, corpus: Corpus, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q = _question("Which sector is project P900001 in, and where does Zedland stand?")
    first = _arm(graph, corpus)
    with pytest.raises(EvalError, match="call begin_run first"):
        first.sources(q)
    first.begin_run(tmp_path)
    shown, steps, _ = first.sources(q)
    run_file = tmp_path / steps["passages"]["run_file"]
    body = json.loads(run_file.read_text(encoding="utf-8"))
    assert steps["passages"]["run_sha256"] == sha256_text(canonical(body))
    assert [u for u, _ in steps["passages"]["retrieved"]] == [e["id"] for e in body["stages"]["reranked"]]
    assert "dense_index_manifest_sha256" in first.config
    # only the local-use passages are screened (kglab.eval.screen): fact sheets and open text are open data
    kinds = {u.id: u.kind for u in corpus.units}
    local_ids = [u for u, _ in shown["chunks"] if kinds[u] == "local"]
    assert all(f"[{u}]" in shown["local"] for u in local_ids)
    assert not any(f"[{u}]" in shown["local"] for u, _ in shown["chunks"] if kinds[u] != "local")
    assert local_ids and any(kinds[u] != "local" for u, _ in shown["chunks"])  # both kinds are shown here

    # a resume reads the recorded ranking and never ranks again
    def never(*_: Any) -> Any:
        raise AssertionError("a matching run file is reused, never retrieved again")

    monkeypatch.setattr(Retriever, "run", never)
    again = _arm(graph, corpus)
    again.begin_run(tmp_path)
    shown_again, steps_again, _ = again.sources(q)
    assert shown_again["chunks"] == shown["chunks"] and steps_again["passages"] == steps["passages"]


def test_the_prompt_bytes_config_and_keys_are_deterministic(
    graph: KnowledgeGraph, corpus: Corpus, tmp_path: Path
) -> None:
    q = _question("Which sector is project P900001 in, and where does Zedland stand?")
    one, two = _arm(graph, corpus), _arm(graph, corpus)
    one.begin_run(tmp_path / "one")
    two.begin_run(tmp_path / "two")
    shown_one, steps_one, _ = one.sources(q)
    shown_two, steps_two, _ = two.sources(q)
    assert canonical(one.prompt(q, shown_one)) == canonical(two.prompt(q, shown_two))
    assert shown_one["chunks"] == shown_two["chunks"] and steps_one == steps_two
    assert arms.config_sha(one) == arms.config_sha(two)
    assert one.corpus_manifest_sha == corpus_sha(GRAPH_SHA, corpus.manifest_sha256)
    assert arms.config_sha(one) != arms.config_sha(_arm(graph, corpus, fact_share=0.4))
    user = one.prompt(q, shown_one)[1]["content"]
    assert user.startswith(prompts.template_text("hybrid_ppr").split("{facts}")[0])
    assert "wb-P900001 | " in user
    assert user.rstrip("\n").endswith(f"Question: {q.question}")
    assert one.prompt(q, shown_one)[0]["content"] == prompts.template_text("instruction")
    for uid, _ in shown_one["chunks"]:
        assert f"[{uid}]\n" in user


def test_no_seed_gives_no_facts_and_the_passages_the_whole_budget(
    graph: KnowledgeGraph, corpus: Corpus, tmp_path: Path
) -> None:
    arm = _arm(graph, corpus, source_chars=2_000)
    arm.begin_run(tmp_path)
    q = _question("Which grid feeder and pump tariff meter?")
    shown, steps, _ = arm.sources(q)
    assert steps["link"] == {"links": [], "seeds": []}
    assert steps["ppr"]["top"] == [] and steps["facts"]["shown"] == 0
    assert shown["facts"] == "" and shown["chunks"]
    assert steps["passages"]["chars"] > 1_000  # more than the passages' half
    user = arm.prompt(q, shown)[1]["content"]
    assert f"Facts:\n{NONE_SHOWN}\n" in user


def test_a_graph_or_retriever_other_than_the_arms_is_refused(graph: KnowledgeGraph, corpus: Corpus) -> None:
    other = HybridPpr(graph_sha="b" * 64, open_graph=lambda: graph, open_retriever=lambda: _retriever(corpus))
    with pytest.raises(EvalError, match="built for"):
        _ = other.adjacency
    tuned = _arm(graph, corpus, retrieval=RetrievalConfig(rerank_n=5))
    with pytest.raises(EvalError, match="config is not the arm's"):
        _ = tuned.corpus_manifest_sha
    with pytest.raises(EvalError, match="damping"):
        _arm(graph, corpus, damping=1.0)
    with pytest.raises(EvalError, match="share"):
        _arm(graph, corpus, fact_share=1.5)
    with pytest.raises(EvalError, match="at least 1"):
        _arm(graph, corpus, top_nodes=0)
    assert "hybrid_ppr" in arms.ARMS


def test_a_run_through_the_runner_writes_ids_and_hashes_but_no_source_text(
    tmp_path: Path, graph: KnowledgeGraph, corpus: Corpus
) -> None:
    arm = _arm(graph, corpus, source_chars=3_000)
    questions = [
        ("q1", "Which sector is project P900001 classified under in Zedland?"),
        ("q2", "Which feeder tariff meter does the grid pump use?"),  # no seed
    ]
    path = tmp_path / "q.jsonl"
    path.write_text(
        "".join(
            json.dumps(
                {"id": i, "split": "dev", "category": "a", "family": "f", "template": "t", "question": q}
            )
            + "\n"
            for i, q in questions
        ),
        encoding="utf-8",
    )
    spec = RunSpec("hy-1", "dev", "hybrid_ppr", "qwen3:8b", path, tmp_path / "runs", OPTIONS)
    fake = FakeOllama()
    result = run(spec, client=fake.client(), repo_root=tmp_path, arm=arm)
    assert (result.called, result.cached) == (2, 0)
    assert len(fake.chats) == 2
    assert result.manifest["corpus_manifest_sha"] == corpus_sha(GRAPH_SHA, corpus.manifest_sha256)
    assert result.manifest["counts"]["ok"] == 2

    item = json.loads(item_path(result.run_dir, result.items[0].key).read_text(encoding="utf-8"))
    stages = [s["stage"] for s in item["steps"]]
    assert stages == ["link", "ppr", "facts", "passages", "answer"]
    link = item["steps"][0]
    assert link["seeds"] == sorted([P1, ZED])
    spans = [(x["start"], x["end"], x["rules"]) for x in link["links"]]
    q1 = questions[0][1]
    at, zed = q1.index("P900001"), q1.index("Zedland")
    assert spans == [(at, at + 7, ["identifier"]), (zed, zed + 7, ["label"])]
    assert item["steps"][1]["top"][0][0] in (P1, ZED)
    record = Cache(spec.root, spec.run_id).get(item["calls"][0])
    assert record is not None
    assert record.fields.params["facts_sha256"] == item["steps"][2]["sha256"]
    shown = item["steps"][3]["shown"]
    assert [list(c) for c in record.fields.chunks] == item["steps"][3]["retrieved"][:shown]

    # nothing the model was shown, and no question, is written anywhere in the run
    user = fake.chats[0]["messages"][1]["content"]
    fact_text = user.split("Facts:\n")[1].split("\n\nPassages:")[0]
    secrets = [corpus.texts[corpus.positions[uid]] for uid, _ in record.fields.chunks]
    secrets += [line for line in fact_text.split("\n") if line]
    secrets += [q for _, q in questions]
    assert secrets and all(len(s) > 20 for s in secrets)
    for written in result.run_dir.rglob("*"):
        if written.is_file():
            body = written.read_text(encoding="utf-8")
            assert not [s for s in secrets if s in body], written.name

    # a second run of the same spec finds every call in the cache
    again = run(spec, client=fake.client(), repo_root=tmp_path, arm=_arm(graph, corpus, source_chars=3_000))
    assert (again.called, again.cached) == (0, 2)
