"""The static graph explorer: one folder that GitHub Pages serves as it is (``kglab site``).

The page runs Oxigraph compiled to WebAssembly in the reader's browser. It downloads the whole store as
gzipped N-Quads, loads it into memory and answers SPARQL there, so no server answers a question. Every
answer can be traced: a row that names its graph opens the provenance graph's record for that graph, which
gives the source file's URL, licence, SHA-256, size and retrieval time.

The build refuses rather than publish a graph it cannot vouch for:

* the N-Quads file must hash to the value in ``data/build/build-report.json``, and the store must hold the
  number of quads the report gives, so the page shows the graph the pipeline validated and nothing else;
* the vendored engine files must hash to the pins in ``site/vendor.json``;
* every question must parse, must not use ``SERVICE`` and must be a ``SELECT`` query.

For each question the manifest stores the answer pyoxigraph computes here, as a digest of its canonical rows
(:func:`canonical_lines`). The page computes the same digest from the answer the browser computed and shows
whether the two agree.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from kglab import er_page, ontology_page, paths, serve
from kglab.config import SCOPE_FILE, load_scope
from kglab.namespaces import BASE, GRAPH, KGL
from kglab.namespaces import PROV_GRAPH as _PROV_GRAPH
from kglab.store import canonical_nquads

SITE_DIR = paths.REPO / "site"
SRC_DIR = SITE_DIR / "src"
QUESTIONS_DIR = SITE_DIR / "questions"
VENDOR_PINS = SITE_DIR / "vendor.json"
VENDOR_LICENCES = SITE_DIR / "vendor-licences"
OUT_DIR = paths.REPO / "_site"
GENERATOR = "kglab site"
GRAPH_FILE = "graph.nq.gz"
ANSWERS_FILE = "answers.json"
PROV_GRAPH = str(_PROV_GRAPH)
SOURCE_FILE = str(KGL.SourceFile)
GRAPHS_COLUMN = "graphs"

_HEADER = re.compile(r"#\s*(title|note|reads):\s*(.*\S)\s*$")
GRAPH_NS = str(GRAPH)
_ID = re.compile(r"^(?:\d+-)?([a-z0-9]+(?:-[a-z0-9]+)*)$")


# GitHub Pages answers every missing path with 404.html. For a path of the website that mirrors an IRI of the
# graph (/id/..., /vocab/...), the page sends the reader to the explorer's description of the IRI under BASE.
# The IRIs themselves live under w3id.org, which redirects /id/... and /vocab/... to #describe=<path> (D-017).
# The script is the only inline script on the site, allowed by its hash and nothing else.
ROUTER = (
    "(function () {"
    " var m = location.pathname.match(/^(.*?\\/)(id|vocab)\\/(.+)$/);"
    ' if (m) location.replace(m[1] + "#describe=" + encodeURIComponent("' + BASE + '" + m[2] + "/" + m[3]));'
    " })();"
)


# The site's two themes, inline (404.html is served at any depth, so a relative stylesheet would not load).
NOT_FOUND_STYLE = (
    "body{margin:0;background:#1f1611;color:#f0e4cf;"
    "font:18px/1.6 'Iowan Old Style','Palatino Linotype',Palatino,'Book Antiqua',Georgia,serif}"
    "main{max-width:42rem;padding:2.6rem 1.5rem}"
    ".kicker{margin:0 0 .6rem;font:600 .78rem/1.4 system-ui,sans-serif;letter-spacing:.14em;"
    "text-transform:uppercase;color:#b7a78c}"
    "nav{display:flex;flex-wrap:wrap;gap:.2rem 1.2rem;font:600 .8rem/1.6 system-ui,sans-serif}"
    "nav a{color:#b7a78c;text-decoration:none}"
    "h1{font-weight:400;font-size:2.6rem;line-height:1.1;margin:1.6rem 0 1.2rem}a{color:#c9a24d}"
    "code{font:.85em ui-monospace,Consolas,monospace}"
    "[data-theme=paper] body{background:#f6f0e4;color:#2a1e15}"
    "[data-theme=paper] .kicker,[data-theme=paper] nav a{color:#6b5a45}[data-theme=paper] a{color:#8a6419}"
    ".bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.4rem 1rem}"
    ".theme{background:transparent;color:inherit;border:1px solid #4a3727;border-radius:999px;"
    "padding:.3rem .8rem;font:.8rem system-ui,sans-serif;cursor:pointer}"
    "[data-theme=paper] .theme{border-color:#d9c9aa}"
    "@media (pointer:coarse){nav a,.theme{display:inline-flex;align-items:center;min-height:44px}}"
)

# The theme the reader chose on the other pages (theme.js), or the system's; inline, allowed by its hash.
THEME = (
    "var root = document.documentElement;"
    " try { var t = localStorage.getItem('kglab-theme');"
    " root.dataset.theme = t === 'paper' || t === 'library' ? t"
    " : matchMedia('(prefers-color-scheme: light)').matches ? 'paper' : 'library'; } catch (e) {}"
    " document.addEventListener('DOMContentLoaded', function () {"
    " var b = document.getElementById('theme');"
    " function show(t) { root.dataset.theme = t; b.textContent = 'Theme: ' + t;"
    " var other = t === 'paper' ? 'library' : 'paper';"
    " b.setAttribute('aria-label', 'Theme: ' + t + '. Switch to the ' + other + ' theme'); }"
    " show(root.dataset.theme === 'paper' ? 'paper' : 'library'); b.hidden = false;"
    " b.addEventListener('click', function () {"
    " var t = root.dataset.theme === 'paper' ? 'library' : 'paper'; show(t);"
    " try { localStorage.setItem('kglab-theme', t); } catch (e) {} }); });"
)


def _csp_hash(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


SITE = "https://mqcarim.github.io/kg-grounding-lab/"


def not_found_page() -> str:
    """404.html: the IRI router, and a plain page for any other missing address."""
    csp = (
        f"default-src 'none'; script-src {_csp_hash(THEME)} {_csp_hash(ROUTER)};"
        f" style-src {_csp_hash(NOT_FOUND_STYLE)};"
        " base-uri 'none'"
    )
    return f"""<!doctype html>
