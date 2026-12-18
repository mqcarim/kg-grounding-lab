"""The census's world from the committed data (FEASIBILITY.md sections 1 and 6).

:func:`load` reads what ``kglab feasibility`` needs to check every binding and to run the census after it:
the gold dataset, the stand-ins and the one layered store, the ``Links`` accessor, the printed surfaces, the
side of every entity, the twins, the full build graph's separate path for (f) and the competency questions,
pack B's clusters and rows, the merge groups, the accepted census pairs and the D-014 decisions.

:func:`facts` says what the census needs to know about one instance beyond its outcome:

* **Its country** (alpha-3), the lane of its family's queue: the value of a country slot when the template has
  one; otherwise the first in code order of the study countries of the records its slot entities stand on (a
  project's own record, an ADB project's activities, a document's projects, an organisation's mentioning
  records); ``none`` when its slots name no record (a concept or glossary entity alone). Reading R11, the
  tool's.
* **Its source:** the publisher of those records when there is one, ``mixed`` when there are several, ``none``
  when there is no record.
* **A printed name:** a single answer read through ``kgl:mentionName`` (D-024, Q3).
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from kglab import build, census, documents, feasibility, gold_dataset, organisations, paths, tables
from kglab.config import load_scope
from kglab.feasibility import (
    answers,
    countries,
    doccheck,
    faudit,
    frame_kinds,
    goldpy,
    headings,
    instances,
    layered,
    links,
    packb,
    run,
    split,
    standins,
)
from kglab.feasibility import facts as records
from kglab.feasibility import tags as tagging
from kglab.feasibility import whitelist as wl
from kglab.feasibility.instances import Context, Outcome, Sides
from kglab.feasibility.surfaces import Surfaces
from kglab.feasibility.templates import Template
from kglab.namespaces import KGL

CQ_DIR = paths.REPO / "tests" / "cq"
NORMALISED_WB = paths.REPO / "data" / "normalised" / "worldbank.jsonl"
REPLACEMENTS = feasibility.FEASIBILITY_DIR / "e-replacements.jsonl"  # written at gold-writing time (A1.6)
NO_COUNTRY = "none"
_MENTION_NAME = str(KGL.mentionName)


@dataclass(frozen=True)
class Maps:
    """Where each entity's records are, and each record's study countries (alpha-3) and source."""

    record_countries: Mapping[str, frozenset[str]]
    record_source: Mapping[str, str]
    adb_projects: Mapping[str, frozenset[str]]  # adb-<number>: its activity records
    documents: Mapping[str, frozenset[str]]
    organisations: Mapping[str, frozenset[str]]

    def records(self, slot_type: str, entity: str) -> frozenset[str]:
        if slot_type in ("project", "adb-activity"):
            return frozenset({entity}) if entity in self.record_countries else frozenset()
        source = {
            "adb-project": self.adb_projects,
            "document": self.documents,
            "organisation": self.organisations,
        }
        return frozenset(source[slot_type].get(entity, ())) if slot_type in source else frozenset()


def facts(template: Template, outcome: Outcome, maps: Maps) -> run.Facts:
    """The lane, source and printed-name flag of one instance (R11)."""
    slots = dict(outcome.slots)
    country = next((slots[s.name] for s in template.slots if s.type == "country"), None)
    records = frozenset().union(*(maps.records(s.type, slots[s.name]) for s in template.slots))
    if country is not None:
        lane = country.removeprefix("country-")
    else:
        lanes = sorted(frozenset().union(*(maps.record_countries[r] for r in records)))
        lane = lanes[0] if lanes else NO_COUNTRY
    publishers = frozenset(maps.record_source[r] for r in records)
    printed = template.answer == "value" and _MENTION_NAME in tagging.predicates(template.gold)
    return run.Facts(lane, publishers, outcome.touches_dev, printed, outcome.full_graph)


def competency_questions(directory: Path = CQ_DIR) -> tuple[str, ...]:
    """The competency questions' ids, from their query files (``cq01-...`` is ``CQ01``)."""
    return tuple(sorted(p.stem.split("-", 1)[0].upper() for p in directory.glob("cq*.rq")))


def full_graph_path(store: ox.Store) -> instances.FullGraph:
    """(f)'s separate read of the full build graph (D-026, R11): the normalised gold answer goes in, and one
    flag comes out: ``nothing`` when the query gives nothing there, ``equal`` when it gives the gold answer
    after the usual normalisation, ``different`` otherwise. No answer comes back."""

    def flag(
        query: str, bound: Mapping[ox.Variable, ox.NamedNode | ox.Literal], gold: frozenset[str]
    ) -> instances.FullGraphFlag:
        rows = store.query(query, use_default_graph_as_union=True, substitutions=dict(bound))
        assert isinstance(rows, ox.QuerySolutions)
        found = answers.of_rows(rows)
        if not found:
            return "nothing"
        return "equal" if found == gold else "different"

    return flag


