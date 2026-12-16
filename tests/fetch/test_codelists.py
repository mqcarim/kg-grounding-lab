"""The IATI code-list fetcher and parser, against a mock transport."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from kglab.fetch import codelists
from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient


def _client(handler: httpx.MockTransport) -> PoliteClient:
    return PoliteClient(transport=handler, monotonic=lambda: 0.0, sleep=lambda _s: None)


def _doc(name: str, rows: list[dict[str, Any]]) -> bytes:
    return json.dumps({"attributes": {"name": name}, "metadata": {}, "data": rows}).encode()


SECTORS = [
    {
        "code": "23630",
        "category": "236",
        "name": "Electric power  transmission\nand distribution",
        "status": "active",
    },
    {"code": "14020", "category": "140", "name": "Water supply and sanitation - large systems"},
    {"code": "16310", "category": "", "name": "Withdrawn code", "status": "withdrawn"},
]


def test_parse_keeps_codes_names_and_categories() -> None:
    parsed = codelists.parse(_doc("Sector", SECTORS), "Sector")
    assert parsed["23630"] == codelists.Code(
        "23630", "Electric power transmission and distribution", "236", False
    )
    assert parsed["14020"].withdrawn is False
    assert parsed["16310"] == codelists.Code("16310", "Withdrawn code", None, True)


def test_parse_never_keeps_descriptions() -> None:
    # OECD-sourced descriptions are not licensed for reuse (RESEARCH_NOTES O2)
    rows = [{"code": "11110", "name": "Education policy", "description": "LONG OECD TEXT"}]
    assert "LONG OECD TEXT" not in repr(codelists.parse(_doc("Sector", rows), "Sector"))


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (_doc("Country", SECTORS), "not the IATI Sector"),
        (b"[]", "not the IATI Sector"),
        (_doc("Sector", []), "no codes"),
        (_doc("Sector", [{"code": "1"}]), "without a code or a name"),
        (_doc("Sector", [{"code": "", "name": "x"}]), "without a code or a name"),
        (_doc("Sector", [{"code": "1", "name": "  "}]), "without a code or a name"),
        (_doc("Sector", [{"code": "1", "name": "a"}, {"code": "1", "name": "b"}]), "twice"),
    ],
)
def test_parse_refuses_what_is_not_a_well_formed_code_list(body: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        codelists.parse(body, "Sector")


def test_fetch_then_offline_load(tmp_path: Path) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(
            200, content=_doc("Sector", SECTORS), headers={"content-type": "application/json"}
        )

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    codelists.fetch(_client(httpx.MockTransport(handler)), cache, "Sector")
    assert seen[-1] == codelists.BASE_URL + "Sector.json"
    assert set(codelists.load(cache, "Sector")) == {"23630", "14020", "16310"}
    entry = json.loads((tmp_path / "m.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert (entry["source"], entry["licence"]) == ("iati-codelists", codelists.LICENCE)


def test_offline_and_uncached_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(LookupError, match="offline"):
        codelists.load(RawCache(tmp_path / "raw", tmp_path / "m.jsonl"), "Sector")


def test_only_known_code_lists_are_fetched(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a code list"):
        codelists.fetch(None, RawCache(tmp_path / "raw", tmp_path / "m.jsonl"), "OrganisationType")


# ------------------------------------------------------------------------------------------------ countries


def _countries(rows: list[dict[str, Any]], pages: int = 1) -> bytes:
    return json.dumps([{"page": 1, "pages": pages}, rows]).encode()


KENYA = {"id": "KEN", "iso2Code": "KE", "name": "Kenya", "region": {"id": "SSF"}}
AGGREGATE = {"id": "AFE", "iso2Code": "ZH", "name": "Africa Eastern and Southern", "region": {"id": "NA"}}


def test_worldbank_countries_skip_aggregates() -> None:
    assert codelists.parse_worldbank_countries(_countries([KENYA, AGGREGATE])) == {
        "KE": codelists.Country("KE", "KEN", "Kenya")
    }


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (b"{}", "not a World Bank"),
        (_countries([KENYA], pages=2), "2 pages"),
        (_countries([{**KENYA, "id": "KE"}]), "without ISO codes"),
        (_countries([{**KENYA, "iso2Code": None}]), "without ISO codes"),
        (_countries([KENYA, KENYA]), "twice"),
    ],
)
def test_worldbank_countries_refuse_malformed_lists(body: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        codelists.parse_worldbank_countries(body)


def test_worldbank_countries_fetch_then_offline(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        assert request.url.params["per_page"] == "400"
        return httpx.Response(200, content=_countries([KENYA]))

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    codelists.fetch_worldbank_countries(_client(httpx.MockTransport(handler)), cache)
    body = codelists.fetch_worldbank_countries(None, cache)
    assert codelists.parse_worldbank_countries(body)["KE"].alpha3 == "KEN"
    with pytest.raises(LookupError, match="offline"):
        codelists.fetch_worldbank_countries(None, RawCache(tmp_path / "other", tmp_path / "o.jsonl"))


@pytest.mark.parametrize(
    "body", [b"<html>maintenance</html>", _doc("Country", [{"code": "KE", "name": "Kenya"}])]
)
def test_a_code_list_that_is_not_the_named_list_is_never_cached(tmp_path: Path, body: bytes) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    with pytest.raises(ValueError):
        codelists.fetch(_client(httpx.MockTransport(handler)), cache, "Sector")
    assert cache.entries() == []


@pytest.mark.parametrize("body", [b"<html>maintenance</html>", b'[{"message": "bad"}]', b'["x", []]'])
def test_a_country_list_that_is_not_one_is_never_cached(tmp_path: Path, body: bytes) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    with pytest.raises(ValueError):
        codelists.fetch_worldbank_countries(_client(httpx.MockTransport(handler)), cache)
    assert cache.entries() == []