<html lang="en" data-theme="library">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>kg-grounding-lab · not here</title>
<style>{NOT_FOUND_STYLE}</style>
<script>{THEME}</script>
<script>{ROUTER}</script>
</head>
<body>
<main>
<p class="kicker">kg-grounding-lab · graph explorer</p>
<div class="bar"><nav aria-label="Pages"><a href="{SITE}">Explorer</a><a href="{SITE}ont/">Ontology</a>
<a href="{SITE}er/">Proposed merges</a><a href="https://github.com/mqcarim/kg-grounding-lab">Code</a></nav>
<button class="theme" id="theme" type="button" hidden>Theme</button></div>
<h1>Nothing at this address.</h1>
<p>Resources of the graph live under <code>/id/</code> and <code>/vocab/</code>, the ontology under
<code>/ont</code>.</p>
<p><a href="{SITE}">Open the graph explorer</a></p>
</main>
</body>
</html>
"""


class SiteError(ValueError):
    """The site is not built: an input differs from what the pipeline recorded, or a question is unusable."""


@dataclass(frozen=True)
class Question:
    id: str
    title: str
    note: str
    sparql: str
    reads: tuple[str, ...] = ()  # graphs the answer reads but no row cites: names, code lists ("# reads:")


@dataclass(frozen=True)
class Answer:
    vars: tuple[str, ...]
    rows: int
    sha256: str
    cited: frozenset[str] = frozenset()  # the graphs the rows name, in ?g or ?graphs


# ------------------------------------------------------------------ questions


def read_question(path: Path) -> Question:
    """A question file: ``# title:`` and ``# note:`` header lines, then the SPARQL query."""
    match = _ID.match(path.stem)
    if match is None:
        msg = f"{path.name}: a question file is named NN-words-with-hyphens.rq"
        raise SiteError(msg)
    text = path.read_text(encoding="utf-8")
    header: dict[str, str] = {}
    for line in text.splitlines():
        found = _HEADER.match(line)
        if found is None:
            break
        if found.group(1) in header:
            msg = f"{path.name}: two {found.group(1)} lines"
            raise SiteError(msg)
        header[found.group(1)] = found.group(2)
    for key in ("title", "note"):
        if key not in header:
            msg = f"{path.name}: no '# {key}:' line at the top"
            raise SiteError(msg)
    if serve.uses_service(text):
        msg = f"{path.name}: uses SERVICE, which the explorer refuses"
        raise SiteError(msg)
    reads = []
    for name in header.get("reads", "").split():
        if not name.startswith("graph:") or len(name) == len("graph:"):
            msg = f"{path.name}: '# reads:' lists graphs as graph:<name>, not {name!r}"
            raise SiteError(msg)
        reads.append(GRAPH_NS + name.removeprefix("graph:"))
    return Question(match.group(1), header["title"], header["note"], text, tuple(reads))


