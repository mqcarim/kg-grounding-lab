"""The cross-source project census of D-002, as D-018 fixes it: which pairs of records are rated.

The unit is a World Bank project, an AfDB, EBRD or GCF activity, or an ADB *source project* (the activities
that share ADB's project number, D-017). Only units of different publishers are paired. A pair is a candidate
if any of three tiers finds it, and every candidate keeps the tiers that found it:

1. *exact reference*: an identifier of one unit (a World Bank project number, an IATI identifier or
   ``other-identifier`` of at least :data:`MIN_ID` characters, an ADB project number) appears in the other's
   identifiers, title, descriptions or document links;
2. *co-financing evidence*: a participating organisation or World Bank financing line of one unit names the
   other's publisher (an exact registry reference, or a registry label or alternative label of an
   organisation in the publisher's group), and the two are in the country and date block;
3. *blocked similarity*: the country and date block, and at least one shared content word of the titles.

The *block* is a shared study country and dates at most :data:`WINDOW_DAYS` apart (a unit without a date is
blocked by country alone). A World Bank project is dated by its approval; an IATI activity by its earliest
commitment, else its actual start, else its planned start; an ADB project by the earliest of its activities.

Pairs in the block that no tier finds form the *audit pool*; :data:`AUDIT` of them are drawn with the seed and
rated with the candidates, unmarked, to measure what the title filter misses.

Everything here reads the committed tables only, and the output (``data/census/``) is byte-identical on every
run of the same tables: units, pairs and the draw are sorted before anything random happens.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import quote

from kglab import paths
from kglab.config import Scope
from kglab.normalise.iati import IatiActivity
from kglab.normalise.worldbank import WbProject
from kglab.organisations import Registry
from kglab.tables import Tables

VERSION = "census-1"
SEED = 20261216
WINDOW_DAYS = 3 * 365 + 1  # three years, a leap day included
AUDIT = 300
MIN_ID = 7  # shorter identifiers (GCF's five-digit internal numbers) would match by chance
CENSUS_DIR = paths.REPO / "data" / "census"

WORLDBANK = "worldbank"
ADB = "adb"
AFDB = "afdb"
EBRD = "ebrd"
GCF = "gcf"

EXACT = "exact-reference"
EVIDENCE = "co-financing-evidence"
SIMILAR = "blocked-similarity"
TIERS = (EXACT, EVIDENCE, SIMILAR)

# Frozen with D-018: function words, and words every project title uses.
STOP_WORDS = frozenset(
    [
        "the",
        "and",
        "for",
        "with",
        "from",
        "into",
        "under",
        "over",
        "between",
        "within",
        "its",
        "their",
        "this",
        "that",
        "are",
        "was",
        "were",
        "has",
        "have",
        "project",
        "projects",
        "programme",
        "programmes",
        "program",
        "programs",
        "phase",
        "additional",
        "financing",
        "sector",
        "development",
        "support",
        "loan",
        "grant",
        "tranche",
        "facility",
        "investment",
    ]
)
ROMAN = frozenset({"ii", "iii", "iv"})  # "i" and "v" are shorter than three letters already
_WORD = re.compile(r"[a-z]+")
_PNUMBER = re.compile(r"\bP\d{6}\b")
_COMMITMENT = "commitment"


def title_words(title: str | None) -> frozenset[str]:
    """The content words of a title: lower-cased letters, three or more, less the frozen stop list."""
    words = _WORD.findall((title or "").lower())
    return frozenset(w for w in words if len(w) >= 3 and w not in STOP_WORDS and w not in ROMAN)


@dataclass(frozen=True)
class Unit:
    """One rated unit: a World Bank project, an IATI activity, or an ADB project of several activities."""

    id: str  # "<publisher>:<number>"
    publisher: str
    records: tuple[str, ...]  # the project IRIs' local ids of its records, as the builder names them
    countries: frozenset[str]  # ISO 3166-1 alpha-2, study countries only
    day: date | None
    dated_by: str
    words: frozenset[str]
    identifiers: frozenset[str]  # what another unit may cite
    text: str  # where a citation is looked for: identifiers, titles, descriptions, document links
    named_publishers: frozenset[str]  # publishers its organisations or financing lines name


@dataclass
class Draw:
    units: tuple[Unit, ...]
    candidates: list[dict[str, Any]] = field(default_factory=list)
    audit: list[dict[str, Any]] = field(default_factory=list)
    counts: dict[str, Any] = field(default_factory=dict)


def _publisher_names(registry: Registry) -> dict[str, tuple[frozenset[str], frozenset[str]]]:
    """Each publisher's registry references and casefolded names, over every organisation of its group."""
    out = {}
    for source in (WORLDBANK, ADB, AFDB, EBRD, GCF):
        group = registry.reporter(source).group
        orgs = [o for o in registry.organisations if o.group == group]
        refs = frozenset(r for o in orgs for r in o.iati_refs)
        names = frozenset(n.casefold() for o in orgs for n in (o.label, *o.alt_labels))
        out[source] = (refs, names)
    return out


