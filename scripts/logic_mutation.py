"""Logic mutation check: hand-written mutants of the core Python logic must each turn a test red.

Each mutant replaces one exact snippet in a source file and runs the tests that should notice. Everything
happens in a temporary copy of the repository: the working tree is never modified, so a concurrent editor,
test run or a killed process can never see or keep a mutant.

A mutant counts as *killed* only if pytest reports test failures (exit code 1). Any other exit code (a
collection error, a usage error, no tests collected) is reported as an ERROR, never as a kill, and the
targeted tests must pass on the unmutated copy first (the baseline).

Mutants run in parallel, each in its own copy, so no two mutants can see each other's edits.

Usage: uv run python scripts/logic_mutation.py [--list] [--jobs N] [--only TEXT]
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
COPY = (
    "src",
    "tests",
    "ontology",
    "config",
    "scripts",
    "data/normalised",
    "data/er",
    "data/enrich",
    "data/census",
    "data/feasibility",
    "data/packs",
    "eval",
    "data/documents",
    "data/manifests",
    "docs/ENRICHMENT_GUIDE.md",
    "docs/DECISIONS.md",  # the entries a marker log line may cite
    "tools/labelling",
    "pyproject.toml",
    "CHANGELOG.md",
    "README.md",
    "CITATION.cff",
    "data/build/build-report.json",
    "site/src",
    "site/questions",
    "site/vendor.json",
    "site/vendor-licences",
    "site/package-lock.json",
)
PYTEST_FAILED = 1
# A mutant that makes the code loop forever (a union-find whose roots point at each other) is caught: the
# tests never pass and CI would time out. Each mutant gets this many times the time its own test targets took
# in the baseline, at least MIN_SECONDS, and its whole process tree is killed when that runs out (on Windows
# the venv's python.exe is a launcher, so killing the one process would leave the real interpreter
# spinning). The limit is per mutant: five times the whole shard's baseline (8 minutes in CI) outran the CI
# job's 45 minutes, and the job was cancelled instead of the mutant counted.
HANG_FACTOR = 5
MIN_SECONDS = 120
HUNG = -999


@dataclass(frozen=True)
class Mutant:
    path: str
    old: str
    new: str
    tests: tuple[str, ...]


SHACL = "src/kglab/shacl.py"
MAT = "src/kglab/materialise.py"
STORE = "src/kglab/store.py"
CLI = "src/kglab/cli.py"
PATHS = "src/kglab/paths.py"
HTTP = "src/kglab/fetch/http.py"
CACHE = "src/kglab/fetch/cache.py"
FWB = "src/kglab/fetch/worldbank.py"
FIATI = "src/kglab/fetch/iati.py"
FCODES = "src/kglab/fetch/codelists.py"
DIST = "scripts/check_dist.py"
WB = "src/kglab/normalise/worldbank.py"
IATI = "src/kglab/normalise/iati.py"
PRIVACY = "src/kglab/normalise/privacy.py"
TABLES = "src/kglab/tables.py"
BUILD = "src/kglab/build.py"
ORGS = "src/kglab/organisations.py"
PIPE = "src/kglab/pipeline.py"
SERVE = "src/kglab/serve.py"
T_BUILD = ("tests/test_build.py",)
T_ORGS = ("tests/test_organisations.py", "tests/test_build.py")
T_PIPE = ("tests/test_pipeline.py",)
T_SERVE = ("tests/test_serve.py", "tests/test_pipeline.py")
ER_RUN = "src/kglab/er/__init__.py"
ER_NAMES = "src/kglab/er/names.py"
ER_RECORDS = "src/kglab/er/records.py"
ER_RULES = "src/kglab/er/rules.py"
ER_MODEL = "src/kglab/er/model.py"
ER_CLUSTER = "src/kglab/er/cluster.py"
ER_SAMPLE = "src/kglab/er/sample.py"
ER_APPLY = "src/kglab/er/apply.py"
T_ER_APPLY = ("tests/test_er_apply.py",)
EVAL = "src/kglab/er_eval.py"
T_ER = ("tests/test_er.py",)
CENSUS = "src/kglab/census.py"
T_CENSUS = ("tests/test_census.py",)
ADDENDUM = "src/kglab/er/addendum.py"
T_ADDENDUM = ("tests/test_addendum.py",)
ERADD = "src/kglab/er_addendum.py"
T_ERADD = ("tests/test_er_addendum.py",)
T_EVAL = ("tests/test_er_eval.py",)
SITE = "src/kglab/site.py"
ONT_PAGE = "src/kglab/ontology_page.py"
ER_PAGE = "src/kglab/er_page.py"
T_ER_PAGE = ("tests/test_er_page.py",)
JS_SPARQL = "site/src/sparql.js"
JS_TERMS = "site/src/terms.js"
JS_CANON = "site/src/canon.js"
T_SITE = ("tests/test_site.py",)
T_PARITY = ("tests/test_site_parity.py",)
T_WB = "tests/normalise"
T_SHACL = "tests/test_shacl.py"
T_MAT = "tests/test_materialise.py"
ENRICH = "src/kglab/enrich.py"
T_ENRICH = ("tests/test_enrich.py", "tests/test_spot_check_tool.py")
SPOT = "tools/labelling/spot-check.html"
T_SPOT = ("tests/test_spot_check_tool.py",)
CHUNKS = "src/kglab/chunks.py"
T_CHUNKS = ("tests/test_chunks.py", "tests/test_documents.py")
WDS = "src/kglab/fetch/documents.py"
DOCS = "src/kglab/documents.py"
T_DOCS = ("tests/test_documents.py", "tests/test_pipeline.py")
OVERLAP = "src/kglab/overlap.py"
T_OVERLAP = ("tests/test_overlap.py",)
ARCHIVE = "src/kglab/archive.py"
T_ARCHIVE = ("tests/test_archive.py",)
GOLD = "src/kglab/gold_dataset.py"
FZC = "src/kglab/feasibility/countries.py"
FZS = "src/kglab/feasibility/split.py"
T_FZS = ("tests/test_feasibility_split.py",)
T_FZC = ("tests/test_feasibility_countries.py",)
FZG = "src/kglab/feasibility/signature.py"
FZT = "src/kglab/feasibility/templates.py"
T_FZG = ("tests/test_feasibility_signature.py",)
T_FZT = ("tests/test_feasibility_templates.py",)
FZK = "src/kglab/feasibility/frame_kinds.py"
T_FZK = ("tests/test_feasibility_frame_kinds.py",)
FZI = "src/kglab/feasibility/standins.py"
T_FZI = ("tests/test_feasibility_standins.py",)
FZL = "src/kglab/feasibility/links.py"
FZA = "src/kglab/feasibility/tags.py"
T_FZL = ("tests/test_feasibility_links.py",)
FZY = "src/kglab/feasibility/layered.py"
T_FZY = ("tests/test_feasibility_layered.py",)
FZN = "src/kglab/feasibility/instances.py"
FZU = "src/kglab/feasibility/surfaces.py"
FZW = "src/kglab/feasibility/answers.py"
T_FZN = ("tests/test_feasibility_instances.py",)
T_FZU = ("tests/test_feasibility_surfaces.py",)
T_FZW = ("tests/test_feasibility_answers.py",)
FZD = "src/kglab/feasibility/allocate.py"
T_FZD = ("tests/test_feasibility_allocate.py",)
FZB = "src/kglab/feasibility/packb.py"
T_FZB = ("tests/test_feasibility_packb.py",)
FZH = "src/kglab/feasibility/whitelist.py"
T_FZH = ("tests/test_feasibility_whitelist.py",)
FZR = "src/kglab/feasibility/ladder.py"
T_FZR = ("tests/test_feasibility_ladder.py",)
FZE = "src/kglab/feasibility/table.py"
T_FZE = ("tests/test_feasibility_table.py",)
FZX = "src/kglab/feasibility/run.py"
T_FZX = ("tests/test_feasibility_run.py",)
FZO = "src/kglab/feasibility/world.py"
T_FZO = ("tests/test_feasibility_world.py",)
FAU = "src/kglab/feasibility/faudit.py"
FMK = "src/kglab/feasibility/marker.py"
T_FMK = ("tests/test_feasibility_marker.py",)
T_FAU = ("tests/test_feasibility_faudit.py",)
FZF = "src/kglab/feasibility/facts.py"
T_FZF = ("tests/test_feasibility_facts.py",)
FZM = "src/kglab/feasibility/authoring.py"
T_FZM = ("tests/test_feasibility_authoring.py",)
T_GOLD = ("tests/test_gold_dataset.py",)
PKS = "src/kglab/packs.py"
T_PKS = ("tests/test_packs.py",)
FZQ = "src/kglab/feasibility/doccheck.py"
T_FZQ = ("tests/test_feasibility_doccheck.py",)
FZJ = "src/kglab/feasibility/headings.py"
T_FZJ = ("tests/test_feasibility_headings.py",)
DOCTOR = "src/kglab/doctor.py"
T_DOCTOR = ("tests/test_doctor.py",)

MUTANTS = [
    # ---------------------------------------------------------------- the explorer: kglab site
    Mutant(SITE, 'if digest != report.get("kg_nquads_sha256"):', "if False:", T_SITE),
    Mutant(SITE, "for row in result]", "for row in result if False]", T_SITE),
    Mutant(SITE, 'REGEX(STR(?o), "^[-=+@', 'REGEX(STR(?o), "^[=', T_SITE),
    Mutant(SITE, 'if quads != report.get("store_quads"):', "if False:", T_SITE),
    Mutant(SITE, "    if not kg.is_file():", "    if False:", T_SITE),
    Mutant(SITE, 'if store_sha != report.get("store_nquads_sha256"):', "if False:", T_SITE),
    Mutant(SITE, "        if g not in held:", "        if False:", T_SITE),
    Mutant(SITE, "    if answer(store, question, visible).sha256 != full.sha256:", "    if False:", T_SITE),
    Mutant(SITE, "visible - {g}).sha256 == full.sha256", "visible - {g}).sha256 != full.sha256", T_SITE),
    Mutant(SITE, "    visible = set(full.cited) | set(question.reads)", "    visible = held", T_SITE),
    Mutant(SITE, 'if not name.startswith("graph:") or', "if False or", T_SITE),
    Mutant(SITE, ' or len(name) == len("graph:"):', ":", T_SITE),
    Mutant(SITE, "        check_reads(store, q, answers[q.id])", "        pass", T_SITE),
    Mutant(SITE, 'cells.append(" ".join(sorted(term.value.split(" "))))', "cells.append(term.value)", T_SITE),
    Mutant(SITE, "    return sorted(lines)", "    return lines", T_SITE),
    Mutant(SITE, '                cells.append("")', '                cells.append("None")', T_SITE),
    Mutant(SITE, "    if serve.uses_service(text):", "    if False:", T_SITE),
    Mutant(SITE, "        if found.group(1) in header:", "        if False:", T_SITE),
    Mutant(SITE, 'for key in ("title", "note"):', 'for key in ("title",):', T_SITE),
    Mutant(SITE, "            break\n", "            continue\n", T_SITE),
    Mutant(SITE, "    if len(set(ids)) != len(ids):", "    if False:", T_SITE),
    Mutant(SITE, "    if not questions:", "    if False:", T_SITE),
    Mutant(
        SITE,
        'if not isinstance(result, ox.QuerySolutions):\n            msg = f"{question.id}',
        'if False:\n            msg = f"{question.id}',
        T_SITE,
    ),
    Mutant(
        SITE,
        'if not isinstance(result, ox.QuerySolutions):\n            msg = f"{q.id}',
        'if False:\n            msg = f"{q.id}',
        T_SITE,
    ),
    Mutant(SITE, "compresslevel=9, mtime=0)", "compresslevel=9)", T_SITE),
    Mutant(SITE, "        if got != want:", "        if False:", T_SITE),
    Mutant(SITE, "isinstance(files, dict) or not files:", "isinstance(files, dict):", T_SITE),
    Mutant(SITE, "    if any(out.iterdir()) and not made_here:", "    if False:", T_SITE),
    Mutant(SITE, '.get("generator") == GENERATOR', '.get("generator") is not None', T_SITE),
    Mutant(SITE, '    (out / ".nojekyll").write_bytes(b"")\n', "", T_SITE),
    Mutant(SITE, "    _clear(out)\n", "", T_SITE),
    # ---------------------------------------------------------------- IRIs resolve: 404 router, ontology page
    Mutant(SITE, r"(id|vocab)\\/(.+)$/", r"(id)\\/(.+)$/", T_SITE),
    Mutant(SITE, r"(id|vocab)\\/(.+)$/", r"(id|vocab)\\/(.*)$/", T_SITE),
    Mutant(SITE, " if (m) location.replace(", " if (!m) location.replace(", T_SITE),
    Mutant(SITE, '"#describe=" + encodeURIComponent("', '"#describe=" + ("', T_SITE),
    Mutant(SITE, "script-src {_csp_hash(THEME)} {_csp_hash(ROUTER)};", "script-src 'unsafe-inline';", T_SITE),
    Mutant(SITE, "{_csp_hash(THEME)} {_csp_hash(ROUTER)};", "{_csp_hash(ROUTER)};", T_SITE),
    Mutant(SITE, "style-src {_csp_hash(NOT_FOUND_STYLE)};", "style-src {_csp_hash(ROUTER)};", T_SITE),
    Mutant(ONT_PAGE, """f' FILTER(STRSTARTS(STR(?t), "{ONT}")) }}'""", '" }"', T_SITE),
    Mutant(ONT_PAGE, '        if p == "label":', "        if False:", T_SITE),
    Mutant(ONT_PAGE, '"subClassOf": "parents", ', "", T_SITE),
    Mutant(ONT_PAGE, '"domain": "domain", ', "", T_SITE),
    Mutant(ONT_PAGE, '            terms[row["c"]].instances = int(row["n"])', "            pass", T_SITE),
    Mutant(ONT_PAGE, 'f"<p>{html.escape(t.comment)}</p>\\n"', 'f"<p>{t.comment}</p>\\n"', T_SITE),
    Mutant(ONT_PAGE, "    if iri.startswith(ONT):", "    if False:", T_SITE),
    # ---------------------------------------------------------------- stored answers and the preview server
    Mutant(SITE, "        if term.language:", "        if False:", T_SITE + T_PARITY),
    Mutant(SITE, 'if name == "g" and isinstance(t, ox.NamedNode):', "if False:", T_SITE + T_PARITY),
    Mutant(SITE, 'graphs.update(g for g in t.value.split(" ") if g)', "pass", T_SITE),
    Mutant(SITE, '"sha256": hashlib.sha256(stored).hexdigest(),', '"sha256": "",', T_SITE),
    Mutant(SITE, "    (out / ANSWERS_FILE).write_bytes(stored)\n", "", T_SITE),
    Mutant(SITE, "if code != HTTPStatus.NOT_FOUND or not page.is_file():", "if True:", T_SITE),
    Mutant(SITE, "self.extensions_map = {**self.extensions_map, **TYPES}", "pass", T_SITE),
    # ---------------------------------------------------------------- the proposed-merges page
    Mutant(ER_PAGE, "if len(ms) > 1}", "if len(ms) >= 1}", T_ER_PAGE),
    Mutant(ER_PAGE, 'float(str(pair["match_probability"])) >= threshold', "True", T_ER_PAGE),
    Mutant(ER_PAGE, "where.get(right) == group.id", "True", T_ER_PAGE),
    Mutant(ER_PAGE, "key=lambda n: (-counts[n], len(n), n)", "key=lambda n: (counts[n], n)", T_ER_PAGE),
    Mutant(ER_PAGE, "key=lambda g: (-g.mentions, g.title, g.id)", "key=lambda g: (g.title, g.id)", T_ER_PAGE),
    Mutant(
        ER_PAGE, "<strong>Applied, not verified by hand.</strong>", "<strong>Applied.</strong>", T_ER_PAGE
    ),
    Mutant(ER_PAGE, '    name = html.escape(str(m["name"]))', '    name = str(m["name"])', T_ER_PAGE),
    Mutant(ER_PAGE, "        if method in RULES:", "        if False:", T_ER_PAGE),
    Mutant(ER_PAGE, "        read_evaluation(er_dir, summary, er.V1),", "        None,", T_ER_PAGE),
    Mutant(ER_PAGE, "        read_addendum(er_dir),", "        None,", T_ER_PAGE),
    Mutant(ER_PAGE, 'if report.get("post_hoc") is not True or', "if", T_ER_PAGE),
    Mutant(ER_PAGE, "it finds {_num(scored['recall'])} of", "it finds {_num(head['recall'])} of", T_ER_PAGE),
    Mutant(ER_PAGE, "        return among + frame + caveat\n", "        return among + frame\n", T_ER_PAGE),
    Mutant(ER_PAGE, 'or report.get("pairs_labelled") != drawn', "", T_ER_PAGE),
    Mutant(ER_PAGE, '    if head["fp"] == 0:', "    if True:", T_ER_PAGE),
    Mutant(ER_PAGE, "not by hand", "by hand", T_ER_PAGE),
    Mutant(EVAL, 'if not merged or "different" in merged:', "if not merged:", T_EVAL),
    Mutant(EVAL, "* min(len(merged), 3) / len(members)", "* min(len(merged), 1) / len(members)", T_EVAL),
    Mutant(EVAL, "if it.predicted_same]", "if True]", T_EVAL),
    Mutant(ER_PAGE, 'm.get("source") == "registry") > 1:', 'm.get("source") == "registry") > 2:', T_ER_PAGE),
    Mutant(ER_PAGE, "        if rid not in records:", "        if False:", T_ER_PAGE),
    Mutant(ER_PAGE, '    reach = f" · reaches {_org_link(org)}" if org else ""', '    reach = ""', T_ER_PAGE),
    # ---------------------------------------------------------------- the explorer: the page's own logic
    Mutant(JS_SPARQL, r"(?<![${W}?$:.\-])service", r"(?<![${W}$:.\-])service", T_PARITY),
    Mutant(JS_SPARQL, r"String.raw`#[^\n\r]*`,", "", T_PARITY),
    Mutant(JS_SPARQL, "[text, text.replace(ESCAPE, decode)]", "[text]", T_PARITY),
    Mutant(JS_SPARQL, r"const W = String.raw`\p{L}\p{N}_`;", r"const W = String.raw`\w`;", T_PARITY),
    Mutant(JS_SPARQL, "  if (form && UPDATE_FORMS.has(form)) {", "  if (false) {", T_PARITY),
    Mutant(JS_TERMS, r'  [9, "\\t"],', "", T_PARITY),
    Mutant(JS_TERMS, "c <= 0x1f || c === 0x7f", "c <= 0x1f", T_PARITY),
    Mutant(JS_TERMS, ".toString(16).toUpperCase()", ".toString(16)", T_PARITY),
    Mutant(JS_TERMS, "d === XSD_STRING ? quoted(b.value)", "false ? quoted(b.value)", T_PARITY),
    Mutant(JS_TERMS, "return RELATIVE.test(path) ? BASE + path : null;", "return null;", T_PARITY),
    Mutant(JS_TERMS, 'const path = value.replace(/^\\//, "");', "const path = value;", T_PARITY),
    Mutant(
        JS_TERMS, "const RELATIVE = /^(?:id|vocab)\\/", "const RELATIVE = /^(?:id|vocab|ont)?\\/?", T_PARITY
    ),
    Mutant(
        SITE,
        """encodeURIComponent("' + BASE + '" + m[2]""",
        """encodeURIComponent("https://example.org/" + m[2]""",
        T_SITE,
    ),
    Mutant(JS_CANON, 'if (vars[i] === "graphs" && cell.k', 'if (vars[i] === "graph" && cell.k', T_PARITY),
    Mutant(JS_CANON, 'if (t && vars[i] === "graphs"', 'if (t && vars[i] === "graph"', T_PARITY),
    Mutant(JS_CANON, "return lines.sort(byCodePoint);", "return lines.sort();", T_PARITY),
    Mutant(JS_CANON, 'if (!cell) return "";', 'if (!cell) return "null";', T_PARITY),
    # ---------------------------------------------------------------- validation and the report
    Mutant(
        SHACL, "len(self.violations) <= max_violations", "len(self.violations) < max_violations", (T_SHACL,)
    ),
    Mutant(SHACL, "return not self.integrity and len(", "return len(", (T_SHACL,)),
    Mutant(SHACL, "        if max_violations < 0:\n", "        if False:\n", (T_SHACL,)),
    Mutant(SHACL, "return len(ds.default_graph)", "return 0", (T_SHACL,)),
    Mutant(SHACL, "    for t in _schema_triples():\n        g.add(t)\n", "", (T_SHACL,)),
    Mutant(SHACL, 'if r.severity == "Warning")', 'if r.severity == "Info")', (T_SHACL,)),
    Mutant(SHACL, "results=tuple(sorted(set(results)))", "results=tuple(results)", (T_SHACL,)),
    Mutant(SHACL, '        return f"^{inverse}"\n', '        return "complex-path"\n', (T_SHACL,)),
    Mutant(SHACL, "first.setdefault((r.severity, r.key), r)", "first[(r.severity, r.key)] = r", (T_SHACL,)),
    Mutant(
        SHACL, "message=str(results_graph.value(node, SH.resultMessage) or", 'message=str("" or', (T_SHACL,)
    ),
    Mutant(
        SHACL,
        "component=_local(results_graph.value(node, SH.sourceConstraintComponent))",
        'component=""',
        (T_SHACL,),
    ),
    Mutant(SHACL, "or len(g) == 0:", ":", (T_SHACL,)),
    Mutant(
        SHACL,
        "if name in (PROV_GRAPH, ds.default_graph.identifier)",
        "if name in (ds.default_graph.identifier,)",
        (T_SHACL,),
    ),
    Mutant(SHACL, "    integrity += [", "    integrity = [", (T_SHACL,)),
    Mutant(SHACL, "sort_keys=True, indent=2", "sort_keys=False, indent=2", (T_SHACL,)),
    # ---------------------------------------------------------------- materialisation
    Mutant(
        MAT,
        "quad for t in triples if not _holds(store, quad :=",
        "quad for t in triples if (quad :=",
        (T_MAT,),
    ),
    Mutant(MAT, "    store.remove_graph(graph)\n", "", (T_MAT,)),
    Mutant(MAT, "        if added == 0:\n", "        if True:\n", (T_MAT,)),
    Mutant(MAT, "    for quad in stale:\n        store.remove(quad)\n", "", (T_MAT,)),
    Mutant(MAT, 'rule.name.encode("utf-8") + b"\\0" + ', "", (T_MAT,)),
    # ---------------------------------------------------------------- store
    Mutant(
        STORE,
        "    for f in paths.vocab_files():",
        "    for f in []:",
        ("tests/test_store.py", "tests/test_cq.py"),
    ),
    Mutant(
        STORE,
        "    store.load(\n        path=str(paths.ONTOLOGY_FILE)",
        "    (lambda **_: None)(\n        path=str(paths.ONTOLOGY_FILE)",
        ("tests/test_cq.py",),
    ),
    # ---------------------------------------------------------------- command line
    Mutant(CLI, "    if not any(True for _ in ds.quads()):", "    if False:", ("tests/test_cli.py",)),
    Mutant(CLI, "    if value < 0:\n", "    if False:\n", ("tests/test_cli.py",)),
    Mutant(CLI, "    if args.report_json is not None:", "    if False:", ("tests/test_cli.py",)),
    Mutant(CLI, "    if not args.data.is_file():", "    if False:", ("tests/test_cli.py",)),
    # ---------------------------------------------------------------- paths
    Mutant(PATHS, 'if env := os.environ.get("KGLAB_ROOT"):', "if env := None:", ("tests/test_paths.py",)),
    Mutant(PATHS, "return packaged if packaged.is_dir() else", "return", ("tests/test_paths.py",)),
    # ---------------------------------------------------------------- polite fetching and the raw cache
    Mutant(
        HTTP,
        "        if not state.robots.can_fetch(self.user_agent, url):",
        "        if False:",
        ("tests/fetch",),
    ),
    Mutant(
        HTTP,
        "if status in BLOCK_STATUSES or status >= 500:",
        "if status in BLOCK_STATUSES:",
        ("tests/fetch",),
    ),
    Mutant(HTTP, "wait > self.max_retry_after:", "wait > 10 * self.max_retry_after:", ("tests/fetch",)),
    Mutant(HTTP, "wait > self.max_retry_after:", "wait >= self.max_retry_after:", ("tests/fetch",)),
    Mutant(HTTP, "            if wait > 0:\n                self.sleep(wait)\n", "", ("tests/fetch",)),
    Mutant(HTTP, "state.interval = max(state.interval, float(delay))", "pass", ("tests/fetch",)),
    Mutant(
        CACHE,
        "if digest != entry.sha256 and digest != self._deposited.get(key):",
        "if False:",
        ("tests/fetch", *T_ARCHIVE),
    ),
    Mutant(CACHE, " and digest != self._deposited.get(key):", " and False:", T_ARCHIVE),
    Mutant(CACHE, ' = row["archive_sha256"]', ' = row["sha256"]', T_ARCHIVE),
    # a source's error page is never data (engineering audit, finding 3)
    Mutant(HTTP, "            if response.status_code != 200:", "            if False:", ("tests/fetch",)),
    Mutant(CACHE, "        if known is None or known.sha256 == new:", "        if True:", ("tests/fetch",)),
    Mutant(CACHE, "        if not self.accept_changed:", "        if False:", ("tests/fetch",)),
    Mutant(
        CACHE,
        "        if change is not None:\n            self.changed.append(change)\n",
        "",
        ("tests/fetch",),
    ),
    Mutant(FWB, "            parse_page(response.body)\n", "", ("tests/fetch",)),
    Mutant(FWB, '        int(data["total"])', "        pass", ("tests/fetch",)),
    Mutant(FIATI, "        parse_index(response.body)\n", "", ("tests/fetch",)),
    Mutant(FIATI, "        check_activities(response.body)\n", "", ("tests/fetch",)),
    Mutant(
        FIATI,
        '                if element.tag != "iati-activities":',
        "                if False:",
        ("tests/fetch",),
    ),
    Mutant(FCODES, "        parse(response.body, name)\n", "", ("tests/fetch",)),
    Mutant(FCODES, "        parse_worldbank_countries(response.body)\n", "", ("tests/fetch",)),
    Mutant(
        CLI,
        "    except (FetchError, CacheCorruptError, iati.LicenceNotAllowedError, ValueError) as exc:\n"
        '        print(f"{label}: FAILED',
        '    except iati.LicenceNotAllowedError as exc:\n        print(f"{label}: FAILED',
        ("tests/test_cli.py",),
    ),
    Mutant(
        CLI,
        '    except UpstreamChangedError as exc:\n        print(f"{label}: CHANGED',
        '    except ValueError as exc:\n        print(f"{label}: CHANGED',
        ("tests/test_cli.py",),
    ),
    Mutant(
        CLI,
        '        log_changes(cache, args.accept_changed)\n    print(\n        f"scope',
        '    print(\n        f"scope',
        ("tests/test_cli.py",),
    ),
    Mutant(CLI, "    if accept_changed is not None and not accept_changed.strip():", "    if False:", T_DOCS),
    Mutant(CLI, "    if not 0 <= value <= 65535:", "    if False:", ("tests/test_cli.py",)),
    Mutant(
        CLI,
        "    except (InputError, OSError) as exc:",
        "    except InputError as exc:",
        ("tests/test_cli.py",),
    ),
    # ---------------------------------------------------------------- World Bank normaliser
    Mutant(WB, "if previous is None or previous.percent == 0:", "if previous is None:", (T_WB,)),
    Mutant(WB, "if coded and sum(s.percent for s in coded.values()) == _COMPLETE:", "if coded:", (T_WB,)),
    Mutant(
        WB,
        "for name, codes in sorted(seen.items()) if len(codes) == 1}",
        "for name, codes in sorted(seen.items())}",
        (T_WB,),
    ),
    Mutant(WB, '_THEME_SPLIT = re.compile(r",(?=\\d{6}\\$)")', '_THEME_SPLIT = re.compile(r",")', (T_WB,)),
    Mutant(WB, "T00:00:00Z", "T\\d\\d:\\d\\d:\\d\\dZ", (T_WB,)),
    Mutant(WB, 'if (code == "NA") != (name == "NA"):', "if False:", (T_WB,)),
    Mutant(WB, "if previous != share:", "if False:", (T_WB,)),
    Mutant(WB, "if not len(names) == len(amounts) == len(currencies):", "if False:", (T_WB,)),
    Mutant(WB, "sorted(by_code, key=int)", "sorted(by_code)", (T_WB,)),
    Mutant(WB, "if not _AMOUNT.fullmatch(text):", "if False:", (T_WB,)),
    Mutant(WB, "if value not in _FLAGS:", "if False:", (T_WB,)),
    # ---------------------------------------------------------------- IATI normaliser
    Mutant(IATI, "return _ENTITY.sub(one, text)", "return _ENTITY.sub(one, _ENTITY.sub(one, text))", (T_WB,)),
    Mutant(IATI, "if not 0 < point <= 0x10FFFF or 0xD800 <= point <= 0xDFFF:", "if False:", (T_WB,)),
    Mutant(IATI, 'if activity_lang in (None, "en"):', "if True:", (T_WB,)),
    Mutant(IATI, "elif any(p is None for p in pcts):", "elif False:", (T_WB,)),
    Mutant(IATI, "Decimal(100) if pct is None else pct", "pct or Decimal(100)", (T_WB,)),
    Mutant(IATI, "if total > Decimal(100) + _PERCENT_TOLERANCE:", "if total > Decimal(100):", (T_WB,)),
    Mutant(IATI, "if not Decimal(0) <= value <= Decimal(100):", "if not Decimal(0) <= value:", (T_WB,)),
    Mutant(
        IATI,
        'currency = self.currency(value_el.get("currency"), "transaction/value") or default_currency',
        'currency = default_currency or self.currency(value_el.get("currency"), "transaction/value")',
        (T_WB,),
    ),
    Mutant(IATI, "if _DOCTYPE.search(head):", "if False:", (T_WB,)),
    Mutant(IATI, "            root.remove(element)\n", "", (T_WB,)),
    Mutant(
        IATI,
        "if start.year < scope.approved_from_year:",
        "if start.year <= scope.approved_from_year:",
        (T_WB,),
    ),
    Mutant(
        IATI,
        "return self.actual_start or self.planned_start",
        "return self.planned_start or self.actual_start",
        (T_WB,),
    ),
    Mutant(IATI, "if found[name] is not None and found[name] != value:", "if False:", (T_WB,)),
    Mutant(
        IATI,
        '_ADB_PROJECT = re.compile(r"XM-DAC-46004-(\\d{5}-\\d{3})-")',
        '_ADB_PROJECT = re.compile(r".*?(\\d{5}-\\d{3})-")',
        (T_WB,),
    ),
    # ---------------------------------------------------------------- privacy and tables
    Mutant(PRIVACY, "(?<!\\bMr\\.)", "", (T_WB,)),
    Mutant(PRIVACY, "kept = [s for s in sentences if not _PERSON.search(s)]", "kept = sentences", (T_WB,)),
    Mutant(IATI, "if name is None and ref is None and dropped:", "if False:", (T_WB,)),
    Mutant(
        TABLES, "if len(errors) > max_errors:", "if len(errors) > max_errors + 1:", ("tests/test_tables.py",)
    ),
    Mutant(
        TABLES,
        "first_seen.setdefault(pid, (entry.key, record))",
        "first_seen[pid] = (entry.key, record)",
        ("tests/test_tables.py",),
    ),
    Mutant(TABLES, "if set(data) != names:", "if not set(data) >= names:", ("tests/test_tables.py",)),
    Mutant(TABLES, 'if meta.get("version") != TABLES_VERSION:', "if False:", ("tests/test_tables.py",)),
    # ---------------------------------------------------------------- distribution check
    Mutant(
        DIST,
        'return name.startswith("docs/") and name not in docs',
        "return False",
        ("tests/test_check_dist.py",),
    ),
    # ---------------------------------------------------------------- the builder
    Mutant(BUILD, '"Active": "2", "Closed": "4"', '"Active": "4", "Closed": "2"', T_BUILD),
    Mutant(BUILD, '"F": "ea-FI"', '"F": "ea-C"', T_BUILD),
    Mutant(BUILD, "if t.percent > _HUNDRED:", "if False:", T_BUILD),
    Mutant(BUILD, "if net < 0:", "if False:", T_BUILD),
    Mutant(BUILD, "nets[(t.kind, t.currency)] += t.value", "nets[(t.kind, t.currency)] = t.value", T_BUILD),
    Mutant(BUILD, "org.group == reporter_group", "org.group != reporter_group", T_BUILD),
    Mutant(BUILD, 'return "borrower" if o.type == _GOVERNMENT else None', 'return "borrower"', T_BUILD),
    Mutant(BUILD, "if code not in names:", "if False:", T_BUILD),
    Mutant(BUILD, "key=lambda kv: (-kv[1], kv[0])", "key=lambda kv: (kv[1], kv[0])", T_BUILD),
    Mutant(BUILD, "if len(self.ds.graph(graph)) == 0:", "if False:", T_BUILD),
    Mutant(BUILD, "        if c.iri in self.defined:\n            return False", "", T_BUILD),
    Mutant(
        BUILD,
        'self.resolutions[self.mention(w, "lender", name, None)] = (window, SOURCE_METHOD)',
        'self.mention(w, "lender", name, None)',
        T_BUILD,
    ),
    Mutant(BUILD, "window = self.registry.window(name) or reporter", "window = reporter", T_BUILD),
    Mutant(BUILD, "if o.part_of is not None:\n", "if False:\n", T_ORGS),
    Mutant(BUILD, "if a.parent_project is not None:  # D-017", "if False:  # D-017", T_BUILD),
    Mutant(BUILD, "w.g.add((group, RDF.type, KGL.SourceProject))", "pass", T_BUILD),
    Mutant(BUILD, "if row is None or row.parent is None:", "if row is None:", T_BUILD),
    Mutant(BUILD, "if not first:\n            return", "if False:\n            return", T_BUILD),
    Mutant(
        BUILD,
        'if a.commitment_providers and not any(o.role == "funding" for o in orgs):',
        "if a.commitment_providers:",
        T_BUILD,
    ),
    Mutant(IATI, 'kind_el.get("code") != _COMMITMENT or provider is None', "provider is None", (T_WB,)),
    Mutant(ORGS, "if name in self.generic_names:", "if False:", T_ORGS),
    Mutant(ORGS, "if name in w.names or name.startswith(w.prefixes):", "if name in w.names:", T_ORGS),
    Mutant(
        ORGS, "if name in w.names or name.startswith(w.prefixes):", "if name.startswith(w.prefixes):", T_ORGS
    ),
    Mutant(ORGS, "if self.window(name) is not None:", "if False:", T_ORGS),
    Mutant(ORGS, "o.part_of not in known or o.part_of == o.id", "o.part_of not in known", T_ORGS),
    Mutant(ORGS, "o.part_of not in known or o.part_of == o.id", "o.part_of == o.id", T_ORGS),
    Mutant(ORGS, "        if w.organisation not in known:", "        if False:", T_ORGS),
    Mutant(ORGS, 'entity_resolution=o.get("entity_resolution", True)', "entity_resolution=True", T_ORGS),
    Mutant(ORGS, "if source in o.reports:", "if True:", T_ORGS),
    # ---------------------------------------------------------------- the pipeline and the endpoint
    Mutant(PIPE, "if t.scope_sha256 != scope.sha256:", "if False:", T_PIPE),
    Mutant(PIPE, "if not report.passes(max_violations):", "if False:", T_PIPE),
    Mutant(PIPE, "if store_dir.exists():\n        shutil.rmtree(store_dir)", "", T_PIPE),
    Mutant(PIPE, "    materialise.materialise(store)\n", "", T_PIPE),
    Mutant(SERVE, "return ox.Store.read_only(str(store_dir))", "return ox.Store(str(store_dir))", T_SERVE),
    Mutant(SERVE, "use_default_graph_as_union=True", "use_default_graph_as_union=False", T_SERVE),
    Mutant(SERVE, 'if "update" in params:', "if False:", T_SERVE),
    Mutant(SERVE, 'sorted(row[i].split(" "))', 'row[i].split(" ")', T_PARITY),
    Mutant(SERVE, "if length > MAX_BODY:", "if False:", T_SERVE),
    Mutant(SERVE, "if uses_service(text):", "if False:", T_SERVE),
    Mutant(SERVE, "for t in (text, _ESCAPE.sub(_decode, text))", "for t in (text,)", T_SERVE),
    Mutant(
        SERVE,
        "for t in (text, _ESCAPE.sub(_decode, text))",
        "for t in (_ESCAPE.sub(_decode, text),)",
        T_SERVE,
    ),
    Mutant(SERVE, 'service(?![\\w:.-])", re.IGNORECASE)', 'service(?![\\w:.-])")', T_SERVE),
    Mutant(SERVE, "|#[^\\n\\r]*", "", T_SERVE),
    Mutant(SERVE, "(?<![\\w?$:.-])service", "service", T_SERVE),
    Mutant(
        SERVE, "if not (declared.isascii() and declared.isdigit()):", "if not declared.isdigit():", T_SERVE
    ),
    # ---------------------------------------------------------------- entity resolution (D-010)
    Mutant(ER_RULES, ' and a["country"] != b["country"]', "", T_ER),
    Mutant(ER_RULES, 'return not (a["source"] == REGISTRY and b["source"] == REGISTRY)', "return True", T_ER),
    Mutant(ER_RULES, 'return a["name_norm"] is not None and a["name_norm"]', 'return a["name_norm"]', T_ER),
    Mutant(ER_RULES, 'if set(a["abbrevs"] or ()) & set(b["abbrevs"] or ()):', "if False:", T_ER),
    Mutant(ER_RULES, "and blocked(a, b) and not same_canonical(a, b)", "and blocked(a, b)", T_ER),
    Mutant(ER_MODEL, 'if lv["m_probability"] < MIN_M:', "if False:", T_ER),
    Mutant(ER_MODEL, "if factors[0] <= 1 or against is None:", "if against is None:", T_ER),
    Mutant(ER_MODEL, "if factors[0] <= 1 or against is None:", "if factors[0] <= 1:", T_ER),
    Mutant(ER_MODEL, "if any(b >= a for a, b in", "if any(b > a for a, b in", T_ER),
    Mutant(ER_MODEL, "f >= 1 for f in factors[against:]", "f > 1 for f in factors[against:]", T_ER),
    Mutant(ER_CLUSTER, "if a == b or len(orgs[a] | orgs[b]) > 1 or", "if a == b or", T_ER),
    Mutant(ER_CLUSTER, " or len(countries[a] | countries[b]) > 1:", ":", T_ER),
    Mutant(ER_CLUSTER, "continue  # a list of bodies", "pass  # a list of bodies", T_ER),
    Mutant(
        ER_CLUSTER,
        "key=lambda p: (-p.match_probability, p.left",
        "key=lambda p: (p.match_probability, p.left",
        T_ER,
    ),
    Mutant(ER_CLUSTER, "if p.match_probability >= threshold]", "if p.match_probability > threshold]", T_ER),
    Mutant(ER_NAMES, 'part in re.split(r"[,;]", flat)) >= 2', 'part in re.split(r"[,;]", flat)) >= 1', T_ER),
    Mutant(
        ER_NAMES,
        "    if words & STATE_WORDS:\n        return False",
        "    if False:\n        return False",
        T_ER,
    ),
    Mutant(ER_NAMES, "    if not rest:\n        return False", "    if False:\n        return False", T_ER),
    Mutant(ER_NAMES, "if rest & BODY_WORDS or words & LEGAL_FORMS:", "if rest & BODY_WORDS:", T_ER),
    Mutant(ER_SAMPLE, ' or set(fa["frame_tokens"]).isdisjoint(fb["frame_tokens"]):', ":", T_ER),
    Mutant(
        ER_SAMPLE, 'fb["frame_tokens"]) >= SIMILAR_JACCARD', 'fb["frame_tokens"]) > SIMILAR_JACCARD', T_ER
    ),
    Mutant(ER_SAMPLE, "name, len(members), w)", "name, len(eligible), w)", T_ER),
    Mutant(ER_SAMPLE, "enumerate(rows[: max(0, n - REPEAT_GAP)])", "enumerate(rows)", T_ER),
    Mutant(ER_SAMPLE, '"a": rows[i]["b"], "b": rows[i]["a"]}', '"a": rows[i]["a"], "b": rows[i]["b"]}', T_ER),
    Mutant(ER_SAMPLE, "rng.uniform(i + REPEAT_GAP, n)", "rng.uniform(i, n)", T_ER),
    Mutant(ER_RUN, 'if sample == "again" and (gold / LABELS).exists():', "if False:", T_ER),
    Mutant(ER_RUN, '"same_cluster": found[c.left] == found[c.right]}', '"same_cluster": True}', T_ER),
    Mutant(ER_RUN, 'draw = max(int(d["draw"]) for d in design) + 1', "draw = 1", T_ER),
    Mutant(ER_RUN, 'exclude=frozenset(d["pair_id"] for d in design),', "exclude=frozenset(),", T_ER),
    # version 2 (D-013): canonical names, the rules before the model, siblings and the holdout
    Mutant(ER_NAMES, "if STATE_FORM_WORDS & set(tail.split()) and state_of(tail)", "if state_of(tail)", T_ER),
    Mutant(
        ER_NAMES,
        "    if _ASIDE.match(inner.strip()):\n        return False",
        "    if False:\n        return False",
        T_ER,
    ),
    Mutant(ER_NAMES, 'if set(roles) == {"cofinancier"}:', "if True:", T_ER),
    Mutant(
        ER_NAMES,
        "while len(words) > 1 and words[-1] in INSTRUMENT_WORDS",
        "while words and words[-1] in INSTRUMENT_WORDS",
        T_ER,
    ),
    Mutant(ER_NAMES, 'if _words(text).startswith(prefix + " "):', "if False:", T_ER),
    Mutant(ER_NAMES, 'r"(?=\\s*(?:$|[:(]))",  # only where', 'r"",  # only where', T_ER),
    Mutant(ER_NAMES, 'key = key.removeprefix("federal ")', "pass", T_ER),
    Mutant(
        ER_NAMES,
        'if len(found) == 1 and not prefix:\n            return f"state:{found.pop()}"',
        "if False:\n            pass",
        T_ER,
    ),
    Mutant(
        ER_RULES,
        "return len(differ) == 1 and _jaro_winkler(*differ[0]) < SIBLING_JW",
        "return len(differ) == 1",
        T_ER,
    ),
    Mutant(ER_RULES, "if len(ta) != len(tb) or len(ta) < 2:", "if len(ta) != len(tb):", T_ER),
    Mutant(ER_RULES, "    ) and not siblings(a, b)  # fmt: skip", "    )  # fmt: skip", T_ER),
    Mutant(ER_CLUSTER, "if check_siblings and any(", "if False and any(", T_ER),
    Mutant(ER_RULES, "if len({d.canonical for d in found}) != 1:", "if not found:", T_ER),
    Mutant(ER_RULES, " and not lists_bodies(r.name):  # a list declares", ":  # a list declares", T_ER),
    Mutant(
        ER_RULES, "chain(s for s in sets if small < s) and chain(s for s in sets if s < large)", "True", T_ER
    ),
    Mutant(
        ER_RULES, "return found if found and found <= PORTFOLIO_WORDS else None", "return found or None", T_ER
    ),
    Mutant(ER_RULES, 'or " of " in f" {rest} ":', ":", T_ER),
    Mutant(
        ER_RULES,
        "method = EXACT_METHOD if same_name(a, b) else CANONICAL_METHOD",
        "method = EXACT_METHOD",
        T_ER,
    ),
    Mutant(
        ER_SAMPLE,
        "stratum = EXACT_STRATUM if p.method == EXACT_METHOD else RULE_STRATUM",
        "stratum = EXACT_STRATUM",
        T_ER,
    ),
    Mutant(
        ER_SAMPLE,
        "members = [m for m in strata[name] if pair_id(m[0], m[1]) not in outside]",
        "members = strata[name]",
        T_ER,
    ),
    Mutant(
        ER_RUN,
        "records, pairs, sizes=CURRENT.sizes, seed=CURRENT.seed, outside=development",
        "records, pairs, sizes=CURRENT.sizes, seed=CURRENT.seed",
        T_ER,
    ),
    Mutant(ER_MODEL, "if any(f <= 1 for f in subset):", "if False:", T_ER),
    Mutant(ER_RECORDS, '"abbrevs": abbrevs or None,', '"abbrevs": abbrevs,', T_ER),
    Mutant(ER_RECORDS, "?m kgl:resolvedTo ?o ; kgl:matchMethod ?method .", "?m kgl:resolvedTo ?o .", T_ER),
    Mutant(ER_RECORDS, "FILTER(?method IN (", "FILTER(?method NOT IN (", T_ER),
    Mutant(
        ER_RECORDS,
        "for org in (o for o in registry.organisations if o.entity_resolution):",
        "for org in registry.organisations:",
        T_ER,
    ),
    Mutant(
        ER_RECORDS,
        '"country_key": self.country if _specific(self.country) else None,',
        '"country_key": self.country,',
        T_ER,
    ),
    Mutant(CLI, "sample_id=sample.sample_id", "sample_id=er.CURRENT.sample_id", T_ER),
    Mutant(EVAL, 'if row.get("sample_id") != sample_id:', "if False:", T_EVAL),
    Mutant(EVAL, 'if row.get("label") not in LABELS:', "if False:", T_EVAL),
    Mutant(EVAL, "if key in seen:", "if False:", T_EVAL),
    Mutant(EVAL, 'return None if unsure == "drop" else unsure', "return None", T_EVAL),
    Mutant(EVAL, "weight = members[0][0].stratum_size / len(members)", "weight = 1.0", T_EVAL),
    Mutant(EVAL, 'fn += weight * (not said and label == "same")', 'fn += weight * (label == "same")', T_EVAL),
    Mutant(EVAL, "k=len(strata[name])", "k=1", T_EVAL),
    Mutant(EVAL, "if not any(not m.predicted_same for m in members):", "if False:", T_EVAL),
    Mutant(EVAL, "min(1.0, 3 / len(members))", "3 / len(members)", T_EVAL),
    Mutant(EVAL, "/ (n * n)", "/ n", T_EVAL),
    Mutant(EVAL, "if it.stratum == er.EXACT_STRATUM:", "if False:", T_EVAL),
    Mutant(EVAL, "return stratum != er.EXACT_STRATUM", "return True", T_EVAL),
    Mutant(EVAL, "return stratum not in er.UNSCORED", "return True", T_EVAL),
    Mutant(EVAL, ' or counts["different"] < ENOUGH_DIFFERENT', "", T_EVAL),
    # unsure bounds in every section of the report (D-013 results), and an unknown mode refused
    Mutant(
        EVAL,
        '"unsure_as_same": estimate(items, unsure="same", **options)',
        '"unsure_as_same": estimate(items, unsure="same")',
        T_EVAL,
    ),
    Mutant(
        EVAL,
        '"unsure_as_different": estimate(items, unsure="different", **options)',
        '"unsure_as_different": estimate(items, unsure="same", **options)',
        T_EVAL,
    ),
    Mutant(EVAL, '    if unsure not in ("drop", "same", "different"):', "    if False:", T_EVAL),
    Mutant(CLI, '        if report["labels"]["unsure"]:', "        if False:", T_ER),
    Mutant(CLI, '            ways = ("same", "different")', '            ways = ("different", "same")', T_ER),
    Mutant(ER_PAGE, "    if unsure and isinstance(bound, dict)", "    if isinstance(bound, dict)", T_ER_PAGE),
    Mutant(ER_PAGE, '{bound["recall"]:.0%}', '{head["recall"]:.0%}', T_ER_PAGE),
    Mutant(DIST, ' or fnmatch("/" + name, p)', "", ("tests/test_check_dist.py",)),
    Mutant(DIST, "if not any(fnmatch(n, g) for n in names)", "if False", ("tests/test_check_dist.py",)),
    Mutant(DIST, '    "*/data/interim/*",  # the local chunk lists\n', "", ("tests/test_check_dist.py",)),
    Mutant(
        DIST,
        '"*/documents/text/*",  # local-use document text (DATA_SOURCES.md section 2a)',
        "",
        ("tests/test_check_dist.py",),
    ),
    Mutant(DIST, '    "*/labels/*",  # labelling workspaces\n', "", ("tests/test_check_dist.py",)),
    Mutant(DIST, '    "*/.100x/*",\n', "", ("tests/test_check_dist.py",)),
    Mutant(DIST, '[i.removeprefix("/") for i in', "[i for i in", ("tests/test_check_dist.py",)),
    Mutant(DIST, '    "data/enrich/baseline.jsonl",\n', "", ("tests/test_check_dist.py",)),
    Mutant(JS_TERMS, " || c === 0xfffe || c === 0xffff)", ")", T_PARITY),
    # semantic enrichment (D-014): frame, matcher, key, published links, spot-check, graph, CLI
    Mutant(ENRICH, "        if digest != pinned:", "        if False:", T_ENRICH),
    Mutant(ENRICH, "        if not path.is_file():", "        if False:", T_ENRICH),
    Mutant(
        ENRICH,
        '    if wrong:\n        msg = f"{folder} is not',
        '    if False:\n        msg = f"{folder} is not',
        T_ENRICH,
    ),
    Mutant(
        ENRICH,
        'f"{name}: expected sha256 {pinned}, found {digest}"',
        'f"{name}: expected sha256 {pinned}"',
        T_ENRICH,
    ),
    Mutant(ENRICH, "MODEL_SOURCE.replace('/', '--')", "MODEL_SOURCE", T_ENRICH),
    Mutant(CLI, "except enrich.ModelMismatchError as exc:", "except LookupError as exc:", T_ENRICH),
    Mutant(ENRICH, 'and len(str(r["code"])) == 5', "", T_ENRICH),
    Mutant(
        ENRICH,
        "    return DEV if h < DEV_SHARE else TEST",
        "    return TEST if h < DEV_SHARE else DEV",
        T_ENRICH,
    ),
    Mutant(ENRICH, "if t.level == 3 and t.code not in GRAB_BAGS), key", "if t.level == 3), key", T_ENRICH),
    Mutant(ENRICH, "if t is None or (t.level == 3 and t.code in GRAB_BAGS):", "if t is None:", T_ENRICH),
    Mutant(ENRICH, "not any(t.level == 5 and t.category == head for t in tgts.values())", "True", T_ENRICH),
    Mutant(ENRICH, "    return exact, (c1 if c1 == c2 else UNSURE)", "    return exact, c1", T_ENRICH),
    Mutant(ENRICH, '        if k["label"] != UNSURE:', "        if True:", T_ENRICH),
    Mutant(ENRICH, "            if p != NONE:", "            if True:", T_ENRICH),
    Mutant(ENRICH, '            if k["category"] != NONE:', "            if True:", T_ENRICH),
    Mutant(ENRICH, "        if got != want:", "        if False:", T_ENRICH),
    Mutant(
        ENRICH,
        "return (first, AGREED) if first != UNSURE else (NONE, NO_LINK)",
        "return (first, AGREED)",
        T_ENRICH,
    ),
    Mutant(ENRICH, "    if c1 == c2 and c1 not in GRAB_BAGS:", "    if c1 == c2:", T_ENRICH),
    Mutant(ENRICH, "    if c1 != c2 and group(c1, tgts) == group(c2, tgts):", "    if c1 != c2:", T_ENRICH),
    Mutant(
        ENRICH,
        "    if c1 != c2 and group(c1, tgts) == group(c2, tgts):",
        "    if group(c1, tgts) == group(c2, tgts):",
        T_ENRICH,
    ),
    Mutant(
        ENRICH,
        "    if not (folder / LINKS).is_file():",
        "    if not (folder / PREDICTIONS).is_file():",
        T_ENRICH,
    ),
    Mutant(
        ENRICH,
        'json.dumps(sorted((r["concept"], r["label"]) for r in links)',
        'json.dumps([(r["concept"], r["label"]) for r in links]',
        T_ENRICH,
    ),
    Mutant(
        ENRICH,
        '    written = [r for r in links if r["label"] != NONE]',
        "    written = list(links)",
        T_ENRICH,
    ),
    Mutant(ENRICH, "    for r in drawn[:n]:", "    for r in drawn[: n + 1]:", T_ENRICH),
    Mutant(ENRICH, "f\"{seed}|spot|{r['concept']}\"", "f\"|spot|{r['concept']}\"", T_ENRICH),
    Mutant(
        ENRICH,
        '"close match" if t.level == 5 else "broad match"',
        '"broad match" if t.level == 5 else "close match"',
        T_ENRICH,
    ),
    Mutant(
        ENRICH,
        '        if d is None or c.get("sample_id") != d["sample_id"]:',
        "        if d is None:",
        T_ENRICH,
    ),
    Mutant(ENRICH, '        if c.get("link") != d["link"]:', "        if False:", T_ENRICH),
    Mutant(ENRICH, '        if c.get("verdict") not in VERDICTS:', "        if False:", T_ENRICH),
    Mutant(ENRICH, '        if d["concept"] in seen:', "        if False:", T_ENRICH),
    Mutant(ENRICH, '"complete": len(seen) == len(drawn)', '"complete": True', T_ENRICH),
    Mutant(ENRICH, 'tally["correct"] + tally["wrong"])', "len(seen))", T_ENRICH),
    Mutant(
        CLI,
        "    if any((enrich.gold_dir(enrich.TEST, folder) / r).is_file() for r in enrich.ROUNDS):",
        "    if False:",
        T_ENRICH,
    ),
    Mutant(CLI, "    if (folder / enrich.PREDICTIONS).is_file() and (", "    if False and (", T_ENRICH),
    Mutant(CLI, "        keys += key\n", "        keys = key\n", T_ENRICH),
    Mutant(CLI, "    if len(links) < len(items):", "    if False:", T_ENRICH),
    Mutant(CLI, '"done" if result["complete"] else "partial"', '"done"', T_ENRICH),
    Mutant(
        CLI,
        'enrich.evaluate([p for p in preds if p["concept"] in mine], key, tgts)',
        "enrich.evaluate(preds, key, tgts)",
        T_ENRICH,
    ),
    Mutant(
        BUILD, "if label != enrich.NONE and KGV[cid] in self.defined]", "if label != enrich.NONE]", T_ENRICH
    ),
    Mutant(
        BUILD,
        "        if not written:\n            return",
        "        if False:\n            return",
        T_ENRICH,
    ),
    Mutant(BUILD, "SKOS.closeMatch if target.level == 5 else SKOS.broadMatch", "SKOS.closeMatch", T_ENRICH),
    Mutant(
        BUILD,
        "                if head != t.code and head in groups:",
        "                if head != t.code:",
        T_ENRICH,
    ),
    Mutant(BUILD, "            self._dac_concept(target, targets)\n", "", T_ENRICH),
    Mutant(
        PIPE,
        "        links, targets = enrich.frozen_links(where.enrich_dir)",
        "        links, targets = {}, None",
        T_PIPE,
    ),
    Mutant(SPOT, "    if (r.link !== links[r.concept]) throw", "    if (false) throw", T_SPOT),
    Mutant(SPOT, "    if (seen.has(r.concept)) throw", "    if (false) throw", T_SPOT),
    Mutant(SPOT, "    else if (incoming.checked_at > mine.checked_at)", "    else if (true)", T_SPOT),
    Mutant(SPOT, "link: it.link, verdict: c.verdict", "link: it.target_name, verdict: c.verdict", T_SPOT),
    Mutant(SPOT, "connect-src 'none'", "connect-src *", T_SPOT),
    # the document corpus (D-015): chunker, fetcher, corpus run, graph, pipeline, leak check
    Mutant(CHUNKS, '.replace("\\r\\n", "\\n").replace("\\r", "\\n")', '.replace("\\r", "\\n")', T_CHUNKS),
    Mutant(CHUNKS, 'unicodedata.normalize("NFC",', 'unicodedata.normalize("NFD",', T_CHUNKS),
    Mutant(
        CHUNKS,
        'f"{doc}|{NORMALISER}|{CHUNKER}|{start}|{end}"',
        'f"{doc}|{NORMALISER}|{start}|{end}"',
        T_CHUNKS,
    ),
    Mutant(CHUNKS, "            cut += 1  # after the full stop", "            cut += 0", T_CHUNKS),
    Mutant(
        CHUNKS,
        "        short = bool(out) and out[-1][1] - out[-1][0] < MIN_SPAN",
        "        short = False",
        T_CHUNKS,
    ),
    Mutant(CHUNKS, " <= TARGET and a not in sections)", " <= TARGET)", T_CHUNKS),
    Mutant(CHUNKS, "    if len(out) > 1 and out[-1][1] - out[-1][0] < MIN_SPAN:", "    if False:", T_CHUNKS),
    Mutant(
        CHUNKS,
        "    if not open_text and out and out[0][1] - out[0][0] < MIN_SPAN:",
        "    if False:",
        T_CHUNKS,
    ),
    Mutant(CHUNKS, " if repeats[name] <= MAX_REPEATS]", "]", T_CHUNKS),
    Mutant(CHUNKS, "not (number.isdigit() and int(number) > MAX_PARAGRAPH_NUMBER)", "True", T_CHUNKS),
    Mutant(CHUNKS, "            and not title[-1][-1].isdigit()\n", "\n", T_CHUNKS),
    Mutant(CHUNKS, " and letters >= 3 * words", "", T_CHUNKS),
    Mutant(CHUNKS, "if text[i].isspace()), default=-1)", 'if text[i] == " "), default=-1)', T_CHUNKS),
    Mutant(CHUNKS, 'line.endswith((".", ",", ";", ":"))', 'line.endswith((".", ",", ";"))', T_CHUNKS),
    Mutant(
        CHUNKS, r'r"^(?P<number>(?:[IVX]{1,5}|[A-H])\.|', r'r"^(?P<number>(?:[IVX]{1,5}|[A-H])\.?|', T_CHUNKS
    ),
    Mutant(WDS, '    if int(data.get("total", 0)) > len(docs):', "    if False:", T_DOCS),
    Mutant(
        WDS,
        'if project not in str(d.get("projectid") or "").split(","):',
        'if project not in str(d.get("projectid")):',
        T_DOCS,
    ),
    Mutant(WDS, "        if d.language != LANGUAGE or not d.text_url:", "        if not d.text_url:", T_DOCS),
    Mutant(
        WDS,
        "        if d.language != LANGUAGE or not d.text_url:",
        "        if d.language != LANGUAGE:",
        T_DOCS,
    ),
    Mutant(WDS, "if key not in best or rank > (", "if key not in best or rank < (", T_DOCS),
    Mutant(
        WDS,
        "    if key in cache:\n        return parse_metadata",
        "    if False:\n        return parse_metadata",
        T_DOCS,
    ),
    Mutant(
        WDS,
        "    docs = parse_metadata(response.body, project)\n"
        "    cache.put(key, response, source=SOURCE, licence=TERMS)\n",
        "    cache.put(key, response, source=SOURCE, licence=TERMS)\n"
        "    docs = parse_metadata(response.body, project)\n",
        T_DOCS,
    ),
    Mutant(WDS, '    if "html" in response.content_type.lower():', "    if False:", T_DOCS),
    Mutant(
        DOCS,
        "        except UpstreamChangedError as exc:\n            out.changed[key] = str(exc)\n",
        "",
        T_DOCS,
    ),
    Mutant(
        DOCS,
        "not self.missing and not self.failed and not self.changed",
        "not self.missing and not self.failed",
        T_DOCS,
    ),
    Mutant(WDS, '        if not str(d.get("id") or "").isdigit():', "        if False:", T_DOCS),
    Mutant(
        WDS,
        'if not isinstance(data, dict) or not isinstance(data.get("documents") or {}, dict):',
        "if False:",
        T_DOCS,
    ),
    Mutant(WDS, '"display_title", "projectid",\n)', '"display_title", "projectid", "authr",\n)', T_DOCS),
    Mutant(
        DOCS, "        if client is None and key in known and key not in cache:", "        if False:", T_DOCS
    ),
    Mutant(
        DOCS,
        '            out.unavailable[key] = f"blocked: {exc}"',
        "            out.missing.append(key)",
        T_DOCS,
    ),
    Mutant(
        DOCS,
        '            out.unavailable[key] = f"not found: {exc}"',
        "            out.missing.append(key)",
        T_DOCS,
    ),
    Mutant(DOCS, '            if (text or "").strip():', "            if True:", T_DOCS),
    Mutant(DOCS, "        return not self.missing and not self.failed", "        return True", T_DOCS),
    Mutant(
        DOCS, "        return not self.missing and not self.failed", "        return not self.missing", T_DOCS
    ),
    Mutant(
        DOCS,
        "        except (FetchError, CacheCorruptError, ValueError) as exc:",
        "        except FetchError as exc:",
        T_DOCS,
    ),
    Mutant(DOCS, "        except MissingFromCacheError:", "        except LookupError:", T_DOCS),
    Mutant(BUILD, "        if project not in projects:", "        if False:", T_DOCS),
    Mutant(BUILD, "        if doc not in self.defined:  # a document shared", "        if True:  #", T_DOCS),
    Mutant(BUILD, "Literal(text[c.start : c.end])", "Literal(text)", T_DOCS),
    Mutant(BUILD, 'CHUNK[f"{slug(doc_id)}-{chunk_id}"]', "CHUNK[chunk_id]", T_DOCS),
    Mutant(
        BUILD,
        'self._document(g, project, doc, r.doc_type, "local-use")',
        'self._document(g, project, doc, r.doc_type, "open")',
        T_DOCS,
    ),
    Mutant(
        BUILD,
        '        g.add((doc, DCTERMS.license, URIRef(str(entry["licence"]))))',
        "        g.add((doc, DCTERMS.license, URIRef(wds.TERMS)))",
        T_DOCS,
    ),
    Mutant(PIPE, "            manifest |= listed\n", "", T_DOCS),
    Mutant(
        PIPE,
        "            if clash := sorted(manifest.keys() & listed.keys()):",
        "            if clash := []:",
        T_DOCS,
    ),
    Mutant(
        PIPE,
        "            open_text=documents.open_texts(t.worldbank, t.iati),",
        "            open_text=(),",
        T_DOCS,
    ),
    Mutant(CLI, "    if not corpus.complete:", "    if False:", T_DOCS),
    Mutant(OVERLAP, r'WORD = re.compile(r"[^\W_]+")', r'WORD = re.compile(r"\w+")', T_OVERLAP),
    Mutant(OVERLAP, "unescape(text)).casefold())", "unescape(text)))", T_OVERLAP),
    Mutant(OVERLAP, 'unicodedata.normalize("NFKC", unescape(text))', "unescape(text)", T_OVERLAP),
    Mutant(
        OVERLAP,
        'WORD.findall(unicodedata.normalize("NFKC", unescape(text))',
        'WORD.findall(unicodedata.normalize("NFKC", text)',
        T_OVERLAP,
    ),
    Mutant(OVERLAP, 'chr(int(m[1], 16)) if m[1] else " "', '" "', T_OVERLAP),
    Mutant(OVERLAP, "        if not value.startswith(URL):", "        if True:", T_OVERLAP),
    Mutant(OVERLAP, '    if path.endswith(".json"):', "    if False:", T_OVERLAP),
    Mutant(OVERLAP, '    if b"\\x00" in data:', "    if False:", T_OVERLAP),
    Mutant(OVERLAP, 'if data.startswith((b"\\xff\\xfe", b"\\xfe\\xff")):', "if False:", T_OVERLAP),
    Mutant(OVERLAP, "        at += [n] * len(found)", "        at += [first] * len(found)", T_OVERLAP),
    Mutant(OVERLAP, "            self.binary.append(name)", "            pass", T_OVERLAP),
    Mutant(OVERLAP, "    for i in range(len(ws) - n + 1):", "    for i in range(len(ws) - n):", T_OVERLAP),
    Mutant(OVERLAP, "            if k not in skipped:", "            if True:", T_OVERLAP),
    Mutant(OVERLAP, "(INDEX_FIELDS if path == INDEX else frozenset())", "INDEX_FIELDS", T_OVERLAP),
    Mutant(OVERLAP, "            seen.pop(s, None)", "            pass", T_OVERLAP),
    Mutant(
        OVERLAP, '"--cached", "--others", "--exclude-standard"', '"--cached", "--exclude-standard"', T_OVERLAP
    ),
    Mutant(OVERLAP, "        if path.stat().st_size > MAX_BYTES:", "        if False:", T_OVERLAP),
    Mutant(CLI, "    return 1 if found else 0", "    return 0", T_OVERLAP),
    # ---------------------------------------------------------------- the cross-source census (D-018)
    Mutant(CENSUS, "        if a.publisher == b.publisher:\n            continue", "        pass", T_CENSUS),
    Mutant(
        CENSUS,
        "abs((a.day - b.day).days) <= WINDOW_DAYS",
        "abs((a.day - b.day).days) < WINDOW_DAYS",
        T_CENSUS,
    ),
    Mutant(CENSUS, "    if not a.countries & b.countries:\n        return False", "", T_CENSUS),
    Mutant(CENSUS, "if block and a.words & b.words:", "if a.words & b.words:", T_CENSUS),
    Mutant(
        CENSUS,
        "if block and (b.publisher in a.named_publishers",
        "if (b.publisher in a.named_publishers",
        T_CENSUS,
    ),
    Mutant(CENSUS, "or a.publisher in b.named_publishers):", "):", T_CENSUS),
    Mutant(CENSUS, "if _cites(a, b) or _cites(b, a):", "if _cites(a, b):", T_CENSUS),
    Mutant(CENSUS, '_PNUMBER = re.compile(r"\\bP\\d{6}\\b")', '_PNUMBER = re.compile(r"P\\d{6}")', T_CENSUS),
    Mutant(
        CENSUS, "if len(w) >= 3 and w not in STOP_WORDS", "if len(w) >= 2 and w not in STOP_WORDS", T_CENSUS
    ),
    Mutant(
        CENSUS,
        "        elif block:\n            pool.append",
        "        else:\n            pool.append",
        T_CENSUS,
    ),
    Mutant(CENSUS, "if rng.random() < 0.5:", "if False:", T_CENSUS),
    Mutant(CENSUS, "if len(text) <= DESCRIPTION_CHARS", "if True", T_CENSUS),
    Mutant(CENSUS, 'if first == second == "same":', 'if first == "same":', T_CENSUS),
    Mutant(CENSUS, 'if first == second == "different":', 'if second == "different":', T_CENSUS),
    Mutant(CENSUS, "if item in got:", "if False:", T_CENSUS),
    Mutant(CENSUS, "not 1 <= conf <= 5", "not 1 <= conf <= 6", T_CENSUS),
    Mutant(CENSUS, 'if not str(row.get("reason") or "").strip():', "if False:", T_CENSUS),
    Mutant(
        CENSUS,
        'key=lambda r: (-r["shared_words"], order[r["pair"]])',
        'key=lambda r: (r["shared_words"], order[r["pair"]])',
        T_CENSUS,
    ),
    Mutant("src/kglab/cli.py", "if census.rated():", "if False:", T_CENSUS),
    # ---------------------------------------------------------------- the recall addendum (D-019)
    Mutant(ADDENDUM, "if lo <= jaccard < hi:", "if lo < jaccard <= hi:", T_ADDENDUM),
    Mutant(ADDENDUM, 'same = fa["country_key"] is not None and ', "same = ", T_ADDENDUM),
    Mutant(
        ADDENDUM,
        "key=lambda k: (-(quotas[k] - out[k]), k)",
        "key=lambda k: ((quotas[k] - out[k]), k)",
        T_ADDENDUM,
    ),
    Mutant(
        ADDENDUM,
        "key=lambda k: (-(quotas[k] - out[k]), k)",
        "key=lambda k: (-(quotas[k] - out[k]), -ord(k[0]))",
        T_ADDENDUM,
    ),
    Mutant(ADDENDUM, "return {k: min(v, sizes[k]) for", "return {k: v for", T_ADDENDUM),
    Mutant(ADDENDUM, "if pair_id(a, b) not in development)", ")", T_ADDENDUM),
    Mutant(ADDENDUM, "        if pair_id(a, b) not in drawn_before:\n", "        if True:\n", T_ADDENDUM),
    Mutant(ADDENDUM, 'rng = random.Random(f"{SEED}-{name}")', "rng = random.Random(SEED)", T_ADDENDUM),
    Mutant(ADDENDUM, '        row.pop("repeat")', "        pass", T_ADDENDUM),
    Mutant(ADDENDUM, 'return sorted(folder.glob("rounds/*/sheet-*.jsonl"))', "return []", T_ADDENDUM),
    Mutant(ADDENDUM, "    return out + sorted(extra)", "    return out", T_ADDENDUM),
    Mutant(CLI, "    if addendum.rated(folder):", "    if False:", T_ADDENDUM),
    # -------------------------------------------------------- the addendum's key and estimates (D-019)
    Mutant(ERADD, "    if not files:", "    if False:", T_ERADD),
    Mutant(ERADD, '            if row["pair_id"] in got:', "            if False:", T_ERADD),
    Mutant(ERADD, "    if missing or extra:", "    if missing:", T_ERADD),
    Mutant(ERADD, "    if set(row) != FIELDS:", "    if not set(row) >= FIELDS:", T_ERADD),
    Mutant(ERADD, '(row["labeller"] == labeller,', "(True,", T_ERADD),
    Mutant(ERADD, '(bool(str(row["note"]).strip()),', '(bool(str(row["note"])),', T_ERADD),
    Mutant(
        ERADD,
        'one[pid]["label"] if one[pid]["label"] == two[pid]["label"] else "unsure"',
        'one[pid]["label"]',
        T_ERADD,
    ),
    Mutant(ERADD, "            continue  # census in the addendum", "            pass", T_ERADD),
    Mutant(ERADD, "and cell != DRAWN_BY_D013", "", T_ERADD),
    Mutant(
        ERADD,
        "            if all_said:\n                share = 1.0",
        "            if False:\n                share = 1.0",
        T_ERADD,
    ),
    Mutant(ERADD, "elif not any_said or s == 0:", "elif s == 0:", T_ERADD),
    Mutant(
        ERADD,
        "return float(size * (1 - (1 - level) ** (1 / n)))",
        "return float(size * (1 - level ** (1 / n)))",
        T_ERADD,
    ),
    Mutant(ERADD, "    if not drawn or missed:", "    if not drawn or seen:", T_ERADD),
    Mutant(
        ERADD,
        'missed = sum(label == "same" and not it.predicted_same',
        'missed = sum(label == "same"',
        T_ERADD,
    ),
    Mutant(ERADD, "for name in rng.choices(names, k=len(names))", "for name in names", T_ERADD),
    Mutant(CLI, "    if args.key:\n        return _addendum_key()", "", T_ERADD),
    # ---------------------------------------------------------------- the census summary (D-018)
    Mutant(
        CENSUS,
        'names = "-".join(sorted((_publisher(r["left"]), _publisher(r["right"]))))',
        'names = "-".join((_publisher(r["left"]), _publisher(r["right"])))',
        T_CENSUS,
    ),
    Mutant(
        CENSUS,
        '        parent[find(r["left"])] = find(r["right"])',
        '        find(r["left"]), find(r["right"])',
        T_CENSUS,
    ),
    Mutant(CENSUS, "at_most(mid) > 0.05", "at_most(mid) > 0.025", T_CENSUS),
    Mutant(CENSUS, "for k in range(found + 1))", "for k in range(found))", T_CENSUS),
    Mutant(
        CENSUS,
        '"matches_missed_at_most": round(pool * rate, 1)',
        '"matches_missed_at_most": round(rate, 1)',
        T_CENSUS,
    ),
    Mutant(CLI, "overlap.staged_files(paths.REPO) if args.staged else", "", T_OVERLAP),
    Mutant(OVERLAP, 'if stage == "0" and mode != "160000":', 'if mode != "160000":', T_OVERLAP),
    Mutant(OVERLAP, 'if stage == "0" and mode != "160000":', 'if stage == "0":', T_OVERLAP),
    Mutant(OVERLAP, "        if int(listed) > MAX_BYTES:", "        if False:", T_OVERLAP),
    Mutant(
        OVERLAP, "        at = header_end + 1 + size + 1", "        at = header_end + 1 + size", T_OVERLAP
    ),
    # ---------------------------------------------------------------- kglab doctor: the leak-check guard
    Mutant(
        DOCTOR, "folder.is_dir() and any(p.is_file() for p in folder.iterdir())", "folder.is_dir()", T_DOCTOR
    ),
    Mutant(DOCTOR, "    if not corpus_present(corpus):", "    if False:", T_DOCTOR),
    Mutant(DOCTOR, "    return root / out", '    return root / ".git" / "hooks"', T_DOCTOR),
    Mutant(DOCTOR, "    if not path.is_file():", "    if False:", T_DOCTOR),
    Mutant(DOCTOR, "if PRE_COMMIT_MARK not in text or args is None:", "if args is None:", T_DOCTOR),
    Mutant(
        DOCTOR,
        '{f"--config={CONFIG}", f"--hook-type={hook_type}"} <=',
        '{f"--hook-type={hook_type}"} <=',
        T_DOCTOR,
    ),
    Mutant(
        DOCTOR, '{f"--config={CONFIG}", f"--hook-type={hook_type}"} <=', '{f"--config={CONFIG}"} <=', T_DOCTOR
    ),
    Mutant(DOCTOR, "if not (interpreter and Path(interpreter).is_file()) and which", "if which", T_DOCTOR),
    Mutant(DOCTOR, 'and which("pre-commit") is None:', "and False:", T_DOCTOR),
    Mutant(DOCTOR, '    if which("gitleaks") is None:', "    if False:", T_DOCTOR),
    Mutant(DOCTOR, '    if which("uv") is None:', "    if False:", T_DOCTOR),
    Mutant(DOCTOR, "    if code != 0:", "    if False:", T_DOCTOR),
    Mutant(DOCTOR, '["uv", "lock", "--check", "--offline"]', '["uv", "lock", "--check"]', T_DOCTOR),
    Mutant(DOCTOR, "(gitleaks_problem(which), lock_problem(root, which, run))", "()", T_DOCTOR),
    Mutant(
        DOCTOR, "    return [p for t in HOOK_TYPES if", "    return [p for t in HOOK_TYPES[:1] if", T_DOCTOR
    ),
    Mutant(CLI, "    if found:\n        return 1\n", "", T_DOCTOR),
    Mutant(
        ER_APPLY,
        "key=lambda r: (-r.mentions, r.record_id))",
        "key=lambda r: (r.mentions, r.record_id))",
        T_ER_APPLY,
    ),
    Mutant(ER_APPLY, "key=lambda r: (-r.mentions, r.record_id))", "key=lambda r: r.record_id)", T_ER_APPLY),
    Mutant(
        ER_APPLY,
        "return (-p.match_probability, _RANK.get(p.method, len(_RANK)), -weight, partner)",
        "return (-p.match_probability, -weight, partner)",
        T_ER_APPLY,
    ),
    Mutant(
        ER_APPLY,
        "return (-p.match_probability, _RANK.get(p.method, len(_RANK)), -weight, partner)",
        "return (-p.match_probability, _RANK.get(p.method, len(_RANK)), weight, partner)",
        T_ER_APPLY,
    ),
    Mutant(
        ER_APPLY,
        "return (-p.match_probability, _RANK.get(p.method, len(_RANK)), -weight, partner)",
        "return (_RANK.get(p.method, len(_RANK)), -weight, partner)",
        T_ER_APPLY,
    ),
    Mutant(ER_APPLY, "in cluster - {record}", "not in ()", T_ER_APPLY),
    Mutant(ER_APPLY, "        if registry:\n", "        if False:\n", T_ER_APPLY),
    Mutant(ER_APPLY, "        if len(registry) > 1:", "        if False:", T_ER_APPLY),
    Mutant(
        ER_APPLY, "{_label(r) for r in mentioned} - {label})", "{_label(r) for r in mentioned})", T_ER_APPLY
    ),
    Mutant(ER_APPLY, "                if len(group) > 1:", "                if False:", T_ER_APPLY),
    Mutant(
        ER_APPLY,
        "Resolution(organisation, UNMERGED_METHOD, _ONE)",
        "Resolution(organisation, UNMERGED_METHOD, Decimal(0))",
        T_ER_APPLY,
    ),
    Mutant(ER_APPLY, "if r.organisation is None]", "]", T_ER_APPLY),
    Mutant(ER_APPLY, "    if set(by_id) != set(clusters):", "    if False:", T_ER_APPLY),
    Mutant(
        ER_APPLY, "    if not all((er_dir / name).exists() for name in FILES):", "    if False:", T_ER_APPLY
    ),
    Mutant(BUILD, "            links |= self._applied(g, applied)", "            pass", T_ER_APPLY),
    Mutant(
        BUILD,
        "country = countries[0] if len(countries) == 1 else (MULTI if countries else NONE)",
        "country = MULTI if countries else NONE",
        T_ER_APPLY,
    ),
    Mutant(
        BUILD,
        "for mention in sorted(self.mentions.keys() - self.resolutions.keys()):",
        "for mention in sorted(self.mentions.keys()):",
        T_ER_APPLY,
    ),
    Mutant(
        BUILD,
        "SKOS.prefLabel, Literal(o.label, lang=UNDETERMINED)",
        "SKOS.prefLabel, Literal(o.label, lang=EN)",
        T_ER_APPLY,
    ),
    Mutant(BUILD, "            if r is None:\n", "            if False:\n", T_ER_APPLY),
    # ---------------------------------------------------------------- the gold dataset (D-022)
    Mutant(GOLD, "if _graph_of(q) not in EXCLUDED and _graph_of(q) !=", "if _graph_of(q) !=", T_GOLD),
    Mutant(GOLD, "    dropped = EXCLUDED | only_excluded", "    dropped = only_excluded", T_GOLD),
    Mutant(GOLD, "if graphs <= EXCLUDED}", "if False}", T_GOLD),
    Mutant(GOLD, "    if missing := triples - er:", "    if False:", T_GOLD),
    Mutant(GOLD, "    if extra := built - triples:", "    if False:", T_GOLD),
    Mutant(GOLD, "t.object.value in EXACT_METHODS", "t.object.value not in EXACT_METHODS", T_GOLD),
    Mutant(GOLD, "    if other := sorted(", "    if False and sorted(", T_GOLD),
    Mutant(GOLD, "(SERVICE|BASE|LOAD|", "(LOAD|", T_GOLD),
    Mutant(GOLD, "named |= {iri + m for m in local.findall(body)}", "named |= set()", T_GOLD),
    Mutant(GOLD, "    text = _STRING.sub('\"\"', sparql)", "    text = sparql", T_GOLD),
    Mutant(GOLD, 'if digest != report.get("kg_nquads_sha256"):', "if False:", T_GOLD),
    Mutant(GOLD, "into=GOLD_INFERRED)", "into=str(ER_GRAPH))", T_GOLD),
    # the DAC concepts no record uses are dropped (D-027, B4)
    Mutant(GOLD, "        and q.subject.value in used\n", "        and False\n", T_GOLD),
    Mutant(GOLD, "    return frozenset(named - used_dac(quads))", "    return frozenset()", T_GOLD),
    Mutant(GOLD, "store.extend(q for q in kept if not names_unused(q))", "store.extend(kept)", T_GOLD),
    Mutant(GOLD, '"unused_dac_quads_dropped": len(dropped),', '"unused_dac_quads_dropped": 0,', T_GOLD),
    Mutant(GOLD, "    if unused := sorted(unused_dac(list(store))):", "    if unused := []:", T_GOLD),
    Mutant(MAT, "    graph = ox.NamedNode(into)", "    graph = ox.NamedNode(str(INFERRED_GRAPH))", T_GOLD),
    Mutant(
        CLI,
        'same = target.is_file() and target.read_text(encoding="utf-8") == text\n'
        "        print(\n            line",
        "same = target.is_file()\n        print(\n            line",
        T_GOLD,
    ),
    # ---------------------------------------------------------------- the dev-country draw (D-022)
    Mutant(
        CLI,
        'if not p.is_file() or p.read_text(encoding="utf-8") != body]',
        "if not p.is_file()]",
        T_FZC,
    ),
    Mutant(FZC, "if not SHARE_LOW * total <= 100 * inside", "if not SHARE_LOW * total < 100 * inside", T_FZC),
    Mutant(FZC, "<= 100 * inside <= SHARE_HIGH * total:", "<= 100 * inside < SHARE_HIGH * total:", T_FZC),
    Mutant(
        FZC,
        "if 100 * touching > OPERATIONS_HIGH * ops:",
        "if 100 * touching >= OPERATIONS_HIGH * ops:",
        T_FZC,
    ),
    Mutant(FZC, "        if min(clusters.values()) < 1:", "        if False:", T_FZC),
    Mutant(
        FZC,
        "for c in records.values() if c and c <= chosen)",
        "for c in records.values() if c <= chosen)",
        T_FZC,
    ),
    Mutant(
        FZC,
        "for c in operation_countries if c & chosen)",
        "for c in operation_countries if c <= chosen)",
        T_FZC,
    ),
    Mutant(FZC, 'len({r["source"] for r in rows}) > 1', 'len({r["source"] for r in rows}) >= 1', T_FZC),
    Mutant(FZC, "if len(countries) == 1 and", "if", T_FZC),
    Mutant(FZC, "    return min(qualifying, key=", "    return max(qualifying, key=", T_FZC),
    Mutant(FZC, "        parent[find(left)] = find(right)", "        find(left)", T_FZC),
    Mutant(FZC, 'if r["decision"] == "accepted"', 'if r["decision"] != "rejected"', T_FZC),
    Mutant(FZC, "frozenset(r.project.countries) & study", "frozenset(r.project.countries)", T_FZC),
    Mutant(
        "src/kglab/feasibility/draw.py", 'f"{SEED}|{purpose}|{stable_id}"', 'f"{SEED}|{stable_id}"', T_FZC
    ),
    # ---------------------------------------------------------------- the split of an entity (D-022 F2)
    Mutant(
        FZS,
        "    return DEV if named and named <= dev else TEST",
        "    return DEV if named <= dev else TEST",
        T_FZS,
    ),
    Mutant(
        FZS,
        "    return DEV if named and named <= dev else TEST",
        "    return DEV if named & dev else TEST",
        T_FZS,
    ),
    Mutant(
        FZS, "    if seen == {DEV}:\n        return DEV", "    if DEV in seen:\n        return DEV", T_FZS
    ),
    Mutant(
        FZS, "    if seen == {TEST}:\n        return TEST", "    if TEST in seen:\n        return TEST", T_FZS
    ),
    Mutant(FZS, "    if not seen:\n        return TEST", "    if not seen:\n        return DEV", T_FZS),
    Mutant(
        FZS, "int(head, 16) % CONCEPT_DEV_MODULUS == 0", "int(head, 16) % CONCEPT_DEV_MODULUS != 0", T_FZS
    ),
    Mutant(
        FZS,
        '    head = digest(CONCEPT_PURPOSE, f"{scheme}:{code}")[:8]',
        "    head = digest(CONCEPT_PURPOSE, code)[:8]",
        T_FZS,
    ),
    Mutant(FZS, "adb[adb_activities[r]] if r in adb_activities else", "", T_FZS),
    Mutant(
        FZS,
        "        by_project.setdefault(project, set()).update(records[record])",
        "        by_project[project] = set(records[record])",
        T_FZS,
    ),
    Mutant(
        FZS,
        'if r.activity.source == "adb" and r.activity.parent_project',
        "if r.activity.parent_project",
        T_FZS,
    ),
    # -------------------------------------------------------- the build report's graph count (D-016 audit, 4)
    Mutant(PIPE, "if g.identifier != DEFAULT_GRAPH)", "if True)", T_PIPE),
    # ----------------------------------------------------------- the endpoint's Host check (D-016 audit, 14b)
    Mutant(SERVE, '            if host_allowed(self.headers.get("Host")):', "            if True:", T_SERVE),
    Mutant(
        SERVE, '    if name.lower() == "localhost":', '    if name.lower().startswith("localhost"):', T_SERVE
    ),
    Mutant(
        SERVE, '        if not bracket or (port and not port.startswith(":")):', "        if False:", T_SERVE
    ),
    Mutant(SERVE, "    if port and not (port.isascii() and port.isdigit()):", "    if False:", T_SERVE),
    Mutant(
        SERVE,
        "        def do_POST(self) -> None:\n            if self._foreign():\n                return\n",
        "        def do_POST(self) -> None:\n",
        T_SERVE,
    ),
    # ------------------------------------------------------------- enrichment coverage by use (D-016 audit 4)
    Mutant(ENRICH, 'for r in links if r["label"] != NONE}', "for r in links}", T_ENRICH),
    Mutant(ENRICH, 'if kind in ("all", c.kind)]', "if kind == c.kind]", T_ENRICH),
    Mutant(
        ENRICH,
        "hit = sum(c.uses for c in mine if c.id in linked)",
        "hit = sum(1 for c in mine if c.id in linked)",
        T_ENRICH,
    ),
    # ------------------------------------------------------------- the stand-ins for unverified layers (F1)
    Mutant(
        FZI,
        "rest = [q for q in er if ox.Triple(q.subject, q.predicate, q.object) not in exact]",
        "rest = er",
        T_FZI,
    ),
    Mutant(
        FZI,
        "elif q.predicate.value != _BROADER and subject != ENRICH_GRAPH:",
        "elif subject != ENRICH_GRAPH:",
        T_FZI,
    ),
    Mutant(FZI, "if size[clusters[record]] > 1)", "if size[clusters[record]] >= 1)", T_FZI),
    Mutant(FZI, "        materialise.materialise(store, into=GOLD_INFERRED)\n", "", T_FZI),
    Mutant(FZI, 'own = Item("er", item.id) if item.layer == "anchor" else item', "own = item", T_FZI + T_FZL),
    # a dropped DAC concept is a unit that comes with any decision reaching it (D-027, B4)
    Mutant(
        FZI, "        units = tuple(q for c in sorted(", "        units = () and tuple(q for c in (", T_FZI
    ),
    Mutant(
        FZI,
        "for t in (q.subject, q.object) if isinstance(t, ox.NamedNode) and t.value in dropped",
        "for t in (q.object, q.subject) if isinstance(t, ox.NamedNode) and t.value in dropped",
        T_FZI,
    ),
    Mutant(FZI, "                if parent in units:", "                if False:", T_FZI),
    Mutant(FZI, "                todo.extend(up[c])", "                pass", T_FZI),
    Mutant(FZI, "    if lost := sorted(set(units) - {", "    if lost := [] and sorted(set(units) - {", T_FZI),
    # ---------------------------------------------------------- the Links accessor and its tags (F1, Q3-Q5)
    Mutant(
        FZL,
        '            return None\n        self._log.append(Lookup("exact" if link.exact',
        '            return None\n        self._log.append(Lookup("exact" if True',
        T_FZL,
    ),
    Mutant(FZL, "        elif r.record in resolver:", "        if r.record in resolver:", T_FZL),
    Mutant(FZL, "if (role is not None and m.role != role) or (", "if (", T_FZL),
    Mutant(FZL, " or (scope is not None and m.project not in scope):", ":", T_FZL),
    Mutant(
        FZL,
        "                self._log.append("
        'Lookup("exact" if link.exact else "resolver", organisation, m.id))\n',
        "",
        T_FZL,
    ),
    Mutant(
        FZL,
        "if organisation not in self.registry_ids and organisation not in self.known:",
        "if organisation not in self.known:",
        T_FZL,
    ),
    Mutant(
        FZL,
        '        self._log.append(Lookup("decision", concept))\n'
        "        if label == NONE_LABEL:\n            return None\n",
        "        if label == NONE_LABEL:\n            return None\n"
        '        self._log.append(Lookup("decision", concept))\n',
        T_FZL,
    ),
    Mutant(FZL, '"closeMatch" if level == "dac5" else "broadMatch"', '"closeMatch"', T_FZL),
    Mutant(FZL, "in ((m.left, m.right), (m.right, m.left)):", "in ((m.left, m.right),):", T_FZL),
    Mutant(FZL, "        self._log.clear()", "        pass", T_FZL),
    Mutant(FZL, 'self._log.append(Lookup("part-of", organisation))', "pass", T_FZL),
    Mutant(FZA, "            if x.key in anchors:\n                continue", "            pass", T_FZL),
    Mutant(
        FZA,
        'if x.key in merge_groups else Item("anchor", x.key))',
        'if x.key in merge_groups else Item("er", x.key))',
        T_FZL,
    ),
    Mutant(FZA, "            if x.key in registry_ids:", "            if False:", T_FZL),
    Mutant(FZA, 'frozenset(tags or {"none"})', "frozenset(tags)", T_FZL),
    Mutant(
        FZA, "                walk(node.graph)  # rdflib keeps", "                pass  # rdflib keeps", T_FZL
    ),
    # every IRI a query names, for (d)'s side (D-027, B3)
    Mutant(
        FZA,
        "        if isinstance(node, URIRef | Path):\n            found.update(_steps(node))",
        "        if isinstance(node, URIRef):\n            found.update(_steps(node))",
        T_FZL,
    ),
    Mutant(
        FZA,
        "        elif isinstance(node, dict):\n            for value in node.values():\n"
        "                walk(value)",
        "        elif isinstance(node, dict):\n            pass",
        T_FZL,
    ),
    Mutant(
        FZA,
        "                walk(node.graph)\n                return\n            for value in node.values():\n"
        "                walk(value)\n        elif isinstance(node, dict):",
        "                return\n            for value in node.values():\n"
        "                walk(value)\n        elif isinstance(node, dict):",
        T_FZL,
    ),
    Mutant(FZA, 'for name in ("args", "arg", "path"):', 'for name in ("arg", "path"):', T_FZL),
    Mutant(FZA, "        if not requirement.tags & need:", "        if False:", T_FZL),
    Mutant(FZA, '            items.add(Item("census", x.key))', "            pass", T_FZL),
    Mutant(
        FZA,
        '                items.add(Item("anchor", x.key))\n        elif x.kind == "resolver":',
        '                pass\n        elif x.kind == "resolver":',
        T_FZL,
    ),
    Mutant(
        BUILD, "                exact=b.resolutions.get(mention),", "                exact=None,", T_BUILD
    ),
    Mutant(
        BUILD, "                role=role.removeprefix(role_prefix),", "                role=role,", T_BUILD
    ),
    # ------------------------------------------------------------- one store for every scenario (guard)
    Mutant(FZY, "    if lost := from_gold - from_all:", "    if lost := set():", T_FZY),
    Mutant(FZY, "        if len(owners) != 1:", "        if not owners:", T_FZY),
    Mutant(FZY, "for i in sorted(owned | units))", "for i in sorted(owned | units) if False)", T_FZY),
    Mutant(FZY, "for c in self.reaches.get(i, ())}", "for c in ()}", T_FZY),
    Mutant(FZY, "].add(concept_unit(concept))", "].discard(concept_unit(concept))", T_FZY),
    Mutant(FZY, "every, dict(standins.reaches))", "every)", T_FZY),
    Mutant(FZY, "((item_graph(i), inferred_graph(i)) for i", "((item_graph(i),) for i", T_FZY),
    Mutant(FZY, 'return Item("er", item.id) if item.layer == "anchor" else item', "return item", T_FZY),
    Mutant(FZY, '        if gold_dataset.uses(sparql, "GRAPH"):', "        if False:", T_FZY),
    Mutant(FZY, "            if t.predicate == _CORRESPONDS", "            if False", T_FZY),
    Mutant(FZY, "        gold_dataset.refuse(sparql)\n", "", T_FZY),
    Mutant(
        GOLD, '    bare = _TERM.sub(" ", _IRI.sub(" ", _STRING.sub(" ", sparql)))', "    bare = sparql", T_FZY
    ),
    Mutant(FZT, '    if gold_dataset.uses(t.gold, "GRAPH"):', "    if False:", T_FZT),
    Mutant(FZT, "        gold_dataset.refuse(t.gold)\n", "        pass\n", T_FZT),
    # ------------------------------------------------------------------- instances and their checks (s. 4)
    Mutant(FZN, "return bool(gold) and len(gold) <= template.cap", "return bool(gold)", T_FZN),
    Mutant(
        FZN,
        "if gold or python.answer or ctx.sparql(template.gold, frozenset(), bound):",
        "if gold or python.answer:",
        T_FZN,
    ),
    Mutant(FZN, "    return not twin(ctx.links.only(()), slots).answer", "    return True", T_FZN),
    Mutant(FZN, "if (template.superlative and python.tie) or (", "if (python.tie) or (", T_FZN),
    Mutant(FZN, "len(python.currencies) != 1", "len(python.currencies) > 1", T_FZN),
    Mutant(FZN, " or len(python.measures) > 1)", ")", T_FZN),
    Mutant(
        FZN,
        "members = python.answer if python.members is None else python.members",
        "members = python.answer",
        T_FZN,
    ),
    Mutant(FZN, "    if gold != python.answer:", "    if False:", T_FZN),
    Mutant(FZN, "        if gold:  # an absence", "        if True:  # an absence", T_FZN),
    Mutant(FZN, "    if ctx.sparql(template.gold, need.items, bound) != gold:", "    if False:", T_FZN),
    Mutant(FZN, '            if s.type == "organisation" and aggregate:', "            if False:", T_FZN),
    Mutant(FZN, "    if spanning and TEST not in countries:", "    if False:", T_FZN),
    Mutant(FZN, "return bool(seen) and set(seen) == {family_side}", "return bool(seen)", T_FZN),
    Mutant(FZN, "            if not countries:\n", "            if False:\n", T_FZN),
    Mutant(
        FZN,
        '    if template.answer == "absent" and (\n        ctx.full_graph is None',
        "    if False and (\n        ctx.full_graph is None",
        T_FZN,
    ),
    Mutant(
        FZN,
        "slots[s.name]) for s in template.slots):\n        return out(",
        "slots[s.name]) for s in template.slots) and False:\n        return out(",
        T_FZN,
    ),
    # the study-country check, its own and just before the split (D-027, B1)
    Mutant(FZN, "    return named <= study_countries", "    return True", T_FZN),
    Mutant(FZN, '        return out("study-country", need)', '        return out("split", need)', T_FZN),
    Mutant(FZN, "    if not in_study(template, slots, ctx.sides.study_countries):", "    if False:", T_FZN),
    Mutant(FZN, "            if code not in self.study_countries:", "            if False:", T_FZN),
    Mutant(
        FZN,
        "return BOTH if entity in self.mixed else self.records[entity]",
        "return self.records[entity]",
        T_FZN,
    ),
    Mutant(FZU, " + ([_ALSO[surface]] if surface in _ALSO else [])", "", T_FZU),
    Mutant(FZU, ".strip().casefold()", ".strip()", T_FZU),
    Mutant(
        FZU, "return values[0] if len(values) == 1 else None", "return values[0] if values else None", T_FZU
    ),
    Mutant(FZU, ".get(fold(value), set()) == {entity})", ".get(fold(value), set()) >= {entity})", T_FZU),
    # D-027 A1.1: an (e) document's reference.
    Mutant(FZU, '        if value is None or surface != "reference":', "        if True:", T_FZU),
    Mutant(FZU, "        if not projects or len(dates) > 1:", "        if len(dates) > 1:", T_FZU),
    Mutant(FZU, "        if not projects or len(dates) > 1:", "        if not projects:", T_FZU),
    Mutant(FZU, "project{'s' if len(projects) > 1 else ''}", "project{'s' if projects else ''}", T_FZU),
    Mutant(FZU, "            and self.printed(slot_type, surface, entity) is not None\n", "", T_FZU),
    Mutant(
        FZU,
        'for row in self.query(PREFIXES + (_PROJECTS if which == "projects" else _DATES)):',
        "for row in self.query(PREFIXES + _PROJECTS):",
        T_FZU,
    ),
    Mutant(FZW, 'return frozenset() if out == {"0"} else frozenset(out)', "return frozenset(out)", T_FZW),
    Mutant(FZW, 'format(d.normalize(), "f")', 'format(d, "f")', T_FZW),
    Mutant(FZW, 'return "0" if text in ("-0", "") else text', "return text", T_FZW),
    Mutant(FZW, "        if t.datatype.value in _NUMBERS:", "        if False:", T_FZW),
    Mutant(FZW, "    if value.startswith(str(KGV)):", "    if False:", T_FZW),
    Mutant(FZL, "if k.exact or k.organisation in orgs}", "if k.exact}", T_FZL),
    Mutant(FZL, "{c: label if c in concepts else NONE_LABEL for", "{c: label for", T_FZL),
    Mutant(FZL, "accepted=m.accepted and m.pair in pairs)", "accepted=m.pair in pairs)", T_FZL),
    Mutant(
        FZL,
        'orgs = {i.id for i in items if i.layer in ("er", "anchor")}',
        'orgs = {i.id for i in items if i.layer == "er"}',
        T_FZL,
    ),
    # ------------------------------------------------------------------ families and the instance draw (F7)
    Mutant(
        FZD,
        "        if len(signatures) != 1 or len(categories) != 1:",
        "        if len(categories) != 1:",
        T_FZD,
    ),
    Mutant(FZD, "        if sig in owner:", "        if False:", T_FZD),
    Mutant(
        FZD,
        "max(DEV_MINIMUM, math.ceil(families_in_category / DEV_SHARE))",
        "math.ceil(families_in_category / DEV_SHARE)",
        T_FZD,
    ),
    Mutant(FZD, "DEV_SHARE = 5", "DEV_SHARE = 4", T_FZD),
    Mutant(FZD, '"dev" if i < dev else "test"', '"dev" if i <= dev else "test"', T_FZD),
    Mutant(
        FZD,
        'ordered("family", by_category[c], lambda f: f.signature)',
        'ordered("family", by_category[c], lambda f: f.id)',
        T_FZD,
    ),
    Mutant(FZD, "        for c in sorted(by_country)\n", "        for c in by_country\n", T_FZD),
    Mutant(FZD, 'return "|".join([family, *values])', 'return "|".join(values)', T_FZD),
    Mutant(
        FZD,
        "if taken[f] >= min(cap, len(queues.get(f, ()))):",
        "if taken[f] >= len(queues.get(f, ())):",
        T_FZD,
    ),
    Mutant(
        FZD,
        "            if sum(map(len, drawn.values())) < planned:",
        "            if sum(map(len, drawn.values())) <= planned:",
        T_FZD,
    ),
    # --------------------------------------------------------------------------- pack B's anchors (F2, Q2)
    Mutant(FZB, "        and c.mentions >= MIN_MENTIONS", "        and c.mentions > MIN_MENTIONS", T_FZB),
    Mutant(FZB, "        not c.registry\n", "        True\n", T_FZB),
    Mutant(FZB, "        and c.country not in NOT_ONE_COUNTRY\n", "", T_FZB),
    Mutant(FZB, "    pool = [c for c in frame if c.organisation in allowed]", "    pool = frame", T_FZB),
    Mutant(
        FZB,
        'ordered("packB", members, lambda c: c.representative)',
        'ordered("packB", members, lambda c: c.records[-1])',
        T_FZB,
    ),
    Mutant(
        FZB, "        for stratum in (several, not several):", "        for stratum in (several,):", T_FZB
    ),
    Mutant(
        FZB,
        "    for country in dev + test:\n        take(country, several=True, round_=1)",
        "    for country in test + dev:\n        take(country, several=True, round_=1)",
        T_FZB,
    ),
    Mutant(
        FZB,
        "key=lambda k: (-eligible_by_country[k], k))",
        "key=lambda k: (eligible_by_country[k], k))",
        T_FZB,
    ),
    Mutant(
        FZB,
        "    while kept and sum(a.rows for a in kept) > cap:",
        "    while kept and sum(a.rows for a in kept) >= cap:",
        T_FZB,
    ),
    Mutant(FZB, ' if str(r["pair_id"]) in labelled]', "]", T_FZB),
    Mutant(
        FZB,
        "        shown = set(recs).union(*(partners[r] for r in recs))",
        "        shown = set(recs)",
        T_FZB,
    ),
    # ------------------------------------------------------------------- the enrichment whitelist (F3)
    Mutant(FZH, "    if any(c.sector_quantifier for c in found):", "    if False:", T_FZH),
    Mutant(FZH, "out = set(fallback).union(", "out = set().union(", T_FZH),
    Mutant(FZH, "    while len(found) > cap:", "    while len(found) >= cap:", T_FZH),
    Mutant(FZH, "worst = max(themed, key=", "worst = min(themed, key=", T_FZH),
    Mutant(
        FZH,
        'key=lambda c: (c.family_digest, digest("template", c.template)))',
        "key=lambda c: (c.family_digest, c.template))",
        T_FZH,
    ),
    Mutant(FZH, "            raise WhitelistError(msg)", "            break", T_FZH),
    Mutant(FZH, "return any(c.startswith(THEME_PREFIX) for c in self.concepts)", "return True", T_FZH),
    Mutant(
        FZH,
        'FALLBACK_BASES = frozenset({"category", "group"})',
        'FALLBACK_BASES = frozenset({"category"})',
        T_FZH,
    ),
    # ----------------------------------------------------------------------------- the ladder (F5)
    Mutant(FZR, "    if test_families >= MARGIN_FAMILIES:", "    if test_families > MARGIN_FAMILIES:", T_FZR),
    Mutant(
        FZR, "    if test_families >= TEST_FAMILY_FLOOR:", "    if test_families > TEST_FAMILY_FLOOR:", T_FZR
    ),
    Mutant(FZR, "    return entry.items <= scenario", "    return True", T_FZR),
    Mutant(
        FZR,
        "max(shares) > DOMINANT_SHARE * total",
        "max(shares) >= DOMINANT_SHARE * total",
        T_FZR,
    ),
    Mutant(FZR, '        return "source-dominated (by construction)"', '        return ""', T_FZR),
    Mutant(FZR, "        if len(out) >= planned:", "        if len(out) > planned:", T_FZR),
    Mutant(FZR, "key=lambda e: e.rank or 0)", "key=lambda e: -(e.rank or 0))", T_FZR),
    Mutant(FZR, "if families[f].reserve and t <= FILL_TAGS}", "if families[f].reserve}", T_FZR),
    Mutant(
        FZR,
        "        main = [e for e in of_split if not families[e.family].reserve]",
        "        main = of_split",
        T_FZR,
    ),
    Mutant(FZR, "        if sum(e.rank is None for e in main) > target:", "        if False:", T_FZR),
    Mutant(
        FZR,
        "        base_families[split] = len({e.family for e in drawn})",
        "        base_families[split] = len({e.family for e in drawn}) + len(fillable)",
        T_FZR,
    ),
    Mutant(
        FZR,
        "        got, b = _fill(got, _ranked(e for e in of_split if e.family in fillable), target, items)",
        "        got, b = got, 0",
        T_FZR,
    ),
    Mutant(FZR, '    if counted["test"] < TEST_FAMILY_FLOOR:', '    if counted["test"] < 7:', T_FZR),
    Mutant(
        FZR,
        "    if len(test) < two_thirds(target_test):",
        "    if len(test) < two_thirds(target_test) - 1:",
        T_FZR,
    ),
    Mutant(FZR, "    return math.ceil(2 * planned / 3)", "    return 2 * planned // 3", T_FZR),
    Mutant(
        FZR,
        'counted["dev"] < DEV_FAMILY_FLOOR or len(dev) < target_dev',
        'counted["dev"] < DEV_FAMILY_FLOOR',
        T_FZR,
    ),
    Mutant(FZR, "    elif filled:", "    elif False:", T_FZR),
    Mutant(FZR, "    if not disjoint:", "    if False:", T_FZR),
    Mutant(FZR, "            return PENDING", "            return self.step", T_FZR),
    Mutant(
        FZR,
        '        family_status=family_status(counted["test"]),',
        '        family_status=family_status(base_families["test"]),',
        T_FZR,
    ),
    Mutant(
        FZR,
        "    if unknown := sorted({e.family for e in mine} - set(families)):",
        "    if unknown := []:",
        T_FZR,
    ),
    # ------------------------------------------------------------------------------ the census table
    Mutant(FZE, "if e.id not in had]", "]", T_FZE),
    Mutant(
        FZE, "last = _gain(every, full - packs[p], full)", "last = _gain(every, frozenset(), full)", T_FZE
    ),
    Mutant(FZE, "    if len(by_id) != len(every):", "    if False:", T_FZE),
    Mutant(
        FZE,
        'held["dac"] >= C3_SIDE_FLOOR and held["worldbank"]',
        'held["dac"] >= C3_SIDE_FLOOR or held["worldbank"]',
        T_FZE,
    ),
    Mutant(FZE, 'and families[e.family].part == "d1"]', "]", T_FZE),
    Mutant(FZE, '"d2": held["cross"],', '"d2": held["dac"],', T_FZE),
    Mutant(FZE, 'and "er-verified" not in tags[e.family]]', "]", T_FZE),
    Mutant(
        FZE,
        'if f.split == "dev" and f.signature in test_signatures)',
        "if f.signature in test_signatures)",
        T_FZE,
    ),
    Mutant(FZE, "for a in pb.anchors if not a.several}", "for a in pb.anchors}", T_FZE),
    Mutant(FZE, 'for e in s4["f"] if e.split == "test")', 'for e in s4["f"])', T_FZE),
    Mutant(
        FZE,
        'if stray := sorted(i for i in items if not i.startswith(f"{PACK_LAYER[p]}:")):',
        "if stray := []:",
        T_FZE,
    ),
    Mutant(FZE, '    "S2": ("A", "enrichment"),', '    "S2": ("A",),', T_FZE),
    Mutant(
        FZE,
        'out["anchors_test"] = len({a for i in rung.test for a in by_id[i].anchors})',
        'out["anchors_test"] = len([a for i in rung.test for a in by_id[i].anchors])',
        T_FZE,
    ),
    Mutant(
        FZN,
        'if a.removeprefix("country-") in sides.dev_countries:',
        "if False:",
        ("tests/test_feasibility_instances.py",),
    ),
    Mutant(
        FZN, "        if a in sides.mixed:", "        if False:", ("tests/test_feasibility_instances.py",)
    ),
    Mutant(
        FZN,
        "if side_of.get(a, TEST) != TEST:",
        "if side_of.get(a, TEST) == DEV:",
        ("tests/test_feasibility_instances.py",),
    ),
    Mutant(
        FZN,
        "touches_dev=family_side == TEST and touches_dev(gold, ctx.sides)",
        "touches_dev=touches_dev(gold, ctx.sides)",
        ("tests/test_feasibility_instances.py",),
    ),
    Mutant(
        FZN,
        "if template.cq and ctx.full_graph is not None",
        "if ctx.full_graph is not None",
        ("tests/test_feasibility_instances.py",),
    ),
    Mutant(
        FZN,
        "if template.cq and ctx.full_graph is not None else",
        "if ctx.full_graph is not None and template.answer != 'absent' else",
        ("tests/test_feasibility_instances.py",),
    ),
    # ------------------------------------------------------------------ the census after the checks
    Mutant(
        FZX,
        "if s.type == ORGANISATION_SLOT}\n        for o in outcomes",
        "}\n        for o in outcomes",
        T_FZX,
    ),
    Mutant(FZX, "if s.type == ORGANISATION_SLOT}\n    return", "}\n    return", T_FZX),
    Mutant(FZX, "            if o.ok:\n", "            if True:\n", T_FZX),
    Mutant(FZX, "        if len(kinds) != 1:", "        if False:", T_FZX),
    Mutant(FZX, "        if kinds == {True}:", "        if True in kinds and False:", T_FZX),
    Mutant(
        FZX,
        "winner = min(members, key=lambda m: duplicate_digest(family, slots, m[0].id))",
        "winner = members[0]",
        T_FZX,
    ),
    Mutant(
        FZX,
        "        if needs <= anchors:\n            kept.append",
        "        if True:\n            kept.append",
        T_FZX,
    ),
    Mutant(
        FZX, 'sum(k.get("cut", 0) for k in v.values())', "sum(sum(k.values()) for k in v.values())", T_FZX
    ),
    Mutant(FZX, "            out += _deal(c, split, spare, by_family, 0)", "            pass", T_FZX),
    Mutant(
        FZX,
        'needed[p.outcome.template].update(_items(p.outcome, "enrich"))',
        'needed[p.outcome.template].update(_items(p.outcome, "er"))',
        T_FZX,
    ),
    Mutant(FZX, "crosses(t) and t.answer in QUANTIFIERS", "crosses(t)", T_FZX),
    Mutant(
        FZX,
        "for p in confirmatory if set(p.outcome.items) <= s4",
        "for p in confirmatory",
        T_FZX,
    ),
    # ------------------------------------------------------------------ D-026: the census's rulings
    Mutant(
        FZR,
        "counted[split] = len({e.family for e in got if not families[e.family].reserve})",
        "counted[split] = len({e.family for e in got})",
        T_FZR,
    ),
    Mutant(FZR, 'return f"{step}, {DEV_SHORT}" if self.dev_short else step', "return step", T_FZR),
    Mutant(
        FZR,
        "        if len(e.sources) > 1:\n            out[MIXED] += 1",
        "        if False:\n            pass",
        T_FZR,
    ),
    Mutant(
        FZR,
        "shares = [n for p, n in publishers.items() if p not in (MIXED, NO_SOURCE)]",
        "shares = list(publishers.values())",
        T_FZR,
    ),
    Mutant(FZR, "        out.update(e.sources)\n", "        out.update(sorted(e.sources)[:1])\n", T_FZR),
    Mutant(
        FZX, 'kind = "organisation slot" if missing & _org_values(t, o) else "other"', 'kind = "other"', T_FZX
    ),
    Mutant(FZX, 'why = "cut" if missing & cut else "not drawn"', 'why = "not drawn"', T_FZX),
    Mutant(FZX, "        if needs - {v for _, v in o.slots}:", "        if needs:", T_FZX),
    Mutant(
        FZX,
        'outside[t.category]["survive"] += needs <= anchors',
        'outside[t.category]["survive"] += 1',
        T_FZX,
    ),
    Mutant(FZX, "    chosen = _choose(kept, family_of)", "    chosen = _choose(valid, family_of)", T_FZX),
    Mutant(
        FZX,
        'duplicates[category]["differing"] += len(answers_) > 1 or len(tag_sets) > 1',
        'duplicates[category]["differing"] += len(tag_sets) > 1',
        T_FZX,
    ),
    Mutant(FZX, "            beyond[t.category] += 1", "            pass", T_FZX),
    Mutant(FZX, '    both = seen["dev"] & seen["test"]', "    both: set[str] = set()", T_FZX),
    Mutant(
        FZX,
        'if s.type not in GLOSSARY_TYPES and not (s.type.startswith("concept:") and beside_country)',
        "if s.type not in GLOSSARY_TYPES",
        T_FZX,
    ),
    Mutant(FZX, "                set(p.outcome.items) <= scenario\n", "                True\n", T_FZX),
    Mutant(
        FZX,
        "        if not negating[t.id]:\n            continue",
        "        if False:\n            continue",
        T_FZX,
    ),
    Mutant(
        FZX,
        "eligible=eligible_anchors([t for t in pool if t.category != CROSS_SOURCE], outcomes)",
        "eligible=eligible_anchors(pool, outcomes)",
        T_FZX,
    ),
    Mutant(
        FZX,
        "target = UNCAPPED if c == CROSS_SOURCE else planned[split][c]",
        "target = planned[split].get(c, 0)",
        T_FZX,
    ),
    Mutant(
        FZE,
        "    joint = {c: inputs.disjoint.get(c, True) for c in CATEGORIES}",
        "    joint = dict.fromkeys(CATEGORIES, True)",
        T_FZE,
    ),
    Mutant(
        FZE,
        'e.category == "f" and e.tags == {"none"} and e.link_read',
        'e.category == "f" and e.link_read',
        T_FZE,
    ),
    Mutant(
        FZE,
        "for e in every if e.full_graph == flag and families",
        "for e in every if e.full_graph and families",
        T_FZE,
    ),
    Mutant(FZE, 'if r["dev_short"] and ladder.DEV_SHORT not in r["status"]:', 'if r["dev_short"]:', T_FZE),
    Mutant(
        FZA, "            return node.name in NEGATIONS or any(", "            return False or any(", T_FZN
    ),
    Mutant(FZI, "        if layer not in LAYERS or not id_:", "        if not id_:", T_FZI),
    Mutant(
        FZN,
        "for i in map(Item.parse, items) if _stands_in(i, ctx))",
        "for i in map(Item.parse, items))",
        T_FZN,
    ),
    Mutant(FZY, "{ ?w ?p ?d } UNION { ?d ?p ?w }", "{ ?w ?p ?d }", T_FZY),
    Mutant(
        FZY,
        "    if other := sorted(taxonomy_predicates(store) - TAXONOMY_LINKS):",
        "    if other := []:",
        T_FZY,
    ),
    # ------------------------------------------------------------------------- the census's world
    Mutant(FZO, 'if s.type == "country"), None)', 'if s.type == "project"), None)', T_FZO),
    Mutant(
        FZO,
        "        lane = lanes[0] if lanes else NO_COUNTRY",
        "        lane = lanes[-1] if lanes else NO_COUNTRY",
        T_FZO,
    ),
    Mutant(
        FZO,
        "publishers = frozenset(maps.record_source[r] for r in records)",
        "publishers = frozenset(maps.record_source[r] for r in sorted(records)[:1])",
        T_FZO,
    ),
    Mutant(FZO, 'printed = template.answer == "value" and _MENTION_NAME', "printed = _MENTION_NAME", T_FZO),
    Mutant(
        FZO,
        'p.stem.split("-", 1)[0].upper() for p in directory.glob("cq*.rq")',
        'p.stem.split("-", 1)[0].upper() for p in directory.glob("*")',
        T_FZO,
    ),
    Mutant(FZO, '        return "equal" if found == gold else "different"', '        return "equal"', T_FZO),
    Mutant(
        FZO,
        '        if not found:\n            return "nothing"',
        "        if False:\n            pass",
        T_FZO,
    ),
    Mutant(FZY, "    refuse_other_taxonomy_links(store)\n    return Layered", "    return Layered", T_FZY),
    Mutant(
        FZO,
        'out[split.concept_side(scheme, str(c["code"]))]',
        'out[split.concept_side("wb-sector", str(c["code"]))]',
        T_FZO,
    ),
    Mutant(FZO, "        if not p.is_file():\n            continue\n", "", T_FZO),
    Mutant(
        CLI,
        '    if target.is_file() and target.read_text(encoding="utf-8") != files[target]:',
        "    if False:",
        T_FZO,
    ),
    Mutant(
        CLI,
        'and json.loads(design_target.read_text(encoding="utf-8")).get("e_frame_kinds") != kinds\n    ):',
        "and False\n    ):",
        T_FZO,
    ),
    Mutant(
        CLI,
        "    if committed != kinds:\n        print(",
        "    if False:\n        print(",
        ("tests/test_feasibility_frame_kinds.py",),
    ),
    # ------------------------------------------------------------------------- (e)'s frame kinds (D-025)
    Mutant(
        FZK,
        'if instrument_code in DEVELOPMENT_POLICY:\n        return "development-policy"',
        "if False:\n        pass",
        T_FZK,
    ),
    Mutant(FZK, '(first is None or (date or "") >= first)', '(first is None or (date or "") > first)', T_FZK),
    Mutant(FZK, '(first is None or (date or "") >= first)', "True", T_FZK),
    Mutant(
        FZK,
        'if doc_type == "pid" and (date or "") >= ESF else name',
        'if (date or "") >= ESF else name',
        T_FZK,
    ),
    Mutant(
        FZK,
        "return [p for p, scope in PATTERNS[kind] if scope is None or doc_type in scope]",
        "return [p for p, scope in PATTERNS[kind]]",
        T_FZK,
    ),
    Mutant(FZK, r'pattern.replace(" ", r"\s*")', r'pattern.replace(" ", r"\s+")', T_FZK),
    Mutant(FZK, r'if re.search(r":\s*\S", body):', "if False:", T_FZK),
    Mutant(FZK, ' or body.endswith((".", ",", ";")):', ":", T_FZK),
    Mutant(
        FZK, "if len(words) <= 3 or (numbered and len(body) <= 70):", "if len(words) <= 3 or numbered:", T_FZK
    ),
    Mutant(FZK, "capitalised / len(content) >= 0.6", "capitalised / len(content) >= 0.3", T_FZK),
    Mutant(FZK, "if not 0 < len(words) <= 12 or", "if not 0 < len(words) <= 20 or", T_FZK),
    Mutant(
        CLI,
        "    return 1 if failed else 0\n\n\ndef _feasibility_write",
        "    return 0\n\n\ndef _feasibility_write",
        T_FZK,
    ),
    # ---------------------------------------------------------------- a template's signature (F1, D-024 Q1)
    Mutant(FZG, 'return [CLASSES.get(str(p), f"<{p}>")]', 'return [f"<{p}>"]', T_FZG),
    Mutant(
        FZG, "for cls, rule in ((ROLE, PARTICIPATION), (DATE, MILESTONE)):", "for cls, rule in ():", T_FZG
    ),
    Mutant(FZG, "            rest[:] = trial\n", "", T_FZG),
    Mutant(FZG, "(objects is None or str(t[2]) in objects)", "True", T_FZG),
    Mutant(
        FZG,
        "        if _take(trial, head[2], qualifier, constants) is None:\n            continue\n",
        "",
        T_FZG,
    ),
    Mutant(
        FZG,
        "nodes = [s, *(BNode() for _ in p.args[1:]), o]",
        "nodes = [s, *(s for _ in p.args[1:]), o]",
        T_FZG,
    ),
    Mutant(FZG, "CONSTANTS.get(str(o), f'<{o}>')", "f'<{o}>'", T_FZG),
    Mutant(FZG, '    return order if length == 1 else f"top:{order}"', "    return order", T_FZG),
    Mutant(FZG, "    if start:", "    if False:", T_FZG),
    Mutant(
        FZG, '"predicates": sorted(found.predicates)', '"predicates": sorted(set(found.predicates))', T_FZG
    ),
    Mutant(FZG, 'if name == "Aggregate_Sample":', "if False:", T_FZG),
    Mutant(FZG, 'ctx + "not:"', "ctx", T_FZG),
    Mutant(FZG, '    if name == "ToMultiSet":  # a subquery\n', "    if False:\n", T_FZG),
    Mutant(FZG, "    return superlative if depth == 0 else", "    return superlative if True else", T_FZG),
    Mutant(FZT, 'if (t.answer == "absent") != (t.category == "f"):', "if False:", T_FZT),
    # (f)'s kinds, fields and answerable twins (D-027, A2 and B5)
    Mutant(FZT, "and t.absence not in ABSENCE_KINDS:", "and not t.absence:", T_FZT),
    Mutant(
        FZT,
        '    if t.category != "f":\n        if present:',
        '    if t.category != "f":\n        if False:',
        T_FZT,
    ),
    Mutant(FZT, " or not patterns or not all(isinstance(x, str) and x for x in patterns):", ":", T_FZT),
    Mutant(FZT, "            compiled(x)  # as the document check matches it\n", "            pass\n", T_FZT),
    Mutant(FZT, '    if not text["answerable"]:', "    if False:", T_FZT),
    Mutant(
        FZT,
        '    if (text["answerable"] == NO_TWIN) != bool(text["answerable_reason"]):',
        "    if False:",
        T_FZT,
    ),
    Mutant(FZT, ' or not text["neighbour_reason"]:', ":", T_FZT),
    Mutant(
        FZT,
        'slot_types=slot_types, answer="", qualifier="")',
        'slot_types=slot_types, answer=t.answer, qualifier="")',
        T_FZT,
    ),
    Mutant(FZT, "twin.category not in CATEGORIES[:4]", "twin.category not in CATEGORIES", T_FZT),
    Mutant(FZT, " or twin.frame != t.frame:", ":", T_FZT),
    Mutant(FZT, "        if neutral_signature(twin) != neutral_signature(t):", "        if False:", T_FZT),
    Mutant(FZT, "    check_twins(pool)\n", "", T_FZT),
    Mutant(FZT, 'if t.category != "f" or t.answerable == NO_TWIN:', 'if t.category != "f":', T_FZT),
    Mutant(FZT, ' or (t.answer != "set" and t.cap != 1):', ":", T_FZT),
    Mutant(FZT, 'if types & GLOSSARY_NEEDING_COUNTRY and "country" not in types:', "if False:", T_FZT),
    Mutant(FZT, 'and "concept:theme" in types and t.part == "d2":', ":", T_FZT),
    Mutant(FZT, 'if s.type == "adb-activity" and s.surface == "title":', "if False:", T_FZT),
    Mutant(FZT, "if missing := sorted(set(names) - projected):", "if missing := []:", T_FZT),
    Mutant(FZT, "    if not literal_free(t.gold):", "    if False:", T_FZT),
    Mutant(FZT, "    if t.id != path.stem:", "    if False:", T_FZT),
    Mutant(FZT, "    if path.parent.name != t.category:", "    if False:", T_FZT),
    Mutant(FZT, '    if not t.id.startswith(f"{t.category}-"):', "    if False:", T_FZT),
    Mutant(FZT, "    if not types & ENTITY_TYPES:", "    if False:", T_FZT),
    Mutant(FZT, "    if set(_PLACEHOLDER.findall(t.frame)) != set(names):", "    if False:", T_FZT),
    # ---------------------------------------------------------------- the open deposit (D-016 item 7)
    Mutant(ARCHIVE, 'rb"(?:\\r?\\n[ \\t]*)?<contact-info', 'rb"<contact-info', T_ARCHIVE),
    Mutant(ARCHIVE, "    if after or cut != before:", "    if after:", T_ARCHIVE),
    Mutant(ARCHIVE, "    if dropped == 0:\n        return data, 0\n", "", T_ARCHIVE),
    Mutant(
        ARCHIVE,
        "return out, (REDACTION_WB if n else REDACTION_NONE), n",
        "return out, REDACTION_WB, n",
        T_ARCHIVE,
    ),
    Mutant(ARCHIVE, ' or row["id"] in seen:', ":", T_ARCHIVE),
    Mutant(
        ARCHIVE,
        '("id", "start", "end", "page", "text_sha256")',
        '("id", "start", "end", "page", "section")',
        T_ARCHIVE,
    ),
    Mutant(ARCHIVE, 'or len(items) != row["chunks"]:', ":", T_ARCHIVE),
    Mutant(
        ARCHIVE,
        '        if _sha("\\n".join(lines).encode()) != row["chunks_sha256"]',
        "        if False",
        T_ARCHIVE,
    ),
    Mutant(ARCHIVE, '        if _sha(data) != rec["sha256"]:', "        if False:", T_ARCHIVE),
    Mutant(ARCHIVE, '        if _sha(data) != rec["archive_sha256"]:', "        if False:", T_ARCHIVE),
    Mutant(ARCHIVE, "        if got != want:", "        if False:", T_ARCHIVE),
    Mutant(ARCHIVE, "    if out.exists() and any(out.iterdir()):", "    if False:", T_ARCHIVE),
    Mutant(CLI, '    if not (folder / "raw").is_dir():', "    if False:", T_ARCHIVE),
    # D-026: the twins' records, the authoring runner, R2's loader rules and accessor, the pool marker
    Mutant(FZF, "share=t.percent if t.percent <= _HUNDRED else None", "share=t.percent", T_FZF),
    Mutant(FZF, "if s.code is not None and s.code in sectors", "if s.code is not None", T_FZF),
    Mutant(FZF, "        if net >= 0\n", "        if net > 0\n", T_FZF),
    Mutant(FZF, "safeguards = [EA[p.ea_category]] if p.ea_category in EA else []", "safeguards = []", T_FZF),
    Mutant(FZF, "issued = date.fromisoformat(d.date) if d.date else None", "issued = None", T_FZF),
    Mutant(FZF, '            broader[f"dac5-{code}"] = f"dac3-{row.parent}"', "            pass", T_FZF),
    Mutant(FZF, "if a.parent_project is not None else None,", "if False else None,", T_FZF),
    Mutant(FZF, "key=lambda kv: (-kv[1], kv[0]))[0]", "key=lambda kv: (kv[1], kv[0]))[0]", T_FZF),
    Mutant(FZF, "    labels |= _sector_labels(tables)\n", "", T_FZF),
    Mutant(FZF, "c.concept.startswith(SECTOR_SCHEMES)", 'c.concept.startswith("wb-sector-")', T_FZF),
    Mutant(FZF, "return country in self.records[record_id].countries", "return True", T_FZF),
    Mutant(FZF, 'f"region-{r.id}"', 'f"{r.id}"', T_FZF),
    Mutant(FZF, "d.title or None, issued, local=True)", "d.title or None, issued)", T_FZF),
    Mutant(
        FZS,
        "out.setdefault(answers.iri(org.value), set())",
        "out.setdefault(local_id(org.value), set())",
        T_FZS,
    ),
    Mutant(
        FZF,
        "return [(r, d) for r in self.records.values() for d in r.documents if d.id == doc_id]",
        "return [(r, d) for r in self.records.values() for d in r.documents[:1] if d.id == doc_id]",
        T_FZF,
    ),
    Mutant(FZM, '        if o.failed in (None, "split"):', "        if o.failed is None:", T_FZM),
    Mutant(FZM, "            done = done or o.failed is None", "            done = True", T_FZM),
    Mutant(
        FZM, "every = every and r.done and not DEFECTS & r.failed.keys()", "every = every and r.done", T_FZM
    ),
    Mutant(FZT, '    if named and t.answer == "absent":', "    if False:", T_FZT),
    Mutant(FZT, "    if tags.negated_predicates(t.gold) & CENSUS_PREDICATES:", "    if False:", T_FZT),
    Mutant(FZT, "    if named and t.category != CROSS_SOURCE:", "    if False:", T_FZT),
    Mutant(FZT, "    if not named and t.category == CROSS_SOURCE:", "    if False:", T_FZT),
    # (d)'s part and side are computed (D-027, B3)
    Mutant(FZT, 'return "d2" if tags.predicates(gold) & TAXONOMY_MATCHES else "d1"', 'return "d1"', T_FZT),
    Mutant(FZT, '    str(KGV["dac5"]): "dac",\n', "", T_FZT),
    Mutant(FZT, '    str(KGV["wb-sector"]): "worldbank",\n', "", T_FZT),
    Mutant(FZT, '    str(KGL.hasTheme): "worldbank",\n', "", T_FZT),
    Mutant(FZT, '"concept:dac": "dac", ', "", T_FZT),
    Mutant(FZT, "        if len(sides) != 1:", "        if not sides:", T_FZT),
    Mutant(FZT, '        side = "cross"', '        side = "dac"', T_FZT),
    Mutant(FZT, "    if typed_part and typed_part != part:", "    if False:", T_FZT),
    Mutant(FZT, "    if typed_side and typed_side != side:", "    if False:", T_FZT),
    Mutant(FZT, "        if typed_part or typed_side:", "        if False:", T_FZT),
    Mutant(FZT, "    return replace(t, part=part, side=side)", "    return t", T_FZT),
    Mutant(FZA, "                walk(node.p2, True)", "                walk(node.p2, negated)", T_FZT),
    Mutant(FZA, "                walk(node.graph, True)", "                walk(node.graph, negated)", T_FZT),
    Mutant(FZL, "                    if m.accepted:", "                    if True:", T_FZL),
    Mutant(FZL, "replace(m, accepted=m.accepted and m.pair in pairs)", "m", T_FZL),
    Mutant(
        FZI,
        'out: dict[Item, list[ox.Quad]] = {Item("census", p): [] for p in shown}',
        "out: dict[Item, list[ox.Quad]] = {}",
        T_FZI,
    ),
    Mutant(FZQ, " and not _RUN.match(text, end, end + 1):", ":", T_FZQ),
    Mutant(FZQ, "                if text.startswith(ident, m.start())", "                if True", T_FZQ),
    Mutant(FZQ, "        if any(a in self.local for a in anchors):", "        if False:", T_FZQ),
    Mutant(FZQ, "            if a in hits or any(", "            if any(", T_FZQ),
    Mutant(FZQ, ", *(p.text for p in self.naming.get(a, ()))]", "]", T_FZQ),
    Mutant(FZQ, "texts = [*self.own.get(a, ()),", 'texts = ["\\n".join(self.own.get(a, ())),', T_FZQ),
    Mutant(FZQ, "        if not anchors:", "        if False:", T_FZQ),
    Mutant(FZQ, "if s.type in ANCHOR_TYPES]", "]", T_FZQ),
    Mutant(FZQ, "namer.named(piece.text) - {piece.owner}", "namer.named(piece.text)", T_FZQ),
    Mutant(
        FZQ,
        "local=frozenset(r.id for r in found.records.values() if any(",
        "local=frozenset(r.id for r in found.records.values() if all(",
        T_FZQ,
    ),
    Mutant(FZQ, "if not any(d.local for d in r.documents)}", "if any(d.local for d in r.documents)}", T_FZQ),
    Mutant(FZQ, "        if digest != d.sha256:", "        if False:", T_FZQ),
    Mutant(
        FZQ,
        "                    if any(p.search(piece) for p in found):",
        "                    if True:",
        T_FZQ,
    ),
    Mutant(
        FZQ, '    if results.get("documents") != {d.id: d.sha256 for d in index}:', "    if False:", T_FZQ
    ),
    Mutant(FZQ, "    if have != want:", "    if False:", T_FZQ),
    Mutant(
        FZN,
        "    failed = _documents_failed(template, slots, ctx)\n    if failed is not None:",
        "    failed = _documents_failed(template, slots, ctx)\n    if False:",
        T_FZN,
    ),
    Mutant(FZN, "    if ctx.document_check is None:", "    if False:", T_FZN),
    Mutant(FZT, '    if not any(s.type == "project" for s in t.slots):', "    if False:", T_FZT),
    Mutant(FZT, '    if (t.answer == "narrative") != (t.category == "e"):', "    if False:", T_FZT),
    Mutant(FZT, '        if s.surface == "reference" and s.type != "document":', "        if False:", T_FZT),
    Mutant(FZT, "        _check_e(t)\n", "        pass\n", T_FZT),
    Mutant(FZT, "    if (t.doc_type, t.kind) not in E_PAIRS:", "    if False:", T_FZT),
    Mutant(
        FZT,
        '    if [(s.type, s.surface) for s in t.slots] != [("document", "reference")]:',
        "    if False:",
        T_FZT,
    ),
    Mutant(FZT, "    if t.fact_sheet:", "    if False:", T_FZT),
    Mutant(FZT, "    if projected != {t.slots[0].name}:", "    if False:", T_FZT),
    Mutant(FZT, "        gold_dataset.refuse(t.candidates)\n", "        pass\n", T_FZT),
    Mutant(FZT, "        if not has_gold or not has_python:", "        if False:", T_FZT),
    Mutant(FZT, "    if has_gold or has_python:", "    if False:", T_FZT),
    Mutant(FZT, "    if len(present) != len(E_FIELDS):", "    if False:", T_FZT),
    Mutant(
        FZT, '            raise _fail(path, f"only an (e) template has {present}")', "            pass", T_FZT
    ),
    Mutant(
        FZT,
        "doc_type=t.doc_type, kind=t.kind, slot_types=slot_types",
        "doc_type=t.doc_type, kind=t.doc_type, slot_types=slot_types",
        T_FZT,
    ),
    Mutant(FZT, "pairs if pairs.count(p) > 1}", "pairs if pairs.count(p) > 2}", T_FZT),
    Mutant(FZT, ' or r["reason"] != NO_ANCHOR or pair in out:', ' or r["reason"] != NO_ANCHOR:', T_FZT),
    Mutant(
        FZT,
        "    if both := sorted(written & set(dropped)):",
        "    if both := sorted(written & set()):",
        T_FZT,
    ),
    Mutant(FZT, "sorted(E_PAIRS - written - set(dropped))", "sorted(E_PAIRS - written)", T_FZT),
    Mutant(
        FZJ,
        "        if any((r.doc_type, r.date, r.sha256)",
        "        if False and any((r.doc_type, r.date, r.sha256)",
        T_FZJ,
    ),
    Mutant(FZJ, "        if listed:", "        if True:", T_FZJ),
    Mutant(FZJ, "frozenset.intersection(*kinds)", "listed", T_FZJ),
    Mutant(
        FZJ, "sorted(k for k in kinds if frame_kinds.matching(doc_type, k, lines))", "sorted(kinds)", T_FZJ
    ),
    Mutant(FZJ, "        if raw is None:", "        if False:", T_FZJ),
    Mutant(FZJ, "        if digest != s.sha256:", "        if False:", T_FZJ),
    Mutant(
        FZJ,
        "s.doc_type == doc_type and kind in s.every",
        "s.doc_type == doc_type and kind in s.listed",
        T_FZJ,
    ),
    Mutant(FZJ, "        if got != want:", "        if not got <= want:", T_FZJ),
    Mutant(FZJ, "        return kind in self.found.get(doc, frozenset())", "        return True", T_FZJ),
    Mutant(FZJ, "    if set(listed) != set(found_strata):", "    if False:", T_FZJ),
    Mutant(FZJ, '        if entry["sha256"] != s.sha256:', "        if False:", T_FZJ),
    Mutant(FZJ, "        if not kinds <= s.listed:", "        if False:", T_FZJ),
    Mutant(
        FZN,
        '    if template.category == "e":\n        return evaluate_e(',
        "    if False:\n        return evaluate_e(",
        T_FZN,
    ),
    Mutant(
        FZN,
        "    if not all(kinds.heading(slots[s.name], template.kind) for s in template.slots):",
        "    if False:",
        T_FZN,
    ),
    Mutant(
        FZN,
        "    if not side(template, slots, ctx.sides, family_side):\n        return Outcome(",
        "    if False:\n        return Outcome(",
        T_FZN,
    ),
    Mutant(
        FZN,
        '    if template.category == "e":\n        kinds = _kinds(template, ctx)',
        "    if False:\n        kinds = _kinds(template, ctx)",
        T_FZN,
    ),
    Mutant(FZN, "    if ctx.kinds is None:", "    if False:", T_FZN),
    Mutant(
        FZN,
        '        return Outcome(template.id, key, "surface")',
        '        return Outcome(template.id, key, "heading")',
        T_FZN,
    ),
    Mutant(FZU, '    "reference": "dcterms:identifier",', '    "reference": "dcterms:title",', T_FZU),
    # D-026 G6, D-027 M1 and M2: the pool-complete marker, its hashed files, its log and its refusals.
    Mutant(FMK, '    "data/feasibility/v1/headings.json",\n', "", T_FMK),
    Mutant(FMK, '    "data/documents/worldbank.jsonl",\n', "", T_FMK),
    Mutant(FMK, '    "src/kglab/gold_dataset.py",\n', "", T_FMK),
    Mutant(FMK, '    "eval/templates/e/dropped.json",\n', "", T_FMK),
    Mutant(FMK, '(root / CODE).rglob("*.py")', '(root / CODE).glob("*.py")', T_FMK),
    Mutant(FMK, "    return name in FIXED or (", "    return (", T_FMK),
    Mutant(FMK, ' and name.endswith(".py"))', ")", T_FMK),
    Mutant(FMK, '    if b"\\r" in data:', "    if False:", T_FMK),
    Mutant(FMK, '        if b"\\r" in t.path.read_bytes():', "        if False:", T_FMK),
    Mutant(
        FMK, "if missing := sorted(n for n, h in files.items() if h is None):", "if missing := []:", T_FMK
    ),
    Mutant(
        FMK,
        "for n in (MARKER, LOG) if (folder / n).exists()]:",
        "for n in (MARKER,) if (folder / n).exists()]:",
        T_FMK,
    ),
    Mutant(FMK, '        or body.get("complete") is not True\n', "", T_FMK),
    Mutant(FMK, '        or body.get("version") != VERSION\n', "", T_FMK),
    Mutant(
        FMK,
        'if not isinstance(row, dict) or ("template" in row) == ("file" in row):',
        'if not isinstance(row, dict) or ("template" not in row and "file" not in row):',
        T_FMK,
    ),
    Mutant(
        FMK,
        "not (sha is None or (isinstance(sha, str) and SHA256.fullmatch(sha))):",
        "not (isinstance(sha, str)):",
        T_FMK,
    ),
    Mutant(
        FMK, "    if decision is None or decision.group(1) not in known:", "    if decision is None:", T_FMK
    ),
    Mutant(FMK, '        if not _frozen_name(str(row["file"])):', "        if False:", T_FMK),
    Mutant(FMK, '        or row["template"] not in listed\n', "", T_FMK),
    Mutant(FMK, "        or change not in CHANGES\n", "", T_FMK),
    Mutant(FMK, '        or (change == "drop") != (sha is None)\n', "", T_FMK),
    Mutant(FMK, "        check_line(row, listed, known)\n", "", T_FMK),
    Mutant(FMK, '        want_t[name] = row["sha256"]\n', "", T_FMK),
    Mutant(FMK, '    want_f[name] = row["sha256"]\n', "", T_FMK),
    # The log's holes, closed after the second engineering audit.
    Mutant(FMK, "        if want_t[name] is None:", "        if False:", T_FMK),
    Mutant(FMK, '    if row["sha256"] is None and want_f.get(name) is None:', "    if False:", T_FMK),
    Mutant(FMK, "    _apply(want_t, want_f, row)\n", "", T_FMK),
    Mutant(FMK, '(("\\n" if torn else "") + json.dumps(', "(json.dumps(", T_FMK),
    Mutant(
        FMK,
        '    except UnicodeDecodeError as exc:\n        raise MarkerError(f"{LOG} is not UTF-8',
        '    except KeyError as exc:\n        raise MarkerError(f"{LOG} is not UTF-8',
        T_FMK,
    ),
    Mutant(
        FMK, 'if isinstance(row, dict) and row.get("change") == "drop":', "if isinstance(row, dict):", T_FMK
    ),
    Mutant(FMK, '        not isinstance(row["template"], str)\n        or ', "        ", T_FMK),
    Mutant(
        FMK,
        '    if not path.is_file():\n        msg = "docs/DECISIONS.md is missing',
        '    if False:\n        msg = "docs/DECISIONS.md is missing',
        T_FMK,
    ),
    Mutant(
        FMK,
        '    except (UnicodeDecodeError, json.JSONDecodeError) as exc:\n        raise MarkerError(f"{MARKER}',
        '    except json.JSONDecodeError as exc:\n        raise MarkerError(f"{MARKER}',
        T_FMK,
    ),
    Mutant(FZO, '        if b"\\r" in data:', "        if False:", T_FZO),
    Mutant(
        FZO,
        '        if not isinstance(row, dict):\n            msg = f"{path.name}: {row!r}',
        '        if False:\n            msg = f"{path.name}: {row!r}',
        T_FZO,
    ),
    Mutant(
        CLI,
        "    except ValueError as exc:  # a line refused (RunError), the ladder's or the table's refusal",
        "    except KeyError as exc:  # a line refused (RunError), the ladder's or the table's refusal",
        T_FMK,
    ),
    Mutant(
        CLI,
        "    except ValueError as exc:  # a results file or a replacement refused\n"
        "        raise InputError(str(exc)) from exc\n    lines, done",
        "    except KeyError as exc:  # a results file or a replacement refused\n"
        "        raise InputError(str(exc)) from exc\n    lines, done",
        T_FMK,
    ),
    Mutant(FMK, "f\"{k}: now {have.get(k) or 'absent'}\"", 'f"{k}"', T_FMK),
    Mutant(
        FMK,
        "    if not (folder / MARKER).is_file():\n        return []",
        "    if not (folder / MARKER).is_file():\n        return pool",
        T_FMK,
    ),
    Mutant(FMK, "    if changed := _differing(want_t, have_t):", "    if changed := []:", T_FMK),
    Mutant(FMK, "    names = set(want_f) | set(frozen_files(root))", "    names = set(want_f)", T_FMK),
    Mutant(
        FMK,
        "    if changed := _differing({n: want_f.get(n) for n in names}, have_f):",
        "    if changed := []:",
        T_FMK,
    ),
    Mutant(FMK, "sha = template_hashes([found[name]])[name] if name in found else None", "sha = None", T_FMK),
    Mutant(FMK, '    check_line(row, marker["templates"], decisions(root))\n', "", T_FMK),
    Mutant(FMK, "    if not ready.authoring_done:", "    if False:", T_FMK),
    Mutant(FMK, "        check_e_pairs(pool, ready.e_dropped)", "        pass", T_FMK),
    Mutant(
        FMK,
        '        doccheck.load(ready.index, pool, root / "data/feasibility/v1/document-check.json")\n',
        "",
        T_FMK,
    ),
    Mutant(
        FMK,
        '        headings.load(ready.index, ready.codes, root / "data/feasibility/v1/headings.json")\n',
        "",
        T_FMK,
    ),
    Mutant(
        FMK,
        ' or gold.read_text(encoding="utf-8") != gold_dataset.summary_text(dict(ready.gold)):',
        ":",
        T_FMK,
    ),
    Mutant(FMK, "    if not gold.is_file() or ", "    if ", T_FMK),
    Mutant(FMK, ' or design.read_text(encoding="utf-8") != ready.design:', ":", T_FMK),
    Mutant(
        FMK,
        '    fields = ("document_patterns", "answerable", "neighbour", "neighbour_reason")',
        '    fields = ("document_patterns", "answerable", "neighbour")',
        T_FMK,
    ),
    # D-027 A3: CQ05, CQ06 and CQ12 are fixture tests only.
    Mutant(FZT, "    if t.cq in FIXTURE_ONLY_CQS:", "    if False:", T_FZT),
    Mutant(
        FZE,
        'full_graph["equal"][q] for q in inputs.cqs if q not in FIXTURE_ONLY_CQS}',
        'full_graph["equal"][q] for q in inputs.cqs}',
        T_FZE,
    ),
    Mutant(
        FZE,
        'full_graph["different"][q] for q in inputs.cqs if q not in FIXTURE_ONLY_CQS\n',
        'full_graph["different"][q] for q in inputs.cqs\n',
        T_FZE,
    ),
    # D-027 A2.4: the owner's (f) audit, its draw, pack, verdicts, interval, threshold and local read.
    Mutant(FAU, 'if r.get("drawn") is True and', 'if r.get("drawn") is not False and', T_FAU),
    Mutant(FAU, ' and pool[str(r["template"])].category == "f"\n', "\n", T_FAU),
    Mutant(
        FAU,
        'for t in d.ordered("f-audit-template", by_template, key=lambda t: t)',
        "for t in sorted(by_template)",
        T_FAU,
    ),
    Mutant(FAU, 'd.ordered("f-audit", by_template[t], key=lambda i: i.id)', "by_template[t]", T_FAU),
    Mutant(FAU, "if turn < len(q)][: size - len(out)]", "if turn < len(q)]", T_FAU),
    Mutant(FAU, "    if path.exists():\n", "    if False:\n", T_FAU),
    Mutant(
        FAU, '    if not items:\n        msg = "no drawn', '    if False:\n        msg = "no drawn', T_FAU
    ),
    Mutant(FAU, 'if [r["id"] for r in rows] != [i.id for i in items]:', "if False:", T_FAU),
    Mutant(FAU, "if k not in ids or v not in get_args(Verdict):", "if v not in get_args(Verdict):", T_FAU),
    Mutant(FAU, "if k not in ids or v not in get_args(Verdict):", "if k not in ids:", T_FAU),
    Mutant(
        FAU,
        'for k, v in verdicts.items() if v != "not stated")',
        'for k, v in verdicts.items() if v == "stated")',
        T_FAU,
    ),
    Mutant(FAU, "centre = (p + z * z / (2 * n))", "centre = (p + z * z / n)", T_FAU),
    Mutant(FAU, "p * (1 - p) / n + z * z / (4 * n * n)", "p * (1 - p) / n", T_FAU),
    Mutant(FAU, "failed = stated * 10 > audited", "failed = stated * 10 >= audited", T_FAU),
    Mutant(
        FAU,
        '"not_audited": sorted(set(placed_ids) - packed),',
        '"not_audited": sorted(set(placed_ids)),',
        T_FAU,
    ),
    Mutant(FAU, "        if value is None:\n", "        if False:\n", T_FAU),
    Mutant(
        FAU,
        "for doc in sorted({x.id: x for x in index}.values(), key=lambda x: x.id):",
        "for doc in index:",
        T_FAU,
    ),
    Mutant(FAU, "if hashlib.sha256(raw).hexdigest() != doc.sha256:", "if False:", T_FAU),
    Mutant(
        FAU,
        "        out += [(f\"{a}: named in {p.owner}'s open text",
        "        out += [] and [(f\"{a}: named in {p.owner}'s open text",
        T_FAU,
    ),
    Mutant(
        FAU,
        "        if item.id in verdicts:\n            continue",
        "        if False:\n            continue",
        T_FAU,
    ),
    Mutant(
        FAU,
        'while reply not in VERDICT_KEYS and reply != "q":',
        'if reply not in VERDICT_KEYS and reply != "q":',
        T_FAU,
    ),
    Mutant(FAU, "        save(verdicts)\n", "", T_FAU),
    Mutant(FAU, "    if not read:\n", "    if False:\n", T_FAU),
    Mutant(FAU, "    if bad := [v for _, v in values if SEPARATOR in v]:", "    if bad := []:", T_FAU),
    Mutant(FAU, "    if len(set(ids)) != len(ids):", "    if False:", T_FAU),
    Mutant(FAU, '    _unique([i.id for i in items], "the draw")\n', "", T_FAU),
    Mutant(FAU, "    _unique([i.id for i in items], path.name)\n", "", T_FAU),
    Mutant(FAU, "    if not isinstance(found, dict) or key not in found:", "    if key not in found:", T_FAU),
    Mutant(FAU, '        and all(isinstance(v, str) for v in r["slots"].values())\n', "", T_FAU),
    Mutant(FAU, '        and isinstance(r.get("slots"), dict)\n', "", T_FAU),
    Mutant(FAU, 'if t is None or t.category != "f" or [', "if t is None or [", T_FAU),
    Mutant(FAU, " or [n for n, _ in i.slots] != [s.name for s in t.slots]:", ":", T_FAU),
    Mutant(FAU, "    if not isinstance(found, dict):\n", "    if False:\n", T_FAU),
    Mutant(FAU, "    if not 0 <= k <= n or n == 0:", "    if n == 0:", T_FAU),
    Mutant(FAU, "    if audited < expected:", "    if False:", T_FAU),
    Mutant(FAU, '        "stale": stale_ids,', '        "stale": [],', T_FAU),
    # The second audits: a stale item never answered, a certain failure, an item no arm could read, CRLF.
    Mutant(
        FAU,
        "    expected = len(items) - len(set(stale_ids) - set(verdicts))",
        "    expected = len(items)",
        T_FAU,
    ),
    Mutant(FAU, "    stale_ids = sorted(set(stale) & packed)", "    stale_ids = sorted(set(stale))", T_FAU),
    Mutant(FAU, "        if stated * 10 > expected:  # certain", "        if False:  # certain", T_FAU),
    Mutant(
        FAU,
        "        if stated * 10 > expected:  # certain",
        "        if stated * 10 >= expected:  # certain",
        T_FAU,
    ),
    Mutant(FAU, "            unread(item, exc)\n            continue\n", "            raise\n", T_FAU),
    Mutant(FAU, '    if "\\r" in body:', "    if False:", T_FAU),
    Mutant(FAU, 'body = path.read_bytes().decode("utf-8")', 'body = path.read_text(encoding="utf-8")', T_FAU),
    Mutant(FZO, '    if b"\\r" in path.read_bytes():', "    if False:", T_FZO),
    Mutant(FZX, '                row["stated_in_audit"] = True', "                pass", T_FZX),
    Mutant(
        FZE,
        '    left = f" ({gone} stale before an answer, never asked)" if gone else ""',
        '    left = ""',
        T_FZE,
    ),
    Mutant(FZE, '    if audit["status"] == FAILED:  # certain', "    if False:  # certain", T_FZE),
    Mutant(FZX, "    outcomes = mark_stated(by_id, family_of, outcomes, world.audit_verdicts)\n", "", T_FZX),
    Mutant(FZX, "            replace(o, items=(*o.items, faudit.STATED_ITEM))\n", "            (o)\n", T_FZX),
    Mutant(
        FZX,
        "            if o.ok and (family_of[t], o.slots) in stated\n",
        "            if o.ok and (family_of[t], o.slots) in stated and _item_id(by_id[t], o) in errors\n",
        T_FZX,
    ),
    Mutant(
        FZX,
        'p.outcome) for p in placed if p.category == "f"',
        'p.outcome) for p in placed if p.category == "f" and p.rank is None',
        T_FZX,
    ),
    Mutant(FZX, "[i.id for i in pack if i.id not in instances_]", "[]", T_FZX),
    Mutant(FZX, "    if not pack:\n        return {}\n", "", T_FZX),
    Mutant(
        FZE, '    failed = table["reports"]["f_audit"].get("status") == FAILED', "    failed = False", T_FZE
    ),
    Mutant(
        FZE,
        '    return f"({c}), {FAILED}" if c == "f" and failed else',
        '    return f"({c}), {FAILED}" if failed else',
        T_FZE,
    ),
    Mutant(FZE, "    if failed:\n        out += [", "    if False:\n        out += [", T_FZE),
    Mutant(FZE, '    if audit["audited"]:  # incomplete: never scored', "    if False:", T_FZE),
    Mutant(FZE, "f\" {len(audit['stale'])}.\"", 'f" 0."', T_FZE),
    Mutant(FZO, "            faudit.PACK,  # (f)'s audit", "            # (f)'s audit", T_FZO),
    Mutant(FZO, "            REPLACEMENTS,  # (e)'s", "            # (e)'s", T_FZO),
    # D-027 A1.5, A1.6, A2.7, B1: the census's (f), (e) and study-country blocks.
    Mutant(FZO, "if doc not in strata or kind not in frame_kinds.KINDS or", "if doc not in strata or", T_FZO),
    Mutant(
        FZO,
        "        if not isinstance(justification, str) or not justification.strip():",
        "        if not isinstance(justification, str):",
        T_FZO,
    ),
    Mutant(FZO, "        if len(strata[doc]) != 1:", "        if not strata[doc]:", T_FZO),
    Mutant(
        FZO, "        if any((r.document, r.kind) == (doc, kind) for r in out):", "        if False:", T_FZO
    ),
    Mutant(
        FZO,
        "        if any((r.document, r.kind) == (doc, kind) for r in out):",
        "        if any(r.document == doc for r in out):",
        T_FZO,
    ),
    Mutant(FZO, "or reason not in frame_kinds.REPLACEMENT:", ":", T_FZO),
    Mutant(
        FZX,
        '_CLEAR = frozenset({None, "study-country", "split", "full-graph"})',
        "_CLEAR = frozenset({None})",
        T_FZX,
    ),
    Mutant(FZX, '"pending": seen.count("local-document"),', '"pending": seen.count("document"),', T_FZX),
    Mutant(FZX, '"hit": seen.count("document"),', '"hit": seen.count("local-document"),', T_FZX),
    Mutant(
        FZX,
        'for o in outcomes.get(t, ())),\n            "twin_family_dev"',
        'for o in outcomes.get(t, ()) if False),\n            "twin_family_dev"',
        T_FZX,
    ),
    Mutant(FZX, '"twin": sorted(set().union(*(sources[t] for t in twin_families))),', '"twin": [],', T_FZX),
    Mutant(FZX, '"split": seen.count("split")}', '"split": seen.count("study-country")}', T_FZX),
    Mutant(
        FZX,
        "reserve = sum(p.rank is not None for p in mine)",
        "reserve = sum(p.rank is None for p in mine)",
        T_FZX,
    ),
    Mutant(
        FZX,
        "if r.kind == t.kind and r.document in _documents(mine))",
        "if r.document in _documents(mine))",
        T_FZX,
    ),
    Mutant(FZX, '"thin": family_rejected > reserve,', '"thin": family_rejected >= reserve,', T_FZX),
    Mutant(
        FZX,
        '"by_stratum": dict(sorted(Counter(r.stratum for r',
        '"by_stratum": dict(sorted(Counter(r.kind for r',
        T_FZX,
    ),
    # D-027 A1.6: (e) replacements, computed in the census.
    Mutant(
        FZX,
        "    placed, rejected = apply_replacements(placed, by_id, world.replacements, selected)\n",
        "    rejected: dict[Key, str] = {}\n",
        T_FZX,
    ),
    Mutant(FZX, "    unplaced |= rejected\n", "", T_FZX),
    Mutant(
        FZX,
        "e_families(pool, families, outcomes, dealt_placed, world.replacements)",
        "e_families(pool, families, outcomes, placed, world.replacements)",
        T_FZX,
    ),
    Mutant(
        FZX,
        "        i = where.get((r.kind, r.document))",
        "        i = next((i for (k, d), i in where.items() if d == r.document), None)",
        T_FZX,
    ),
    Mutant(
        FZX,
        '        if p is None:\n            msg = f"(e) {r.document}',
        '        if False:\n            msg = f"(e) {r.document}',
        T_FZX,
    ),
    Mutant(
        FZX, "        if p.id not in selected([q for q in out if q is not None]):", "        if False:", T_FZX
    ),
    Mutant(FZX, "    return frozenset((*rung.test, *rung.dev))", "    return frozenset(rung.test)", T_FZX),
    Mutant(
        FZX, "if q and q.family == p.family and q.rank is not None]", "if q and q.rank is not None]", T_FZX
    ),
    Mutant(FZX, "        if p.rank is None and spare:", "        if spare:", T_FZX),
    Mutant(FZX, '    if len(where) != sum(p.category == "e" for p in placed):', "    if False:", T_FZX),
    Mutant(FZX, "            nxt = min(spare)[1]", "            nxt = max(spare)[1]", T_FZX),
    Mutant(
        FZX, "            out[nxt] = replace(cast(Placed, out[nxt]), rank=None)", "            pass", T_FZX
    ),
    Mutant(
        FZX,
        '    documents = [v for s, (_, v) in zip(t.slots, o.slots, strict=True) if s.type == "document"]',
        "    documents = [v for _, v in o.slots]",
        T_FZX,
    ),
    Mutant(FZE, 'for i in rungs["d", s].test} - {', 'for i in rungs["d", s].test} - set() or {', T_FZE),
    Mutant(FZE, '            if v["twin_family_dev"]\n', "            if False\n", T_FZE),
    Mutant(FZE, '+ ("; thin." if v["thin"] else ".")', '+ "."', T_FZE),
    Mutant(
        FZE,
        'out.append(f"- (e) replacements by kind: {_cell(by_kind)}; by stratum: {_cell(by_stratum)}.")',
        'out.append(f"- (e) replacements by kind: {_cell(by_kind)}.")',
        T_FZE,
    ),
    # the owner's verification packs (D-020; docs/PACKS.md): the build, its blinding and decoys, the ingest
    Mutant(PKS, 'f"er:{org}" if c in er.mentioned else None', 'f"er:{org}"', T_PKS),
    Mutant(
        PKS, "        if a < b and frozenset({a, b}) not in NOT_CERTAINLY_DISTINCT", "        if a < b", T_PKS
    ),
    Mutant(PKS, ".split()) >= 2]", ".split()) >= 1]", T_PKS),
    Mutant(PKS, "shown - {reference}, lambda r: r)", "shown, lambda r: r)", T_PKS),
    Mutant(PKS, '        "ref": r["ref"],\n', '        "ref": r["ref"],\n        "record": record,\n', T_PKS),
    Mutant(PKS, "abs(at[d] - at[t]) > TWIN_GAP", "abs(at[d] - at[t]) >= 0", T_PKS),
    Mutant(PKS, "            and t.category[0] not in fams\n", "\n", T_PKS),
    Mutant(PKS, "            and t.category not in near\n", "\n", T_PKS),
    Mutant(
        PKS,
        'a, b = (right, left) if _swapped("census|side", what) else (left, right)',
        "a, b = left, right",
        T_PKS,
    ),
    Mutant(PKS, "    return late[0] > _decade_after(early[-1])", "    return late[0] > early[-1]", T_PKS),
    Mutant(
        PKS,
        "                if pid not in candidates and pid not in pool:",
        "                if pid not in pool:",
        T_PKS,
    ),
    Mutant(PKS, "        if a.id in used or b.id in used:\n            continue\n", "", T_PKS),
    Mutant(
        PKS,
        '        if row.get("pack") != pack["pack"] or row.get("pack_sha256") != pack_sha256:',
        '        if row.get("pack") != pack["pack"]:',
        T_PKS,
    ),
    Mutant(PKS, '        if item["id"] in out:\n', "        if False:\n", T_PKS),
    Mutant(PKS, '    done = "done" if set(rows) == known else "partial"', '    done = "done"', T_PKS),
    Mutant(
        PKS,
        '        if verdict == "not-one" and not 0 < len(ticked) < len(names):',
        "        if False:",
        T_PKS,
    ),
    Mutant(PKS, "not 0 < len(ticked) < len(names):", "not ticked:", T_PKS),
    Mutant(PKS, '    return v.verdict not in (UNFINISHED, "partial")', "    return True", T_PKS),
    Mutant(PKS, "items.get(given) if isinstance(given, str) else None", "items.get(given)", T_PKS),
    Mutant(PKS, "            out += [(rest[0], r, True) for r in rest[1:]]\n", "", T_PKS),
    Mutant(
        PKS, 'v.verdict == "done" and all(x != "unsure" for _, x in v.rows)', 'v.verdict == "done"', T_PKS
    ),
    Mutant(PKS, 'state = "verified" if v.verdict == "correct" else "refuted"', 'state = "verified"', T_PKS),
    Mutant(PKS, "    if extra := sorted(reach - records):", "    if extra := []:", T_PKS),
    Mutant(PKS, 'if s["pack"] == "pack-a" and s["state"] == "verified"', 'if s["pack"] == "pack-a"', T_PKS),
    Mutant(
        PKS,
        'caught = sum(1 for v in given if v.verdict == key[v.item]["expect"])',
        'caught = sum(1 for v in given if v.verdict != "unsure")',
        T_PKS,
    ),
    Mutant(
        PKS,
        ' and s["state"] == "verified" and s["verdict"] == "same"',
        ' and s["state"] == "verified"',
        T_PKS,
    ),
    # the cross-check (the chair's B3, the pre-tag audit's M3)
    Mutant(
        PKS,
        '(v is None or v.verdict not in ("same", "different"))',
        '(v is not None and v.verdict not in ("same", "different"))',
        T_PKS,
    ),
    Mutant(
        PKS, 'for r, x in v.rows if x == "unsure"\n        ]', "for r, x in v.rows if False\n        ]", T_PKS
    ),
    Mutant(PKS, "not s <= (records if whole else judged)", "not s <= records", T_PKS),
    Mutant(PKS, "not s <= (records if whole else judged)", "not s <= judged", T_PKS),
    Mutant(
        PKS,
        "                conflict = _anchor_conflict(v, keys, called)",
        "                conflict = None",
        T_PKS,
    ),
    Mutant(PKS, "i != v.item and _cluster(o) & taken)", "i != v.item and False)", T_PKS),
    Mutant(PKS, 'if x == "no" and e["ai"][r])', "if False)", T_PKS),
    Mutant(PKS, 'and called.get(i) == "not-one"', "and False", T_PKS),
    Mutant(PKS, '    if sha256(raw) != key["sha256"]:', "    if False:", T_PKS),
    Mutant(
        PKS,
        "    if (dropped := sorted(set(before) - set(now))) and not allow_drop:",
        "    if (dropped := sorted(set(before) - set(now))) and False:",
        T_PKS,
    ),
    Mutant(PKS, "self.up[self.find(a)] = self.find(b)", "self.up[a] = b", T_PKS),
    # the census's contradictions (the re-audit's N4)
    Mutant(PKS, "if reason := torn.get(v.item):", "if reason := None:", T_PKS),
    Mutant(PKS, "if joined.find(units[i][0]) in split.values():", "if False:", T_PKS),
    Mutant(PKS, 'and v.verdict == "different"\n', 'and v.verdict != "unsure"\n', T_PKS),
]


def _prepare(dest: Path) -> None:
    for name in COPY:
        src = REPO / name
        if src.is_dir():
            shutil.copytree(src, dest / name, ignore=shutil.ignore_patterns("__pycache__", ".hypothesis"))
        else:
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / name)
    # The pool-complete marker hashes every module of the feasibility package: in a copy it would refuse any
    # mutant of one, and the tests that read the counted pool would "kill" it whatever they check. A copy is
    # the pool before its marker (the committed census is checked only where the graph is built, never here),
    # and keeps the log, whose drop lines tell the tests pinned to the pool which templates have left.
    (dest / "eval" / "templates" / "POOL.json").unlink(missing_ok=True)


def _kill_tree(proc: subprocess.Popen[str]) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        os.killpg(proc.pid, signal.SIGKILL)  # the session start_new_session gave it


def _pytest(
    root: Path, tests: tuple[str, ...], limit: float | None = None, junit: Path | None = None
) -> tuple[int, str]:
    """Pytest's exit code (HUNG past `limit` seconds), and the tail of its output (shown for any mutant
    that is not killed). With `junit`, pytest writes its JUnit XML report there (the baseline's times)."""
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root)]),
        "HYPOTHESIS_PROFILE": "ci",
    }
    env.pop("KGLAB_ROOT", None)
    cmd = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:warnings", "-p", "no:cacheprovider", *tests]
    if junit is not None:
        cmd.append(f"--junitxml={junit}")
    with subprocess.Popen(
        cmd,
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    ) as proc:
        try:
            out, _ = proc.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            out, _ = proc.communicate()
            return HUNG, f"hung past {limit:.0f} s"
    tail = "\n".join(out.strip().splitlines()[-6:])
    return proc.returncode, tail