def read_questions(folder: Path) -> list[Question]:
    questions = [read_question(p) for p in sorted(folder.glob("*.rq"))]
    if not questions:
        msg = f"no questions in {folder}"
        raise SiteError(msg)
    ids = [q.id for q in questions]
    if len(set(ids)) != len(ids):
        msg = f"two questions share an id: {sorted(i for i in ids if ids.count(i) > 1)}"
        raise SiteError(msg)
    return questions


Cell = ox.NamedNode | ox.BlankNode | ox.Literal | ox.Triple | None


def canonical_lines(variables: list[str], rows: list[list[Cell]]) -> list[str]:
    """One line per row: each cell as its N-Triples term ("" when unbound), joined by tabs; lines sorted.

    The ``graphs`` column holds a space-separated list whose order the engine does not fix, so it is written
    as its items, sorted. ``site/src/canon.js`` computes the same lines in the browser.
    """
    lines = []
    for row in rows:
        cells = []
        for name, term in zip(variables, row, strict=True):
            if term is None:
                cells.append("")
            elif name == GRAPHS_COLUMN and isinstance(term, ox.Literal):
                cells.append(" ".join(sorted(term.value.split(" "))))
            else:
                cells.append(str(term))
        lines.append("\t".join(cells))
    return sorted(lines)


def answer(store: ox.Store, question: Question, visible: set[str] | None = None) -> Answer:
    """The answer pyoxigraph gives, reduced to the variables, the row count, the canonical digest and the
    graphs the rows cite. With ``visible``, the query sees those named graphs only, as named graphs and as
    the default graph."""
    try:
        if visible is None:
            result = store.query(question.sparql, use_default_graph_as_union=True)
        else:
            named: list[ox.NamedNode | ox.BlankNode] = [ox.NamedNode(g) for g in sorted(visible)]
            default: list[ox.NamedNode | ox.BlankNode | ox.DefaultGraph] = list(named)
            result = store.query(question.sparql, default_graph=default, named_graphs=named)
        if not isinstance(result, ox.QuerySolutions):
            msg = f"{question.id}: only SELECT questions are published (their answers can be compared)"
            raise SiteError(msg)
        variables = [v.value for v in result.variables]
        rows = [[solution[v] for v in variables] for solution in result]
    except (SyntaxError, OSError, RuntimeError) as e:
        msg = f"{question.id}: {e}"
        raise SiteError(msg) from e
    text = "\n".join(canonical_lines(variables, rows))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return Answer(tuple(variables), len(rows), digest, frozenset(cited_graphs(variables, rows)))


def cited_graphs(variables: list[str], rows: list[list[Cell]]) -> set[str]:
    """The graphs the rows name: an IRI in ?g, or the items of the ?graphs list."""
    graphs: set[str] = set()
    for row in rows:
        for name, t in zip(variables, row, strict=True):
            if name == "g" and isinstance(t, ox.NamedNode):
                graphs.add(t.value)
            elif name == GRAPHS_COLUMN and isinstance(t, ox.Literal):
                graphs.update(g for g in t.value.split(" ") if g)
    return graphs


def check_reads(store: ox.Store, question: Question, full: Answer) -> None:
    """Refuse a question whose trace would leave out a graph the answer rests on.

    A trace shows the graphs a row cites and the question's ``# reads:`` graphs. Run with only those graphs
    visible, the question must give the same answer, so no quad it uses sits anywhere else; and each
    ``# reads:`` graph must be needed, so the list names nothing for show.
    """
    held = {g.value for g in store.named_graphs()}
    for g in question.reads:
        if g not in held:
            msg = f"{question.id}: '# reads:' names {g}, which the store does not hold"
            raise SiteError(msg)
    visible = set(full.cited) | set(question.reads)
    if answer(store, question, visible).sha256 != full.sha256:
        msg = (
            f"{question.id}: the answer changes when only the graphs its rows cite and its '# reads:' graphs "
            "are visible; name the other graphs it reads in '# reads:'"
        )
        raise SiteError(msg)
    for g in question.reads:
        if answer(store, question, visible - {g}).sha256 == full.sha256:
            msg = f"{question.id}: '# reads:' names {g}, but the answer is the same without it"
            raise SiteError(msg)


# ------------------------------------------------------------------ the graph


