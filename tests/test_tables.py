"""The normalised tables: an exact JSON codec, and a run from a small synthetic raw cache to tables."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import tables
from kglab.config import IatiSource, load_scope
from kglab.fetch import codelists
from kglab.fetch.cache import RawCache
from kglab.fetch.http import Response

# ------------------------------------------------------------------------------------------------ codec


@dataclass(frozen=True)
class Inner:
    when: date
    amount: Decimal
    kind: Literal["a", "b"]


@dataclass(frozen=True)
class Outer:
    name: str
    count: int
    flag: bool
    note: str | None
    inners: tuple[Inner, ...]
    pair: tuple[str, int]
    maybe: Inner | None


inners = st.builds(
    Inner,
    when=st.dates(),
    amount=st.decimals(allow_nan=False, allow_infinity=False, places=2),
    kind=st.sampled_from(["a", "b"]),
)
outers = st.builds(
    Outer,
    name=st.text(),
    count=st.integers(),
    flag=st.booleans(),
    note=st.none() | st.text(),
    inners=st.lists(inners, max_size=3).map(tuple),
    pair=st.tuples(st.text(), st.integers()),
    maybe=st.none() | inners,
)


@given(outers)
def test_codec_round_trips_through_json(value: Outer) -> None:
    assert tables.decode(Outer, json.loads(json.dumps(tables.encode(value)))) == value


def test_decimals_keep_their_exponent() -> None:
    # "100.00" and "100" are equal decimals but different published values; the tables keep what was read
    encoded = tables.encode(Inner(date(2020, 1, 2), Decimal("100.00"), "a"))
    assert encoded == {"when": "2020-01-02", "amount": "100.00", "kind": "a"}


@pytest.mark.parametrize(
    ("data", "error", "match"),
    [
        ({"when": "2020-01-02", "amount": "1", "kind": "c"}, ValueError, "not one of"),
        ({"when": "2020-01-02", "amount": "1"}, ValueError, "do not match"),
        ({"when": "2020-01-02", "amount": "1", "kind": "a", "extra": 1}, ValueError, "do not match"),
        ({"when": "2020-01-02", "amount": 1, "kind": "a"}, TypeError, "cannot decode"),
        ({"when": 20200102, "amount": "1", "kind": "a"}, TypeError, "cannot decode"),
        (["2020-01-02", "1", "a"], TypeError, "expected an object"),
    ],
)
def test_decode_refuses_rows_that_do_not_fit(data: object, error: type[Exception], match: str) -> None:
    with pytest.raises(error, match=match):
        tables.decode(Inner, data)


@pytest.mark.parametrize(
    ("tp", "data", "match"),
    [
        (tuple[str, int], ["a"], "expected 2 items"),
        (tuple[str, ...], "a", "expected a list"),
        (int, True, "cannot decode"),  # a bool is not an int here
        (str, None, "cannot decode"),
    ],
)
def test_decode_refuses_wrong_shapes(tp: object, data: object, match: str) -> None:
    with pytest.raises((TypeError, ValueError), match=match):
        tables.decode(tp, data)


def test_encode_refuses_unknown_types() -> None:
    with pytest.raises(TypeError, match="cannot encode"):
        tables.encode({1, 2})


# ------------------------------------------------------------------------------------------------ a run


def _response(body: bytes, url: str, content_type: str = "application/json") -> Response:
    return Response(url, 200, body, content_type, hashlib.sha256(body).hexdigest(), "2026-12-14T00:00:00Z")


def _code_list(name: str, rows: list[dict[str, str]]) -> bytes:
    return json.dumps({"attributes": {"name": name}, "data": rows}).encode()


WB_PAGE = {
    "projects": {
        "P000002": {  # in scope
            "id": "P000002",
            "project_name": "Grid project",
            "status": "Active",
            "countrycode": ["KE"],
            "boardapprovaldate": "2015-06-30T00:00:00Z",
            "sectordata": "LD$Power$100",
            "totalcommamt": "50,000,000",
            "fincrname": ["Ida Credit"],
            "fincr_usd_amt": ["40,000,000"],
            "fincr_curr_id": ["XDR"],
        },
        "P000001": {  # approved too early
            "id": "P000001",
            "status": "Closed",
            "countrycode": ["KE"],
            "boardapprovaldate": "1990-06-30T00:00:00Z",
            "sectordata": "LD$Power$100",
        },
    }
}

GCF_XML = b"""<?xml version="1.0"?><iati-activities version="2.03">
<iati-activity default-currency="USD"><iati-identifier>XM-DAC-41317-FP001</iati-identifier>
<reporting-org ref="XM-DAC-41317"/><title><narrative>Solar</narrative></title>
<activity-status code="2"/><activity-date type="2" iso-date="2018-01-01"/>
<recipient-country code="KE" percentage="50"/><recipient-country code="SO" percentage="50"/>
<sector code="23230"/><policy-marker code="6" significance="2"/>
<transaction><transaction-type code="2"/><transaction-date iso-date="2018-01-01"/>
<value>10</value></transaction>
</iati-activity>
<iati-activity><iati-identifier>XM-DAC-41317-FP002</iati-identifier><reporting-org ref="XM-DAC-41317"/>
<recipient-country code="FR"/><sector code="23230"/></iati-activity>
<iati-activity><iati-identifier>XM-DAC-41317-FP003</iati-identifier><reporting-org ref="XM-DAC-41317"/>
<sector code="bad"/></iati-activity>
</iati-activities>"""


@pytest.fixture
def cache(tmp_path: Path) -> RawCache:
    # accept_changed: several tests replace a seeded file with a broken one on purpose
    c = RawCache(tmp_path / "raw", tmp_path / "raw.jsonl", accept_changed=True)
    c.put(
        "worldbank/projects/KE/page-0000.json",
        _response(json.dumps(WB_PAGE).encode(), "u"),
        source="worldbank",
        licence="L",
    )
    c.put(
        "iati/gcf/gcf-activities.xml", _response(GCF_XML, "u", "application/xml"), source="gcf", licence="L"
    )
    lists = {
        "Sector": [{"code": "23230", "category": "232", "name": "Solar energy"}],
        "SectorCategory": [
            {"code": "232", "category": "232", "name": "II.3.b. Energy generation, renewable"}
        ],
        "Country": [{"code": "KE", "name": "Kenya"}, {"code": "SO", "name": "Somalia"}],
        "Region": [{"code": "298", "name": "Africa, regional"}],
        "Currency": [{"code": c, "name": c} for c in ("USD", "XDR")],
        "PolicyMarker": [{"code": "6", "name": "Climate mitigation"}],
    }
    for name, rows in lists.items():
        c.put(
            codelists.cache_key(name),
            _response(_code_list(name, rows), "u"),
            source="iati-codelists",
            licence="L",
        )
    countries = [
        {"page": 1, "pages": 1},
        [
            {"id": "KEN", "iso2Code": "KE", "name": "Kenya", "region": {"id": "SSF"}},
            {"id": "SOM", "iso2Code": "SO", "name": "Somalia", "region": {"id": "SSF"}},
        ],
    ]
    c.put(
        codelists.WB_COUNTRIES_KEY, _response(json.dumps(countries).encode(), "u"), source="wb", licence="L"
    )
    return c


SCOPE = dataclasses.replace(load_scope(), iati=(IatiSource("gcf", "gcf", ("cc-zero",), ("gcf-activities",)),))


def test_a_run_writes_in_scope_rows_and_reads_them_back(cache: RawCache, tmp_path: Path) -> None:
    out = tmp_path / "tables"
    summary = tables.write_tables(cache, out, max_errors=1, scope=SCOPE)
    assert summary.records == {"worldbank": 2, "gcf": 3}
    assert summary.in_scope == {"worldbank": 1, "gcf": 1}
    assert summary.excluded == {
        "worldbank": {"approved before 2000": 1},
        "gcf": {"no recipient country in scope": 1},
    }
    assert [e.split(":")[0] for e in summary.errors] == ["gcf XM-DAC-41317-FP003"]

    t = tables.read_tables(out)
    assert t.scope_sha256 == SCOPE.sha256
    (w,) = t.worldbank
    assert (w.source_file, w.project.id) == ("worldbank/projects/KE/page-0000.json", "P000002")
    (i,) = t.iati
    assert (i.source_file, i.activity.identifier) == ("iati/gcf/gcf-activities.xml", "XM-DAC-41317-FP001")
    # only the codes the in-scope rows use, with a sector's category and a country's alpha-3 code
    assert sorted((c.list, c.code, c.parent) for c in t.codes) == [
        ("Country", "KE", None),
        ("Country", "SO", None),
        ("Currency", "USD", None),
        ("Currency", "XDR", None),
        ("PolicyMarker", "6", None),
        ("Sector", "23230", "232"),
        ("SectorCategory", "232", None),
        ("worldbank-countries", "KE", "KEN"),
        ("worldbank-countries", "SO", "SOM"),
    ]
    assert t.codes_of("Sector")["23230"].name == "Solar energy"
    meta = json.loads((out / "tables.json").read_text(encoding="utf-8"))
    assert (meta["normalise_errors"], meta["in_scope"]) == (1, {"gcf": 1, "worldbank": 1})


def test_a_run_over_the_error_threshold_writes_nothing(cache: RawCache, tmp_path: Path) -> None:
    out = tmp_path / "tables"
    with pytest.raises(ValueError, match="1 records failed to normalise"):
        tables.write_tables(cache, out, max_errors=0, scope=SCOPE)
    assert not out.exists()


def test_a_code_missing_from_its_list_fails_the_run(cache: RawCache, tmp_path: Path) -> None:
    cache.put(
        codelists.cache_key("Currency"),
        _response(_code_list("Currency", [{"code": "USD", "name": "Dollar"}]), "u"),
        source="x",
        licence="L",
    )
    with pytest.raises(LookupError, match="'XDR' is not in the IATI Currency"):
        tables.write_tables(cache, tmp_path / "t", max_errors=1, scope=SCOPE)


def test_tables_of_another_version_are_refused(cache: RawCache, tmp_path: Path) -> None:
    out = tmp_path / "tables"
    tables.write_tables(cache, out, max_errors=1, scope=SCOPE)
    meta = json.loads((out / "tables.json").read_text(encoding="utf-8"))
    (out / "tables.json").write_text(json.dumps({**meta, "version": 0}), encoding="utf-8")
    with pytest.raises(ValueError, match="tables version 0"):
        tables.read_tables(out)


def test_a_malformed_row_is_reported_with_its_line(cache: RawCache, tmp_path: Path) -> None:
    out = tmp_path / "tables"
    tables.write_tables(cache, out, max_errors=1, scope=SCOPE)
    (out / "codes.jsonl").write_text('{"list": "Sector"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"codes.jsonl:1: CodeRow: fields"):
        tables.read_tables(out)


def test_the_committed_tables_match_the_current_scope() -> None:
    # A changed scope.toml must be followed by `kglab normalise`: stale tables would build a stale graph.
    assert tables.read_tables().scope_sha256 == load_scope().sha256


def test_a_malformed_world_bank_record_is_an_error(cache: RawCache, tmp_path: Path) -> None:
    page = {"projects": {**WB_PAGE["projects"], "P000003": {"id": "P000003", "closingdate": "31/12/2020"}}}
    body = json.dumps(page).encode()
    cache.put("worldbank/projects/KE/page-0000.json", _response(body, "u"), source="worldbank", licence="L")
    summary = tables.write_tables(cache, tmp_path / "t", max_errors=2, scope=SCOPE)
    assert [e.split(":")[0] for e in summary.errors] == ["worldbank P000003", "gcf XM-DAC-41317-FP003"]


def test_a_country_without_an_alpha3_code_fails_the_run(cache: RawCache, tmp_path: Path) -> None:
    only_kenya = [
        {"page": 1, "pages": 1},
        [{"id": "KEN", "iso2Code": "KE", "name": "Kenya", "region": {"id": "S"}}],
    ]
    body = json.dumps(only_kenya).encode()
    cache.put(codelists.WB_COUNTRIES_KEY, _response(body, "u"), source="wb", licence="L")
    with pytest.raises(LookupError, match="'SO' has no alpha-3 code"):
        tables.write_tables(cache, tmp_path / "t", max_errors=1, scope=SCOPE)


def test_a_project_listed_under_two_countries_comes_from_the_first_page(
    cache: RawCache, tmp_path: Path
) -> None:
    # A multi-country project is returned once per country; the row names the first page in key order.
    body = json.dumps(WB_PAGE).encode()
    cache.put("worldbank/projects/UG/page-0000.json", _response(body, "u"), source="worldbank", licence="L")
    summary = tables.write_tables(cache, tmp_path / "t", max_errors=1, scope=SCOPE)
    assert summary.records["worldbank"] == 2
    (row,) = tables.read_tables(tmp_path / "t").worldbank
    assert row.source_file == "worldbank/projects/KE/page-0000.json"