def times(report: Path) -> dict[str, float]:
    """Seconds per test class name (``tests.test_packs``, ``tests.normalise.test_x.TestY``) in a JUnit XML
    report."""
    out: dict[str, float] = {}
    for case in ET.parse(report).iter("testcase"):
        name = case.get("classname", "")
        out[name] = out.get(name, 0.0) + float(case.get("time", "0") or 0)
    return out


def limit_for(tests: tuple[str, ...], seconds: dict[str, float]) -> float:
    """A mutant's time limit: HANG_FACTOR times what its own targets took in the baseline, at least
    MIN_SECONDS. A target is a file or folder (``tests/normalise``); a node id counts its whole file."""
    names = {t.split("::")[0].removesuffix(".py").replace("/", ".") for t in tests}
    took = sum(s for c, s in seconds.items() if any(c == n or c.startswith(f"{n}.") for n in names))
    return max(MIN_SECONDS, HANG_FACTOR * took)


def run(mutant: Mutant, limit: float | None = None) -> str:
    with tempfile.TemporaryDirectory(prefix="kglab-mutant-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _prepare(root)
        target = root / mutant.path
        original = target.read_text(encoding="utf-8")
        if original.count(mutant.old) != 1:
            return f"ERROR: snippet not found exactly once: {mutant.old!r}"
        target.write_text(original.replace(mutant.old, mutant.new), encoding="utf-8", newline="\n")
        code, tail = _pytest(root, mutant.tests, limit)
    if code == PYTEST_FAILED:
        return "killed"
    if code == HUNG:
        return f"killed ({tail})"
    verdict = "SURVIVED" if code == 0 else f"ERROR: pytest exit code {code}"
    return verdict + "\n    " + tail.replace("\n", "\n    ")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="list the mutants and exit")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument(
        "--only", default="", help="run only the mutants whose snippet or file path contains TEXT"
    )
    parser.add_argument(
        "--shard",
        default="1/1",
        help="run every Nth mutant from the Kth, as K/N (CI splits the mutants over parallel runners)",
    )
    args = parser.parse_args()
    k, _, n = args.shard.partition("/")
    if not (k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
        parser.error(f"--shard takes K/N with 1 <= K <= N, not {args.shard!r}")
    mutants = [m for m in MUTANTS if args.only in m.old or args.only in m.path][int(k) - 1 :: int(n)]
    if args.list:
        for m in mutants:
            print(f"{m.path}: {m.old.strip()[:70]!r}")
        return 0
    with tempfile.TemporaryDirectory(prefix="kglab-mutants-") as tmp:
        root = Path(tmp)
        _prepare(root)
        targeted = tuple(sorted({t for m in mutants for t in m.tests}))
        report = root / "baseline.xml"
        start = time.monotonic()
        baseline, tail = _pytest(root, targeted, junit=report)
        if baseline != 0:
            print(f"baseline FAILED (pytest exit code {baseline}): fix the tests before mutating\n{tail}")
            return 2
        seconds = times(report)
        limits = {m: limit_for(m.tests, seconds) for m in mutants}
        print(
            f"baseline: {len(targeted)} test target(s) pass on the unmutated copy in "
            f"{time.monotonic() - start:.0f} s; a mutant hangs past "
            f"{min(limits.values(), default=MIN_SECONDS):.0f} to "
            f"{max(limits.values(), default=MIN_SECONDS):.0f} s",
            flush=True,
        )
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(zip(mutants, pool.map(lambda m: run(m, limits[m]), mutants), strict=True))
    bad = [(m, r) for m, r in results if not r.startswith("killed")]
    for m, r in results:
        verdict, _, detail = r.partition("\n")
        print(f"{verdict:<9} {m.path}: {m.old.strip()[:50]!r} -> {m.new.strip()[:30]!r}")
        if detail:
            print(detail)
    print(f"\n{len(results) - len(bad)}/{len(results)} mutants killed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
