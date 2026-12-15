"""Command-line interface: ``kglab <command>``.

Each command is a thin wrapper: parsing and printing here, policy in pure functions that tests call directly.
"""

from __future__ import annotations

import argparse
import http.server
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import rdflib

from kglab import __version__, build, er, er_eval, organisations, paths, pipeline, serve, shacl, site, tables
from kglab.config import load_scope
from kglab.fetch import codelists, iati, worldbank
from kglab.fetch.cache import RawCache
from kglab.fetch.http import FetchBlockedError, PoliteClient

RAW_DIR = paths.REPO / "data" / "raw"
RAW_MANIFEST = paths.REPO / "data" / "manifests" / "raw.jsonl"
FETCH_SOURCES = ("worldbank", "codelists", "adb", "afdb", "ebrd", "gcf")  # the IATI ones match scope.toml


def run_validate(data: Path, fmt: str, max_violations: int) -> tuple[shacl.ValidationReport, bool]:
    """Validate a dataset file. An empty dataset fails: a pipeline gate must not pass on no input."""
    ds = rdflib.Dataset()
    ds.parse(data, format=fmt)
    report = shacl.validate_dataset(ds)
    if not any(True for _ in ds.quads()):
        report = shacl.ValidationReport(
            results=report.results, integrity=(*report.integrity, "dataset is empty")
        )
    return report, report.passes(max_violations)


def _non_negative(text: str) -> int:
    value = int(text)
    if value < 0:
        msg = "must be a non-negative integer"
        raise argparse.ArgumentTypeError(msg)
    return value


def _validate(args: argparse.Namespace) -> int:
    if not args.data.is_file():
        print(f"error: no such file: {args.data}", file=sys.stderr)
        return 2
    report, ok = run_validate(args.data, args.format, args.max_violations)
    print(report.summary())
    if args.report_json is not None:
        args.report_json.write_text(report.to_json(), encoding="utf-8", newline="\n")
    if ok:
        print("PASS")
    else:
        reasons = [f"{len(report.violations)} violation(s) > threshold {args.max_violations}"]
        if len(report.violations) <= args.max_violations:
            reasons = []
        reasons += [f"integrity: {p}" for p in report.integrity]
        print("FAIL: " + "; ".join(reasons))
    return 0 if ok else 1


def _attempt(label: str, action: Callable[[], str]) -> bool:
    """Run one fetch step. A block or a cold cache is reported and skipped, never worked around."""
    try:
        print(f"{label}: {action()}")
    except FetchBlockedError as exc:
        print(f"{label}: BLOCKED ({exc}); recorded, not retried")
        return False
    except LookupError as exc:
        print(f"{label}: MISSING ({exc}); run without --offline to fetch it")
        return False
    return True


def _fetch(args: argparse.Namespace) -> int:
    scope = load_scope()
    cache = RawCache(RAW_DIR, RAW_MANIFEST)
    client = None if args.offline else PoliteClient()
    wanted = set(args.sources or FETCH_SOURCES)
    failures = 0
    try:
        if "worldbank" in wanted:
            for iso2 in scope.countries:

                def pull(iso2: str = iso2) -> str:
                    result = worldbank.fetch_country(client, cache, iso2, scope.worldbank_licence)
                    return f"{result.total} projects in {len(result.pages)} page(s)"

                failures += not _attempt(f"worldbank {iso2}", pull)
        if "codelists" in wanted:
            for name in codelists.NAMES:

                def code_list(name: str = name) -> str:
                    return f"{len(codelists.parse(codelists.fetch(client, cache, name), name))} codes"

                failures += not _attempt(f"codelists {name}", code_list)

            def countries() -> str:
                body = codelists.fetch_worldbank_countries(client, cache)
                return f"{len(codelists.parse_worldbank_countries(body))} countries"

            failures += not _attempt("codelists worldbank-countries", countries)
        iati_sources = [s for s in scope.iati if s.id in wanted]
        index: dict[str, dict[str, object]] = {}

        def load_index() -> str:
            index.update(iati.load_index(client, cache))
            return f"{len(index)} datasets in the bulk index"

        if iati_sources and not _attempt("iati index", load_index):
            return 1
        for source in iati_sources:
            for f in iati.select_files(index, source):

                def get(f: iati.IatiFile = f) -> str:
                    return f"{len(iati.fetch_file(client, cache, f)) / 1e6:.1f} MB ({f.licence_id})"

                failures += not _attempt(f"{source.id} {f.short_name}", get)
    finally:
        if client is not None:
            client.close()
    print(
        f"scope {scope.sha256[:12]}; manifest {RAW_MANIFEST.relative_to(paths.REPO)}; {failures} not fetched"
    )
    return 1 if failures else 0