def _names(
    pubs: dict[str, tuple[frozenset[str], frozenset[str]]],
    own: str,
    refs: Iterable[str],
    names: Iterable[str],
) -> frozenset[str]:
    ref_set = set(refs)
    name_set = {n.casefold() for n in names}
    return frozenset(p for p, (r, n) in pubs.items() if p != own and (ref_set & r or name_set & n))


def _wb_unit(
    p: WbProject, study: frozenset[str], pubs: dict[str, tuple[frozenset[str], frozenset[str]]]
) -> Unit:
    text = " ".join(x for x in (p.id, p.title, p.abstract, p.pdo, p.url) if x)
    names = [f.name for f in p.financiers]
    return Unit(
        id=f"{WORLDBANK}:{p.id}",
        publisher=WORLDBANK,
        records=(f"wb-{quote(p.id, safe='-._~')}",),
        countries=frozenset(p.countries) & study,
        day=p.approval_date,
        dated_by="approval" if p.approval_date else "none",
        words=title_words(p.title),
        identifiers=frozenset({p.id}),
        text=text,
        named_publishers=_names(pubs, WORLDBANK, (), names),
    )


def _activity_day(a: IatiActivity) -> tuple[date | None, str]:
    commitments = [t.transaction_date for t in a.transactions if t.kind == _COMMITMENT]
    if commitments:
        return min(commitments), "first commitment"
    if a.actual_start:
        return a.actual_start, "actual start"
    if a.planned_start:
        return a.planned_start, "planned start"
    return None, "none"


def _iati_unit(
    acts: list[IatiActivity],
    study: frozenset[str],
    pubs: dict[str, tuple[frozenset[str], frozenset[str]]],
    record_id: dict[str, str],
) -> Unit:
    first = acts[0]
    source = first.source
    days = [(d, how) for d, how in map(_activity_day, acts) if d is not None]
    day, dated_by = min(days) if days else (None, "none")
    ids = {a.identifier for a in acts} | {o.ref for a in acts for o in a.other_identifiers}
    if first.parent_project:
        ids.add(first.parent_project)
    parts: list[str] = []
    for a in acts:
        parts += [a.identifier, *(o.ref for o in a.other_identifiers), a.title or ""]
        parts += [text for _, text in a.descriptions]
        parts += [d.url for d in a.documents]
    orgs = [o for a in acts for o in (*a.orgs, *a.commitment_providers)]
    unit_id = (
        f"{ADB}:{first.parent_project}"
        if source == ADB and first.parent_project
        else f"{source}:{first.identifier}"
    )
    return Unit(
        id=unit_id,
        publisher=source,
        records=tuple(sorted(record_id[a.identifier] for a in acts)),
        countries=frozenset(c.code for a in acts for c in a.countries) & study,
        day=day,
        dated_by=dated_by,
        words=frozenset().union(*(title_words(a.title) for a in acts)),
        identifiers=frozenset(i for i in ids if len(i) >= MIN_ID),
        text=" ".join(p for p in parts if p),
        named_publishers=_names(
            pubs, source, (o.ref for o in orgs if o.ref), (o.name for o in orgs if o.name)
        ),
    )


