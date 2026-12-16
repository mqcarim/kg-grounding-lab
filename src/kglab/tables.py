"""Normalised tables: every in-scope record, typed, as JSON Lines, committed to git (decision D-002).

The tables sit between the raw cache (gitignored, 430 MB) and the knowledge graph. They are small, open data
(CC BY 4.0, CC0 and ODC-BY), so they are committed, and CI builds the full-scope graph from them without the
raw cache. Each row names the raw file it came from, whose URL, licence and SHA-256 are in the committed raw
manifest.

Writing them needs the raw cache (:func:`write_tables`); reading them needs only the repository
(:func:`read_tables`). Rows round-trip exactly through :func:`encode` and :func:`decode`.
"""

from __future__ import annotations

import dataclasses
import json
import types
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

from kglab import paths
from kglab.config import Scope, load_scope
from kglab.fetch import codelists
from kglab.fetch.cache import RawCache
from kglab.normalise import iati, worldbank
from kglab.normalise.errors import NormaliseError

TABLES_DIR = paths.REPO / "data" / "normalised"
TABLES_VERSION = 4  # bump when a row's shape changes (4: IATI other-identifier)

# ------------------------------------------------------------------------------------------------ codec


def encode(value: Any) -> Any:
    """A dataclass tree as plain JSON values: decimals and dates as strings, tuples as lists."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: encode(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, tuple | list):
        return [encode(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, str | int | bool):
        return value
    msg = f"cannot encode {type(value).__name__}"
    raise TypeError(msg)


def _decode_union(tp: Any, data: Any) -> Any:
    options = get_args(tp)
    if data is None and type(None) in options:
        return None
    (inner,) = [o for o in options if o is not type(None)]
    return decode(inner, data)


def _decode_literal(tp: Any, data: Any) -> Any:
    if data not in get_args(tp):
        msg = f"{data!r} is not one of {get_args(tp)}"
        raise ValueError(msg)
    return data


def _decode_tuple(tp: Any, data: Any) -> tuple[Any, ...]:
    args = get_args(tp)
    if not isinstance(data, list):
        msg = f"expected a list for {tp}, got {type(data).__name__}"
        raise TypeError(msg)
    if len(args) == 2 and args[1] is Ellipsis:
        return tuple(decode(args[0], v) for v in data)
    if len(args) != len(data):
        msg = f"expected {len(args)} items for {tp}, got {len(data)}"
        raise ValueError(msg)
    return tuple(decode(a, v) for a, v in zip(args, data, strict=True))


def _decode_dataclass(tp: Any, data: Any) -> Any:
    if not isinstance(data, dict):
        msg = f"expected an object for {tp.__name__}, got {type(data).__name__}"
        raise TypeError(msg)
    hints = get_type_hints(tp)
    names = {f.name for f in dataclasses.fields(tp)}
    if set(data) != names:
        msg = f"{tp.__name__}: fields {sorted(set(data) ^ names)} do not match"
        raise ValueError(msg)
    return tp(**{name: decode(hints[name], data[name]) for name in names})


def _decode_scalar(tp: Any, data: Any) -> Any:
    if tp is Decimal and isinstance(data, str):
        return Decimal(data)
    if tp is date and isinstance(data, str):
        return date.fromisoformat(data)
    if tp in (str, int, bool) and type(data) is tp:
        return data
    msg = f"cannot decode {data!r} as {tp}"
    raise TypeError(msg)


def decode(tp: Any, data: Any) -> Any:
    """The inverse of :func:`encode`, driven by the type annotations of the target."""
    origin = get_origin(tp)
    if origin in (Union, types.UnionType):
        return _decode_union(tp, data)
    if origin is Literal:
        return _decode_literal(tp, data)
    if origin is tuple:
        return _decode_tuple(tp, data)
    if isinstance(tp, type) and dataclasses.is_dataclass(tp):
        return _decode_dataclass(tp, data)
    return _decode_scalar(tp, data)


# ------------------------------------------------------------------------------------------------ rows


@dataclass(frozen=True)
class WbRow:
    source_file: str  # the raw cache key, as in data/manifests/raw.jsonl
    project: worldbank.WbProject


@dataclass(frozen=True)
class IatiRow:
    source_file: str
    activity: iati.IatiActivity


@dataclass(frozen=True)
class CodeRow:
    """One code of a source code list, as the graph uses it."""

    source_file: str
    list: str  # the IATI code-list name, or "worldbank-countries"
    code: str
    name: str
    parent: str | None  # a DAC5 sector's DAC3 category; a country's alpha-3 code
    withdrawn: bool


@dataclass(frozen=True)
class Tables:
    worldbank: tuple[WbRow, ...]
    iati: tuple[IatiRow, ...]
    codes: tuple[CodeRow, ...]
    scope_sha256: str

    def codes_of(self, name: str) -> dict[str, CodeRow]:
        return {c.code: c for c in self.codes if c.list == name}


_FILES = {
    "worldbank": ("worldbank.jsonl", WbRow),
    "iati": ("iati.jsonl", IatiRow),
    "codes": ("codes.jsonl", CodeRow),
}


def _write_jsonl(path: Path, rows: Iterator[Any] | tuple[Any, ...]) -> int:
    lines = [json.dumps(encode(r), ensure_ascii=False, sort_keys=True, separators=(",", ":")) for r in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(line + "\n" for line in lines))
    tmp.replace(path)
    return len(lines)


def _read_jsonl[T](path: Path, cls: type[T]) -> tuple[T, ...]:
    rows: list[T] = []
    with path.open(encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            try:
                rows.append(decode(cls, json.loads(line)))
            except (TypeError, ValueError, KeyError) as e:
                msg = f"{path.name}:{number}: {e}"
                raise ValueError(msg) from e
    return tuple(rows)


def read_tables(directory: Path = TABLES_DIR) -> Tables:
    """The committed tables (no raw cache needed). Raises if they were written by another table version."""
    meta = json.loads((directory / "tables.json").read_text(encoding="utf-8"))
    if meta.get("version") != TABLES_VERSION:
        msg = f"tables version {meta.get('version')} != {TABLES_VERSION}: rebuild with `kglab normalise`"
        raise ValueError(msg)
    return Tables(
        worldbank=_read_jsonl(directory / "worldbank.jsonl", WbRow),
        iati=_read_jsonl(directory / "iati.jsonl", IatiRow),
        codes=_read_jsonl(directory / "codes.jsonl", CodeRow),
        scope_sha256=str(meta["scope_sha256"]),
    )


# ------------------------------------------------------------------------------------------------ building


@dataclass(frozen=True)
class NormaliseSummary:
    records: dict[str, int]
    in_scope: dict[str, int]
    excluded: dict[str, dict[str, int]]
    errors: tuple[str, ...]


def _worldbank_rows(
    cache: RawCache, scope: Scope, errors: list[str], excluded: Counter[str]
) -> tuple[list[WbRow], int]:
    first_seen: dict[str, tuple[str, dict[str, Any]]] = {}
    for entry in cache.entries():
        if entry.source != "worldbank" or not entry.key.startswith("worldbank/projects/"):
            continue
        for pid, record in json.loads(cache.get(entry.key)).get("projects", {}).items():
            first_seen.setdefault(pid, (entry.key, record))
    crosswalk = worldbank.build_crosswalk(record for _, record in first_seen.values())
    rows: list[WbRow] = []
    for pid in sorted(first_seen):
        key, record = first_seen[pid]
        try:
            project = worldbank.normalise_project(record, crosswalk)
        except NormaliseError as e:
            errors.append(f"worldbank {e}")
            continue
        reason = worldbank.scope_exclusion(project, scope)
        if reason is None:
            rows.append(WbRow(key, project))
        else:
            excluded[reason] += 1
    return rows, len(first_seen)


def _iati_rows(
    cache: RawCache, scope: Scope, errors: list[str], excluded: dict[str, Counter[str]]
) -> tuple[list[IatiRow], Counter[str]]:
    rows: list[IatiRow] = []
    totals: Counter[str] = Counter()
    for source in scope.iati:
        for name in source.files:
            key = f"iati/{source.id}/{name}.xml"
            cache.get(key)  # verifies the checksum before the file is parsed
            activities, problems = iati.read_file(cache.root / key, source.id)
            totals[source.id] += len(activities) + len(problems)
            errors.extend(f"{source.id} {e}" for e in problems)
            for activity in activities:
                reason = iati.scope_exclusion(activity, scope)
                if reason is None:
                    rows.append(IatiRow(key, activity))
                else:
                    excluded.setdefault(source.id, Counter())[reason] += 1
    rows.sort(key=lambda r: (r.activity.source, r.activity.identifier))
    return rows, totals


def _code_rows(cache: RawCache, wb_rows: list[WbRow], iati_rows: list[IatiRow]) -> list[CodeRow]:
    """The codes the in-scope records use, with the parents they need (a DAC5 sector's DAC3 category)."""
    used: dict[str, set[str]] = {name: set() for name in codelists.NAMES}
    countries: set[str] = set()
    for w in wb_rows:
        countries.update(w.project.countries)
        used["Currency"].update(f.currency for f in w.project.financiers)
    used["Currency"].add("USD")  # World Bank project amounts
    for r in iati_rows:
        a = r.activity
        countries.update(c.code for c in a.countries)
        used["Region"].update(a.regions)
        used["Sector"].update(s.code for s in a.sectors)
        used["PolicyMarker"].update(m.code for m in a.policy_markers)
        used["Currency"].update(t.currency for t in a.transactions)
    used["Country"] = countries
    out: list[CodeRow] = []
    sectors = codelists.load(cache, "Sector")
    used["SectorCategory"] = {sectors[c].category or "" for c in used["Sector"] if c in sectors}
    for name in codelists.NAMES:
        codes = codelists.load(cache, name)
        key = codelists.cache_key(name)
        for code in sorted(used[name]):
            if code not in codes:
                msg = f"code {code!r} is not in the IATI {name} code list"
                raise LookupError(msg)
            c = codes[code]
            parent = c.category if name == "Sector" else None
            out.append(CodeRow(key, name, code, c.name, parent, c.withdrawn))
    wb_countries = codelists.parse_worldbank_countries(codelists.fetch_worldbank_countries(None, cache))
    for code in sorted(countries):
        if code not in wb_countries:
            msg = f"country {code!r} has no alpha-3 code in the World Bank country list"
            raise LookupError(msg)
        c3 = wb_countries[code]
        out.append(
            CodeRow(codelists.WB_COUNTRIES_KEY, "worldbank-countries", code, c3.name, c3.alpha3, False)
        )
    return out


def write_tables(
    cache: RawCache, directory: Path = TABLES_DIR, max_errors: int = 0, scope: Scope | None = None
) -> NormaliseSummary:
    """Normalise the whole raw cache into the tables. Raises if more than ``max_errors`` records fail."""
    scope = scope or load_scope()
    errors: list[str] = []
    wb_excluded: Counter[str] = Counter()
    iati_excluded: dict[str, Counter[str]] = {}
    wb_rows, wb_total = _worldbank_rows(cache, scope, errors, wb_excluded)
    iati_rows, iati_totals = _iati_rows(cache, scope, errors, iati_excluded)
    if len(errors) > max_errors:
        msg = f"{len(errors)} records failed to normalise (threshold {max_errors}); first: {errors[0]}"
        raise ValueError(msg)
    codes = _code_rows(cache, wb_rows, iati_rows)
    in_scope = Counter(r.activity.source for r in iati_rows)
    summary = NormaliseSummary(
        records={"worldbank": wb_total, **dict(sorted(iati_totals.items()))},
        in_scope={"worldbank": len(wb_rows), **dict(sorted(in_scope.items()))},
        excluded={"worldbank": dict(wb_excluded.most_common())}
        | {k: dict(v.most_common()) for k, v in sorted(iati_excluded.items())},
        errors=tuple(errors),
    )
    t = Tables(tuple(wb_rows), tuple(iati_rows), tuple(codes), scope.sha256)
    save_tables(
        t,
        directory,
        {
            "records": summary.records,
            "in_scope": summary.in_scope,
            "excluded": summary.excluded,
            "normalise_errors": len(errors),
        },
    )
    return summary


def save_tables(t: Tables, directory: Path, summary: dict[str, Any] | None = None) -> None:
    """Write tables (and their metadata, with an optional run summary) so :func:`read_tables` reads them."""
    _write_jsonl(directory / "worldbank.jsonl", t.worldbank)
    _write_jsonl(directory / "iati.jsonl", t.iati)
    _write_jsonl(directory / "codes.jsonl", t.codes)
    meta = {
        "version": TABLES_VERSION,
        "scope_sha256": t.scope_sha256,
        "codes": dict(sorted(Counter(c.list for c in t.codes).items())),
        **(summary or {}),
    }
    (directory / "tables.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
