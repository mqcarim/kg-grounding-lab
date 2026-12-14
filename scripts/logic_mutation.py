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
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
COPY = ("src", "tests", "ontology", "config", "scripts", "data/normalised", "pyproject.toml", "CHANGELOG.md")
PYTEST_FAILED = 1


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
T_WB = "tests/normalise"
T_SHACL = "tests/test_shacl.py"
T_MAT = "tests/test_materialise.py"

MUTANTS = [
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
    Mutant(CACHE, "if hashlib.sha256(body).hexdigest() != entry.sha256:", "if False:", ("tests/fetch",)),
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
        'self.resolutions[self.mention(w, "lender", name, None)] = (reporter, SOURCE_METHOD)',
        'self.mention(w, "lender", name, None)',
        T_BUILD,
    ),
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
    Mutant(ORGS, "or name.startswith(self.own_prefixes)", "", T_ORGS),
    Mutant(ORGS, "if source in o.reports:", "if True:", T_ORGS),
    # ---------------------------------------------------------------- the pipeline and the endpoint
    Mutant(PIPE, "if t.scope_sha256 != scope.sha256:", "if False:", T_PIPE),
    Mutant(PIPE, "if not report.passes(max_violations):", "if False:", T_PIPE),
    Mutant(PIPE, "if store_dir.exists():\n        shutil.rmtree(store_dir)", "", T_PIPE),
    Mutant(PIPE, "    materialise.materialise(store)\n", "", T_PIPE),
    Mutant(SERVE, "return ox.Store.read_only(str(store_dir))", "return ox.Store(str(store_dir))", T_SERVE),
    Mutant(SERVE, "use_default_graph_as_union=True", "use_default_graph_as_union=False", T_SERVE),
    Mutant(SERVE, 'if "update" in params:', "if False:", T_SERVE),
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
    Mutant(DIST, ' or fnmatch("/" + name, p)', "", ("tests/test_check_dist.py",)),
    Mutant(DIST, "if not any(fnmatch(n, g) for n in names)", "if False", ("tests/test_check_dist.py",)),
]


def _prepare(dest: Path) -> None:
    for name in COPY:
        src = REPO / name
        if src.is_dir():
            shutil.copytree(src, dest / name, ignore=shutil.ignore_patterns("__pycache__", ".hypothesis"))
        else:
            shutil.copy2(src, dest / name)


def _pytest(root: Path, tests: tuple[str, ...]) -> tuple[int, str]:
    """Pytest's exit code, and the tail of its output (shown for any mutant that is not killed)."""
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root)]),
        "HYPOTHESIS_PROFILE": "ci",
    }
    env.pop("KGLAB_ROOT", None)
    cmd = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:warnings", "-p", "no:cacheprovider", *tests]
    done = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, check=False)
    tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-6:])
    return done.returncode, tail


def run(mutant: Mutant) -> str:
    with tempfile.TemporaryDirectory(prefix="kglab-mutant-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _prepare(root)
        target = root / mutant.path
        original = target.read_text(encoding="utf-8")
        if original.count(mutant.old) != 1:
            return f"ERROR: snippet not found exactly once: {mutant.old!r}"
        target.write_text(original.replace(mutant.old, mutant.new), encoding="utf-8", newline="\n")
        code, tail = _pytest(root, mutant.tests)
    if code == PYTEST_FAILED:
        return "killed"
    verdict = "SURVIVED" if code == 0 else f"ERROR: pytest exit code {code}"
    return verdict + "\n    " + tail.replace("\n", "\n    ")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="list the mutants and exit")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument(
        "--only", default="", help="run only the mutants whose snippet or file path contains TEXT"
    )
    args = parser.parse_args()
    mutants = [m for m in MUTANTS if args.only in m.old or args.only in m.path]
    if args.list:
        for m in mutants:
            print(f"{m.path}: {m.old.strip()[:70]!r}")
        return 0
    with tempfile.TemporaryDirectory(prefix="kglab-mutants-") as tmp:
        root = Path(tmp)
        _prepare(root)
        targeted = tuple(sorted({t for m in mutants for t in m.tests}))
        baseline, tail = _pytest(root, targeted)
        if baseline != 0:
            print(f"baseline FAILED (pytest exit code {baseline}): fix the tests before mutating\n{tail}")
            return 2
        print(f"baseline: {len(targeted)} test target(s) pass on the unmutated copy", flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(zip(mutants, pool.map(run, mutants), strict=True))
    bad = [(m, r) for m, r in results if r != "killed"]
    for m, r in results:
        verdict, _, detail = r.partition("\n")
        print(f"{verdict:<9} {m.path}: {m.old.strip()[:50]!r} -> {m.new.strip()[:30]!r}")
        if detail:
            print(detail)
    print(f"\n{len(results) - len(bad)}/{len(results)} mutants killed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