@dataclass(frozen=True)
class Loaded:
    context: Context
    world: run.World
    maps: Maps
    dev: tuple[str, ...]  # alpha-2, as countries.json holds them
    test: tuple[str, ...]
    inputs: dict[str, str]  # every file read, with its SHA-256
    gold: dict[str, Any] = field(
        default_factory=dict
    )  # the gold dataset's summary, as gold-dataset.json holds it


def input_files(pool: Iterable[Template]) -> list[Path]:
    """Every committed file the census reads (the build is made from them), but the country draw, which the
    same command writes from files listed here."""
    sources = standins.Sources()
    return sorted(
        {
            *(paths.REPO / "data" / "normalised").glob("*.json*"),
            *sources.er_dir.glob("*.jsonl"),
            *(sources.er_dir / "gold-v2").glob("*.jsonl"),
            sources.enrich_dir / "links.jsonl",
            sources.enrich_dir / "concepts.jsonl",
            *sources.census_dir.glob("*.jsonl"),
            sources.census_dir / "summary.json",  # the near misses the census pack shows (D-026, R2)
            documents.INDEX,
            doccheck.RESULTS,  # (f)'s document check over the local texts (D-027, A2.3)
            headings.RESULTS,  # (e)'s heading rule over the local texts (D-027, A1.4)
            REPLACEMENTS,  # (e)'s replacements at gold-writing (D-027, A1.6), once written
            faudit.PACK,  # (f)'s audit and the owner's verdicts (D-027, A2.4), once drawn
            faudit.VERDICTS,
            gold_dataset.SUMMARY_FILE,
            *CQ_DIR.glob("cq*.rq"),
            *(t.path for t in pool),
        }
    )


def hashes(paths_: Iterable[Path]) -> dict[str, str]:
    """Each existing file's SHA-256, by its path in the repository. A file holding a carriage return is
    refused: git checks every input out with LF, so its hash here would not be CI's."""
    out = {}
    for p in sorted(paths_):
        if not p.is_file():
            continue
        data = p.read_bytes()
        name = p.relative_to(paths.REPO).as_posix()
        if b"\r" in data:
            msg = f"{name} holds a carriage return; convert the file to LF, or its hash differs from CI's"
            raise ValueError(msg)
        out[name] = hashlib.sha256(data).hexdigest()
    return out


def concept_split(concepts: Iterable[Mapping[str, object]]) -> dict[str, dict[str, int]]:
    """F2's concept split (by the digest of scheme and code) against D-014's seeded split (65 and 158)."""
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for c in concepts:
        scheme = "wb-sector" if c["kind"] == "sector" else "wb-theme"
        out[split.concept_side(scheme, str(c["code"]))][f"d014-{c['split']}"] += 1
    return {s: dict(v) for s, v in sorted(out.items())}


def load(pool: Sequence[Template]) -> Loaded:
    """Everything the census reads, from the committed data and the build (run ``kglab all`` first)."""
    tabs = tables.read_tables()
    registry = organisations.load_registry()
    manifest = build.read_manifest()
    scope = load_scope()
    kg = build.BUILD_DIR / "kg.nq"
    report = json.loads((build.BUILD_DIR / "build-report.json").read_text(encoding="utf-8"))
    gold = gold_dataset.build_gold(kg, report, tabs, registry, manifest)
    units = {u.id: u.records for u in census.units(tabs, registry, scope)}
    stand = standins.load(kg, gold.store, units)
    store = layered.build(list(gold.store), stand)
    every = frozenset(stand.quads)
    index = tuple(documents.read_index())
    accessor = links.load(tabs, registry, manifest, units, documents=index)
    proposals = standins.proposals(units)

    full = ox.Store()
    full.bulk_load(path=str(kg), format=ox.RdfFormat.N_QUADS)
    alpha3 = {code: c.parent for code, c in tabs.codes_of("worldbank-countries").items() if c.parent}
    drawn = json.loads((feasibility.FEASIBILITY_DIR / countries.OUTPUT).read_text(encoding="utf-8"))
    dev2, test2 = tuple(drawn["dev_countries"]), tuple(drawn["test_countries"])
    records2 = countries.record_countries(tabs, scope)
    activities = split.adb_activities(tabs)
    doc_projects = split.document_projects(index)
    org_records = split.organisation_records(full)
    sides = split.split(frozenset(dev2), records2, activities, doc_projects, org_records)
    dev3 = frozenset(alpha3[c] for c in dev2)
    record_countries = {r: frozenset(alpha3[c] for c in cs) for r, cs in records2.items()}
    mixed = frozenset(r for r, cs in record_countries.items() if cs & dev3 and cs - dev3)
    adb_records: dict[str, set[str]] = defaultdict(set)
    for record, number in activities.items():
        adb_records[f"adb-{build.slug(number)}"].add(record)
    maps = Maps(
        record_countries=record_countries,
        record_source={
            **{countries.local_id(build.wb_project(r.project.id)): "worldbank" for r in tabs.worldbank},
            **{
                countries.local_id(build.iati_project(r.activity.identifier)): r.activity.source
                for r in tabs.iati
            },
        },
        adb_projects={k: frozenset(v) for k, v in adb_records.items()},
        documents=doc_projects,
        organisations=org_records,
    )
    context = Context(
        layered=store,
        links=accessor,
        surfaces=Surfaces(lambda q: store.query(q, every)),
        sides=Sides(
            dev_countries=dev3,
            records=sides.records,
            mixed=mixed,
            adb_projects={f"adb-{build.slug(p)}": s for p, s in sides.adb_projects.items()},
            documents=sides.documents,
            organisations=sides.organisations,
            study_countries=frozenset(alpha3[c] for c in scope.countries),
        ),
        twins=goldpy.TWINS,
        every=every,
        full_graph=full_graph_path(full),
        document_check=document_check(pool, tabs, index),
        kinds=document_kinds(pool, index),
    )
    clusters, rows = packb.load({r: res.organisation for r, res in proposals.applied.resolutions.items()})
    bases = {
        str(r["concept"]): str(r["basis"]) for r in _jsonl(standins.Sources().enrich_dir / "links.jsonl")
    }
    world = run.World(
        clusters=clusters,
        rows=rows,
        dev_countries=dev3,
        test_countries=frozenset(alpha3[c] for c in test2),
        groups=stand.merge_groups,
        pairs=frozenset(proposals.pairs) | frozenset(proposals.shown),
        sectors=frozenset(c for c in proposals.labels if c.startswith(wl.SECTOR_PREFIX)),
        fallback=wl.fallbacks(bases),
        cqs=competency_questions(),
        concept_split=concept_split(_jsonl(standins.Sources().enrich_dir / "concepts.jsonl")),
        replacements=replacements(index, frame_kinds.instrument_codes(NORMALISED_WB)),
        audit_pack=(pack := faudit.read_pack()),
        audit_verdicts=faudit.read_verdicts(pack),
    )
    return Loaded(context, world, maps, dev2, test2, hashes(input_files(pool)), gold.summary)


