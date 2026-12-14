"""The command-line interface: exit codes, messages and the JSON report."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
import rdflib

from kglab import cli, paths, tables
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
