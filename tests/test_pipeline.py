"""The offline pipeline end to end on small synthetic tables, and the read-only SPARQL endpoint."""

from __future__ import annotations

import dataclasses
import http.client
import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import cli, documents, enrich, pipeline, serve, tables
from kglab.config import load_scope
from kglab.fetch import documents as wds
from kglab.fetch.cache import RawCache
from tests import test_documents, test_enrich
from tests.test_build import AFDB, MANIFEST
from tests.test_build import tables as synthetic_tables


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> tuple[pipeline.PipelineResult, pipeline.Locations]:
    root = tmp_path_factory.mktemp("pipeline")
    where = _locations(root, dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256))
    return pipeline.run_all(where), where


def _locations(root: Path, t: tables.Tables) -> pipeline.Locations:
    (root / "tables").mkdir(parents=True, exist_ok=True)
    tables.save_tables(t, root / "tables")
    manifest = root / "raw.jsonl"
    manifest.write_text("".join(json.dumps(e) + "\n" for e in MANIFEST.values()), encoding="utf-8")
    return pipeline.Locations(
        root / "build",
        root / "store",
        root / "tables",
        manifest,
        root / "enrich",
        root / "documents" / "worldbank.jsonl",
        root / "documents" / "manifest.jsonl",
        root / "er",
    )


def test_the_pipeline_builds_validates_stores_and_infers(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
) -> None:
    result, where = run
    assert result.ok, result.log
    report = json.loads((where.out_dir / "build-report.json").read_text(encoding="utf-8"))
    assert report == result.report
    assert report["projects"] == {"afdb": 1, "worldbank": 1}
    assert report["shacl"] == {"violations": 0, "warnings": 0}
    assert report["inferred_quads"] > 0
    assert len(report["kg_nquads_sha256"]) == 64
    graphs = ox.Store()
    graphs.bulk_load(path=where.out_dir / "kg.nq", format=ox.RdfFormat.N_QUADS)
    assert report["named_graphs"] == len({q.graph_name for q in graphs}) > 1  # the graph names in kg.nq
    assert [line.split()[0] for line in result.log] == ["build", "validate", "store"]
    assert (where.out_dir / "shacl-report.json").is_file()


def test_the_pipeline_builds_the_published_enrichment_links(tmp_path: Path) -> None:
    where = _locations(tmp_path, dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256))
    tgts = test_enrich.TGTS
    enrich.write_jsonl(where.enrich_dir / enrich.TARGETS, [enrich.as_row(t) for t in tgts.values()])
    links = [{"concept": "wb-sector-LT", "label": "dac5:23630"}, {"concept": "wb-theme-80", "label": "none"}]
    enrich.write_jsonl(where.enrich_dir / enrich.LINKS, links)
    result = pipeline.run_all(where)
    assert result.ok, result.log
    assert result.report["enrichment_links"] == {"sector to dac5": 1}
    assert "1 enrichment links" in result.log[0]
    found = ox.Store(str(where.store_dir)).query(
        "ASK { GRAPH ?g { <https://w3id.org/kg-grounding-lab/vocab/wb-sector-LT> "
        "<http://www.w3.org/2004/02/skos/core#closeMatch> ?dac } }"
    )
    assert bool(found)


def test_the_pipeline_builds_the_document_index_and_the_open_text(tmp_path: Path) -> None:
    with_text = test_documents._with_text()  # a World Bank project with an abstract and an objective
    where = _locations(tmp_path, dataclasses.replace(with_text, scope_sha256=load_scope().sha256))
    record = test_documents._record()
    documents.write_index([record], where.documents_index)
    entry = {**MANIFEST[AFDB], "key": record.source_file, "licence": wds.TERMS}
    where.documents_manifest.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    result = pipeline.run_all(where)
    assert result.ok, result.log
    assert result.report["documents"] == {"abstract": 1, "pad": 1, "pdo": 1}
    assert result.report["chunks"] == 2
    assert "; 3 documents, 2 chunks" in result.log[0]
    found = ox.Store(str(where.store_dir)).query(
        "ASK { GRAPH ?g { ?p <https://w3id.org/kg-grounding-lab/ont#hasDocument> "
        "<https://w3id.org/kg-grounding-lab/id/document/wds-1> } }"
    )
    assert bool(found)