def _normalise(args: argparse.Namespace) -> int:
    cache = RawCache(RAW_DIR, RAW_MANIFEST)
    try:
        summary = tables.write_tables(cache, args.out, max_errors=args.max_errors)
    except LookupError as exc:
        print(f"error: {exc}; run `kglab fetch` first", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    for source, total in summary.records.items():
        print(f"{source}: {total} records, {summary.in_scope.get(source, 0)} in scope")
    print(f"{len(summary.errors)} normalise error(s); tables in {args.out}")
    return 0


def _all(args: argparse.Namespace) -> int:
    cache = RawCache(RAW_DIR, RAW_MANIFEST) if args.normalise else None
    if not args.offline:
        print("note: `kglab all` never fetches; run `kglab fetch` first to refresh the raw cache")
    result = pipeline.run_all(renormalise_from=cache, max_violations=args.max_violations)
    for line in result.log:
        print(line)
    print("PASS" if result.ok else "FAIL")
    return 0 if result.ok else 1


def _query(args: argparse.Namespace) -> int:
    if not pipeline.STORE_DIR.is_dir():
        print("error: no store; run `kglab all --offline` first", file=sys.stderr)
        return 2
    text = args.file.read_text(encoding="utf-8") if args.file else args.query_text
    if not text:
        print("error: give a query, or --file", file=sys.stderr)
        return 2
    store = serve.open_read_only(pipeline.STORE_DIR)
    try:
        body, kind = serve.run_query(store, text, "text/csv")
    except serve.QueryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if serve.uses_from(text):
        print(f"note: {serve.FROM_NOTE}", file=sys.stderr)
    # the CSV's own bytes: UTF-8 with CRLF row ends (RFC 4180), never re-encoded or re-ended by the console
    sys.stdout.flush()
    sys.stdout.buffer.write(serve.answer_csv(body) if kind.startswith("text/csv") else body)
    sys.stdout.buffer.flush()
    return 0


def _serve(args: argparse.Namespace) -> int:
    if not pipeline.STORE_DIR.is_dir():
        print("error: no store; run `kglab all --offline` first", file=sys.stderr)
        return 2
    serve.serve(pipeline.STORE_DIR, host=args.host, port=args.port)
    return 0


def _er_evaluate() -> int:
    """Score every gold sample that has labels: version 1's (development data) and the current holdout."""
    scored = 0
    for sample in er.SAMPLES:
        gold = er.ER_DIR / sample.folder
        if not (gold / er.LABELS).is_file():
            continue
        try:
            report = er_eval.evaluate(
                er.read_jsonl(gold / er.DESIGN), er.read_jsonl(gold / er.LABELS), sample_id=sample.sample_id
            )
        except er_eval.LabelError as exc:
            print(f"error: {sample.folder}: {exc}", file=sys.stderr)
            return 1
        (gold / er_eval.REPORT).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        scored += 1
        print(f"{sample.sample_id} ({sample.folder}):")
        head = report["headline_without_exact_names"]
        for metric in ("precision", "recall", "f1"):
            value, ci = head[metric], head["ci95"][metric]
            shown = "n/a" if value is None else f"{value:.3f}"
            print(f"  {metric}: {shown}" + ("" if ci is None else f" (95% CI {ci[0]:.3f}-{ci[1]:.3f})"))
        if report["labels"]["unsure"]:
            ways = ("same", "different")
            bounds = [head[f"unsure_as_{way}"][m] for m in ("precision", "recall") for way in ways]
            p_same, p_diff, r_same, r_diff = ("n/a" if v is None else f"{v:.3f}" for v in bounds)
            print(f"  unsure counted as same, then as different: precision {p_same}, {p_diff}; "
                  f"recall {r_same}, {r_diff}")  # fmt: skip
        print(f"  intra-rater kappa: {report['intra_rater']['kappa']}")
        if report["topup_due"] and sample == er.CURRENT:
            enough = f"{er_eval.ENOUGH_SAME} same or {er_eval.ENOUGH_DIFFERENT} different"
            print(f"  top-up due: fewer than {enough} labels; run `kglab er --topup`")
    if not scored:
        gold = er.ER_DIR / er.CURRENT.folder
        print(f"error: no labels at {gold / er.LABELS}: label the sample first (docs/LABELLING_GUIDE.md)",
              file=sys.stderr)  # fmt: skip
        return 2
    return 0


def _er(args: argparse.Namespace) -> int:
    if args.evaluate:
        return _er_evaluate()
    if not pipeline.STORE_DIR.is_dir():
        print("error: no store; run `kglab all --offline` first", file=sys.stderr)
        return 2
    try:
        import splink  # noqa: F401, PLC0415 - only to report a missing optional dependency clearly
    except ImportError:
        print("error: entity resolution needs Splink: run `uv sync --group er`", file=sys.stderr)
        return 2
    store = serve.open_read_only(pipeline.STORE_DIR)
    try:
        mode: er.SampleMode = (
            "again" if args.resample else "new" if args.sample else "topup" if args.topup else "none"
        )
        summary = er.run(store, organisations.load_registry(), sample=mode)
    except er.FrozenSampleError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


def _site(args: argparse.Namespace) -> int:
    if not pipeline.STORE_DIR.is_dir():
        print("error: no store; run `kglab all --offline` first", file=sys.stderr)
        return 2
    store = serve.open_read_only(pipeline.STORE_DIR)
    inputs = site.Inputs(kg=build.BUILD_DIR / "kg.nq", report=build.BUILD_DIR / "build-report.json")
    try:
        built = site.build_site(store, inputs, args.out)
    except site.SiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"site: {args.out}")
    print(f"graph: {built.quads} quads from {built.files} files, {built.gzip_bytes} bytes gzipped")
    for qid, ans in built.answers.items():
        print(f"question {qid}: {ans.rows} rows")
    print(f"preview: uv run kglab preview --dir {args.out}")
    return 0