def units(tables: Tables, registry: Registry, scope: Scope) -> tuple[Unit, ...]:
    """Every unit of the committed tables, sorted by id."""
    study = frozenset(scope.countries)
    pubs = _publisher_names(registry)
    out = [_wb_unit(r.project, study, pubs) for r in tables.worldbank]
    groups: dict[str, list[IatiActivity]] = {}
    for r in tables.iati:
        a = r.activity
        key = (
            f"{ADB}:{a.parent_project}"
            if a.source == ADB and a.parent_project
            else f"{a.source}:{a.identifier}"
        )
        groups.setdefault(key, []).append(a)
    record_id = {r.activity.identifier: _project_local(r.activity.identifier) for r in tables.iati}
    for key in sorted(groups):
        acts = sorted(groups[key], key=lambda a: a.identifier)
        out.append(_iati_unit(acts, study, pubs, record_id))
    return tuple(sorted(out, key=lambda u: u.id))


def _project_local(identifier: str) -> str:
    """The local name the builder gives an IATI activity's project IRI (``kglab.build.iati_project``)."""
    return f"iati-{quote(identifier, safe='-._~')}"


def _cites(a: Unit, b: Unit) -> bool:
    """An identifier of ``b`` appears in ``a`` (a World Bank number only as a whole P-number)."""
    if b.publisher == WORLDBANK:
        return bool(b.identifiers & set(_PNUMBER.findall(a.text)))
    return any(i in a.text for i in b.identifiers)


def _in_block(a: Unit, b: Unit) -> bool:
    if not a.countries & b.countries:
        return False
    return a.day is None or b.day is None or abs((a.day - b.day).days) <= WINDOW_DAYS


def pair_row(a: Unit, b: Unit, tiers: list[str]) -> dict[str, object]:
    gap = abs((a.day - b.day).days) if a.day and b.day else None
    return {
        "pair": pair_id(a.id, b.id),
        "left": a.id,
        "right": b.id,
        "tiers": tiers,
        "shared_words": len(a.words & b.words),
        "shared_countries": sorted(a.countries & b.countries),
        "days_apart": gap,
    }


def pair_id(left: str, right: str) -> str:
    return "c-" + hashlib.sha256(json.dumps([left, right]).encode("utf-8")).hexdigest()[:16]


def _citations(all_units: tuple[Unit, ...]) -> set[tuple[int, int]]:
    """Index pairs ``(i, j)``, ``i < j``, where one unit's text holds an identifier of the other: every pair
    :func:`_cites` can find, found by searching one joined text once per identifier."""
    sep = "\x00"
    starts, parts, at = [], [], 0
    for u in all_units:
        starts.append(at)
        parts.append(u.text)
        at += len(u.text) + 1
    joined = sep.join(parts)
    out: set[tuple[int, int]] = set()
    for j, b in enumerate(all_units):
        for ident in b.identifiers:
            pos = joined.find(ident)
            while pos != -1:
                i = bisect_right(starts, pos) - 1
                if i != j:
                    out.add((min(i, j), max(i, j)))
                pos = joined.find(ident, pos + 1)
    return out