def test_a_file_in_both_manifests_stops_the_build(tmp_path: Path) -> None:
    where = _locations(tmp_path, dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256))
    documents.write_index([test_documents._record()], where.documents_index)
    where.documents_manifest.write_text(json.dumps(MANIFEST[AFDB]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="in both the raw and the documents manifest"):
        pipeline.run_all(where)


def test_the_store_answers_through_inferred_shortcuts(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
) -> None:
    store = serve.open_read_only(run[1].store_dir)
    body, media = serve.run_query(
        store,
        "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#> "
        "PREFIX org: <https://w3id.org/kg-grounding-lab/id/organisation/> "
        "PREFIX w3org: <http://www.w3.org/ns/org#> "
        # the line names IDA; "the World Bank" is IBRD and IDA together (D-017)
        "SELECT ?p WHERE { ?p kgl:financedBy/w3org:subOrganizationOf* org:world-bank }",
        "text/csv",
    )
    assert media == "text/csv"
    assert body.decode().splitlines() == [
        "p",
        "https://w3id.org/kg-grounding-lab/id/project/wb-P000001",
    ]


def test_a_rerun_rebuilds_the_store_from_scratch(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
) -> None:
    result, where = run
    again = pipeline.run_all(where)
    assert again.ok
    assert again.report == result.report  # byte-identical graph, same counts


def test_tables_for_another_scope_stop_the_pipeline(tmp_path: Path) -> None:
    where = _locations(tmp_path, dataclasses.replace(synthetic_tables(), scope_sha256="old"))
    result = pipeline.run_all(where)
    assert not result.ok
    assert "another scope" in result.log[-1]
    assert not where.store_dir.exists()


def test_a_shacl_violation_stops_the_pipeline_before_the_store(tmp_path: Path) -> None:
    t = synthetic_tables()
    untitled = tables.IatiRow(AFDB, dataclasses.replace(t.iati[0].activity, title=None, title_lang=None))
    t = dataclasses.replace(t, iati=(untitled,), scope_sha256=load_scope().sha256)
    where = _locations(tmp_path, t)
    result = pipeline.run_all(where)
    assert not result.ok
    assert "Project-title" in result.log[-1]
    assert not where.store_dir.exists()
    assert pipeline.run_all(where, max_violations=1).ok  # the threshold is explicit


def test_renormalising_needs_the_raw_cache(tmp_path: Path) -> None:
    where = _locations(tmp_path, synthetic_tables())
    with pytest.raises(LookupError):
        pipeline.run_all(where, renormalise_from=RawCache(tmp_path / "raw", tmp_path / "m.jsonl"))


# ------------------------------------------------------------------------------------------------ endpoint


@pytest.fixture(scope="module")
def endpoint(run: tuple[pipeline.PipelineResult, pipeline.Locations]) -> Iterator[str]:
    server = serve.make_server(run[1].store_dir, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


ASK = "ASK { ?s ?p ?o }"


def _get(url: str, headers: dict[str, str] | None = None, data: bytes | None = None) -> tuple[int, str, str]:
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.headers["Content-Type"], response.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.headers["Content-Type"], e.read().decode()


def test_get_query_returns_sparql_json(endpoint: str) -> None:
    status, media, body = _get(f"{endpoint}/sparql?query={urllib.parse.quote(ASK)}")
    assert (status, media) == (200, "application/sparql-results+json")
    assert json.loads(body)["boolean"] is True


def test_post_query_and_form_with_csv(endpoint: str) -> None:
    query = "SELECT (COUNT(*) AS ?n) WHERE { ?p a <https://w3id.org/kg-grounding-lab/ont#Project> }"
    status, media, body = _get(
        f"{endpoint}/sparql",
        {"Content-Type": "application/sparql-query", "Accept": "text/csv"},
        query.encode(),
    )
    assert (status, media, body.splitlines()) == (200, "text/csv", ["n", "2"])
    form = urllib.parse.urlencode({"query": query}).encode()
    status, _, body = _get(
        f"{endpoint}/sparql",
        {"Content-Type": "application/x-www-form-urlencoded", "Accept": "text/csv"},
        form,
    )
    assert (status, body.splitlines()) == (200, ["n", "2"])


def test_construct_returns_n_triples(endpoint: str) -> None:
    query = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o } LIMIT 1"
    status, media, body = _get(f"{endpoint}/sparql?query={urllib.parse.quote(query)}")
    assert (status, media) == (200, "application/n-triples")
    assert body.count(" .\n") == 1


@pytest.mark.parametrize(
    ("path", "headers", "data", "status"),
    [
        ("/sparql?update=" + urllib.parse.quote("CLEAR ALL"), {}, None, 403),
        ("/sparql?query=" + urllib.parse.quote("CLEAR ALL"), {}, None, 400),  # update syntax is not a query
        ("/sparql?query=" + urllib.parse.quote("SELEC nothing"), {}, None, 400),
        (
            "/sparql?query=" + urllib.parse.quote("SELECT * { SERVICE <http://127.0.0.1:1/> { } }"),
            {},
            None,
            400,
        ),
        ("/sparql", {}, None, 400),  # no query
        ("/sparql?query=a&query=b", {}, None, 400),  # two queries
        ("/", {}, None, 404),
        ("/other", {"Content-Type": "application/sparql-query"}, b"ASK {}", 404),
        ("/sparql", {"Content-Type": "text/plain"}, b"ASK {}", 415),
        ("/sparql", {"Content-Type": "application/sparql-query", "Content-Length": "2000000"}, b"", 413),
        ("/sparql", {"Content-Type": "application/sparql-query", "Content-Length": "-1"}, b"", 400),
        ("/sparql", {"Content-Type": "application/sparql-query", "Content-Length": "ten"}, b"", 400),
        ("/sparql", {"Content-Type": "application/sparql-query", "Content-Length": "\u00b2"}, b"", 400),
        ("/sparql?query=" + urllib.parse.quote(ASK), {"Host": "rebound.example"}, None, 403),  # DNS rebinding
        ("/sparql", {"Host": "rebound.example", "Content-Type": "application/sparql-query"}, b"ASK {}", 403),
    ],
)
def test_the_endpoint_refuses_what_it_does_not_serve(
    endpoint: str, path: str, headers: dict[str, str], data: bytes | None, status: int
) -> None:
    if "Content-Length" in headers:
        host, port = endpoint.removeprefix("http://").split(":")
        conn = http.client.HTTPConnection(host, int(port), timeout=10)
        conn.putrequest("POST", path)
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.endheaders()
        assert conn.getresponse().status == status
        conn.close()
        return
    assert _get(endpoint + path, headers, data)[0] == status


def test_the_store_is_opened_read_only(run: tuple[pipeline.PipelineResult, pipeline.Locations]) -> None:
    store = serve.open_read_only(run[1].store_dir)
    with pytest.raises(RuntimeError, match="read-write"):
        store.update("CLEAR ALL")
    assert isinstance(store, ox.Store)


# ------------------------------------------------------------------------------------------------ CLI


def test_cli_query_needs_a_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "none")
    assert cli.main(["query", ASK]) == 2
    assert cli.main(["serve"]) == 2
    assert "kglab all --offline" in capsys.readouterr().err


