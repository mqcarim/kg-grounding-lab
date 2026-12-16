"""Scope loading and the World Bank / IATI fetchers, against a mock transport."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from kglab.config import IatiSource, load_scope
from kglab.fetch import iati, worldbank
from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient


def _client(handler: httpx.MockTransport) -> PoliteClient:
    return PoliteClient(transport=handler, monotonic=lambda: 0.0, sleep=lambda _s: None)


# --------------------------------------------------------------------------------------------- scope


def test_scope_loads_thirteen_countries_in_three_regions() -> None:
    scope = load_scope()
    assert len(scope.regions) == 3
    assert len(scope.countries) == 13 == len(set(scope.countries))
    assert scope.region_of("KE") is not None and scope.region_of("KE").id == "eastern-africa"  # type: ignore[union-attr]
    assert {s.id for s in scope.iati} == {"adb", "afdb", "ebrd", "gcf"}


def test_scope_hash_changes_when_the_file_changes(tmp_path: Path) -> None:
    original = load_scope()
    text = (Path(__file__).resolve().parents[2] / "config" / "scope.toml").read_text(encoding="utf-8")
    changed = tmp_path / "scope.toml"
    changed.write_text(
        text.replace("approved_from_year = 2000", "approved_from_year = 2001"), encoding="utf-8"
    )
    assert load_scope(changed).sha256 != original.sha256
    same = tmp_path / "same.toml"
    same.write_text(text + "\n# a comment changes nothing\n", encoding="utf-8")
    assert load_scope(same).sha256 == original.sha256


def test_scope_rejects_a_licence_id_off_the_allow_list(tmp_path: Path) -> None:
    text = (Path(__file__).resolve().parents[2] / "config" / "scope.toml").read_text(encoding="utf-8")
    bad = tmp_path / "scope.toml"
    bad.write_text(text.replace('licence_ids = ["odc-by"]', 'licence_ids = ["other-at"]'), encoding="utf-8")
    with pytest.raises(ValueError, match="allow-list"):
        load_scope(bad)


@pytest.mark.parametrize(
    ("codes", "groups"),
    [({"LD"}, {"energy"}), ({"PA"}, {"energy"}), ({"WC", "TA"}, {"water", "transport"}), ({"SA"}, set())],
)
def test_worldbank_sector_groups_use_the_major_sector_letter(codes: set[str], groups: set[str]) -> None:
    assert load_scope().sector_groups_for_worldbank(codes) == groups


@pytest.mark.parametrize(
    ("codes", "groups"),
    [({"23630"}, {"energy"}), ({"14020"}, {"water"}), ({"21020"}, {"transport"}), ({"11110"}, set())],
)
def test_dac_sector_groups_use_prefixes(codes: set[str], groups: set[str]) -> None:
    assert load_scope().sector_groups_for_dac5(codes) == groups


# --------------------------------------------------------------------------------------------- World Bank


def test_field_allow_list_never_includes_personal_fields() -> None:
    assert not set(worldbank.FIELDS) & worldbank.PERSONAL_FIELDS
    assert len(worldbank.FIELDS) == len(set(worldbank.FIELDS))


def test_worldbank_pagination_explicit_fields_and_offline_replay(tmp_path: Path) -> None:
    requests: list[dict[str, list[str]]] = []
    projects = {f"P{i:06d}": {"id": f"P{i:06d}", "teamleadname": "SHOULD BE STRIPPED"} for i in range(1200)}
    ordered = sorted(projects)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        query = parse_qs(request.url.query.decode())
        requests.append(query)
        offset, rows = int(query["os"][0]), int(query["rows"][0])
        page = {k: projects[k] for k in ordered[offset : offset + rows]}
        return httpx.Response(200, json={"total": len(projects), "projects": page})

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    pull = worldbank.fetch_country(_client(httpx.MockTransport(handler)), cache, "KE", "L")
    assert pull.total == 1200 and len(pull.pages) == 3
    assert all("fl" in q and "teamleadname" not in q["fl"][0] for q in requests)
    recs = worldbank.records(cache, pull)
    assert len(recs) == 1200 and all("teamleadname" not in r for r in recs)

    replay = worldbank.fetch_country(None, cache, "KE", "L")  # offline: no client, no network
    assert replay == pull


ERROR_PAGES = [
    b"<html>Service unavailable for maintenance</html>",
    b'{"error": "bad request"}',
    b'{"total": "many", "projects": {}}',
    b'{"total": 3, "projects": []}',
    b"\xff\xfe not text",
]


@pytest.mark.parametrize("body", ERROR_PAGES)
def test_worldbank_page_that_is_not_a_projects_page_is_never_cached(tmp_path: Path, body: bytes) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    with pytest.raises(ValueError, match="not a Projects API page"):
        worldbank.fetch_country(_client(httpx.MockTransport(handler)), cache, "KE", "L")
    assert cache.entries() == [] and not (tmp_path / "m.jsonl").exists()


def test_worldbank_offline_without_cache_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(LookupError, match="offline"):
        worldbank.fetch_country(None, RawCache(tmp_path / "raw", tmp_path / "m.jsonl"), "KE", "L")


# --------------------------------------------------------------------------------------------- IATI


def _index(**files: tuple[str, str]) -> dict[str, dict[str, object]]:
    return {
        name: {
            "short_name": name,
            "reporting_org_short_name": publisher,
            "licence_id": licence,
            "last_known_good_dataset": {
                "cached_dataset_url_xml": f"https://bulk.example.org/{name}.xml",
                "hash": "h",
            },
        }
        for name, (publisher, licence) in files.items()
    }


def test_iati_selects_only_listed_files_with_allowed_licences() -> None:
    src = IatiSource(id="afdb", publisher="afdb", licence_ids=("cc-by",), files=("afdb-kenya",))
    files = iati.select_files(_index(**{"afdb-kenya": ("afdb", "cc-by"), "afdb-org": ("afdb", "cc-by")}), src)
    assert [f.short_name for f in files] == ["afdb-kenya"]
    assert files[0].licence == "https://creativecommons.org/licenses/by/4.0/"


def test_iati_refuses_a_file_whose_declared_licence_changed() -> None:
    src = IatiSource(id="afdb", publisher="afdb", licence_ids=("cc-by",), files=("afdb-kenya",))
    with pytest.raises(iati.LicenceNotAllowedError):
        iati.select_files(_index(**{"afdb-kenya": ("afdb", "other-at")}), src)


def test_iati_refuses_a_file_from_another_publisher() -> None:
    src = IatiSource(id="afdb", publisher="afdb", licence_ids=("cc-by",), files=("libya",))
    with pytest.raises(ValueError, match="published by"):
        iati.select_files(_index(libya=("someone-else", "cc-by")), src)


def test_iati_fetch_then_offline_read(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=b"<iati-activities/>")

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    src = IatiSource(id="gcf", publisher="gcf", licence_ids=("cc-zero",), files=("gcf-activities",))
    (f,) = iati.select_files(_index(**{"gcf-activities": ("gcf", "cc-zero")}), src)
    assert iati.fetch_file(_client(httpx.MockTransport(handler)), cache, f) == b"<iati-activities/>"
    assert iati.fetch_file(None, cache, f) == b"<iati-activities/>"
    assert json.loads((tmp_path / "m.jsonl").read_text(encoding="utf-8"))["licence"].endswith("/zero/1.0/")


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (b"<html><body>Bad gateway</body></html>", "root element is <html>"),
        (b"<iati-organisations/>", "root element is <iati-organisations>"),
        (b"<iati-activities><iati-activity>", "not an IATI activity file"),
        (b"", "not an IATI activity file"),
    ],
)
def test_iati_file_that_is_not_an_activity_file_is_never_cached(
    tmp_path: Path, body: bytes, match: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    src = IatiSource(id="gcf", publisher="gcf", licence_ids=("cc-zero",), files=("gcf-activities",))
    (f,) = iati.select_files(_index(**{"gcf-activities": ("gcf", "cc-zero")}), src)
    with pytest.raises(ValueError, match=match):
        iati.fetch_file(_client(httpx.MockTransport(handler)), cache, f)
    assert cache.entries() == []


# --------------------------------------------------------------------------------------------- IATI index


def _index_body(*names: str) -> bytes:
    datasets = [
        {
            "short_name": n,
            "reporting_org_short_name": "afdb",
            "licence_id": "cc-by",
            "last_known_good_dataset": {
                "cached_dataset_url_xml": f"https://example.org/{n}.xml",
                "hash": "h",
            },
        }
        for n in names
    ]
    return json.dumps({"datasets": datasets}).encode()


def test_iati_index_offline_and_uncached_is_an_error(tmp_path: Path) -> None:
    cache = RawCache(tmp_path / "raw", tmp_path / "raw.jsonl")
    with pytest.raises(LookupError, match="offline and not cached"):
        iati.load_index(None, cache)


def test_iati_index_is_fetched_once_and_cached(tmp_path: Path) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=_index_body("afdb-kenya"))

    cache = RawCache(tmp_path / "raw", tmp_path / "raw.jsonl")
    index = iati.load_index(_client(httpx.MockTransport(handler)), cache)
    assert list(index) == ["afdb-kenya"]
    assert iati.load_index(None, cache) == index
    assert calls.count("/datasets-minimal") == 1


@pytest.mark.parametrize(
    "body", [b"<html>maintenance</html>", b'{"datasets": {}}', b'{"datasets": [{"name": "x"}]}', b"[]"]
)
def test_iati_index_that_is_not_the_index_is_never_cached(tmp_path: Path, body: bytes) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=body)

    cache = RawCache(tmp_path / "raw", tmp_path / "raw.jsonl")
    with pytest.raises(ValueError, match="not the IATI bulk index"):
        iati.load_index(_client(httpx.MockTransport(handler)), cache)
    assert cache.entries() == []


def test_iati_selection_fails_on_a_file_missing_from_the_index() -> None:
    index = {d["short_name"]: d for d in json.loads(_index_body("afdb-kenya"))["datasets"]}
    source = IatiSource(
        id="afdb", publisher="afdb", licence_ids=("cc-by",), files=("afdb-kenya", "afdb-absent")
    )
    with pytest.raises(LookupError, match="afdb-absent"):
        iati.select_files(index, source)


def test_iati_file_offline_and_uncached_is_an_error(tmp_path: Path) -> None:
    index = {d["short_name"]: d for d in json.loads(_index_body("afdb-kenya"))["datasets"]}
    source = IatiSource(id="afdb", publisher="afdb", licence_ids=("cc-by",), files=("afdb-kenya",))
    (f,) = iati.select_files(index, source)
    with pytest.raises(LookupError, match="offline and not cached"):
        iati.fetch_file(None, RawCache(tmp_path / "raw", tmp_path / "raw.jsonl"), f)