def _pairs(all_units: tuple[Unit, ...]) -> Iterator[tuple[Unit, Unit, list[str], bool]]:
    """Every pair that shares a study country or cites the other, in the order of ``combinations``; any other
    pair has no tier and is outside the block, so leaving it out changes nothing."""
    by_country: dict[str, list[int]] = {}
    for i, u in enumerate(all_units):
        for c in u.countries:
            by_country.setdefault(c, []).append(i)
    near = _citations(all_units)
    for members in by_country.values():
        near.update(combinations(members, 2))  # members are in index order, so each pair is (low, high)
    for i, j in sorted(near):
        a, b = all_units[i], all_units[j]
        if a.publisher == b.publisher:
            continue
        block = _in_block(a, b)
        tiers = []
        if _cites(a, b) or _cites(b, a):
            tiers.append(EXACT)
        if block and (b.publisher in a.named_publishers or a.publisher in b.named_publishers):
            tiers.append(EVIDENCE)
        if block and a.words & b.words:
            tiers.append(SIMILAR)
        yield a, b, tiers, block


def draw(tables: Tables, registry: Registry, scope: Scope) -> Draw:
    """The frozen candidates and the audit sample, with the counts D-018 records."""
    all_units = units(tables, registry, scope)
    result = Draw(all_units)
    pool: list[tuple[Unit, Unit]] = []
    block_pairs = 0
    tier_counts: Counter[str] = Counter()
    for a, b, tiers, block in _pairs(all_units):
        block_pairs += block
        if tiers:
            result.candidates.append(pair_row(a, b, tiers))
            tier_counts.update(tiers)
        elif block:
            pool.append((a, b))
    rng = random.Random(SEED)
    picked = sorted(rng.sample(range(len(pool)), min(AUDIT, len(pool))))
    result.audit = [pair_row(*pool[i], []) for i in picked]
    result.counts = {
        "version": VERSION,
        "seed": SEED,
        "window_days": WINDOW_DAYS,
        "min_identifier_length": MIN_ID,
        "stop_words": sorted(STOP_WORDS | ROMAN),
        "units": dict(sorted(Counter(u.publisher for u in all_units).items())),
        "records": sum(len(u.records) for u in all_units),
        "block_pairs": block_pairs,
        "candidates": len(result.candidates),
        "by_tier": {t: tier_counts[t] for t in TIERS},
        "audit_pool": len(pool),
        "audit_drawn": len(result.audit),
        "dated_by": dict(sorted(Counter(u.dated_by for u in all_units).items())),
    }
    return result


# ------------------------------------------------------------------------------------------- what raters see

DESCRIPTION_CHARS = 600
BATCH = 150
_IATI_STATUS = {
    "1": "pipeline",
    "2": "implementation",
    "3": "finalisation",
    "4": "closed",
    "5": "cancelled",
    "6": "suspended",
}


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _cut(text: str | None) -> str | None:
    if not text:
        return None
    return text if len(text) <= DESCRIPTION_CHARS else text[: DESCRIPTION_CHARS - 1].rstrip() + "…"


def _sum_commitments(a: IatiActivity) -> list[str]:
    totals: dict[str, Decimal] = {}
    for t in a.transactions:
        if t.kind == _COMMITMENT:
            totals[t.currency] = totals.get(t.currency, Decimal(0)) + t.value
    return [f"{v:,.0f} {c}" for c, v in sorted(totals.items())]


