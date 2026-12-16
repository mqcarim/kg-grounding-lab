"""World Bank Projects API v2 (CC BY 4.0): every project for each in-scope country, with allow-listed fields.

Personal data is never requested. The API returns staff names and e-mail addresses unless told otherwise
(``fl=*`` includes ``teamleadname``, ``teamleademail``, ``teammemfullname`` and more). So every request names
its fields explicitly with ``fl=``, from :data:`FIELDS`. A test asserts the allow-list and the deny-list are
disjoint, and that no request ever omits ``fl``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient

API = "https://search.worldbank.org/api/v2/projects"
PAGE_SIZE = 500
SOURCE = "worldbank"

FIELDS: tuple[str, ...] = (
    "id", "project_name", "status", "projectstatusdisplay",
    "countrycode", "countryshortname", "regionname",
    "boardapprovaldate", "closingdate", "approvalfy",
    "totalamt", "totalcommamt", "ibrdcommamt", "idacommamt", "grantamt", "lendprojectcost",
    "lendinginstr", "lendinginstrcode", "lendinginstrtype", "prodline", "prodlinetext",
    "borrower", "impagency",
    "envassesmentcategorycode", "esrc_ovrl_risk_rate", "esrc_env_risk_rate_name", "esf_flag",
    "sectordata", "sector1", "sector2", "sector3", "sector4", "sector5",
    "themedata", "theme_namecodelist",
    "fincrname", "financiertype", "financierdesc", "fincr_usd_amt", "fincr_curr_id",
    "project_abstract", "pdo", "url", "source", "supplementprojectflg", "parentprojid",
    "proj_last_upd_date",
)  # fmt: skip

# Fields that carry personal data. Never requested; also stripped if a response ever contains them.
PERSONAL_FIELDS: frozenset[str] = frozenset({
    "teamleadname", "teamleadname_exact", "teamleademail", "teamleademail_exact", "teammemfullname",
    "team_leads", "team_lead_details", "teamleaderupi", "teamleaderupi_exact",
    "teamleadupi", "teamleadupi_exact",
})  # fmt: skip


@dataclass(frozen=True)
class CountryPull:
    iso2: str
    total: int
    pages: tuple[str, ...]


def page_key(iso2: str, page: int) -> str:
    return f"{SOURCE}/projects/{iso2}/page-{page:04d}.json"


def params_for(iso2: str, offset: int) -> dict[str, str]:
    return {
        "format": "json",
        "rows": str(PAGE_SIZE),
        "os": str(offset),
        "countrycode_exact": iso2,
        "fl": ",".join(FIELDS),
    }


def parse_page(body: bytes) -> dict[str, Any]:
    """One page of the Projects API. ValueError for anything else (an error page, a changed API)."""
    try:
        data: Any = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f"not a Projects API page: {exc}"
        raise ValueError(msg) from exc
    if not isinstance(data, dict) or not isinstance(data.get("projects", {}), dict):
        msg = "not a Projects API page: no projects object"
        raise ValueError(msg)
    try:
        int(data["total"])
    except (KeyError, TypeError, ValueError) as exc:
        msg = "not a Projects API page: no numeric total"
        raise ValueError(msg) from exc
    return data


def fetch_country(client: PoliteClient | None, cache: RawCache, iso2: str, licence: str) -> CountryPull:
    """Fetch (or, with ``client=None``, read from cache) every page of projects for one country. A fetched
    page is parsed before it is cached (ValueError if it is not a Projects API page)."""
    pages: list[str] = []
    total: int | None = None
    offset = 0
    while total is None or offset < total:
        key = page_key(iso2, len(pages))
        if key not in cache:
            if client is None:
                msg = f"offline and not cached: {key}"
                raise LookupError(msg)
            response = client.get(API, params_for(iso2, offset))
            parse_page(response.body)
            cache.put(key, response, source=SOURCE, licence=licence)
        body = parse_page(cache.get(key))
        total = int(body["total"])
        pages.append(key)
        offset += PAGE_SIZE
        if not body.get("projects"):
            break
    return CountryPull(iso2=iso2, total=total or 0, pages=tuple(pages))


def records(cache: RawCache, pull: CountryPull) -> list[dict[str, object]]:
    """All project records of a pull, deduplicated by id, with personal fields removed defensively."""
    out: dict[str, dict[str, object]] = {}
    for key in pull.pages:
        for pid, record in json.loads(cache.get(key)).get("projects", {}).items():
            out[pid] = {k: v for k, v in record.items() if k not in PERSONAL_FIELDS}
    return [out[k] for k in sorted(out)]