def test_cli_query(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(pipeline, "STORE_DIR", run[1].store_dir)
    assert cli.main(["query", "SELECT ?x WHERE { VALUES ?x { 1 } }"]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["x", "1"] and captured.err == ""
    # FROM does not narrow the union default graph: the answer stands, and stderr says so
    assert cli.main(["query", "SELECT ?x FROM <http://example.org/none> WHERE { VALUES ?x { 1 } }"]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["x", "1"] and "FROM is not applied" in captured.err
    q = tmp_path / "q.rq"
    q.write_text("SELECT ?x WHERE { VALUES ?x { 2 } }", encoding="utf-8")
    assert cli.main(["query", "--file", str(q)]) == 0
    assert capsys.readouterr().out.splitlines() == ["x", "2"]
    assert cli.main(["query", "SELEC"]) == 1
    assert cli.main(["query"]) == 2


def test_cli_query_writes_the_csv_bytes_as_they_are(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
) -> None:
    # UTF-8 whatever the console's encoding, and CRLF row ends written once. A real process, because pytest's
    # capture neither re-encodes nor translates line ends: here stdout is cp1252, which cannot encode this
    # text, and on Windows a text stream would double each row end into \r\r\n.
    code = (
        "import sys; from kglab import cli, pipeline; from pathlib import Path; "
        f"pipeline.STORE_DIR = Path({str(run[1].store_dir)!r}); "
        "sys.exit(cli.main(['query', sys.argv[1]]))"
    )
    query = 'SELECT ?x WHERE { VALUES ?x { "Жك—é" "a" } }'
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    done = subprocess.run([sys.executable, "-c", code, query], capture_output=True, env=env, check=False)
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert done.stdout == "x\r\nЖك—é\r\na\r\n".encode()


def test_cli_all_reports_each_step(
    run: tuple[pipeline.PipelineResult, pipeline.Locations],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(pipeline, "run_all", lambda *_a, **_k: run[0])
    assert cli.main(["all", "--offline"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[-1] == "PASS"
    assert cli.main(["all"]) == 0
    assert "never fetches" in capsys.readouterr().out


def test_cli_serve_binds_where_asked(
    run: tuple[pipeline.PipelineResult, pipeline.Locations], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Path, str, int]] = []
    monkeypatch.setattr(pipeline, "STORE_DIR", run[1].store_dir)
    monkeypatch.setattr(serve, "serve", lambda d, host, port: calls.append((d, host, port)))
    assert cli.main(["serve"]) == 0
    assert cli.main(["serve", "--host", "0.0.0.0", "--port", "9000"]) == 0
    assert calls == [(run[1].store_dir, "127.0.0.1", 7878), (run[1].store_dir, "0.0.0.0", 9000)]


def test_renormalising_rewrites_the_tables_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    where = _locations(tmp_path, dataclasses.replace(synthetic_tables(), scope_sha256="stale"))
    fresh = dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256)

    def write_tables(_cache: RawCache, directory: Path) -> tables.NormaliseSummary:
        tables.save_tables(fresh, directory)
        return tables.NormaliseSummary(
            records={}, in_scope={"worldbank": 1, "afdb": 1}, excluded={}, errors=()
        )

    monkeypatch.setattr(tables, "write_tables", write_tables)
    result = pipeline.run_all(where, renormalise_from=RawCache(tmp_path / "raw", tmp_path / "m.jsonl"))
    assert result.ok, result.log
    assert result.log[0].startswith("normalise") and result.log[0].endswith("2 in-scope records, 0 error(s)")


def test_nothing_from_an_older_store_survives_a_run(tmp_path: Path) -> None:
    where = _locations(tmp_path, dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256))
    stray = ox.Quad(
        ox.NamedNode("urn:x:old"), ox.NamedNode("urn:x:p"), ox.Literal("stale"), ox.NamedNode("urn:x:g")
    )
    old = ox.Store(str(where.store_dir))
    old.add(stray)
    old.flush()
    del old
    assert pipeline.run_all(where).ok
    assert stray not in serve.open_read_only(where.store_dir)