def describe(tables: Tables) -> dict[str, dict[str, object]]:
    """What a rater is shown of each unit, by unit id: open-tier fields only (DATA_SOURCES.md section 2a)."""
    names = {(c.list, c.code): c.name for c in tables.codes}

    def country(code: str) -> str:
        return names.get(("Country", code), code)

    out: dict[str, dict[str, object]] = {}
    for r in tables.worldbank:
        p = r.project
        out[f"{WORLDBANK}:{p.id}"] = {
            "source": "World Bank",
            "project": p.id,
            "title": p.title,
            "countries": [country(c) for c in p.countries],
            "approved": _iso(p.approval_date),
            "closing": _iso(p.closing_date),
            "status": p.status,
            "World Bank commitment": f"{p.commitment_usd:,.0f} USD" if p.commitment_usd is not None else None,
            "sectors": [s.name for s in p.sectors.shares if s.name],
            "financing plan": [f.name for f in p.financiers],
            "borrower": p.borrower,
            "implementing agency": p.implementing_agency,
            "description": _cut(p.abstract or p.pdo),
        }
    groups: dict[str, list[IatiActivity]] = {}
    for row in tables.iati:
        a = row.activity
        key = (
            f"{ADB}:{a.parent_project}"
            if a.source == ADB and a.parent_project
            else f"{a.source}:{a.identifier}"
        )
        groups.setdefault(key, []).append(a)
    label = {
        ADB: "Asian Development Bank",
        AFDB: "African Development Bank",
        EBRD: "EBRD",
        GCF: "Green Climate Fund",
    }
    for key, group in groups.items():
        acts = sorted(group, key=lambda a: a.identifier)
        first = acts[0]
        desc = next((text for a in acts for _, text in a.descriptions if text), None)
        out[key] = {
            "source": label[first.source],
            "project": first.parent_project if first.source == ADB else first.identifier,
            "operations": [
                {
                    "identifier": a.identifier,
                    "title": a.title,
                    "first commitment or start": _iso(_activity_day(a)[0]),
                    "end (actual, else planned)": _iso(a.actual_end or a.planned_end),
                    "status": _IATI_STATUS.get(a.status or "", a.status),
                    "commitments": _sum_commitments(a),
                }
                for a in acts
            ],
            "countries": sorted({country(c.code) for a in acts for c in a.countries}),
            "sectors": sorted({names.get(("Sector", s.code), s.code) for a in acts for s in a.sectors}),
            "organisations": sorted(
                {f"{o.name or o.ref} ({o.role})" for a in acts for o in a.orgs if o.name or o.ref}
            ),
            "description": _cut(desc),
        }
    return out


def batches(result: Draw, shown: dict[str, dict[str, object]]) -> list[list[dict[str, Any]]]:
    """Every rated pair (candidates and audit, unmarked), shuffled and sides swapped by the seed, batched."""
    rows = sorted([*result.candidates, *result.audit], key=lambda r: str(r["pair"]))
    rng = random.Random(f"{SEED}-batches")
    rng.shuffle(rows)
    items = []
    for row in rows:
        left, right = str(row["left"]), str(row["right"])
        if rng.random() < 0.5:
            left, right = right, left
        items.append({"item": row["pair"], "record_a": shown[left], "record_b": shown[right]})
    return [items[i : i + BATCH] for i in range(0, len(items), BATCH)]


SHEET = 50  # items a rater reads in one session (D-018, amended): a batch is read as three sheets


def sheet(items: Sequence[dict[str, Any]], name: str, first: int) -> str:
    """Items as a sheet a rater reads in full: indented JSON, one field per line, each item numbered.

    JSON, not prose, so the leak check reads it value by value, as it reads the batches: fields that run
    together on a page would form word sequences no open record holds."""
    numbered = [{"n": n, **item} for n, item in enumerate(items, start=first)]
    body = {"sheet": name, "items": len(items), "answer_each_item_by_its_id": numbered}
    return json.dumps(body, ensure_ascii=False, indent=2) + "\n"