@dataclass(frozen=True)
class CheckedGraph:
    kg_sha256: str
    nquads: bytes  # the store's canonical dump, which hashes to the build report's store_nquads_sha256


def check_graph(kg: Path, report: dict[str, object], store: ox.Store) -> CheckedGraph:
    """Refuse unless the N-Quads file and the store are the ones the build report describes.

    The quad count is a quick first check; the hash of the store's canonical dump is the real one, because
    those are the bytes that ship: a store with one quad changed and the same count is refused.
    """
    if not kg.is_file():
        msg = f"{kg} is missing: run `kglab all --offline` first"
        raise SiteError(msg)
    digest = hashlib.sha256(kg.read_bytes()).hexdigest()
    if digest != report.get("kg_nquads_sha256"):
        msg = f"{kg.name} hashes to {digest}, not to the build report's {report.get('kg_nquads_sha256')}"
        raise SiteError(msg)
    quads = len(store)
    if quads != report.get("store_quads"):
        msg = f"the store holds {quads} quads, not the build report's {report.get('store_quads')}"
        raise SiteError(msg)
    nquads = dump(store)
    store_sha = hashlib.sha256(nquads).hexdigest()
    if store_sha != report.get("store_nquads_sha256"):
        msg = (
            f"the store dumps to {store_sha}, not to the build report's {report.get('store_nquads_sha256')}: "
            "rebuild it with `kglab all --offline`"
        )
        raise SiteError(msg)
    return CheckedGraph(digest, nquads)


# ------------------------------------------------------------------ precomputed answers

# What the trace needs about one graph, read from graph:prov exactly as the page's openTrace reads it.
PROV_QUERY = """PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX kgl: <KGL>
SELECT ?g ?kind ?file ?url ?licence ?sha ?bytes ?when ?activity WHERE {
  VALUES ?g { %s }
  GRAPH <%s> {
    ?g a ?kind .
    OPTIONAL { ?g prov:wasGeneratedBy ?activity }
    OPTIONAL {
      ?g prov:wasDerivedFrom ?file .
      ?file dcat:downloadURL ?url ; dct:license ?licence ; kgl:sha256 ?sha ;
            dcat:byteSize ?bytes ; prov:generatedAtTime ?when .
    }
  }
}""".replace("<KGL>", f"<{KGL}>")


def cell(term: Cell) -> dict[str, str] | None:
    """A term in the page's shape (``site/src/terms.js``): kind, value, language or datatype, N-Triples."""
    if term is None:
        return None
    if isinstance(term, ox.Triple):  # an RDF 1.2 triple term: shown, never compared (as in terms.js)
        return {"k": "Other", "v": str(term), "s": str(term)}
    out = {"k": type(term).__name__, "v": term.value, "s": str(term)}
    if isinstance(term, ox.Literal):
        if term.language:
            out["l"] = term.language
        else:
            out["d"] = term.datatype.value
    return out


def precomputed(store: ox.Store, questions: list[Question]) -> dict[str, object]:
    """Each question's rows and the provenance of the graphs they cite: the answers without the engine."""
    answers: dict[str, object] = {}
    graphs: set[str] = set()
    for q in questions:
        result = store.query(q.sparql, use_default_graph_as_union=True)
        if not isinstance(result, ox.QuerySolutions):
            msg = f"{q.id}: only SELECT questions are published"
            raise SiteError(msg)
        names = [v.value for v in result.variables]
        terms = [[solution[n] for n in names] for solution in result]
        graphs |= cited_graphs(names, terms) | set(q.reads)
        answers[q.id] = {"vars": names, "rows": [[cell(t) for t in row] for row in terms]}
    prov: dict[str, dict[str, str]] = {}
    ordered = sorted(graphs)
    for i in range(0, len(ordered), 200):
        values = " ".join(f"<{g}>" for g in ordered[i : i + 200])
        result = store.query(PROV_QUERY % (values, PROV_GRAPH))
        assert isinstance(result, ox.QuerySolutions)
        names = [v.value for v in result.variables]
        for solution in result:
            record = {n: term.value for n in names if (term := solution[n]) is not None}
            prov[record["g"]] = record
    return {"questions": answers, "prov": {g: prov[g] for g in sorted(prov)}}


def source_commit() -> str | None:
    """The commit the site is built from: CI's GITHUB_SHA, else the checkout's HEAD; None outside git."""
    sha = os.environ.get("GITHUB_SHA", "").strip()
    if not sha:
        try:
            done = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=paths.REPO,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        sha = done.stdout.strip() if done.returncode == 0 else ""
    return sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None


