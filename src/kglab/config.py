"""The data scope (``config/scope.toml``), loaded into typed objects and hashed.

``Scope.sha256`` is a hash of the canonical JSON of the parsed file. It feeds every corpus manifest and cache
key, so a change of scope invalidates derived data and recorded model responses by construction.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import paths

SCOPE_FILE = paths.REPO / "config" / "scope.toml"

# Licence identifiers declared by IATI publishers, mapped to licence IRIs. Only these are accepted
# (RESEARCH_NOTES D8): anything else fails the fetch.
IATI_LICENCES: dict[str, str] = {
    "cc-by": "https://creativecommons.org/licenses/by/4.0/",
    "cc-zero": "https://creativecommons.org/publicdomain/zero/1.0/",
    "odc-by": "https://opendatacommons.org/licenses/by/1-0/",
    "odc-pddl": "https://opendatacommons.org/licenses/pddl/1-0/",
    "uk-ogl": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
}


@dataclass(frozen=True)
class Region:
    id: str
    label: str
    countries: tuple[str, ...]
    sources: tuple[str, ...]


@dataclass(frozen=True)
class SectorGroup:
    id: str
    label: str
    worldbank_major: tuple[str, ...]
    dac5_prefixes: tuple[str, ...]


@dataclass(frozen=True)
class IatiSource:
    id: str
    publisher: str
    licence_ids: tuple[str, ...]
    files: tuple[str, ...]


@dataclass(frozen=True)
class Scope:
    approved_from_year: int
    regions: tuple[Region, ...]
    sectors: tuple[SectorGroup, ...]
    worldbank_excluded_statuses: tuple[str, ...]
    worldbank_licence: str
    iati: tuple[IatiSource, ...]
    sha256: str

    @property
    def countries(self) -> tuple[str, ...]:
        return tuple(c for r in self.regions for c in r.countries)

    def region_of(self, iso2: str) -> Region | None:
        return next((r for r in self.regions if iso2 in r.countries), None)

    def sector_groups_for_worldbank(self, sector_codes: set[str]) -> set[str]:
        """Sector groups matched by World Bank sector codes (major sector = first letter + 'X')."""
        majors = {code[0] + "X" for code in sector_codes if code}
        return {g.id for g in self.sectors if majors & set(g.worldbank_major)}

    def sector_groups_for_dac5(self, dac5_codes: set[str]) -> set[str]:
        return {
            g.id for g in self.sectors if any(c.startswith(p) for c in dac5_codes for p in g.dac5_prefixes)
        }


def _canonical_hash(data: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def load_scope(path: Path = SCOPE_FILE) -> Scope:
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    sources = data["sources"]
    iati = tuple(
        IatiSource(
            id=sid, publisher=s["publisher"], licence_ids=tuple(s["licence_ids"]), files=tuple(s["files"])
        )
        for sid, s in sorted(sources.items())
        if s["kind"] == "iati-bulk"
    )
    for src in iati:
        unknown = set(src.licence_ids) - IATI_LICENCES.keys()
        if unknown:
            msg = f"source {src.id}: licence ids {sorted(unknown)} are not on the open-licence allow-list"
            raise ValueError(msg)
    wb = sources["worldbank"]
    return Scope(
        approved_from_year=int(data["approved_from_year"]),
        regions=tuple(
            Region(r["id"], r["label"], tuple(r["countries"]), tuple(r["sources"])) for r in data["regions"]
        ),
        sectors=tuple(
            SectorGroup(s["id"], s["label"], tuple(s["worldbank_major"]), tuple(s["dac5_prefixes"]))
            for s in data["sectors"]
        ),
        worldbank_excluded_statuses=tuple(wb["excluded_statuses"]),
        worldbank_licence=wb["licence"],
        iati=iati,
        sha256=_canonical_hash(data),
    )