def rendered(result: Draw, shown: dict[str, dict[str, object]]) -> dict[str, str]:
    """Every file of a draw, by path relative to the census folder, as the bytes :func:`write_all` writes."""

    def jsonl(rows: Iterable[dict[str, object]]) -> str:
        return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)

    files = {
        "candidates.jsonl": jsonl(result.candidates),
        "audit.jsonl": jsonl(result.audit),
        "design.json": json.dumps(result.counts, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    }
    for i, group in enumerate(batches(result, shown), start=1):
        files[f"batches/batch-{i:02d}.jsonl"] = jsonl(group)
        for k in range(0, len(group), SHEET):
            part = k // SHEET + 1
            name = f"batch-{i:02d}-part-{part}"
            files[f"sheets/{name}.json"] = sheet(group[k : k + SHEET], name, k + 1)
    return files


def rated(directory: Path = CENSUS_DIR) -> list[Path]:
    """The AI answers already written: once any exists, the draw is frozen."""
    return sorted(directory.glob("rounds/*/batch-*.jsonl"))


GENERATED = (("batches", "batch-*.jsonl"), ("sheets", "batch-*.json"))


def _generated(directory: Path) -> list[Path]:
    return [p for folder, pattern in GENERATED for p in (directory / folder).glob(pattern)]


def write_all(files: dict[str, str], directory: Path = CENSUS_DIR) -> None:
    for old in _generated(directory):
        old.unlink()
    for name, text in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def differences(files: dict[str, str], directory: Path = CENSUS_DIR) -> list[str]:
    """The files of a fresh draw that differ from or are missing in the folder, and any extra batch."""
    out = [name for name, text in sorted(files.items()) if _read(directory / name) != text]
    extra = {p.relative_to(directory).as_posix() for p in _generated(directory)} - set(files)
    return out + sorted(extra)


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() else None


# ------------------------------------------------------------------------------------------------ the AI key

ROUNDS = ("round-1", "round-2")  # Claude Sonnet 5.5, then Claude Opus 5.5 (D-018)
LABELS = ("same", "different", "unsure")
ACCEPTED, REJECTED, REVIEW = "accepted", "rejected", "review"


class RatingError(ValueError):
    """A round that does not rate every shown item exactly once, or rates one outside the rules."""


def read_round(directory: Path, items: list[str]) -> dict[str, dict[str, Any]]:
    """One AI round: its batch answer files, checked to rate each shown item exactly once."""
    got: dict[str, dict[str, Any]] = {}
    files = sorted(directory.glob("batch-*.jsonl"))
    if not files:
        msg = f"{directory}: no answers"
        raise RatingError(msg)
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            where = f"{path.name}:{n}"
            if row.get("label") not in LABELS:
                msg = f"{where}: label {row.get('label')!r} is not one of {LABELS}"
                raise RatingError(msg)
            conf = row.get("confidence")
            if not isinstance(conf, int) or not 1 <= conf <= 5:
                msg = f"{where}: confidence {conf!r} is not an integer from 1 to 5"
                raise RatingError(msg)
            if not str(row.get("reason") or "").strip():
                msg = f"{where}: no reason"
                raise RatingError(msg)
            item = str(row.get("item"))
            if item in got:
                msg = f"{where}: item {item} rated twice"
                raise RatingError(msg)
            got[item] = {"label": row["label"], "confidence": conf, "reason": row["reason"].strip()}
    missing, extra = sorted(set(items) - set(got)), sorted(set(got) - set(items))
    if missing or extra:
        msg = f"{directory}: {len(missing)} shown item(s) not rated, {len(extra)} rated that were not shown"
        raise RatingError(msg)
    return got


def decision(first: str, second: str) -> str:
    """D-018's key: both same, accepted (pending the owner); both different, rejected; else review."""
    if first == second == "same":
        return ACCEPTED
    if first == second == "different":
        return REJECTED
    return REVIEW


def key(rounds: tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    one, two = rounds
    return [
        {"pair": item, "round_1": one[item]["label"], "round_2": two[item]["label"],
         "decision": decision(one[item]["label"], two[item]["label"])}
        for item in sorted(one)
    ]  # fmt: skip


NEAR_MISSES = 30


def summarise(
    candidates: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    audit_pool: int | None = None,
) -> dict[str, Any]:
    """Counts by decision, for candidates and audit apart; agreement; the owner's near misses; by pair of
    publishers; the operations of the accepted pairs; and the title filter's miss bound (D-018). Before the
    owner confirms, every count here is the AI key's, not the census count."""
    by_pair = {d["pair"]: d for d in decisions}
    out: dict[str, Any] = {"version": VERSION}
    for name, rows in (("candidates", candidates), ("audit", audit)):
        out[name] = dict(sorted(Counter(by_pair[r["pair"]]["decision"] for r in rows).items()))
    by_tier: dict[str, Counter[str]] = {t: Counter() for t in TIERS}
    for r in candidates:
        for t in r["tiers"]:
            by_tier[t][by_pair[r["pair"]]["decision"]] += 1
    out["candidates_by_tier"] = {t: dict(sorted(c.items())) for t, c in by_tier.items()}
    out["kappa"] = _kappa([(d["round_1"], d["round_2"]) for d in decisions])
    rejected = [r for r in candidates if by_pair[r["pair"]]["decision"] == REJECTED]
    rng = random.Random(f"{SEED}-near-misses")
    order = {r["pair"]: rng.random() for r in sorted(rejected, key=lambda r: r["pair"])}
    rejected.sort(key=lambda r: (-r["shared_words"], order[r["pair"]]))
    out["near_misses"] = [r["pair"] for r in rejected[:NEAR_MISSES]]
    out["candidates_by_publishers"] = _by_publishers(candidates, by_pair)
    out["operations_accepted"] = _operations(
        [r for r in candidates if by_pair[r["pair"]]["decision"] == ACCEPTED]
    )
    if audit_pool is not None:
        out["audit_miss_bound95"] = _miss_bound(audit, by_pair, audit_pool)
    return out


def _publisher(unit: str) -> str:
    return unit.split(":", 1)[0]


def _by_publishers(candidates: list[dict[str, Any]], by_pair: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """D-018: decisions by pair of publishers, the two names in alphabetical order."""
    out: dict[str, Counter[str]] = {}
    for r in candidates:
        names = "-".join(sorted((_publisher(r["left"]), _publisher(r["right"]))))
        out.setdefault(names, Counter())[by_pair[r["pair"]]["decision"]] += 1
    return {k: dict(sorted(c.items())) for k, c in sorted(out.items())}


def _operations(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """D-018: the operations the pairs form, as connected components of their units."""
    parent: dict[str, str] = {}

    def find(unit: str) -> str:
        parent.setdefault(unit, unit)
        while parent[unit] != unit:
            parent[unit] = parent[parent[unit]]
            unit = parent[unit]
        return unit

    for r in pairs:
        parent[find(r["left"])] = find(r["right"])
    sizes = Counter(Counter(find(u) for u in parent).values())
    return {
        "pairs": len(pairs),
        "units": len(parent),
        "operations": sum(sizes.values()),
        "by_size": {str(k): v for k, v in sorted(sizes.items())},
    }


def upper95(found: int, drawn: int) -> float:
    """The exact (Clopper-Pearson) one-sided 95% upper bound on a rate seen `found` times in `drawn`."""

    def at_most(p: float) -> float:
        return sum(math.comb(drawn, k) * p**k * (1 - p) ** (drawn - k) for k in range(found + 1))

    low, high = found / drawn, 1.0
    for _ in range(100):
        mid = (low + high) / 2
        low, high = (mid, high) if at_most(mid) > 0.05 else (low, mid)
    return high


def _miss_bound(audit: list[dict[str, Any]], by_pair: dict[str, dict[str, Any]], pool: int) -> dict[str, Any]:
    """D-018: matches the title filter missed over the whole pool, from the random audit draw."""
    found = sum(by_pair[r["pair"]]["decision"] == ACCEPTED for r in audit)
    rate = upper95(found, len(audit)) if audit else 1.0
    return {
        "pool": pool,
        "drawn": len(audit),
        "accepted": found,
        "review": sum(by_pair[r["pair"]]["decision"] == REVIEW for r in audit),
        "matches_missed_at_most": round(pool * rate, 1),
    }


def _kappa(pairs: list[tuple[str, str]]) -> float | None:
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(first[k] * second[k] for k in LABELS) / (n * n)
    return None if expected == 1 else round((observed - expected) / (1 - expected), 4)
