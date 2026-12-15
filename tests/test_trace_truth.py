"""The one thing that must not break: the trace shows the true source of each row.

For every row of every published question, the explorer's trace names a file, its publisher URL, licence,
size, retrieval time and SHA-256, and lists what that file says about the row's project. This test checks each
of those against the bytes on disk, not against the graph:

- the file the trace names is the downloaded file with that URL; its SHA-256 and size, recomputed here from
  the bytes, are the ones shown; its licence and retrieval time are the ones recorded when it was fetched;
- every project the cited graph holds is a record in that file, which binds the graph to the file by content
  (a World Bank document list holds no project record: there every document the graph describes by its WDS id
  is a document of that list);
- every text fact the trace lists about the row's project appears inside that project's own record in the
  file (the IATI activity with that identifier, or the World Bank project with that id).

It reads the provenance from ``site.precomputed``, which writes the stored answers the page shows without its
engine; ``test_site_parity`` proves the engine's answers are the same cells. The raw files are local only
(``data/raw`` is not in the repository), so the test is skipped without them unless ``KGLAB_REQUIRE_RAW`` is
set.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import paths, pipeline, serve, site

RAW = paths.REPO / "data" / "raw"
MANIFEST = paths.REPO / "data" / "manifests" / "raw.jsonl"
MANIFESTS = (MANIFEST, paths.REPO / "data" / "manifests" / "documents.jsonl")  # what every source graph cites
BASE = "https://mqcarim.github.io/kg-grounding-lab/"
PROJECT = BASE + "id/project/"
DOCUMENT = BASE + "id/document/"
IDENTIFIER = "http://purl.org/dc/terms/identifier"
TEXT_TYPES = (
    "http://www.w3.org/2001/XMLSchema#string",
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#langString",
)


def ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _leaves(o: object) -> Iterable[str]:
    if isinstance(o, dict):
        for v in o.values():
            yield from _leaves(v)
    elif isinstance(o, list):
        for v in o:
            yield from _leaves(v)
    elif o is not None:
        yield str(o)


def records(path: Path) -> dict[str, str]:
    """Each project record in a downloaded file, by its identifier: all its text and attribute values."""
    if path.suffix == ".json":
        data = json.loads(path.read_bytes())
        if "documents" in data:  # a WDS document list: its documents, by the lab's id for them
            listed = {k: v for k, v in data["documents"].items() if k != "facets"}
            return {f"wds-{d.get('id')}": ws(" ".join(_leaves(d))) for d in listed.values()}
        projects = data.get("projects") or {}
        return {str(p.get("id")): ws(" ".join(_leaves(p))) for p in projects.values()}
    out: dict[str, str] = {}
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag.rsplit("}", 1)[-1] != "iati-activity":
            continue
        ident = el.findtext("iati-identifier")
        if ident:
            parts = [*el.itertext()]
            for sub in el.iter():
                parts.extend(sub.attrib.values())
            out[ws(ident)] = ws(" ".join(parts))
        el.clear()
    return out


@dataclass
class Report:
    files: set[str] = field(default_factory=set)
    rows: int = 0
    projects: int = 0
    facts: int = 0
    identifiers: int = 0
    problems: list[str] = field(default_factory=list)


Stored = dict[str, object]
Manifest = dict[str, dict[str, object]]
Cell = dict[str, str] | None


class TraceCheck:
    """Every claim the trace makes for every published row, checked against the downloaded bytes."""

    def __init__(self, store: ox.Store, stored: Stored, manifest: Manifest, raw: Path) -> None:
        self.store, self.manifest, self.raw = store, manifest, raw
        self.prov: dict[str, dict[str, str]] = stored["prov"]  # type: ignore[assignment]
        self.questions: dict[str, dict[str, list[list[Cell]]]] = stored["questions"]  # type: ignore[assignment]
        self.report = Report()
        self.hashed: dict[Path, tuple[str, int]] = {}  # by full path: every World Bank page is page-0000.json
        self.parsed: dict[Path, dict[str, str]] = {}
        self.bound: set[str] = set()

    def problem(self, text: str) -> None:
        self.report.problems.append(text)

    def held(self, path: Path) -> dict[str, str]:
        if path not in self.parsed:
            self.parsed[path] = records(path)
        return self.parsed[path]

    def source(self, graph: str) -> Path | None:
        """The file the trace names for a graph, checked against its bytes and bound to the graph."""
        p = self.prov.get(graph)
        if p is None or not p.get("url"):
            self.problem(f"{graph}: the trace names no file")
            return None
        m = self.manifest.get(p["url"])
        if m is None:
            self.problem(f"{graph}: {p['url']} was never downloaded")
            return None
        path = self.raw / str(m["key"])
        if path not in self.hashed:
            self.hashed[path] = (sha256(path), path.stat().st_size)
        digest, size = self.hashed[path]
        self.report.files.add(str(m["key"]))
        for what, shown, true in (
            ("SHA-256", p["sha"], digest),
            ("size", p["bytes"], str(size)),
            ("licence", p["licence"], m["licence"]),
            ("retrieval time", p["when"], m["retrieved_at"]),
        ):
            if shown != true:
                self.problem(f"{graph}: the trace shows {what} {shown}, the file has {true}")
        if graph not in self.bound:
            self.bound.add(graph)
            self.bind(graph, path, str(m["key"]))
        return path

    def bind(self, graph: str, path: Path, key: str) -> None:
        """The graph is bound to the file by content: every project it holds is a record in that file, and
        every World Bank document it describes (``wds-`` ids, held only by a document list's graph) is a
        document of that list."""
        query = f"""SELECT DISTINCT ?id WHERE {{ GRAPH <{graph}> {{ ?s <{IDENTIFIER}> ?id }}
            FILTER(STRSTARTS(STR(?s), "{PROJECT}")
                   || (STRSTARTS(STR(?s), "{DOCUMENT}") && STRSTARTS(STR(?id), "wds-"))) }}"""
        idents = [str(r["id"].value) for r in self.store.query(query)]  # type: ignore[union-attr]
        self.report.identifiers += len(idents)
        if not idents:
            self.problem(f"{graph}: holds no project or document, so nothing binds it to {path.name}")
        missing = [i for i in idents if ws(i) not in self.held(path)]
        if missing:
            self.problem(
                f"{graph}: {len(missing)} of {len(idents)} projects are not in {key}, e.g. {missing[0]}"
            )

    def facts(self, qid: str, graph: str, path: Path, subject: str) -> None:
        """Every text fact the trace lists about a project is in that project's own record in the file."""
        self.report.projects += 1
        query = f"SELECT ?p ?o WHERE {{ GRAPH <{graph}> {{ <{subject}> ?p ?o }} }}"
        facts = [(str(r["p"].value), r["o"]) for r in self.store.query(query)]  # type: ignore[union-attr]
        idents = [o.value for p, o in facts if p == IDENTIFIER and isinstance(o, ox.Literal)]
        if len(idents) != 1:
            self.problem(f"{qid}: {subject} has {len(idents)} identifiers in {graph}")
            return
        record = self.held(path).get(ws(idents[0]))
        if record is None:
            self.problem(f"{qid}: {path.name} holds no record {idents[0]}")
            return
        for p, o in facts:
            if isinstance(o, ox.Literal) and o.datatype.value in TEXT_TYPES:
                self.report.facts += 1
                if ws(o.value) not in record:
                    self.problem(f"{qid}: {path.name} record {idents[0]} does not say {p} {o.value!r}")

    def run(self) -> Report:
        for qid, answer in self.questions.items():
            names = [str(n) for n in answer["vars"]]
            for row in answer["rows"]:
                self.report.rows += 1
                cells = dict(zip(names, row, strict=True))
                one, many = cells.get("g"), cells.get("graphs")
                graphs = many["v"].split(" ") if many else [one["v"]] if one else []
                if not graphs:
                    self.problem(f"{qid}: a row names no graph")
                    continue
                files = {g: self.source(g) for g in graphs}
                path = files.get(one["v"]) if one else None
                if one is None or path is None:
                    continue
                for subject in {
                    c["v"] for c in row if c and c["k"] == "NamedNode" and c["v"].startswith(PROJECT)
                }:
                    self.facts(qid, one["v"], path, subject)
        return self.report


def check_trace(store: ox.Store, stored: Stored, manifest: Manifest, raw: Path) -> Report:
    return TraceCheck(store, stored, manifest, raw).run()


def read_manifest(manifests: Iterable[Path] = MANIFESTS) -> Manifest:
    out: Manifest = {}
    for path in manifests:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                out[entry["url"]] = entry
    return out


Real = tuple[ox.Store, Stored, Manifest]


@pytest.fixture(scope="module")
def real() -> Real:
    if not (RAW.is_dir() and MANIFEST.is_file() and pipeline.STORE_DIR.is_dir()):
        if os.environ.get("KGLAB_REQUIRE_RAW"):
            pytest.fail("KGLAB_REQUIRE_RAW is set but data/raw, its manifest or the store is missing")
        pytest.skip("the downloaded files are local only: run kglab fetch and kglab all first")
    store = serve.open_read_only(pipeline.STORE_DIR)
    stored = site.precomputed(store, site.read_questions(site.QUESTIONS_DIR))
    return store, stored, read_manifest()


def test_every_trace_shows_the_true_source_of_its_row(real: Real) -> None:
    store, stored, manifest = real
    report = check_trace(store, stored, manifest, RAW)
    print(
        f"rows {report.rows}, files {len(report.files)}, projects {report.projects}, "
        f"text facts {report.facts}, graph-to-file identifiers {report.identifiers}, "
        f"problems {len(report.problems)}"
    )
    assert report.rows > 0 and report.facts > 0, "nothing was checked"
    assert not report.problems, "\n".join(report.problems[:20])


def test_a_trace_that_names_the_wrong_file_is_caught(real: Real) -> None:
    """Swap the provenance of two source graphs, as a wrong join would: the check must name both."""
    store, stored, manifest = real
    prov = dict(stored["prov"])  # type: ignore[call-overload]
    sources = [g for g, p in prov.items() if p.get("url") and "/graph/src-iati--" in g]
    a, b = sources[0], sources[1]
    prov[a], prov[b] = {**prov[b], "g": a}, {**prov[a], "g": b}
    report = check_trace(store, {**stored, "prov": prov}, manifest, RAW)
    assert any(a in p for p in report.problems) and any(b in p for p in report.problems)


def test_a_fact_the_file_does_not_hold_is_caught(real: Real, tmp_path: Path) -> None:
    """A downloaded file whose record says something else than the graph: the shown fact is refused."""
    store, stored, manifest = real
    report = check_trace(store, stored, manifest, RAW)
    assert not report.problems
    # copy every file a trace cites, then change one title in the file behind question I's first row
    first = next(iter(stored["questions"].values()))  # type: ignore[attr-defined]
    graph = dict(zip(first["vars"], first["rows"][0], strict=True))["g"]["v"]
    key = str(manifest[stored["prov"][graph]["url"]]["key"])  # type: ignore[index]
    cited = {p.get("url") for p in stored["prov"].values()}  # type: ignore[attr-defined]
    for entry in (e for url, e in manifest.items() if url in cited):
        dest = tmp_path / str(entry["key"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((RAW / str(entry["key"])).read_bytes())
    target = tmp_path / key
    subject = next(
        c["v"] for c in first["rows"][0] if c and c["k"] == "NamedNode" and c["v"].startswith(PROJECT)
    )
    query = f"SELECT ?o WHERE {{ GRAPH <{graph}> {{ <{subject}> <http://purl.org/dc/terms/title> ?o }} }}"
    titles = [str(r["o"].value) for r in store.query(query)]  # type: ignore[union-attr]
    assert titles, "the row's project has no title"
    text = target.read_text(encoding="utf-8")
    written = html.escape(titles[0], quote=False)
    assert written in text, "the project's title is not written in its file as expected"
    target.write_text(text.replace(written, "A title no source wrote"), encoding="utf-8")
    bad = check_trace(store, stored, manifest, tmp_path)
    assert any("does not say" in p for p in bad.problems), bad.problems[:5]
    assert any("SHA-256" in p for p in bad.problems), "the changed bytes must also change the hash"