def scope_of(path: Path, report: dict[str, object]) -> dict[str, object]:
    """What the graph covers, for the page's "Not complete": the scope file and the build report's counts."""
    scope = load_scope(path)
    projects = report.get("projects")
    return {
        "from_year": scope.approved_from_year,
        "regions": [r.label for r in scope.regions],
        "countries": len({c for r in scope.regions for c in r.countries}),
        "sectors": [s.label for s in scope.sectors],
        "projects": sum(int(n) for n in projects.values()) if isinstance(projects, dict) else None,
    }


def dump(store: ox.Store) -> bytes:
    """The store's canonical N-Quads (sorted lines): the bytes the site publishes."""
    return canonical_nquads(store)


def compress(data: bytes) -> bytes:
    """Gzip with no file name and a zero timestamp. Equal input gives equal bytes with one zlib build only:
    zlib builds differ (CI's file and a Windows build differ at the same size), so the manifest pins the
    unpacked bytes (``graph.sha256``), and the page checks those."""
    return gzip.compress(data, compresslevel=9, mtime=0)


def count_files(store: ox.Store) -> int:
    query = f"SELECT (COUNT(DISTINCT ?f) AS ?n) WHERE {{ GRAPH <{PROV_GRAPH}> {{ ?f a <{SOURCE_FILE}> }} }}"
    result = store.query(query)
    if not isinstance(result, ox.QuerySolutions):  # pragma: no cover - a SELECT query gives solutions
        raise TypeError(type(result))
    term = next(iter(result))["n"]
    if not isinstance(term, ox.Literal):  # pragma: no cover - COUNT is always bound to a literal
        raise TypeError(type(term))
    return int(term.value)


# ------------------------------------------------------------------ the engine


def check_vendor(module_dir: Path, pins: dict[str, object]) -> list[Path]:
    """The engine files, refused unless each hashes to its pin in ``site/vendor.json``."""
    files = pins.get("files")
    if not isinstance(files, dict) or not files:
        msg = "site/vendor.json pins no files"
        raise SiteError(msg)
    out = []
    for name, want in sorted(files.items()):
        path = module_dir / name
        if not path.is_file():
            msg = f"{path} is missing: run `npm ci` in site/"
            raise SiteError(msg)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != want:
            msg = f"{name} hashes to {got}, not to its pin {want}"
            raise SiteError(msg)
        out.append(path)
    return out


# ------------------------------------------------------------------ the folder


def _clear(out: Path) -> None:
    """Empty the output folder, refusing one that ``kglab site`` did not make."""
    if not out.exists():
        return
    marker = out / "manifest.json"
    try:
        made_here = json.loads(marker.read_text(encoding="utf-8")).get("generator") == GENERATOR
    except (OSError, ValueError, AttributeError):
        made_here = False
    if any(out.iterdir()) and not made_here:
        msg = f"{out} exists and was not made by `{GENERATOR}`: not deleting it"
        raise SiteError(msg)
    shutil.rmtree(out)


@dataclass(frozen=True)
class Inputs:
    kg: Path
    report: Path
    src: Path = SRC_DIR
    questions: Path = QUESTIONS_DIR
    vendor_module: Path = SITE_DIR / "node_modules" / "oxigraph"
    vendor_pins: Path = VENDOR_PINS
    vendor_licences: Path = VENDOR_LICENCES
    ontology: Path = paths.ONTOLOGY_FILE
    er: Path = paths.REPO / "data" / "er"
    scope: Path = SCOPE_FILE


@dataclass(frozen=True)
class Built:
    quads: int
    files: int
    gzip_bytes: int
    answers: dict[str, Answer]


# A text value that a spreadsheet would run as a formula when a reader opens a downloaded CSV (OWASP's "CSV
# injection"): it starts with =, +, -, @, a tab or a carriage return. Numbers (-5) are not text, so they pass.
FORMULA_QUERY = r"""SELECT ?g ?s ?p ?o WHERE {
  GRAPH ?g { ?s ?p ?o FILTER(isLiteral(?o) && !isNumeric(?o) && REGEX(STR(?o), "^[-=+@\\t\\r]")) }
} ORDER BY ?g ?s ?p ?o LIMIT 5"""


