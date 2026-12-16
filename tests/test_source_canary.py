"""The source canary passes when every source answers as the fetcher expects, and names each source that does
not: a changed API shape, a changed licence, a block. No network: a mock transport plays the sources."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

from kglab import documents, tables
from kglab.config import load_scope
from kglab.fetch import codelists, iati, worldbank
from kglab.fetch import documents as wds
from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient
from tests._paths import REPO


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("source_canary", REPO / "scripts" / "source_canary.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclass looks its module up by name
    spec.loader.exec_module(module)
    return module


canary = _load()
SCOPE = load_scope()
PROJECT = canary.first_indexed_project()
Bodies = dict[str, Any]


def good() -> Bodies:
    """What each source serves when nothing has changed (synthetic values)."""
    index = [
        {
            "short_name": name,
            "reporting_org_short_name": source.publisher,
            "licence_id": source.licence_ids[0],
            "last_known_good_dataset": {"cached_dataset_url_xml": f"https://bulk.example/{name}.xml"},
        }
        for source in SCOPE.iati
        for name in source.files
    ]
    countries = [
        {"id": f"{c}X", "iso2Code": c, "name": f"Country {c}", "region": {"id": "XX"}}
        for c in SCOPE.countries
    ]
    return {
        "projects": {
            "total": 2,
            "projects": {"P000001": {"id": "P000001", "project_name": "A synthetic project"}},
        },
        "index": {"datasets": [*index, {"short_name": "other-file"}]},
        "codelist": {
            "attributes": {"name": "Sector"},
            "data": [{"code": "11110", "name": "A synthetic sector"}],
        },
        "countries": [{"page": 1, "pages": 1}, countries],
        "documents": {
            "total": 1,
            "documents": {
                "D1": {
                    "id": "100",
                    "docty": "Project Appraisal Document",
                    "projectid": PROJECT,
                    "lang": "English",
                }
            },
        },
    }


def _route(request: httpx.Request) -> str:
    url = str(request.url)
    if url.startswith(worldbank.API):
        return "projects"
    if url.startswith(iati.INDEX_URL):
        return "index"
    if url.startswith(codelists.BASE_URL):
        return "codelist"
    if url.startswith(codelists.WB_COUNTRIES_URL):
        return "countries"
    if url.startswith(wds.API):
        return "documents"
    raise AssertionError(f"the canary asked for an unexpected URL: {url}")


def _client(bodies: Bodies, seen: list[httpx.Request], status: dict[str, int] | None = None) -> PoliteClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        seen.append(request)
        route = _route(request)
        return httpx.Response((status or {}).get(route, 200), json=bodies[route])

    return PoliteClient(transport=httpx.MockTransport(handler), monotonic=lambda: 0.0, sleep=lambda _s: None)


@pytest.fixture(autouse=True)
def no_cache_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the canary must never write to the raw cache")

    monkeypatch.setattr(RawCache, "put", refuse)


def test_every_source_as_expected_passes_with_one_request_each(capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[httpx.Request] = []
    assert canary.main(_client(good(), seen)) == 0
    out, err = capsys.readouterr()
    assert err == ""
    assert sorted(_route(r) for r in seen) == sorted(
        ["projects", "index", "codelist", "countries", "documents"]
    )
    assert [line.split()[1].rstrip(":") for line in out.splitlines()] == [p.source for p in canary.PROBES]
    (projects,) = [r for r in seen if _route(r) == "projects"]
    fields = projects.url.params["fl"].split(",")
    assert fields == list(worldbank.FIELDS) and not set(fields) & worldbank.PERSONAL_FIELDS
    assert projects.url.params["countrycode_exact"] == SCOPE.countries[0]
    (docs,) = [r for r in seen if _route(r) == "documents"]
    assert docs.url.params["proid"] == PROJECT and "authr" not in docs.url.params["fl"]


def _set(route: str, value: Any) -> Callable[[Bodies], None]:
    def change(bodies: Bodies) -> None:
        bodies[route] = value

    return change


def _projects_leak(bodies: Bodies) -> None:
    bodies["projects"]["projects"]["P000001"]["teamleadname"] = "A Person"


def _projects_unasked(bodies: Bodies) -> None:
    bodies["projects"]["projects"]["P000001"]["new_field"] = "x"


def _licence_changed(bodies: Bodies) -> None:
    bodies["index"]["datasets"][0]["licence_id"] = "other-at"


def _file_gone(bodies: Bodies) -> None:
    bodies["index"]["datasets"] = bodies["index"]["datasets"][1:]


def _country_gone(bodies: Bodies) -> None:
    bodies["countries"][1] = bodies["countries"][1][1:]


def _documents_other_project(bodies: Bodies) -> None:
    bodies["documents"]["documents"]["D1"]["projectid"] = "P999999"


def _documents_none(bodies: Bodies) -> None:
    bodies["documents"]["documents"]["D1"]["docty"] = "Procurement Plan"


BROKEN = {
    "projects-is-a-list": ("worldbank-projects", _set("projects", {"total": 1, "projects": [{"id": "P1"}]})),
    "projects-no-total": ("worldbank-projects", _set("projects", {"rows": 10, "projects": {}})),
    "projects-empty": ("worldbank-projects", _set("projects", {"total": 0, "projects": {}})),
    "projects-personal-field": ("worldbank-projects", _projects_leak),
    "projects-ignores-fl": ("worldbank-projects", _projects_unasked),
    "index-renamed-key": ("iati-index", _set("index", {"data": []})),
    "index-licence-changed": ("iati-index", _licence_changed),
    "index-file-gone": ("iati-index", _file_gone),
    "codelist-other-list": (
        "iati-codelists",
        _set("codelist", {"attributes": {"name": "Country"}, "data": []}),
    ),
    "countries-is-an-object": ("worldbank-countries", _set("countries", {"page": 1, "countries": []})),
    "countries-missing-one": ("worldbank-countries", _country_gone),
    "documents-is-a-list": ("worldbank-documents", _set("documents", {"total": 0, "documents": []})),
    "documents-other-project": ("worldbank-documents", _documents_other_project),
    "documents-no-core-type": ("worldbank-documents", _documents_none),
}


@pytest.mark.parametrize("case", sorted(BROKEN))
def test_a_changed_source_fails_with_one_line_naming_it(
    case: str, capsys: pytest.CaptureFixture[str]
) -> None:
    source, change = BROKEN[case]
    bodies = good()
    change(bodies)
    assert canary.main(_client(bodies, [])) == 1
    out, err = capsys.readouterr()
    assert err.splitlines() == [line for line in err.splitlines() if line.startswith(f"FAIL {source}: ")]
    assert len(err.splitlines()) == 1
    assert len(out.splitlines()) == len(canary.PROBES) - 1  # the other sources are still checked


def test_a_block_or_an_error_page_is_a_failure_not_a_crash(capsys: pytest.CaptureFixture[str]) -> None:
    status = {"index": 403, "codelist": 500, "documents": 400}
    assert canary.main(_client(good(), [], status)) == 1
    err = capsys.readouterr().err.splitlines()
    assert [line.split()[1] for line in err] == ["iati-index:", "iati-codelists:", "worldbank-documents:"]
    assert "FetchBlockedError" in err[0] and "FetchError" in err[1] and "HTTP 400" in err[2]


def test_the_project_it_asks_about_is_an_indexed_project_in_scope() -> None:
    rows = [json.loads(line) for line in documents.INDEX.read_text(encoding="utf-8").splitlines() if line]
    assert rows[0]["project"] == PROJECT
    assert PROJECT in {r.project.id for r in tables.read_tables().worldbank}


def test_an_empty_index_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = tmp_path / "worldbank.jsonl"
    empty.write_text("\n", encoding="utf-8")
    monkeypatch.setattr(documents, "INDEX", empty)
    with pytest.raises(LookupError, match="no document"):
        canary.first_indexed_project()
