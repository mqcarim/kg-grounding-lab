"""The command-line interface: exit codes, messages and the JSON report."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
import rdflib

from kglab import cli, paths, pipeline, tables
from kglab.config import load_scope
from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient
from tests._paths import FIXTURE


def _write(tmp_path: Path, text: str, name: str = "data.trig") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def _fixture_without(old: str, new: str = "") -> str:
    text = FIXTURE.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    return text.replace(old, new)


def test_validate_passes_on_fixture(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["validate", str(FIXTURE)]) == 0
    out = capsys.readouterr().out
    assert out.endswith("PASS\n")
    assert out.startswith("0 violation(s), 0 warning(s)\n")


def test_validate_fails_when_violations_exceed_threshold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = _write(tmp_path, _fixture_without("kgl:hasStatus kgv:status-4 ;"))
    assert cli.main(["validate", str(broken)]) == 1
    assert capsys.readouterr().out.endswith("FAIL: 1 violation(s) > threshold 0\n")
    assert cli.main(["validate", str(broken), "--max-violations", "1"]) == 0


def test_a_default_graph_triple_fails_whatever_the_threshold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = FIXTURE.read_text(encoding="utf-8") + "\nproject:wb-P000001 kgl:hasStatus kgv:status-2 .\n"
    data = _write(tmp_path, text)
    assert cli.main(["validate", str(data), "--max-violations", "100"]) == 1
    last = capsys.readouterr().out.splitlines()[-1]
    assert last == "FAIL: integrity: 1 triple(s) in the default graph (every triple must be in a named graph)"


def test_an_undescribed_graph_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = _write(
        tmp_path,
        _fixture_without(
            "    graph:er a kgl:DerivedGraph ;\n        prov:wasGeneratedBy activity:er-fixture .\n"
        ),
    )
    assert cli.main(["validate", str(data)]) == 1
    assert (
        "graph https://mqcarim.github.io/kg-grounding-lab/id/graph/er is not described"
        in capsys.readouterr().out
    )


def test_an_empty_dataset_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["validate", str(_write(tmp_path, ""))]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "FAIL: integrity: dataset is empty"


def test_a_missing_file_is_a_usage_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["validate", str(tmp_path / "absent.trig")]) == 2
    assert "no such file" in capsys.readouterr().err


def test_a_negative_threshold_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["validate", str(FIXTURE), "--max-violations", "-1"])
    assert exc.value.code == 2
    assert "non-negative" in capsys.readouterr().err


def test_report_json_is_written(tmp_path: Path) -> None:
    broken = _write(tmp_path, _fixture_without("kgl:hasStatus kgv:status-4 ;"))
    report = tmp_path / "report.json"
    assert cli.main(["validate", str(broken), "--report-json", str(report)]) == 1
    raw = report.read_bytes()
    assert b"\r" not in raw
    payload = json.loads(raw)
    assert payload["violations"] == 1
    assert [r["key"] for r in payload["results"]] == ["Project-status"]


def test_nquads_input(tmp_path: Path) -> None:
    ds = rdflib.Dataset()
    ds.parse(FIXTURE, format="trig")
    data = _write(tmp_path, ds.serialize(format="nquads"), "data.nq")
    assert cli.main(["validate", str(data), "--format", "nquads"]) == 0


# ------------------------------------------------------------------------------------- fetch


@pytest.fixture
def empty_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(cli, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(cli, "RAW_MANIFEST", tmp_path / "manifests" / "raw.jsonl")
    monkeypatch.setattr(paths, "REPO", tmp_path)
    return tmp_path


def _mock_client(handler: Callable[[httpx.Request], httpx.Response]) -> Callable[[], PoliteClient]:
    return lambda: PoliteClient(
        transport=httpx.MockTransport(handler), monotonic=lambda: 0.0, sleep=lambda _s: None
    )


def test_offline_fetch_with_a_cold_cache_reports_every_missing_item(
    empty_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["fetch", "--offline", "--sources", "worldbank"]) == 1
    out = capsys.readouterr().out.splitlines()
    assert sum("MISSING" in line for line in out) == 13
    assert out[-1].endswith("; 13 not fetched")


def test_fetch_records_pages_in_the_cache(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json={"total": "0", "projects": {}})

    monkeypatch.setattr(cli, "PoliteClient", _mock_client(handler))
    assert cli.main(["fetch", "--sources", "worldbank"]) == 0
    assert "worldbank KE: 0 projects in 1 page(s)" in capsys.readouterr().out
    assert len((empty_cache / "manifests" / "raw.jsonl").read_text(encoding="utf-8").splitlines()) == 13
    # The same run offline now succeeds from the cache alone.
    assert cli.main(["fetch", "--offline", "--sources", "worldbank"]) == 0


def test_a_blocked_source_is_recorded_and_not_retried(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        return httpx.Response(404) if request.url.path == "/robots.txt" else httpx.Response(403)

    monkeypatch.setattr(cli, "PoliteClient", _mock_client(handler))
    assert cli.main(["fetch", "--sources", "worldbank"]) == 1
    out = capsys.readouterr().out
    assert out.count("BLOCKED") == 13
    assert requests.count("/robots.txt") == 1
    assert len(requests) == 1 + 13, "one attempt per country, never a retry"


def test_offline_fetch_without_the_iati_index_stops_early(
    empty_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["fetch", "--offline", "--sources", "gcf"]) == 1
    assert "iati index: MISSING" in capsys.readouterr().out


def test_offline_fetch_of_code_lists_reports_each_missing_list(
    empty_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["fetch", "--offline", "--sources", "codelists"]) == 1
    out = capsys.readouterr().out
    assert out.count("MISSING") == 7  # six IATI code lists and the World Bank country list
    assert out.splitlines()[-1].endswith("; 7 not fetched")


# ------------------------------------------------------------------------------------- normalise


def test_normalise_without_a_cache_is_a_usage_error(
    empty_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["normalise", "--out", str(empty_cache / "t")]) == 2
    assert "run `kglab fetch` first" in capsys.readouterr().err


def test_rebuilding_from_a_cold_cache_is_a_usage_error_not_a_traceback(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def run_all(*, renormalise_from: RawCache | None, **_k: object) -> None:
        assert renormalise_from is not None
        renormalise_from.get("worldbank/page-1.json")  # a cold cache: raises MissingFromCacheError

    monkeypatch.setattr(pipeline, "run_all", run_all)
    assert cli.main(["all", "--offline", "--normalise"]) == 2
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 1
    assert err[0].startswith("error: ") and err[0].endswith("run `kglab fetch` first")


def test_normalise_reports_counts(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = tables.NormaliseSummary({"worldbank": 3, "gcf": 2}, {"worldbank": 1}, {}, ())
    monkeypatch.setattr(tables, "write_tables", lambda *_a, **_k: summary)
    assert cli.main(["normalise", "--out", str(empty_cache / "t")]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ["worldbank: 3 records, 1 in scope", "gcf: 2 records, 0 in scope"]
    assert out[2].startswith("0 normalise error(s)")


def test_normalise_over_the_error_threshold_fails(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(*_a: object, **_k: object) -> None:
        raise ValueError("3 records failed to normalise (threshold 0)")

    monkeypatch.setattr(tables, "write_tables", fail)
    assert cli.main(["normalise", "--out", str(empty_cache / "t")]) == 1
    assert "FAIL: 3 records failed" in capsys.readouterr().err


def test_fetch_of_code_lists_and_iati_files_records_each_in_the_cache(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gcf = next(s for s in load_scope().iati if s.id == "gcf")
    index = {
        "datasets": [
            {
                "short_name": name,
                "reporting_org_short_name": gcf.publisher,
                "licence_id": gcf.licence_ids[0],
                "last_known_good_dataset": {
                    "cached_dataset_url_xml": f"https://iati.test/{name}.xml",
                    "hash": "h",
                },
            }
            for name in gcf.files
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(404)
        if path.startswith("/v2/country"):
            kenya = {"id": "KEN", "iso2Code": "KE", "name": "Kenya", "region": {"id": "SSF"}}
            return httpx.Response(200, json=[{"page": 1, "pages": 1}, [kenya]])
        if path.endswith("/datasets-minimal"):
            return httpx.Response(200, json=index)
        if request.url.host == "iati.test":
            return httpx.Response(200, content=b"<iati-activities/>")
        name = path.rsplit("/", 1)[-1].removesuffix(".json")
        row = {"code": "1", "name": "One", "category": ""}
        return httpx.Response(200, json={"attributes": {"name": name}, "metadata": {}, "data": [row]})

    monkeypatch.setattr(cli, "PoliteClient", _mock_client(handler))
    assert cli.main(["fetch", "--sources", "codelists", "gcf"]) == 0
    out = capsys.readouterr().out
    assert "codelists Sector: 1 codes" in out
    assert "codelists worldbank-countries: 1 countries" in out
    assert f"iati index: {len(gcf.files)} datasets in the bulk index" in out
    assert out.count(f"({gcf.licence_ids[0]})") == len(gcf.files)
    assert cli.main(["fetch", "--offline", "--sources", "codelists", "gcf"]) == 0


def test_fetch_sources_are_the_scope_sources(capsys: pytest.CaptureFixture[str]) -> None:
    assert set(cli.FETCH_SOURCES) == {"worldbank", "codelists", *(s.id for s in load_scope().iati)}
    with pytest.raises(SystemExit):
        cli.main(["fetch", "--offline", "--sources", "codelists,gcf"])
    assert "invalid choice" in capsys.readouterr().err


# ------------------------------------------------------------------------------- errors a user can make


@pytest.mark.parametrize(
    "case",
    [
        (400, b"<html>Bad Request</html>", "FetchError: unexpected HTTP 400"),
        (500, b"<html>down</html>", "FetchError: HTTP 500 after"),
        (200, b"<html>maintenance</html>", "ValueError: not a Projects API page"),
    ],
)
def test_a_failed_or_malformed_response_is_reported_counted_and_never_cached(
    empty_cache: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: tuple[int, bytes, str],
) -> None:
    status, body, why = case

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(status, content=body)

    monkeypatch.setattr(cli, "PoliteClient", _mock_client(handler))
    assert cli.main(["fetch", "--sources", "worldbank"]) == 1
    captured = capsys.readouterr()
    assert captured.err.count("FAILED") == 13 and why in captured.err
    assert captured.out.splitlines()[-1].endswith("; 13 not fetched")
    assert not (empty_cache / "manifests" / "raw.jsonl").exists()


def test_a_fetch_that_meets_changed_bytes_keeps_the_record_until_a_reason_is_given(
    empty_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    total = {"n": "0"}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json={"total": total["n"], "projects": {}})

    monkeypatch.setattr(cli, "PoliteClient", _mock_client(handler))
    monkeypatch.setattr(cli, "CHANGES", empty_cache / "manifests" / "changes.jsonl")
    assert cli.main(["fetch", "--sources", "worldbank"]) == 0
    manifest = (empty_cache / "manifests" / "raw.jsonl").read_bytes()
    for page in (empty_cache / "raw").rglob("*.json"):
        page.unlink()  # a fresh machine, and the source has changed since
    total["n"] = "00"
    assert cli.main(["fetch", "--sources", "worldbank"]) == 1
    assert capsys.readouterr().err.count("CHANGED") == 13
    assert (empty_cache / "manifests" / "raw.jsonl").read_bytes() == manifest
    assert not (empty_cache / "manifests" / "changes.jsonl").exists()
    assert cli.main(["fetch", "--sources", "worldbank", "--accept-changed", "API now pads totals"]) == 0
    rows = (empty_cache / "manifests" / "changes.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 13 and all(json.loads(r)["reason"] == "API now pads totals" for r in rows)


@pytest.mark.parametrize(
    ("argv", "says"),
    [
        (["query", "--file", "{tmp}/no-such-query.rq"], "no-such-query.rq"),
        (["validate", "{tmp}/notes.md"], "is not valid trig"),
        (["enrich", "--pack", "bogus", "{tmp}/out"], "the split is one of dev, test"),
    ],
)
def test_a_user_mistake_ends_with_one_error_line_not_a_traceback(
    argv: list[str], says: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "notes.md").write_text("# Not RDF\n\nA heading and a sentence.\n", encoding="utf-8")
    assert cli.main([a.replace("{tmp}", str(tmp_path)) for a in argv]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error: ") and says in err and "Traceback" not in err


@pytest.mark.parametrize("port", ["99999", "-1", "http"])
def test_a_port_outside_the_tcp_range_is_refused_by_the_parser(
    port: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as caught:
        cli.main(["serve", "--port", port])
    assert caught.value.code == 2 and "--port" in capsys.readouterr().err


# ----------------------------------------------------------------------------------- missing input

MISSING_INPUT = [
    ["validate", "{root}/absent.trig"],
    ["fetch", "--offline"],  # no scope file
    ["normalise"],  # no scope file, no raw cache
    ["documents", "--offline"],  # no tables
    ["all", "--offline"],  # no tables
    ["query"],  # no query text
    ["query", "--file", "{root}/absent.rq"],
    ["query", "ASK {}"],  # no store
    ["serve"],
    ["site"],
    ["preview"],
    ["er"],
    ["er", "--evaluate"],  # no labels
    ["enrich"],  # no tables, no code lists
    ["enrich", "--pack", "dev", "{root}/pack"],  # no frame
    ["enrich", "--predict"],  # no method
    ["enrich", "--evaluate"],  # no frame, no rounds
]


def test_every_command_returns_2_with_one_error_line_when_its_input_is_missing(tmp_path: Path) -> None:
    """Every command, run with KGLAB_ROOT at an empty folder, stops with exit 2 and an ``error:`` line.

    A fresh interpreter, because every default path is fixed when kglab is imported: only a new process sees
    a project root with no config, tables, store, site, labels or enrichment frame."""
    code = (
        "import contextlib, io, json, sys\n"
        "from kglab import cli\n"
        "out = []\n"
        "for argv in json.loads(sys.argv[1]):\n"
        "    err = io.StringIO()\n"
        "    try:\n"
        "        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):\n"
        "            out.append([cli.main(argv), err.getvalue()])\n"
        "    except BaseException as exc:\n"
        "        out.append([type(exc).__name__, str(exc)])\n"
        "print(json.dumps(out))\n"
    )
    argvs = [[a.replace("{root}", str(tmp_path)) for a in argv] for argv in MISSING_INPUT]
    env = {**os.environ, "KGLAB_ROOT": str(tmp_path)}
    done = subprocess.run(
        [sys.executable, "-c", code, json.dumps(argvs)], capture_output=True, env=env, check=False
    )
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    results = json.loads(done.stdout)
    for argv, (status, err) in zip(MISSING_INPUT, results, strict=True):
        assert status == 2, (argv, status, err)
        assert err.startswith("error: ") and err.count("\n") == 1, (argv, err)