def check_no_formulas(store: ox.Store) -> None:
    """Refuse a graph holding a text value that a spreadsheet would run from the page's Download CSV."""
    result = store.query(FORMULA_QUERY)
    assert isinstance(result, ox.QuerySolutions)
    found = [f"{row['o']} in {row['g']}" for row in result]
    if found:
        msg = "a value would run as a spreadsheet formula from a downloaded CSV: " + "; ".join(found)
        raise SiteError(msg)


def build_site(store: ox.Store, inputs: Inputs, out: Path = OUT_DIR) -> Built:
    """Write the explorer to ``out``. All checks run before anything is written: a refusal writes nothing."""
    report = json.loads(inputs.report.read_text(encoding="utf-8"))
    checked = check_graph(inputs.kg, report, store)
    check_no_formulas(store)
    pins = json.loads(inputs.vendor_pins.read_text(encoding="utf-8"))
    engine = check_vendor(inputs.vendor_module, pins)
    questions = read_questions(inputs.questions)
    proposals = er_page.render(inputs.er)
    answers = {q.id: answer(store, q) for q in questions}
    for q in questions:
        check_reads(store, q, answers[q.id])
    stored = json.dumps(precomputed(store, questions), ensure_ascii=False, separators=(",", ":")).encode()
    nquads = checked.nquads
    packed = compress(nquads)

    files = count_files(store)
    manifest: dict[str, object] = {
        "generator": GENERATOR,
        "graph": {
            "path": GRAPH_FILE,
            "sha256": hashlib.sha256(nquads).hexdigest(),
            "gzip_bytes": len(packed),
            "bytes": len(nquads),
            "quads": len(store),
            "files": files,
        },
        "precomputed": {
            "path": ANSWERS_FILE,
            "sha256": hashlib.sha256(stored).hexdigest(),
            "bytes": len(stored),
        },
        "scope": scope_of(inputs.scope, report),
        "build": {
            "kg_nquads_sha256": checked.kg_sha256,
            "store_nquads_sha256": report.get("store_nquads_sha256"),
            "scope_sha256": report.get("scope_sha256"),
            "engine": f"oxigraph {pins.get('version')}",
            "commit": source_commit(),
        },
        "questions": [
            {
                "id": q.id,
                "title": q.title,
                "note": q.note,
                "sparql": q.sparql,
                "reads": list(q.reads),
                "expected": {
                    "vars": list(answers[q.id].vars),
                    "rows": answers[q.id].rows,
                    "sha256": answers[q.id].sha256,
                },
            }
            for q in questions
        ],
    }

    _clear(out)
    shutil.copytree(inputs.src, out)
    vendor = out / "vendor" / "oxigraph"
    vendor.mkdir(parents=True)
    for path in engine:
        shutil.copyfile(path, vendor / path.name)
    for path in sorted(inputs.vendor_licences.iterdir()):
        shutil.copyfile(path, vendor / path.name)
    (out / GRAPH_FILE).write_bytes(packed)
    (out / ANSWERS_FILE).write_bytes(stored)
    (out / ".nojekyll").write_bytes(b"")
    (out / "404.html").write_bytes(not_found_page().encode("utf-8"))
    ont = out / "ont"
    ont.mkdir()
    (ont / "index.html").write_bytes(ontology_page.render(store, quads=len(store)).encode("utf-8"))
    shutil.copyfile(inputs.ontology, ont / "kgl.ttl")
    (out / "er").mkdir()
    (out / "er" / "index.html").write_bytes(proposals.encode("utf-8"))
    text = json.dumps(manifest, indent=1, ensure_ascii=False) + "\n"
    (out / "manifest.json").write_bytes(text.encode("utf-8"))
    return Built(len(store), files, len(packed), answers)


# ------------------------------------------------------------------ preview


TYPES = {
    ".js": "text/javascript",
    ".wasm": "application/wasm",
    ".json": "application/json",
    ".gz": "application/gzip",
}


def pages_handler(root: Path) -> type[http.server.SimpleHTTPRequestHandler]:
    """A static server that behaves as GitHub Pages does where the explorer depends on it: a missing path gets
    404.html with status 404, so an IRI of the graph reaches the router locally too."""

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self.extensions_map = {**self.extensions_map, **TYPES}  # set before the request is handled
            super().__init__(*args, directory=str(root), **kwargs)

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            page = root / "404.html"
            if code != HTTPStatus.NOT_FOUND or not page.is_file():
                super().send_error(code, message, explain)
                return
            body = page.read_bytes()
            self.send_response(HTTPStatus.NOT_FOUND)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

    return Handler