def document_check(
    pool: Sequence[Template], tabs: tables.Tables, index: tuple[documents.DocumentRecord, ...]
) -> doccheck.DocumentCheck:
    """(f)'s document checks: the open text computed here, the local hits read from the committed results
    file, which must cover the index and the pool's (f) templates (D-027, A2.3). A pool with no (f) reads
    no results file."""
    hits = doccheck.load(index, pool) if any(t.category == "f" for t in pool) else {}
    return doccheck.of(records.of(tabs, index), documents.open_texts(tabs.worldbank, tabs.iati), hits)


def document_kinds(pool: Sequence[Template], index: tuple[documents.DocumentRecord, ...]) -> headings.Kinds:
    """(e)'s strata and heading check: from the committed index, the projects' instrument codes and
    ``headings.json``, never local text (D-027, A1.4). A pool with no (e) reads no results file."""
    if not any(t.category == "e" for t in pool):
        return headings.Kinds({}, {})
    return headings.load(index, frame_kinds.instrument_codes(NORMALISED_WB))


def replacements(
    index: Iterable[documents.DocumentRecord], codes: Mapping[str, str | None], path: Path = REPLACEMENTS
) -> tuple[run.Replacement, ...]:
    """(e)'s replacements, one committed line each: the document, the kind, the reason and the gold-writer's
    one-line justification (D-027, A1.6). None until gold-writing. A line twice, a line with no justification,
    or a document whose index rows (one per project) give different strata is refused."""
    if not path.is_file():
        return ()
    if b"\r" in path.read_bytes():  # written by hand: its hash goes in design.json
        msg = f"{path.name} holds a carriage return; renormalise it to LF (git add --renormalize)"
        raise ValueError(msg)
    strata: dict[str, set[str]] = defaultdict(set)
    for r in index:
        strata[r.id].add(frame_kinds.stratum(r.doc_type, r.date, codes.get(r.project)) or "none")
    out: list[run.Replacement] = []
    for row in _jsonl(path):
        if not isinstance(row, dict):
            msg = f"{path.name}: {row!r} is not a line of the rules (one JSON object per line)"
            raise ValueError(msg)
        doc, kind, reason = str(row.get("document")), str(row.get("kind")), str(row.get("reason"))
        if doc not in strata or kind not in frame_kinds.KINDS or reason not in frame_kinds.REPLACEMENT:
            msg = f"{path.name}: {doc}, {kind}, {reason!r} is not a document, kind and reason of the rules"
            raise ValueError(msg)
        justification = row.get("justification")
        if not isinstance(justification, str) or not justification.strip():
            msg = f"{path.name}: {doc}, {kind} has no one-line justification (D-027, A1.6)"
            raise ValueError(msg)
        if len(strata[doc]) != 1:
            msg = f"{path.name}: {doc}'s projects give different strata: {sorted(strata[doc])} (D-027, A1.2)"
            raise ValueError(msg)
        if any((r.document, r.kind) == (doc, kind) for r in out):
            msg = f"{path.name}: {doc}, {kind} is replaced twice (D-027, A1.6)"
            raise ValueError(msg)
        out.append(run.Replacement(doc, kind, next(iter(strata[doc])), reason, justification))
    return tuple(out)


def _jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
