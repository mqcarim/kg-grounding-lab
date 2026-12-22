"""The knowledge graph as built, as the ``kg_sparql`` arm queries it: in process, read-only, once a run.

``kglab all`` writes the on-disk store to ``data/store`` (:data:`kglab.pipeline.STORE_DIR`) and the SHA-256 of
its canonical N-Quads to ``data/build/build-report.json`` (``store_nquads_sha256``); ``kglab serve`` opens the
same store read-only. :meth:`KnowledgeGraph.open` does the same, then refuses a store whose bytes are not the
ones the report names, so a run's ``corpus_manifest_sha`` (that hash) says which graph every result came from.

A query runs as ``kglab serve`` runs one: the default graph is the union of every graph and the lab's
prefixes are predeclared. It runs in a worker thread and is abandoned after the timeout (pyoxigraph has no
cancellation; the read-only store makes an abandoned query harmless, though it may use a core until it ends).
At most :data:`ROW_CAP` rows are read.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyoxigraph as ox
from rdflib.term import Literal

from kglab import paths
from kglab.eval import EvalError
from kglab.eval.kg_schema import RDF_TYPE, Schema
from kglab.eval.sparql_check import Terms
from kglab.namespaces import PREFIXES
from kglab.store import canonical_nquads

STORE_DIR = paths.REPO / "data" / "store"  # kglab.pipeline.STORE_DIR (not imported: it loads the whole build)
BUILD_REPORT = paths.REPO / "data" / "build" / "build-report.json"
ROW_CAP = 1000
LABELS = (PREFIXES["skos"] + "prefLabel", PREFIXES["rdfs"] + "label")


def report_sha(report: Path = BUILD_REPORT) -> str:
    """The SHA-256 of the store's canonical N-Quads, as the build report records it."""
    try:
        sha = json.loads(report.read_text(encoding="utf-8"))["store_nquads_sha256"]
    except (OSError, ValueError, KeyError) as exc:
        msg = f"{report}: no store_nquads_sha256 ({exc}); run `kglab all`"
        raise EvalError(msg) from None
    return str(sha)


@dataclass(frozen=True)
class Execution:
    """One query's run: its variables and rows (at most :data:`ROW_CAP`), or an ASK's boolean."""

    variables: tuple[str, ...] = ()
    rows: tuple[tuple[Any, ...], ...] = ()  # pyoxigraph terms, None where unbound
    boolean: bool | None = None
    truncated: bool = False  # more rows than ROW_CAP
    timed_out: bool = False
    error: str | None = None
    elapsed_ns: int = 0

    @property
    def empty(self) -> bool:
        """No row binds any variable (an ASK is never empty)."""
        return self.boolean is None and not any(v is not None for row in self.rows for v in row)


def to_ox(value: Literal) -> ox.Literal:
    """An rdflib literal as pyoxigraph writes it."""
    if value.language:
        return ox.Literal(str(value), language=value.language)
    if value.datatype is not None:
        return ox.Literal(str(value), datatype=ox.NamedNode(str(value.datatype)))
    return ox.Literal(str(value))


@dataclass
class KnowledgeGraph:
    """A read-only store, its hash, and the :class:`Terms` it holds (built on first use)."""

    store: ox.Store
    sha256: str
    schema: Schema
    prefixes: Mapping[str, str] = field(default_factory=lambda: dict(PREFIXES))
    _terms: Terms | None = None

    @classmethod
    def open(cls, schema: Schema, store_dir: Path = STORE_DIR, report: Path = BUILD_REPORT) -> KnowledgeGraph:
        """The store as built, read-only, after checking its bytes against the build report."""
        if not store_dir.is_dir():
            msg = f"no store at {store_dir}; run `kglab all` first"
            raise EvalError(msg)
        expected = report_sha(report)
        try:
            store = ox.Store.read_only(str(store_dir))
        except OSError as exc:
            msg = f"cannot open {store_dir} read-only: {exc}"
            raise EvalError(msg) from exc
        actual = hashlib.sha256(canonical_nquads(store)).hexdigest()
        if actual != expected:
            msg = (
                f"{store_dir} holds {actual[:12]}, the build report names {expected[:12]};"
                " rebuild with `kglab all`"
            )
            raise EvalError(msg)
        return cls(store=store, sha256=expected, schema=schema)

    @property
    def terms(self) -> Terms:
        if self._terms is None:
            self._terms = Terms.from_store(self.store, self.schema)
        return self._terms

    def execute(self, text: str, *, timeout_s: float, row_cap: int = ROW_CAP) -> Execution:
        """Run one query in a worker thread; give up after ``timeout_s`` seconds."""
        box: dict[str, Any] = {}

        def work() -> None:
            try:  # evaluation is lazy: errors can come while the rows are read, so both steps are inside
                result = self.store.query(text, prefixes=dict(self.prefixes), use_default_graph_as_union=True)
                if isinstance(result, ox.QueryBoolean):
                    box["boolean"] = bool(result)
                    return
                if not isinstance(result, ox.QuerySolutions):
                    box["error"] = "the query returns triples, not rows"
                    return
                names = tuple(v.value for v in result.variables)
                rows: list[tuple[Any, ...]] = []
                for solution in result:
                    if len(rows) == row_cap:
                        box["truncated"] = True
                        break
                    rows.append(tuple(solution[n] for n in names))
                box["variables"], box["rows"] = names, tuple(rows)
            except (SyntaxError, OSError, RuntimeError, ValueError, TypeError) as exc:
                box["error"] = " ".join(str(exc).split())[:300]

        began = time.perf_counter_ns()
        worker = threading.Thread(target=work, name="kg_sparql-query", daemon=True)
        worker.start()
        worker.join(timeout_s)
        elapsed = time.perf_counter_ns() - began
        if worker.is_alive():
            return Execution(timed_out=True, elapsed_ns=elapsed)
        return Execution(
            variables=box.get("variables", ()),
            rows=box.get("rows", ()),
            boolean=box.get("boolean"),
            truncated=box.get("truncated", False),
            error=box.get("error"),
            elapsed_ns=elapsed,
        )

    def occurs(self, predicate: str, value: Literal) -> bool:
        quads = self.store.quads_for_pattern(None, ox.NamedNode(predicate), to_ox(value), None)
        return next(iter(quads), None) is not None

    def types(self, iri: str) -> frozenset[str]:
        quads = self.store.quads_for_pattern(ox.NamedNode(iri), ox.NamedNode(RDF_TYPE), None, None)
        return frozenset(q.object.value for q in quads if isinstance(q.object, ox.NamedNode))

    def label(self, iri: str) -> str | None:
        """The node's ``skos:prefLabel``, else its ``rdfs:label``: an English or untagged one first, then
        the first in code-point order, so the choice is the same on every run."""
        node = ox.NamedNode(iri)
        for predicate in LABELS:
            found = [
                q.object
                for q in self.store.quads_for_pattern(node, ox.NamedNode(predicate), None, None)
                if isinstance(q.object, ox.Literal)
            ]
            if found:
                best = min(found, key=lambda t: (t.language not in (None, "en"), t.value))
                return str(best.value)
        return None
