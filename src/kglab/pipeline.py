"""The whole offline pipeline, one step after another: tables -> graph -> SHACL -> store -> inferences.

``kglab all --offline`` runs it from the committed normalised tables, so a fresh clone needs no network and no
raw cache. With the raw cache present, ``--normalise`` first rebuilds the tables from it.

Each step writes into ``data/build`` (gitignored): the graph as sorted N-Quads, the canonical SHACL report and
a build report with the counts and the SHA-256 of the graph. The on-disk Oxigraph store goes to ``data/store``
and is rebuilt from scratch on every run, so it never holds stale triples.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyoxigraph as ox
import rdflib
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID as DEFAULT_GRAPH

from kglab import build, documents, enrich, materialise, organisations, paths, shacl, tables
from kglab.config import load_scope
from kglab.er import apply as er_apply
from kglab.fetch import documents as wds
from kglab.fetch.cache import RawCache
from kglab.namespaces import INFERRED_GRAPH
from kglab.store import canonical_nquads, load_schema

STORE_DIR = paths.REPO / "data" / "store"


@dataclass
class PipelineResult:
    ok: bool
    report: dict[str, Any] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)


def _timed(log: list[str], label: str, step: Callable[[], str]) -> None:
    start = time.perf_counter()
    detail = step()
    log.append(f"{label:<10} {time.perf_counter() - start:6.1f}s  {detail}")


def load_store(nquads: Path, store_dir: Path) -> ox.Store:
    """A fresh on-disk store with the schema and the graph, then the materialised inferences."""
    if store_dir.exists():
        shutil.rmtree(store_dir)
    store = ox.Store(str(store_dir))
    load_schema(store)
    store.bulk_load(path=str(nquads), format=ox.RdfFormat.N_QUADS)
    materialise.materialise(store)
    store.flush()
    return store


@dataclass(frozen=True)
class Locations:
    """Where the pipeline reads and writes (the repository's defaults; tests point elsewhere)."""

    out_dir: Path = build.BUILD_DIR
    store_dir: Path = STORE_DIR
    tables_dir: Path = tables.TABLES_DIR
    manifest: Path = build.RAW_MANIFEST
    enrich_dir: Path = enrich.ENRICH_DIR  # the frozen enrichment links, if any (D-014)
    documents_index: Path = documents.INDEX  # the World Bank project documents, if any (D-015)
    documents_manifest: Path = wds.MANIFEST
    er_dir: Path = er_apply.ER_DIR  # resolver version 2's committed clusters, if any (D-017)


def run_all(
    where: Locations | None = None, *, renormalise_from: RawCache | None = None, max_violations: int = 0
) -> PipelineResult:
    """Run every offline step. Stops at the first failing gate (stale tables, SHACL), never silently."""
    where = where or Locations()
    out_dir, store_dir, tables_dir = where.out_dir, where.store_dir, where.tables_dir
    result = PipelineResult(ok=False)
    log = result.log
    out_dir.mkdir(parents=True, exist_ok=True)

    if renormalise_from is not None:
        _timed(log, "normalise", lambda: _normalise(renormalise_from, tables_dir))
    t = tables.read_tables(tables_dir)
    scope = load_scope()
    if t.scope_sha256 != scope.sha256:
        log.append("FAIL: the tables were written for another scope; run `kglab normalise`")
        return result

    holder: dict[str, Any] = {}

    def do_build() -> str:
        links, targets = enrich.frozen_links(where.enrich_dir)
        registry, manifest = organisations.load_registry(), build.read_manifest(where.manifest)
        index = documents.read_index(where.documents_index)
        if index:
            listed = build.read_manifest(where.documents_manifest)
            if clash := sorted(manifest.keys() & listed.keys()):
                msg = f"in both the raw and the documents manifest: {clash[:3]}"
                raise ValueError(msg)
            manifest |= listed
        ds, stats = build.build(
            t,
            registry,
            manifest,
            links=links,
            targets=targets,
            documents=index,
            open_text=documents.open_texts(t.worldbank, t.iati),
            resolved=er_apply.load(where.er_dir),
        )
        nquads = build.to_nquads(ds)
        path = out_dir / "kg.nq"
        path.write_text(nquads, encoding="utf-8", newline="\n")
        holder.update(
            ds=ds,
            stats=stats,
            sha=hashlib.sha256(nquads.encode("utf-8")).hexdigest(),
            named_graphs=sum(1 for g in ds.graphs() if g.identifier != DEFAULT_GRAPH),
        )
        holder["quads"] = nquads.count("\n")
        return (
            f"{holder['quads']} quads in {len(list(ds.graphs()))} graphs; projects {dict(stats.projects)};"
            f" {sum(stats.links.values())} enrichment links; {sum(stats.documents.values())} documents,"
            f" {stats.chunks} chunks"
        )

    _timed(log, "build", do_build)

    def do_validate() -> str:
        ds: rdflib.Dataset = holder["ds"]
        report = shacl.validate_dataset(ds)
        (out_dir / "shacl-report.json").write_text(report.to_json(), encoding="utf-8", newline="\n")
        holder["shacl"] = report
        return f"{len(report.violations)} violation(s), {len(report.warnings)} warning(s)"

    _timed(log, "validate", do_validate)
    report: shacl.ValidationReport = holder["shacl"]
    if not report.passes(max_violations):
        log.append("FAIL: SHACL\n" + report.summary())
        return result

    def do_store() -> str:
        store = load_store(out_dir / "kg.nq", store_dir)
        holder["store_quads"] = len(store)
        holder["store_sha"] = hashlib.sha256(canonical_nquads(store)).hexdigest()
        inferred = sum(
            1 for _ in store.quads_for_pattern(None, None, None, ox.NamedNode(str(INFERRED_GRAPH)))
        )
        holder["inferred"] = inferred
        return f"{len(store)} quads in {store_dir.name}/ ({inferred} inferred)"

    _timed(log, "store", do_store)

    stats: build.BuildStats = holder["stats"]
    result.report = {
        "builder": build.BUILDER_VERSION,
        "scope_sha256": scope.sha256,
        "kg_nquads_sha256": holder["sha"],
        "quads": holder["quads"],
        "named_graphs": holder["named_graphs"],
        "store_quads": holder["store_quads"],
        "store_nquads_sha256": holder["store_sha"],
        "inferred_quads": holder["inferred"],
        "projects": dict(sorted(stats.projects.items())),
        "mentions": stats.mentions,
        "resolved_mentions": dict(sorted(stats.resolved_mentions.items())),
        "enrichment_links": dict(sorted(stats.links.items())),
        "documents": dict(sorted(stats.documents.items())),
        "chunks": stats.chunks,
        "not_stored": dict(sorted(stats.skipped.items())),
        "rules_applied": dict(sorted(stats.rules.items())),
        "shacl": {"violations": len(report.violations), "warnings": len(report.warnings)},
    }
    (out_dir / "build-report.json").write_text(
        json.dumps(result.report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    result.ok = True
    return result


def _normalise(cache: RawCache, tables_dir: Path) -> str:
    summary = tables.write_tables(cache, tables_dir)
    return f"{sum(summary.in_scope.values())} in-scope records, {len(summary.errors)} error(s)"
