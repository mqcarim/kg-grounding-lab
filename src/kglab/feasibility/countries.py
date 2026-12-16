"""The dev countries of D-022 (resolution F2): one study country per region, drawn once, never redrawn.

A combination of one country per region qualifies if

1. the records wholly inside its three countries are 15% to 25% of all records;
2. at most 25% of the AI-accepted census operations touch its countries (4 of 17);
3. each of its countries has a single-country resolver cluster with more than one source.

The dev combination is the qualifying one with the smallest SHA-256 of ``20261216|dev-countries|XX-YY-ZZ``,
the codes in region order (eastern Africa, south Asia, central Asia, as ``config/scope.toml`` lists them).
A record is a World Bank project or an IATI activity; its countries are the study countries it names.
Rule 2 was written after the council saw that Uzbekistan holds 10 of the 17 operations; it is disclosed.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import build, census, paths
from kglab.config import Scope
from kglab.feasibility.draw import digest
from kglab.organisations import Registry
from kglab.tables import Tables

PURPOSE = "dev-countries"
SHARE_LOW, SHARE_HIGH = 15, 25  # percent of records wholly inside the combination (rule 1)
OPERATIONS_HIGH = 25  # percent of the accepted census operations that may touch it (rule 2)
ER_DIR = paths.REPO / "data" / "er"  # as kglab.er names it; that package is heavy to import
OUTPUT = "countries.json"


@dataclass(frozen=True)
class Combination:
    countries: tuple[str, ...]  # one per region, in region order
    wholly_inside: int
    operations_touching: int
    multi_source_clusters: dict[str, int]
    failed: tuple[str, ...]  # the rules it fails, by number

    @property
    def name(self) -> str:
        return "-".join(self.countries)

    @property
    def digest(self) -> str:
        return digest(PURPOSE, self.name)

    @property
    def qualifies(self) -> bool:
        return not self.failed


def record_countries(tables: Tables, scope: Scope) -> dict[str, frozenset[str]]:
    """Each record's study countries, by the builder's local id (``wb-<id>``, ``iati-<identifier>``)."""
    study = frozenset(scope.countries)
    out: dict[str, frozenset[str]] = {}
    for r in tables.worldbank:
        out[local_id(build.wb_project(r.project.id))] = frozenset(r.project.countries) & study
    for row in tables.iati:
        a = row.activity
        out[local_id(build.iati_project(a.identifier))] = frozenset(c.code for c in a.countries) & study
    return out


def local_id(iri: str) -> str:
    """The last path segment of a project IRI: ``wb-P123456``, ``iati-XM-DAC-46004-...``."""
    return str(iri).rsplit("/", 1)[1]


def operations(
    accepted: Iterable[tuple[str, str]], unit_countries: Mapping[str, frozenset[str]]
) -> list[frozenset[str]]:
    """The countries of each operation the accepted pairs form (connected components of their units)."""
    parent: dict[str, str] = {}

    def find(unit: str) -> str:
        parent.setdefault(unit, unit)
        while parent[unit] != unit:
            parent[unit] = parent[parent[unit]]
            unit = parent[unit]
        return unit

    for left, right in accepted:
        parent[find(left)] = find(right)
    groups: dict[str, set[str]] = defaultdict(set)
    for unit in list(parent):
        groups[find(unit)].add(unit)
    return sorted(
        (frozenset().union(*(unit_countries[u] for u in units)) for units in groups.values()), key=sorted
    )


def multi_source_clusters(
    records: Sequence[Mapping[str, Any]], clusters: Mapping[str, str], alpha2: Mapping[str, str]
) -> Counter[str]:
    """Per study country, the resolver clusters whose records all lie in it and come from several sources."""
    members: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in records:
        members[clusters[str(r["record_id"])]].append(r)
    out: Counter[str] = Counter()
    for rows in members.values():
        countries = {str(r["country"]) for r in rows}
        if len(countries) == 1 and len({r["source"] for r in rows}) > 1:
            (country,) = countries
            if country in alpha2:
                out[alpha2[country]] += 1
    return out


def combinations(
    scope: Scope,
    records: Mapping[str, frozenset[str]],
    operation_countries: Sequence[frozenset[str]],
    clusters_by_country: Mapping[str, int],
) -> list[Combination]:
    """Every combination of one country per region, with its counts and the rules it fails."""
    total, ops = len(records), len(operation_countries)
    out = []
    for combo in itertools.product(*(r.countries for r in scope.regions)):
        chosen = frozenset(combo)
        inside = sum(1 for c in records.values() if c and c <= chosen)
        touching = sum(1 for c in operation_countries if c & chosen)
        clusters = {c: clusters_by_country.get(c, 0) for c in combo}
        failed = []
        if not SHARE_LOW * total <= 100 * inside <= SHARE_HIGH * total:
            failed.append("1")
        if 100 * touching > OPERATIONS_HIGH * ops:
            failed.append("2")
        if min(clusters.values()) < 1:
            failed.append("3")
        out.append(Combination(tuple(combo), inside, touching, clusters, tuple(failed)))
    return sorted(out, key=lambda c: c.name)


def dev_combination(combos: Sequence[Combination]) -> Combination:
    """The qualifying combination with the smallest digest. No redraw, whatever it gives."""
    qualifying = [c for c in combos if c.qualifies]
    if not qualifying:
        msg = "no combination of one country per region qualifies"
        raise ValueError(msg)
    return min(qualifying, key=lambda c: (c.digest, c.name))


def report(scope: Scope, combos: Sequence[Combination], total: int, operations_total: int) -> dict[str, Any]:
    """The country draw as committed: every combination, the qualifying count, the dev and test countries."""
    dev = dev_combination(combos)
    return {
        "decision": "D-022, resolution F2",
        "purpose": PURPOSE,
        "digest_of": f"20261216|{PURPOSE}|XX-YY-ZZ, codes in region order",
        "regions": {r.id: list(r.countries) for r in scope.regions},
        "records": total,
        "accepted_census_operations": operations_total,
        "rules": {
            "1": f"the records wholly inside the three countries are {SHARE_LOW}% to {SHARE_HIGH}% of all",
            "2": f"at most {OPERATIONS_HIGH}% of the AI-accepted census operations touch the three countries",
            "3": "each country has a single-country resolver cluster with more than one source",
        },
        "combinations": [
            {
                "countries": c.name,
                "wholly_inside": c.wholly_inside,
                "operations_touching": c.operations_touching,
                "multi_source_clusters": c.multi_source_clusters,
                "fails": list(c.failed),
                "sha256": c.digest,
            }
            for c in combos
        ],
        "qualifying": sum(c.qualifies for c in combos),
        "failing_by_rule": {rule: sum(rule in c.failed for c in combos) for rule in ("1", "2", "3")},
        "dev": dev.name,
        "dev_countries": list(dev.countries),
        "test_countries": sorted(set(scope.countries) - set(dev.countries)),
    }


@dataclass(frozen=True)
class Inputs:
    """Where the country draw reads, relative to the repository (tests point elsewhere)."""

    census_candidates: Path
    census_labels: Path
    er_records: Path
    er_clusters: Path


def default_inputs() -> Inputs:
    return Inputs(
        census.CENSUS_DIR / "candidates.jsonl",
        census.CENSUS_DIR / "labels.jsonl",
        ER_DIR / "records.jsonl",
        ER_DIR / "clusters.jsonl",
    )


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def draw(tables: Tables, registry: Registry, scope: Scope, inputs: Inputs) -> dict[str, Any]:
    """The country draw of the committed data, with the SHA-256 of every file it read."""
    records = record_countries(tables, scope)
    units = {u.id: u.countries for u in census.units(tables, registry, scope)}
    pairs = {str(c["pair"]): c for c in _jsonl(inputs.census_candidates)}
    accepted = [
        (str(pairs[str(r["pair"])]["left"]), str(pairs[str(r["pair"])]["right"]))
        for r in _jsonl(inputs.census_labels)
        if r["decision"] == "accepted"
    ]
    ops = operations(accepted, units)
    alpha2 = {c.parent: c.code for c in tables.codes if c.list == "worldbank-countries" and c.parent}
    clusters = {str(r["record_id"]): str(r["cluster"]) for r in _jsonl(inputs.er_clusters)}
    by_country = multi_source_clusters(_jsonl(inputs.er_records), clusters, alpha2)
    out = report(scope, combinations(scope, records, ops, by_country), len(records), len(ops))
    out["inputs"] = {
        "tables_scope_sha256": tables.scope_sha256,
        **{
            p.relative_to(paths.REPO).as_posix() if p.is_relative_to(paths.REPO) else p.name: hashlib.sha256(
                p.read_bytes()
            ).hexdigest()
            for p in (inputs.census_candidates, inputs.census_labels, inputs.er_records, inputs.er_clusters)
        },
    }
    return out


def text(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True) + "\n"