def _preview(args: argparse.Namespace) -> int:
    if not (args.dir / "manifest.json").is_file():
        print(f"error: no site in {args.dir}; run `kglab site` first", file=sys.stderr)
        return 2
    server = http.server.ThreadingHTTPServer((args.host, args.port), site.pages_handler(args.dir))
    print(f"explorer at http://{args.host}:{server.server_address[1]}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kglab", description=__doc__)
    parser.add_argument("--version", action="version", version=f"kglab {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate", help="SHACL-validate an RDF dataset (TriG or N-Quads)")
    v.add_argument("data", type=Path)
    v.add_argument("--format", default="trig", choices=["trig", "nquads"])
    v.add_argument("--max-violations", type=_non_negative, default=0)
    v.add_argument("--report-json", type=Path, help="write the canonical JSON report to this file")
    v.set_defaults(func=_validate)
    f = sub.add_parser(
        "fetch", help="fetch raw source data into the checksummed cache (polite; see DATA_SOURCES.md)"
    )
    f.add_argument(
        "--sources",
        nargs="*",
        choices=FETCH_SOURCES,
        metavar="SOURCE",
        help=f"subset of: {' '.join(FETCH_SOURCES)} (default: all)",
    )
    f.add_argument(
        "--offline", action="store_true", help="read only from the cache; fail on anything missing"
    )
    f.set_defaults(func=_fetch)
    n = sub.add_parser(
        "normalise", help="normalise the raw cache into the committed tables (data/normalised)"
    )
    n.add_argument("--out", type=Path, default=tables.TABLES_DIR)
    n.add_argument("--max-errors", type=_non_negative, default=0)
    n.set_defaults(func=_normalise)
    a = sub.add_parser("all", help="tables -> graph -> SHACL -> store -> inferences, in one run")
    a.add_argument(
        "--offline", action="store_true", help="accepted for clarity: `all` never uses the network"
    )
    a.add_argument("--normalise", action="store_true", help="rebuild the tables from the raw cache first")
    a.add_argument("--max-violations", type=_non_negative, default=0)
    a.set_defaults(func=_all)
    q = sub.add_parser("query", help="run one read-only SPARQL query against the store (CSV out)")
    q.add_argument("query_text", nargs="?", help="the query text")
    q.add_argument("--file", type=Path, help="read the query from a file instead")
    q.set_defaults(func=_query)
    s = sub.add_parser("serve", help="a read-only SPARQL endpoint over the store, on localhost")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=7878)
    s.set_defaults(func=_serve)
    w = sub.add_parser("site", help="build the static graph explorer (runs in the browser; for GitHub Pages)")
    w.add_argument("--out", type=Path, default=site.OUT_DIR)
    w.set_defaults(func=_site)
    pv = sub.add_parser("preview", help="serve the built explorer on localhost as GitHub Pages would")
    pv.add_argument("--dir", type=Path, default=site.OUT_DIR)
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--port", type=int, default=8000)
    pv.set_defaults(func=_preview)
    e = sub.add_parser("er", help="organisation entity resolution: Splink model, clusters, gold candidates")
    how = e.add_mutually_exclusive_group()
    how.add_argument(
        "--sample", action="store_true", help="also draw the gold-set candidates (frozen once drawn)"
    )
    how.add_argument("--resample", action="store_true", help="draw them again (refused once labels exist)")
    how.add_argument("--topup", action="store_true", help="add more pairs to a labelled sample (D-010)")
    how.add_argument(
        "--evaluate", action="store_true", help="score the clusters against the gold labels (no retraining)"
    )
    e.set_defaults(func=_er)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
