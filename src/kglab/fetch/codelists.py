"""IATI code lists (JSON, version 2.03) from the IATI Standard reference downloads.

The code lists name the codes the sources use: DAC 5- and 3-digit sectors, countries, regions, currencies and
policy markers. Their data is CC BY 4.0, attributed as "IATI Standard (http://iatistandard.org/)"
(RESEARCH_NOTES O2). Only codes and IATI-provided names are used; the long descriptions of the OECD-sourced
("Replicated") lists are never copied into the graph.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient

BASE_URL = "https://iatistandard.org/reference_downloads/203/codelists/downloads/clv3/json/en/"
LICENCE = "https://creativecommons.org/licenses/by/4.0/"
SOURCE = "iati-codelists"
NAMES = ("Sector", "SectorCategory", "Country", "Region", "Currency", "PolicyMarker")


@dataclass(frozen=True)
class Code:
    code: str
    name: str
    category: str | None  # the parent code, for lists that have one (a DAC5 sector's DAC3 category)
    withdrawn: bool


def cache_key(name: str) -> str:
    return f"iati/codelists/{name}.json"


def fetch(client: PoliteClient | None, cache: RawCache, name: str) -> bytes:
    """One code list, from the cache or (when online) from the IATI Standard site."""
    if name not in NAMES:
        msg = f"not a code list the lab uses: {name!r}"
        raise ValueError(msg)
    key = cache_key(name)
    if key not in cache:
        if client is None:
            msg = f"offline and not cached: {key}"
            raise LookupError(msg)
        response = client.get(f"{BASE_URL}{name}.json")
        parse(response.body, name)
        cache.put(key, response, source=SOURCE, licence=LICENCE)
    return cache.get(key)


def parse(body: bytes, name: str) -> dict[str, Code]:
    """Codes by code. Raises ValueError for a document that is not the named IATI code list."""
    data: Any = json.loads(body)
    if not isinstance(data, dict) or data.get("attributes", {}).get("name") != name:
        msg = f"not the IATI {name} code list"
        raise ValueError(msg)
    out: dict[str, Code] = {}
    for row in data.get("data", []):
        code, label = row.get("code"), row.get("name")
        if not isinstance(code, str) or not code or not isinstance(label, str) or not label.strip():
            msg = f"{name}: a row without a code or a name: {row!r}"
            raise ValueError(msg)
        if code in out:
            msg = f"{name}: code {code!r} listed twice"
            raise ValueError(msg)
        category = row.get("category")
        out[code] = Code(
            code=code,
            name=" ".join(label.split()),
            category=category if isinstance(category, str) and category else None,
            withdrawn=row.get("status") == "withdrawn",
        )
    if not out:
        msg = f"{name}: no codes"
        raise ValueError(msg)
    return out


def load(cache: RawCache, name: str) -> dict[str, Code]:
    """A cached code list, parsed (offline)."""
    return parse(fetch(None, cache, name), name)


# ------------------------------------------------------------------------------------------------ countries

WB_COUNTRIES_URL = "https://api.worldbank.org/v2/country"
WB_COUNTRIES_KEY = "worldbank/countries.json"
WB_COUNTRIES_LICENCE = "https://creativecommons.org/licenses/by/4.0/"


@dataclass(frozen=True)
class Country:
    alpha2: str
    alpha3: str
    name: str


def fetch_worldbank_countries(client: PoliteClient | None, cache: RawCache) -> bytes:
    """The World Bank API's country list: the ISO 3166-1 alpha-3 code of each alpha-2 code.

    The IATI Country code list has alpha-2 codes only; the lab's country concepts carry both.
    """
    if WB_COUNTRIES_KEY not in cache:
        if client is None:
            msg = f"offline and not cached: {WB_COUNTRIES_KEY}"
            raise LookupError(msg)
        response = client.get(WB_COUNTRIES_URL, params={"format": "json", "per_page": "400"})
        parse_worldbank_countries(response.body)
        cache.put(WB_COUNTRIES_KEY, response, source="worldbank-countries", licence=WB_COUNTRIES_LICENCE)
    return cache.get(WB_COUNTRIES_KEY)


def parse_worldbank_countries(body: bytes) -> dict[str, Country]:
    """Countries by alpha-2 code. Aggregates (regions, income groups) are left out."""
    data: Any = json.loads(body)
    if not (
        isinstance(data, list) and len(data) == 2 and isinstance(data[0], dict) and isinstance(data[1], list)
    ):
        msg = "not a World Bank API country list"
        raise ValueError(msg)
    if data[0].get("pages") != 1:
        msg = f"the country list has {data[0].get('pages')} pages; one was expected"
        raise ValueError(msg)
    out: dict[str, Country] = {}
    for row in data[1]:
        if row.get("region", {}).get("id") == "NA":
            continue  # an aggregate, not a country
        alpha2, alpha3, name = row.get("iso2Code"), row.get("id"), row.get("name")
        if not (
            isinstance(alpha2, str) and len(alpha2) == 2 and isinstance(alpha3, str) and len(alpha3) == 3
        ):
            msg = f"a country without ISO codes: {row!r}"
            raise ValueError(msg)
        if alpha2 in out:
            msg = f"alpha-2 code {alpha2!r} listed twice"
            raise ValueError(msg)
        out[alpha2] = Country(alpha2, alpha3, " ".join(str(name).split()))
    return out
