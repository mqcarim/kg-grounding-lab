"""Command-line interface: ``kglab <command>``.

Each command is a thin wrapper: parsing and printing here, policy in pure functions that tests call directly.
"""

from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import rdflib

from kglab import (
    __version__,
    archive,
    build,
    census,
    doctor,
    documents,
    enrich,
    er,
    er_eval,
    organisations,
    overlap,
    paths,
    pipeline,
    seal,
    serve,
    shacl,
    site,
    tables,
)
from kglab.config import load_scope
from kglab.eval import EvalError
from kglab.eval import arms as eval_arms
from kglab.eval import bench as eval_bench
from kglab.eval import models as eval_models
from kglab.eval import runner as eval_runner
from kglab.eval.ollama import ChatOptions, Client
from kglab.fetch import codelists, iati, worldbank
from kglab.fetch import documents as wds
from kglab.fetch.cache import CacheCorruptError, MissingFromCacheError, RawCache, UpstreamChangedError
from kglab.fetch.http import FetchBlockedError, FetchError, PoliteClient

RAW_DIR = paths.REPO / "data" / "raw"
RAW_MANIFEST = paths.REPO / "data" / "manifests" / "raw.jsonl"
CHANGES = paths.REPO / "data" / "manifests" / "changes.jsonl"  # every upstream change a run accepted, and why
FETCH_SOURCES = ("worldbank", "codelists", "adb", "afdb", "ebrd", "gcf")  # the IATI ones match scope.toml


def run_validate(data: Path, fmt: str, max_violations: int) -> tuple[shacl.ValidationReport, bool]:
    """Validate a dataset file. An empty dataset fails: a pipeline gate must not pass on no input."""
    ds = rdflib.Dataset()
    try:
        ds.parse(data, format=fmt)
    except Exception as exc:  # rdflib raises per-parser types (BadSyntax, ParserError, SAXParseException)
        msg = f"{data} is not valid {fmt}: {type(exc).__name__}: {exc}"
        raise InputError(msg) from exc
    report = shacl.validate_dataset(ds)
    if not any(True for _ in ds.quads()):
        report = shacl.ValidationReport(
            results=report.results, integrity=(*report.integrity, "dataset is empty")
        )
    return report, report.passes(max_violations)


class InputError(Exception):
    """A user's input cannot be read: reported as one line, exit 2, never as a traceback."""


def _port(text: str) -> int:
    value = int(text)
    if not 0 <= value <= 65535:
        msg = "must be a TCP port, 0 to 65535"
        raise argparse.ArgumentTypeError(msg)
    return value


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
    """Run one fetch step. A block or a cold cache is reported and skipped, never worked around; a change
    upstream, a failed request, a corrupt cache file or a response that is not what the source should serve
    is reported and counted, and the run goes on to the next step."""
    try:
        print(f"{label}: {action()}")
    except FetchBlockedError as exc:
        print(f"{label}: BLOCKED ({exc}); recorded, not retried")
        return False
    except LookupError as exc:
        print(f"{label}: MISSING ({exc}); run without --offline to fetch it")
        return False
    except UpstreamChangedError as exc:
        print(f"{label}: CHANGED ({exc})", file=sys.stderr)
        return False
    except (FetchError, CacheCorruptError, iati.LicenceNotAllowedError, ValueError) as exc:
        print(f"{label}: FAILED ({type(exc).__name__}: {exc})", file=sys.stderr)
        return False
    return True


def _cache(manifest: Path, accept_changed: str | None) -> RawCache:
    if accept_changed is not None and not accept_changed.strip():
        msg = "--accept-changed needs a reason, recorded in the change log"
        raise InputError(msg)
    return RawCache(RAW_DIR, manifest, accept_changed=accept_changed is not None)


def log_changes(cache: RawCache, reason: str | None, path: Path | None = None) -> None:
    """Append each upstream change the run accepted to the committed change log, with the reason given."""
    if not cache.changed:
        return
    path = path or CHANGES
    path.parent.mkdir(parents=True, exist_ok=True)
    when = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        for change in cache.changed:
            row = {**asdict(change), "accepted_at": when, "reason": reason}
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            print(f"accepted change: {change.key} ({change.old_sha256[:12]} -> {change.new_sha256[:12]})")


def _from_archive(folder: Path) -> int:
    """Restore the raw cache from an unpacked deposit, every file checked against the committed manifest."""
    if not archive.ARCHIVE_MANIFEST.is_file():
        raise InputError(f"no {archive.ARCHIVE_MANIFEST}; this checkout has no deposit manifest")
    if not (folder / "raw").is_dir():
        raise InputError(f"{folder} holds no raw/ folder; unpack the deposit and pass its folder")
    try:
        keys = archive.restore(folder, archive.ARCHIVE_MANIFEST, RAW_DIR, index=documents.INDEX)
    except archive.ArchiveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{len(keys)} file(s) restored into {RAW_DIR}; next: kglab normalise")
    return 0


def _archive(args: argparse.Namespace) -> int:
    """Build the open deposit (D-016 item 7) and record its manifest in data/manifests/archive.jsonl."""
    try:
        entries = archive.build(
            RAW_DIR,
            RAW_MANIFEST,
            args.out,
            documents=(documents.CHUNKS_DIR, documents.INDEX),
            version=__version__,
        )
    except archive.ArchiveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    archive.write_jsonl((asdict(e) for e in entries), archive.ARCHIVE_MANIFEST)
    removed = Counter[str]()
    for e in entries:
        removed[e.redaction] += e.removed
    print(
        f"{len(entries)} files in {args.out}; removed: "
        + ", ".join(f"{k} {v}" for k, v in sorted(removed.items()) if k != archive.REDACTION_NONE)
    )
    if args.tarball:
        print(f"{args.tarball}: sha256 {archive.pack(args.out, args.tarball)}")
    return 0


def _fetch(args: argparse.Namespace) -> int:
    if args.from_archive is not None:
        return _from_archive(args.from_archive)
    scope = load_scope()
    cache = _cache(RAW_MANIFEST, args.accept_changed)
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
        log_changes(cache, args.accept_changed)
    print(
        f"scope {scope.sha256[:12]}; manifest {RAW_MANIFEST.relative_to(paths.REPO)}; {failures} not fetched"
    )
    return 1 if failures else 0


def _documents(args: argparse.Namespace) -> int:
    """The World Bank project documents (D-015): list, select, fetch, index and chunk. The committed index is
    rewritten only by a complete run, so a cold cache never empties it."""
    cache = _cache(args.manifest, args.accept_changed)
    projects = [r.project.id for r in tables.read_tables(args.tables).worldbank]
    client = None if args.offline else PoliteClient()
    try:
        corpus = documents.gather(client, cache, projects, documents.read_unavailable(args.unavailable))
    finally:
        if client is not None:
            client.close()
        log_changes(cache, args.accept_changed)
    kinds = Counter(r.doc_type for r in corpus.rows)
    size = sum({r.id: r.bytes for r in corpus.rows}.values())
    print(
        f"{corpus.projects} projects; {len(corpus.listed)} core documents listed, {len(corpus.selected)}"
        f" selected; {len(corpus.rows)} indexed ({len(corpus.chunked)} distinct, {size / 1e6:.1f} MB):"
        f" {dict(sorted(kinds.items()))}; {sum(len(c) for c in corpus.chunked.values())} chunks"
    )
    for key, why in sorted(corpus.unavailable.items()):
        print(f"unavailable: {key}: {why}")
    for key, why in sorted(corpus.failed.items()):
        print(f"failed: {key}: {why}", file=sys.stderr)
    if corpus.missing:
        print(
            f"FAIL: {len(corpus.missing)} file(s) not cached (first: {corpus.missing[0]}); run without"
            " --offline to fetch them. The index is not rewritten.",
            file=sys.stderr,
        )
    if corpus.failed:
        print(f"FAIL: {len(corpus.failed)} file(s) failed. The index is not rewritten.", file=sys.stderr)
    for why in corpus.changed.values():
        print(f"changed: {why}", file=sys.stderr)
    if corpus.changed:
        print(
            f"FAIL: {len(corpus.changed)} file(s) changed upstream; the recorded bytes are kept and the index"
            ' is not rewritten. To take the new versions: --accept-changed "<reason>".',
            file=sys.stderr,
        )
    if not corpus.complete:
        return 1
    documents.write_index(corpus.rows, args.index)
    documents.write_unavailable(corpus.unavailable, args.unavailable)
    documents.write_chunks(corpus.chunked, args.chunks)
    print(f"index {args.index}; chunks in {args.chunks} (local only)")
    return 0


def _overlap(args: argparse.Namespace) -> int:
    """DATA_SOURCES.md section 2a: no file git would track shares 12 words in a row with a local document."""
    texts = list(overlap.local_corpus(args.corpus)) if args.corpus.is_dir() else []
    if not texts:
        print(f"no local corpus in {args.corpus}: nothing to check (CI has none; the check is local-only)")
        return 0
    tracked = overlap.staged_files(paths.REPO) if args.staged else overlap.tracked_files()
    found = overlap.check(tracked.texts, texts, overlap.open_strings(args.tables))
    for o in found:  # the place and the document, never the document's words: the output is not a leak
        print(
            f"{o.path}:{o.line}: {o.count} sequence(s) of {overlap.N} words shared with document {o.document}"
        )
    kind = "staged files" if args.staged else "files"
    print(
        f"{len(tracked.texts)} {kind} checked against {len(texts)} local documents "
        f"({len(tracked.binary)} binary files skipped); {len(found)} file-document overlap(s)"
    )
    return 1 if found else 0


def _doctor(args: argparse.Namespace) -> int:
    """The local setup: the leak-check hooks where the documents are, gitleaks, the lock file."""
    found = doctor.problems(paths.REPO, args.corpus)
    for problem in found:
        print(f"FAIL {problem}")
    if found:
        return 1
    held = "held" if doctor.corpus_present(args.corpus) else "not held here"
    print(f"ok: hooks, gitleaks and uv.lock (local documents {held})")
    return 0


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
    text = args.file.read_text(encoding="utf-8") if args.file else args.query_text  # the input first
    if not text:
        print("error: give a query, or --file", file=sys.stderr)
        return 2
    if not pipeline.STORE_DIR.is_dir():
        print("error: no store; run `kglab all --offline` first", file=sys.stderr)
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
        # Intra-rater kappa stays in evaluation.json as D-013's record but is not reported: a model may
        # remember its first answer within a session, so 1.0 says little (D-013, D-019).
        if report["topup_due"] and sample == er.CURRENT:
            enough = f"{er_eval.ENOUGH_SAME} same or {er_eval.ENOUGH_DIFFERENT} different"
            print(f"  top-up due: fewer than {enough} labels; run `kglab er --topup`")
    if not scored:
        gold = er.ER_DIR / er.CURRENT.folder
        print(f"error: no labels at {gold / er.LABELS}: label the sample first (docs/LABELLING_GUIDE.md)",
              file=sys.stderr)  # fmt: skip
        return 2
    return 0


def _enrich_frame(folder: Path) -> int:
    """The concepts in scope, split, and the DAC targets; refused once the links are frozen (D-014)."""
    wb_table = tables.TABLES_DIR / "worldbank.jsonl"
    lists = enrich.CODELISTS_DIR
    if not wb_table.is_file() or not (lists / "Sector.json").is_file():
        print("error: needs the normalised tables and the cached IATI code lists (kglab fetch, normalise)",
              file=sys.stderr)  # fmt: skip
        return 2
    items = enrich.with_splits(enrich.concepts(r["project"] for r in enrich.read_jsonl(wb_table)))
    tgts = enrich.targets(
        json.loads((lists / "Sector.json").read_text(encoding="utf-8"))["data"],
        json.loads((lists / "SectorCategory.json").read_text(encoding="utf-8"))["data"],
    )
    rows = [enrich.as_row(c) for c in items], [enrich.as_row(t) for t in tgts]
    if (folder / enrich.PREDICTIONS).is_file() and (
        enrich.read_jsonl(folder / enrich.CONCEPTS),
        enrich.read_jsonl(folder / enrich.TARGETS),
    ) != (json.loads(json.dumps(rows[0])), json.loads(json.dumps(rows[1]))):
        print("error: the links are frozen and the frame on disk differs; a new frame needs a new decision",
              file=sys.stderr)  # fmt: skip
        return 1
    enrich.write_jsonl(folder / enrich.CONCEPTS, rows[0])
    enrich.write_jsonl(folder / enrich.TARGETS, rows[1])
    splits = Counter(c.split for c in items)
    print(
        f"{len(items)} concepts ({splits[enrich.DEV]} development, {splits[enrich.TEST]} test),"
        f" {len(tgts)} targets"
    )
    return 0


def _enrich_pack(folder: Path, split: str, out: Path) -> int:
    """A labelling pack for one split: the guide, the items and the DAC list; no score, no prediction."""
    if split not in enrich.SPLITS:
        msg = f"--pack: the split is one of {', '.join(enrich.SPLITS)}, not {split!r}"
        raise InputError(msg)
    items = [c for c in enrich.read_concepts(folder / enrich.CONCEPTS) if c.split == split]
    tgts = enrich.read_targets(folder / enrich.TARGETS)
    out.mkdir(parents=True, exist_ok=True)
    enrich.write_jsonl(out / f"items-{split}.jsonl", enrich.labelling_items(items))
    (out / "dac-codes.txt").write_bytes(enrich.dac_list(tgts).encode("utf-8"))
    (out / "ENRICHMENT_GUIDE.md").write_bytes((paths.REPO / "docs" / "ENRICHMENT_GUIDE.md").read_bytes())
    print(f"{len(items)} {split} items -> {out}")
    return 0


def _enrich_predict(folder: Path) -> int:
    """Freeze the links of every concept with the recorded method; refused once test labels exist."""
    if any((enrich.gold_dir(enrich.TEST, folder) / r).is_file() for r in enrich.ROUNDS):
        print("error: test labels exist, so the links are frozen (D-014)", file=sys.stderr)
        return 1
    if not (folder / enrich.METHOD).is_file():
        print(
            f"error: no method at {folder / enrich.METHOD}: choose it on the development split",
            file=sys.stderr,
        )
        return 2
    try:
        embed = enrich.fastembed_model(paths.model_cache())
    except ImportError:
        print("error: enrichment needs fastembed: run `uv sync --group enrich`", file=sys.stderr)
        return 2
    except enrich.ModelMismatchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    method = enrich.Method.from_json(json.loads((folder / enrich.METHOD).read_text(encoding="utf-8")))
    items = enrich.read_concepts(folder / enrich.CONCEPTS)
    tgts = list(enrich.read_targets(folder / enrich.TARGETS).values())
    sims = enrich.similarities(embed, items, tgts, method)
    preds = [enrich.predict(row, tgts, method.thresholds, c.id) for c, row in zip(items, sims, strict=True)]
    enrich.write_jsonl(folder / enrich.PREDICTIONS, [enrich.as_row(p) for p in preds])
    print(f"{len(preds)} links frozen: {dict(Counter(p.label.split(':')[0] for p in preds))}")
    return 0


def _enrich_evaluate(folder: Path) -> int:
    """Build each labelled split's key from its two rounds, publish the links they agree on, score the frozen
    baseline against each key, and draw (or score) the owner's spot-check of the published links."""
    items = enrich.read_concepts(folder / enrich.CONCEPTS)
    tgts = enrich.read_targets(folder / enrich.TARGETS)
    preds = (
        enrich.read_jsonl(folder / enrich.PREDICTIONS) if (folder / enrich.PREDICTIONS).is_file() else None
    )
    keys: list[dict[str, object]] = []
    for split in (enrich.DEV, enrich.TEST):
        gold = enrich.gold_dir(split, folder)
        if not all((gold / r).is_file() for r in enrich.ROUNDS):
            continue
        rounds = [enrich.read_jsonl(gold / r) for r in enrich.ROUNDS]
        try:
            key = enrich.key_from_rounds(rounds[0], rounds[1], [c for c in items if c.split == split], tgts)
        except enrich.LabelError as exc:
            print(f"error: {split}: {exc}", file=sys.stderr)
            return 1
        enrich.write_jsonl(gold / enrich.LABELS, key)
        keys += key
        report: dict[str, object] = {"split": split, "agreement": enrich.agreement(key, tgts)}
        if preds is not None:
            mine = {c.id for c in items if c.split == split}
            report.update(enrich.evaluate([p for p in preds if p["concept"] in mine], key, tgts))
        _write_json(gold / enrich.REPORT, report)
        print(f"{split}: rounds agree {report['agreement']}")
        if preds is not None:
            print("  baseline (embedding matcher) against the key:")
            _print_rates(report, ("exact", "category", "group", "precision", "coverage"))
    if not keys:
        print("error: no split has both labelling rounds (docs/ENRICHMENT_GUIDE.md)", file=sys.stderr)
        return 2
    links = enrich.links_from_keys(keys, tgts)
    enrich.write_jsonl(folder / enrich.LINKS, links)
    usage = enrich.usage_coverage(items, links)
    summary: dict[str, object] = {
        "concepts": len(items),
        "labelled": len(links),
        "links": dict(sorted(Counter(r["label"].split(":")[0] for r in links).items())),
        "basis": dict(sorted(Counter(r["basis"] for r in links).items())),
        "links_id": enrich.links_id(links),
        "usage": usage,
    }
    print(f"published: {summary['links']} by {summary['basis']} -> {folder / enrich.LINKS}")
    print(f"coverage by use: {usage['all']['linked']} of {usage['all']['uses']} uses on a linked concept")
    try:
        summary["spot_check"] = _enrich_spot(folder, links, items, tgts)
    except enrich.LabelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _write_json(folder / enrich.REPORT, summary)
    return 0


def _enrich_spot(
    folder: Path, links: list[dict[str, Any]], items: list[enrich.Concept], tgts: dict[str, enrich.Target]
) -> dict[str, object]:
    """Draw the owner's spot-check once every concept is labelled; score it once the owner has done it."""
    spot = folder / enrich.SPOT_DIR
    if len(links) < len(items):
        return {"status": "waits for every concept to be labelled"}
    sample = enrich.spot_sample(links, {c.id: c for c in items}, tgts)
    enrich.write_jsonl(spot / enrich.SPOT_SAMPLE, sample)
    if not (spot / enrich.SPOT_CHECKS).is_file():
        print(f"spot-check pending: {len(sample)} links drawn to {spot / enrich.SPOT_SAMPLE}; D-020's"
              " enrichment pack (whitelist, random 40, decoys) replaces it once the feasibility census"
              " freezes the whitelist")  # fmt: skip
        return {"status": "pending", "drawn": len(sample)}
    result = enrich.spot_score(enrich.read_jsonl(spot / enrich.SPOT_CHECKS), sample)
    print(f"owner's spot-check: {result['checked']} of {result['drawn']} judged"
          f" ({result['correct']} correct, {result['wrong']} wrong, {result['unsure']} unsure)")  # fmt: skip
    _print_rates(result, ("precision",))
    return {"status": "done" if result["complete"] else "partial", **result}


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def _print_rates(report: Mapping[str, object], metrics: tuple[str, ...]) -> None:
    for metric in metrics:
        r = report.get(metric)
        if isinstance(r, dict) and r["rate"] is not None:
            lo, hi = r["ci95"]
            print(f"  {metric}: {r['rate']:.3f} ({r['k']}/{r['n']}; 95% CI {lo:.3f}-{hi:.3f})")


def _enrich(args: argparse.Namespace) -> int:
    folder = enrich.ENRICH_DIR
    if args.evaluate:
        return _enrich_evaluate(folder)
    if args.pack:
        return _enrich_pack(folder, args.pack[0], Path(args.pack[1]))
    if args.predict:
        return _enrich_predict(folder)
    return _enrich_frame(folder)


def _gold_dataset(args: argparse.Namespace) -> int:
    """D-022's gold dataset of the current build: write or check its committed summary."""
    from kglab import gold_dataset  # noqa: PLC0415 (only this command needs it)

    kg, report_file = build.BUILD_DIR / "kg.nq", build.BUILD_DIR / "build-report.json"
    if not kg.is_file():
        raise InputError(f"{kg} is missing; run `kglab all --offline` first")
    report = json.loads(report_file.read_text(encoding="utf-8"))
    try:
        tabs = tables.read_tables()
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab normalise` first") from exc
    try:
        gold = gold_dataset.build_gold(kg, report, tabs, organisations.load_registry(), build.read_manifest())
    except gold_dataset.GoldDatasetError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    text = gold_dataset.summary_text(gold.summary)
    target = gold_dataset.SUMMARY_FILE
    links = gold.summary["exact_links"]
    line = (
        f"gold dataset: {gold.summary['gold_quads']} quads; exact links {sum(links.values())} {links};"
        f" {gold.summary['sub_organisation_triples']} sub-organisation triples;"
        f" {gold.summary['gold_inferred_quads']} inferred; excluded {gold.summary['excluded_quads']}"
    )
    if args.check:
        same = target.is_file() and target.read_text(encoding="utf-8") == text
        print(
            line
            if same
            else f"FAIL: the gold dataset differs from {target.name}; run `kglab gold-dataset --write`"
        )
        return 0 if same else 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(line)
    return 0


def _feasibility(args: argparse.Namespace) -> int:  # noqa: PLR0911, PLR0912 - one branch per mode
    """D-022's feasibility census: the dev-country draw and design.json, and with ``--census`` (after
    ``kglab all``) every template's instances, pack B, the whitelist and the table."""
    from kglab import feasibility  # noqa: PLC0415 (only this command needs it)
    from kglab.feasibility import countries, marker, templates  # noqa: PLC0415

    try:
        tabs = tables.read_tables()
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab normalise` first") from exc
    try:
        result = countries.draw(tabs, organisations.load_registry(), load_scope(), countries.default_inputs())
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; the census key and the resolver's clusters must be committed") from exc
    try:
        written = templates.load_pool()
    except templates.TemplateError as exc:
        raise InputError(str(exc)) from exc
    if args.complete_pool:
        return _feasibility_complete_pool(written, tabs)
    if args.log_change:
        return _feasibility_log_change(written, args.log_change, args.decision or "", args.change or "")
    if args.authoring:
        return _feasibility_authoring(written, args.only or [])
    if args.document_check:
        return _feasibility_document_check(written, tabs, check=args.local_check)
    if args.headings:
        return _feasibility_headings(check=args.local_check)
    try:
        pool = marker.counted(written)
    except marker.MarkerError as exc:
        raise InputError(str(exc)) from exc
    if args.f_audit_draw:
        return _feasibility_audit_draw(pool)
    if args.f_audit:
        return _feasibility_audit(pool, tabs)
    if written and not pool:
        print(
            f"{len(written)} templates written; no pool-complete marker, so the census counts none"
            " (D-026, G6)"
        )
    folder = feasibility.FEASIBILITY_DIR
    target = folder / countries.OUTPUT
    text = countries.text(result)
    design_target, kinds, design = _feasibility_design(written)
    for c in result["combinations"]:
        if not c["fails"]:
            print(f"qualifies  {c['countries']}  {c['wholly_inside']:4d} records  {c['sha256'][:16]}")
    summary = (
        f"{result['qualifying']} of {len(result['combinations'])} combinations qualify"
        f" (failing rule 1: {result['failing_by_rule']['1']}, rule 2: {result['failing_by_rule']['2']},"
        f" rule 3: {result['failing_by_rule']['3']}); dev countries {result['dev']};"
        f" test countries {' '.join(result['test_countries'])}"
    )
    print(summary)
    files = {target: text, design_target: design}
    if args.census:
        files |= {folder / name: body for name, body in _feasibility_census(pool).items()}
    if args.check:
        return _feasibility_check(files, design_target, kinds)
    _feasibility_write(files, target, design_target, kinds)
    return 0


def _feasibility_check(files: Mapping[Path, str], design_target: Path, kinds: Mapping[str, Any]) -> int:
    failed = [p.name for p, body in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != body]
    try:
        committed = json.loads(design_target.read_text(encoding="utf-8")).get("e_frame_kinds")
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        committed = None
    if committed != kinds:
        print(
            f"FAIL: (e)'s frame kinds in {design_target.name} differ: a change to (e)'s list, rules or"
            " inputs is a logged deviation (D-025)"
        )
    for name in failed:
        print(f"FAIL: {name} differs from a fresh run; run `kglab feasibility --write`")
    if not failed:  # design.json holds the frame kinds, so a change to them is in ``failed`` too
        print(f"unchanged: {', '.join(sorted(p.name for p in files))}")
    return 1 if failed else 0


def _feasibility_write(
    files: Mapping[Path, str], target: Path, design_target: Path, kinds: Mapping[str, Any]
) -> None:
    """Writes every file, but never a changed country draw or changed (e) frame kinds: both are frozen."""
    if target.is_file() and target.read_text(encoding="utf-8") != files[target]:
        raise InputError(
            f"{target.name} differs from a fresh draw: the dev-country draw is never redone (D-022, D-023);"
            " record in DECISIONS.md what moved"
        )
    if (
        design_target.is_file()
        and json.loads(design_target.read_text(encoding="utf-8")).get("e_frame_kinds") != kinds
    ):
        raise InputError(f"(e)'s frame kinds differ from {design_target.name}: a logged deviation (D-025)")
    target.parent.mkdir(parents=True, exist_ok=True)
    for path, body in files.items():
        path.write_text(body, encoding="utf-8", newline="\n")
    print(f"wrote {', '.join(sorted(p.name for p in files))}")


def _signature_of(t: Any) -> str:
    from kglab.feasibility import templates  # noqa: PLC0415

    return templates.signature_text(t)


def _feasibility_authoring(pool: list[Any], only: list[str]) -> int:
    """D-026 G6's authoring runner: per template, what it may show while the pool is written."""
    from kglab.feasibility import allocate, authoring, signature, world  # noqa: PLC0415

    try:
        found = allocate.families(pool, _signature_of)
    except (allocate.AllocationError, signature.SignatureError) as exc:
        raise InputError(str(exc)) from exc
    try:
        loaded = world.load(pool)
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab all` first") from exc
    except ValueError as exc:  # a results file or a replacement refused
        raise InputError(str(exc)) from exc
    lines, done = authoring.run(pool, found, loaded.context, only)
    for text in lines:
        print(text, flush=True)
    return 0 if done else 1


def _local_results(target: Path, body: str, summary: str, *, check: bool) -> int:
    """Writes a local command's results file, or with ``check`` compares it and writes nothing."""
    same = target.is_file() and target.read_text(encoding="utf-8") == body
    if check:
        print(f"{'unchanged' if same else 'FAIL: differs from the local text'}: {target.name}; {summary}")
        return 0 if same else 1
    if not same:
        target.write_text(body, encoding="utf-8", newline="\n")
    print(f"{'unchanged' if same else 'wrote'} {target.name}: {summary}")
    return 0


def _document_cache() -> RawCache:
    return RawCache(RAW_DIR, wds.MANIFEST)  # the document texts' own manifest (local use only)


def _feasibility_document_check(pool: list[Any], tabs: tables.Tables, *, check: bool) -> int:
    """D-027, A2.3: the local part of (f)'s document check, written to document-check.json. It reads every
    indexed document's text from the raw cache, where the texts are, and refuses unless each one's SHA-256
    is the index's."""
    from kglab.feasibility import doccheck, facts  # noqa: PLC0415

    index = tuple(documents.read_index())
    cache = _document_cache()

    def read(d: documents.DocumentRecord) -> bytes | None:
        return cache.get(d.text_key) if d.text_key in cache else None

    try:
        results = doccheck.scan(index, read, doccheck.unlisted(facts.of(tabs, index)), pool)
    except (doccheck.DocumentCheckError, CacheCorruptError) as exc:
        raise InputError(str(exc)) from exc
    summary = (
        f"{len(results['documents'])} documents read, each with the index's SHA-256;"
        f" {len(results['templates'])} (f) templates (D-027, A2.3)"
    )
    return _local_results(doccheck.RESULTS, doccheck.text(results), summary, check=check)


def _feasibility_headings(*, check: bool) -> int:
    """D-027, A1.4: (e)'s heading rule over the local texts, written to headings.json."""
    from kglab.feasibility import frame_kinds, headings  # noqa: PLC0415

    cache = _document_cache()
    codes = frame_kinds.instrument_codes(paths.REPO / "data" / "normalised" / "worldbank.jsonl")
    try:
        results = headings.scan(
            documents.read_index(), codes, lambda key: cache.get(key) if key in cache else None
        )
    except (headings.HeadingsError, CacheCorruptError) as exc:
        raise InputError(str(exc)) from exc
    summary = f"{len(results['documents'])} documents with a stratum read, each with the index's SHA-256"
    return _local_results(headings.RESULTS, headings.text(results), summary + " (D-027, A1.4)", check=check)


def _feasibility_design(written: list[Any]) -> tuple[Path, dict[str, Any], str]:
    """design.json: the seed, (e)'s frame kinds, the planned counts and rules, and the hash of every committed
    input, the written templates among them, so the first counted census leaves it as the marker found it."""
    from kglab import feasibility  # noqa: PLC0415
    from kglab.feasibility import frame_kinds, run, world  # noqa: PLC0415

    kinds = frame_kinds.design(
        {
            "documents_index": paths.REPO / "data" / "documents" / "worldbank.jsonl",
            "normalised_worldbank": paths.REPO / "data" / "normalised" / "worldbank.jsonl",
        }
    )
    target = feasibility.FEASIBILITY_DIR / frame_kinds.DESIGN
    try:
        hashed = world.hashes(world.input_files(written))
    except ValueError as exc:  # an input holding a carriage return
        raise InputError(str(exc)) from exc
    return target, kinds, run.design_text(kinds, hashed)


def _feasibility_complete_pool(written: list[Any], tabs: tables.Tables) -> int:
    """D-026 G6 and D-027 M2: write the pool-complete marker, or refuse with the first rule the pool breaks.
    It runs on the machine that holds the texts: both local results files are recomputed first and must be
    the committed ones. The authoring run's lines are printed, as the marker commit's message carries them
    (M7)."""
    from kglab.feasibility import allocate, authoring, frame_kinds, marker, signature, templates, world  # noqa: PLC0415

    for name in (marker.MARKER, marker.LOG):
        if (templates.TEMPLATES_DIR / name).exists():
            raise InputError(f"{name} exists: the marker is written once; a change after it is logged (G6)")
    if _feasibility_headings(check=True) or _feasibility_document_check(written, tabs, check=True):
        raise InputError("the pool is not complete: a local results file is not what the texts give (M2)")
    try:
        families = allocate.families(written, _signature_of)
        loaded = world.load(written)  # assembles the gold dataset, which refuses an unused DAC concept (B4)
        e_dropped = templates.e_dropped()
    except (allocate.AllocationError, signature.SignatureError, ValueError) as exc:
        raise InputError(str(exc)) from exc
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab all` first") from exc
    lines, done = authoring.run(written, families, loaded.context, [])
    for line in lines:
        print(line, flush=True)
    ready = marker.Ready(
        authoring_done=done,
        e_dropped=e_dropped,
        index=tuple(documents.read_index()),
        codes=frame_kinds.instrument_codes(paths.REPO / "data" / "normalised" / "worldbank.jsonl"),
        gold=loaded.gold,
        design=_feasibility_design(written)[2],
    )
    if why := marker.refusal(written, ready):
        raise InputError(f"the pool is not complete: {why} (D-027, M2)")
    try:
        target = marker.write(marker.text(written))
    except marker.MarkerError as exc:
        raise InputError(str(exc)) from exc
    print(f"pool complete: {len(written)} templates and the files of D-027 M1 hashed in {target.name}")
    return 0


def _feasibility_log_change(written: list[Any], name: str, decision: str, change: str) -> int:
    """G6 stage 2: one line of POOL-log.jsonl for a frozen file or a template, with the hash computed here."""
    from kglab.feasibility import marker  # noqa: PLC0415

    try:
        row = marker.log_change(name, decision, written, change=change)
    except marker.MarkerError as exc:
        raise InputError(str(exc)) from exc
    print(f"logged in {marker.LOG}: {json.dumps(row, sort_keys=True)}")
    return 0


def _feasibility_audit_draw(pool: list[Any]) -> int:
    """D-027, A2.4: draw the owner's (f) audit from the committed census's drawn (f) instances, once, and only
    when a fresh census gives the committed ``instances.jsonl``: the pack is drawn from what the table
    counts."""
    from kglab import feasibility  # noqa: PLC0415
    from kglab.feasibility import faudit  # noqa: PLC0415

    if not pool:
        raise InputError("no pool-complete marker: the (f) audit is drawn after the first counted census")
    committed = feasibility.FEASIBILITY_DIR / "instances.jsonl"
    if not committed.is_file():
        raise InputError(f"{committed.name} is missing: commit the first counted census before the draw")
    fresh = _feasibility_census(pool)["instances.jsonl"]
    if committed.read_bytes() != fresh.encode():
        raise InputError(
            f"{committed.name} differs from a fresh census: commit the counted census"
            " (`kglab feasibility --census --write`) before the draw"
        )
    try:
        rows = [json.loads(line) for line in fresh.splitlines() if line.strip()]
        items = faudit.draw(faudit.drawn(rows, {t.id: t for t in pool}))
        faudit.write_pack(items)
    except faudit.AuditError as exc:
        raise InputError(str(exc)) from exc
    print(f"wrote {faudit.PACK.name}: {len(items)} items, ids only (D-027, A2.4)")
    return 0


def _feasibility_audit(pool: list[Any], tabs: tables.Tables) -> int:
    """D-027, A2.4: the owner's read of the (f) audit, on the machine where the texts are. Each item shows
    the question and every text the check read; the verdicts, ids only, go to f-audit-verdicts.json after
    each answer. Nothing printed here is committed."""
    from kglab.feasibility import doccheck, facts, faudit, world  # noqa: PLC0415

    try:
        items = faudit.read_pack()
        verdicts = faudit.read_verdicts(items)
    except faudit.AuditError as exc:
        raise InputError(str(exc)) from exc
    if not items:
        raise InputError(f"{faudit.PACK.name} is missing: run `kglab feasibility --f-audit-draw` first")
    by_id = {t.id: t for t in pool}
    stale = set(faudit.check_pack(items, by_id))
    if stale:
        print(f"{len(stale)} items stale (their template left the pool), not asked: {sorted(stale)}")
    asked = [i for i in items if i.id not in stale]
    try:
        loaded = world.load(pool)
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab all` first") from exc
    except ValueError as exc:  # a results file or a replacement refused
        raise InputError(str(exc)) from exc
    check = loaded.context.document_check
    assert check is not None
    index = tuple(documents.read_index())
    printed = doccheck.unlisted(facts.of(tabs, index))
    wanted = {a for i in asked for a in doccheck.anchors(by_id[i.template], dict(i.slots))}
    cache = _document_cache()
    try:
        local = faudit.local_naming(
            index,
            lambda d: cache.get(d.text_key) if d.text_key in cache else None,
            {a: printed[a] for a in wanted if a in printed},
        )
    except (faudit.AuditError, CacheCorruptError) as exc:
        raise InputError(str(exc)) from exc

    def view(item: faudit.Item) -> str:
        t, slots = by_id[item.template], dict(item.slots)
        question = faudit.question(t, slots, loaded.context.surfaces)
        return faudit.show(item, question, faudit.texts(t, slots, check, local))

    def answer(prompt: str) -> str:
        try:
            return input(prompt + "\n> ")
        except EOFError:
            return "q"

    unread: list[str] = []

    def skip(item: faudit.Item, exc: faudit.AuditError) -> None:
        unread.append(item.id)
        print(f"not asked: {exc}; no arm could read it, so the census counts it stale")

    left = faudit.sit(asked, verdicts, view, answer, faudit.write_verdicts, unread=skip)
    print(
        f"{len(asked) - left} of {len(asked)} answered, {len(unread)} not asked; {faudit.VERDICTS.name} holds"
        " ids and verdicts only"
    )
    return 0


def _feasibility_census(pool: list[Any]) -> dict[str, str]:
    """The census's files, from the build and the committed data."""
    from kglab.feasibility import allocate, instances, run, signature, world  # noqa: PLC0415

    try:
        families = allocate.families(pool, _signature_of)
    except (allocate.AllocationError, signature.SignatureError) as exc:
        raise InputError(str(exc)) from exc
    try:
        loaded = world.load(pool)
        outcomes = run.evaluate_pool(pool, families, loaded.context)
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab all` first") from exc
    except ValueError as exc:  # a results file refused, a stratum that differs (A1.2), a replacement refused
        raise InputError(str(exc)) from exc
    try:
        found = run.census(
            pool,
            families,
            outcomes,
            lambda t, o: world.facts(t, o, loaded.maps),
            loaded.world,
            rerun=instances.rerunner(loaded.context),
        )
    except ValueError as exc:  # a line refused (RunError), the ladder's or the table's refusal
        raise InputError(f"{type(exc).__name__}: {exc}") from exc
    print(
        f"census: {len(pool)} templates in {len(families)} families; {len(found.placed)} instances drawn or"
        f" in reserve; pack B {len(found.packb.anchors)} anchors ({found.packb.rows} rows,"
        f" {len(found.packb.cut)} cut); whitelist {len(found.whitelist.concepts)}"
    )
    return run.files(found, dev=loaded.dev, test=loaded.test)


def _census(args: argparse.Namespace) -> int:
    if args.key:
        return _census_key()
    try:
        tabs = tables.read_tables()
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab normalise` first") from exc
    result = census.draw(tabs, organisations.load_registry(), load_scope())
    files = census.rendered(result, census.describe(tabs))
    if args.check:
        changed = census.differences(files)
        for name in changed:
            print(f"differs: data/census/{name}", file=sys.stderr)
        print("FAIL: the census draw differs from what is committed" if changed else "census draw: unchanged")
        return 1 if changed else 0
    if census.rated():
        print("error: the census is rated; its draw is frozen (D-018)", file=sys.stderr)
        return 1
    census.write_all(files)
    counts = result.counts
    print(f"{sum(counts['units'].values())} units, {counts['block_pairs']} pairs in the block")
    print(f"{counts['candidates']} candidates {counts['by_tier']}; {counts['audit_drawn']} audit pairs")
    sheets = sum(name.startswith("sheets/") for name in files)
    print(f"{sum(name.startswith('batches/') for name in files)} batches, read as {sheets} sheets")
    return 0


def _packs(args: argparse.Namespace) -> int:
    """The owner's verification packs (D-020; docs/PACKS.md): build, check, or ingest an export."""
    from kglab import packs  # noqa: PLC0415 (the build reads the resolver and the census, heavy to import)

    if args.ingest:
        try:
            line = packs.ingest(
                args.ingest.read_text(encoding="utf-8"),
                today=datetime.now(tz=UTC).date().isoformat(),
                allow_drop=args.allow_drop,
            )
        except packs.PackError as exc:
            raise InputError(f"{args.ingest}: {exc}; nothing was written") from exc
        print(json.dumps(line, ensure_ascii=False, indent=1))
        return 0
    if args.allow_drop:
        raise InputError("--allow-drop goes with --ingest")
    try:
        files = packs.build()
    except packs.PackError as exc:
        raise InputError(str(exc)) from exc
    if args.check:
        changed = packs.differences(files)
        for name in changed:
            print(f"differs: data/packs/v1/{name}", file=sys.stderr)
        print("FAIL: the packs differ from what is committed" if changed else "packs: unchanged")
        return 1 if changed else 0
    if any(packs.GOLD_LINKS_DIR.glob("*.jsonl")):
        print("error: verdicts have been ingested; the packs are frozen (D-020)", file=sys.stderr)
        return 1
    packs.write(files)
    counts = json.loads(files[packs.KEY])["counts"]
    print(", ".join(f"{p}: {c}" for p, c in counts.items()))
    return 0


def _addendum_key() -> int:
    """D-019's key and estimates from the two rounds' answers: labels.jsonl and evaluation.json, post hoc."""
    from kglab import er_addendum  # noqa: PLC0415 (only this command needs it)
    from kglab.er import addendum  # noqa: PLC0415 (er's package import is heavy; only this command needs it)

    folder = er.ER_DIR / addendum.FOLDER
    v2 = er.ER_DIR / "gold-v2"
    try:
        design = er.read_jsonl(folder / "design.jsonl")
        v2_design, v2_labels = er.read_jsonl(v2 / "design.jsonl"), er.read_jsonl(v2 / "labels.jsonl")
        clusters = er.read_jsonl(er.ER_DIR / "clusters.jsonl")
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab addendum --draw` first") from exc
    wanted = [str(d["pair_id"]) for d in design]
    try:
        one, two = (
            er_addendum.read_round(folder / "rounds" / name, wanted, model)
            for name, model in er_addendum.ROUNDS.items()
        )
    except er_addendum.AnswerError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    entity = {str(r["record_id"]): str(r["cluster"]) for r in clusters}
    report = er_addendum.evaluate(v2_design, v2_labels, design, (one, two), entity)
    keyed = er_addendum.key(one, two)
    (folder / er_addendum.LABELS_FILE).write_text(
        er_addendum.labels_text(keyed), encoding="utf-8", newline="\n"
    )
    (folder / er_addendum.REPORT).write_text(er_addendum.report_text(report), encoding="utf-8", newline="\n")
    head = report["headline_without_exact_names"]
    ci, floor = head["clustered_ci95"]["recall"], head["exact_bound"]["recall_floor"]
    shown = "n/a" if head["recall"] is None else f"{head['recall']:.3f}"
    print(f"{report['pairs']} pairs {report['labels']}; kappa {report['rounds']['kappa']}")
    print(
        f"recall {shown}"
        + ("" if ci is None else f" (clustered 95% CI {ci[0]:.3f}-{ci[1]:.3f})")
        + ("" if floor is None else f"; exact floor {floor:.3f}")
        + " (post hoc, D-019)"
    )
    return 0


def _addendum(args: argparse.Namespace) -> int:
    from kglab.er import addendum  # noqa: PLC0415 (er's package import is heavy; only this command needs it)

    if args.key:
        return _addendum_key()
    try:
        records, pairs, found, development, before = addendum.load(er.ER_DIR)
    except FileNotFoundError as exc:
        raise InputError(f"{exc}; run `kglab er` first") from exc
    drawn, counts = addendum.draw(records, pairs, found, development=development, drawn_before=before)
    files = addendum.rendered(drawn, counts, records)
    folder = er.ER_DIR / addendum.FOLDER
    if args.check:
        changed = addendum.differences(files, folder)
        for name in changed:
            print(f"differs: data/er/{addendum.FOLDER}/{name}", file=sys.stderr)
        print(
            "FAIL: the addendum draw differs from what is committed"
            if changed
            else "addendum draw: unchanged"
        )
        return 1 if changed else 0
    if addendum.rated(folder):
        print("error: the addendum is labelled; its draw is frozen (D-019)", file=sys.stderr)
        return 1
    addendum.write_all(files, folder)
    cannot = counts["population"]["unscored-cannot-link"]
    sheets = sum(n.startswith("sheets/") for n in files)
    print(
        f"{counts['pairs']} pairs: {counts['allocation']} and the {cannot} cannot-link pairs; {sheets} sheets"
    )
    return 0


def _census_key() -> int:
    folder = census.CENSUS_DIR
    candidates, audit = (_jsonl(folder / name) for name in ("candidates.jsonl", "audit.jsonl"))
    shown = [str(r["pair"]) for r in (*candidates, *audit)]
    try:
        rounds = tuple(census.read_round(folder / "rounds" / r, shown) for r in census.ROUNDS)
    except census.RatingError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    decisions = census.key((rounds[0], rounds[1]))
    with (folder / "labels.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for row in decisions:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    design = json.loads((folder / "design.json").read_text(encoding="utf-8"))
    summary = census.summarise(candidates, audit, decisions, audit_pool=int(design["audit_pool"]))
    text = json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (folder / "summary.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"candidates: {summary['candidates']}; audit: {summary['audit']}; kappa {summary['kappa']}")
    return 0


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise InputError(f"{path} is missing; run `kglab census --draw` first")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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


EVAL_SEED = 42
EVAL_NUM_CTX = 8192
EVAL_NUM_PREDICT = 512


def _eval_spec(args: argparse.Namespace) -> eval_runner.RunSpec:
    return eval_runner.RunSpec(
        run_id=args.run_id,
        split=args.split,
        arm=args.arm,
        model=args.model,
        questions=args.questions,
        root=args.root,
        options=ChatOptions(seed=args.seed, num_ctx=args.num_ctx, num_predict=args.num_predict),
        repeat=args.repeat,
        limit=args.limit,
    )


def _eval_check(args: argparse.Namespace) -> int:
    """The server's version and every pinned model's digest; read-only (eval/models.json)."""
    client = Client(timeout=args.timeout)
    pins = eval_models.load()
    version = client.version()
    digests = eval_models.check(client.tags(), pins=pins)
    for name, digest in digests.items():
        print(f"{name}: digest {digest[:12]} as pinned")
    if version == pins.server_version:
        print(f"ollama {version}, as pinned")
    else:
        print(
            f"note: ollama {version} is running; models.json recorded {pins.server_version};"
            " each run records the version it ran on"
        )
    return 0


def _eval_run(args: argparse.Namespace) -> int:
    result = eval_runner.run(_eval_spec(args), client=Client(timeout=args.timeout), repo_root=paths.REPO)
    counts = result.manifest["counts"]
    print(
        f"run {args.run_id}: {counts['items']} item(s), {result.called} called,"
        f" {result.cached} from the cache;"
        f" ok {counts['ok']}, malformed {counts['malformed']}, refused {counts['refused']}"
        + (f", invalid {counts['invalid']}" if "invalid" in counts else "")
    )
    if validity := result.manifest.get("validity"):
        floor = validity["floor"]
        print(
            f"valid queries: {validity['valid']} of {validity['items']};"
            f" on (a) to (d), the floor's questions: {floor['valid']} of {floor['items']}"
        )
    ctx = result.manifest["context"]
    print(
        f"context: largest prompt {ctx['max_prompt_tokens']} tokens of num_ctx {ctx['num_ctx']};"
        f" {ctx['over']} call(s) short of reply room, {ctx['length_stops']} stopped for length,"
        f" {ctx['repeat_stops']} stopped for repeating"
    )
    print(f"manifest: {result.run_dir / 'manifest.json'}")
    return 0


def _eval_bench(args: argparse.Namespace) -> int:
    path, body = eval_bench.bench(_eval_spec(args), client=Client(timeout=args.timeout), repo_root=paths.REPO)
    totals, agree = body["totals"], body["agreement"]
    print(
        f"{totals['items']} item(s): latency mean {totals['latency_s_mean']} s, median"
        f" {totals['latency_s_median']} s; {totals['eval_tokens_per_s']} output tokens/s"
    )
    print("processor: " + (", ".join(p["processor"] for p in body["processor"]) or "not seen"))
    if agree["questions"]:
        print(f"repeats agree on {agree['same_answer']} of {agree['questions']} question(s)")
    print(f"bench: {path}")
    return 0


def _eval_score(args: argparse.Namespace) -> int:
    """Score a run against its questions' gold (EVAL_DESIGN section 3); writes ``score.json`` in the run."""
    from kglab.eval import score  # noqa: PLC0415

    run_dir = args.root / args.run_id
    if not run_dir.is_dir():
        raise EvalError(f"no run {args.run_id} in {args.root}")
    try:
        questions = score.checked_questions(run_dir, args.questions, gold_changed=args.gold_changed)
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        scored = score.score_run(run_dir, questions, repeat=int(manifest["repeat"]))
    except score.ScoringRefusedError as exc:
        raise EvalError(str(exc)) from None
    body = {
        "run_id": args.run_id,
        "questions_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "run_questions_sha256": manifest["questions"]["sha256"],
        "gold_changed": args.gold_changed,
        "summary": score.summary(scored),
        "items": [
            {"question_id": s.question_id, "repeat": s.repeat, "outcome": s.outcome, "set_f1": s.f1}
            for s in scored
        ],
    }
    (run_dir / "score.json").write_text(
        json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for cat, row in body["summary"].items():
        print(
            f"({cat}) {row['items']} items: correct {row['correct']}, wrong {row['wrong']},"
            f" abstained {row['abstained']}, failed {row['failed']}, unscored {row['unscored']}"
        )
    return 0


def _eval_names(args: argparse.Namespace) -> int:
    """The person-name scan of a run's answers (D-001 item 8): exit 1 on a hit; the text is never printed."""
    from kglab.eval import names  # noqa: PLC0415

    run_dir = args.root / args.run_id
    if not run_dir.is_dir():
        raise EvalError(f"no run {args.run_id} in {args.root}")
    known = names.known_names()
    hits = names.scan(run_dir, known)
    for hit in hits:
        print(f"{hit.file}: {hit.field}: {hit.rule}")
    print(f"{args.run_id}: {len(hits)} hit(s); {len(known)} listed contact(s) checked")
    return 1 if hits else 0


def _eval_freeze(args: argparse.Namespace) -> int:
    """``dev-freeze`` (D-033 step 6): with ``--write``, the record of each arm's final dev run, written only
    if every final run finished from a clean tree and the code still gives its values; without it, every
    value of the committed record the code no longer gives (exit 1 on one)."""
    from kglab.eval import freeze  # noqa: PLC0415

    path: Path = args.file or freeze.FREEZE_FILE
    if args.write:
        body = freeze.record(args.root, freeze.FINAL_RUNS)
        path.write_text(freeze.dumps(body), encoding="utf-8", newline="\n")
        for name, entry in body["arms"].items():
            print(
                f"{name}: {entry['run']} at {entry['commit'][:7]}, config {entry['arm_config_sha256'][:12]}"
            )
        print(f"wrote {path.name}")
        return 0
    defaults = ChatOptions(seed=EVAL_SEED, num_ctx=EVAL_NUM_CTX, num_predict=EVAL_NUM_PREDICT).as_dict()
    differing = freeze.check(freeze.load(path), options=defaults)
    for line in differing:
        print(line)
    if not differing:
        print(f"the code gives every value of {path.name}")
    return 1 if differing else 0


def _eval(args: argparse.Namespace) -> int:
    """``kglab eval``: a refusal, a server failure or a bad questions file is one ``error:`` line, exit 1."""
    try:
        result: int = args.eval_func(args)
    except EvalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return result


def _positive(text: str) -> int:
    value = int(text)
    if value < 1:
        msg = "must be a positive integer"
        raise argparse.ArgumentTypeError(msg)
    return value


def _questions(args: argparse.Namespace) -> int:
    """D-033 step 4: the dev questions under the scenario in force, from the frozen census (about 11 minutes).
    The test split is materialised only after ``dev-freeze`` (step 8), then printed as counts and hashes."""
    from kglab import questions  # noqa: PLC0415 (only this command needs it)

    if args.split == "test":
        raise InputError("the test split is materialised after the dev-freeze commit (D-033, step 8)")
    try:
        pool = questions.load_pool()
        found, loaded = questions.census(pool)
        selected = questions.select(found, pool, loaded.world)
        files = questions.dev_files(selected["dev"], pool, loaded.context)
    except (questions.QuestionError, ValueError) as exc:
        raise InputError(str(exc)) from exc
    folder = questions.QUESTIONS_DIR
    differing = [
        n
        for n, body in files.items()
        if not (folder / n).is_file() or (folder / n).read_text(encoding="utf-8") != body
    ]
    counts = selected["dev"].count()
    print(f"dev under {questions.SCENARIO}: {sum(counts.values())} questions " + str(counts))
    if args.check:
        if differing:
            print("differs from the committed files: " + ", ".join(differing))
            return 1
        print("unchanged: " + ", ".join(sorted(files)))
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (folder / name).write_text(body, encoding="utf-8", newline="\n")
    print(f"wrote {', '.join(sorted(files))} in {folder}")
    return 0


def _questions_parser(sub: Any) -> None:
    qs = sub.add_parser("questions", help="the question set under the scenario in force (D-033)")
    qs.add_argument("--split", required=True, choices=("dev", "test"))
    qs.add_argument("--check", action="store_true", help="compare with the committed files; write nothing")
    qs.set_defaults(func=_questions)


def _eval_parser(sub: Any) -> None:
    ev = sub.add_parser("eval", help="the evaluation harness: model check, runs, the dev benchmark")
    ev.set_defaults(func=_eval)
    esub = ev.add_subparsers(dest="eval_command", required=True)
    ck = esub.add_parser("check", help="the Ollama server's version and the pinned digests (read-only)")
    ck.add_argument("--timeout", type=float, default=900.0, help=argparse.SUPPRESS)
    ck.set_defaults(eval_func=_eval_check)
    sc = esub.add_parser("score", help="score a run against the gold answers; writes score.json in the run")
    sc.add_argument("--run-id", required=True)
    sc.add_argument("--questions", type=Path, required=True, help="the questions JSONL the run read")
    sc.add_argument("--root", type=Path, default=paths.runs_root(), help="the runs folder (data/runs)")
    sc.add_argument(
        "--gold-changed",
        action="store_true",
        help="the questions file differs from the run's only in its gold (runs before asked_sha256)",
    )
    sc.set_defaults(eval_func=_eval_score)
    nm = esub.add_parser(
        "names", help="scan a run's answers for person names (D-001 item 8); exit 1 on a hit"
    )
    nm.add_argument("--run-id", required=True)
    nm.add_argument("--root", type=Path, default=paths.runs_root(), help="the runs folder (data/runs)")
    nm.set_defaults(eval_func=_eval_names)
    fz = esub.add_parser(
        "freeze",
        help="dev-freeze: check the code against eval/dev-freeze.json; --write records the final runs",
    )
    fz.add_argument("--write", action="store_true", help="write the record from the final dev runs")
    fz.add_argument("--root", type=Path, default=paths.runs_root(), help="the runs folder (data/runs)")
    fz.add_argument("--file", type=Path, default=None, help=argparse.SUPPRESS)
    fz.set_defaults(eval_func=_eval_freeze)
    for name, func, help_text in (
        ("run", _eval_run, "run one arm and model over a split; resumable"),
        ("bench", _eval_bench, "the dev benchmark: run, then bench.json (latency, tokens/s, processor)"),
    ):
        r = esub.add_parser(name, help=help_text)
        r.add_argument("--arm", required=True, choices=eval_arms.ARMS)
        r.add_argument("--split", required=True, choices=("dev", "test"))
        r.add_argument("--questions", type=Path, required=True, help="a questions JSONL file")
        r.add_argument("--model", required=True, help="a model pinned in eval/models.json, e.g. qwen3:8b")
        r.add_argument("--run-id", required=True, help="the run's folder; the same id resumes it")
        r.add_argument("--limit", type=_positive, help="only the first N questions of the file")
        r.add_argument("--repeat", type=_positive, default=2 if name == "bench" else 1)
        r.add_argument("--seed", type=int, default=EVAL_SEED)
        r.add_argument("--num-ctx", type=_positive, default=EVAL_NUM_CTX)
        r.add_argument("--num-predict", type=_positive, default=EVAL_NUM_PREDICT)
        r.add_argument("--timeout", type=float, default=900.0, help="seconds to wait for one answer")
        r.add_argument("--root", type=Path, default=paths.runs_root(), help="the runs folder (data/runs)")
        r.set_defaults(eval_func=func)


def _retrieval_parser(sub: Any) -> None:
    """``kglab retrieval``: the ``vector`` arm's dense index and run files (:mod:`kglab.retrieval`)."""

    def run(args: argparse.Namespace) -> int:
        from kglab.retrieval import RetrievalError, commands  # noqa: PLC0415 - needs the enrich group

        opts = commands.Options(
            index_dir=args.index_dir,
            download=args.download,
            open_only=args.open_only,
            batch_size=args.batch_size,
            threads=args.threads,
            config=args.config,
        )
        try:
            if args.retrieval_command == "index":
                return commands.index(opts)
            if args.retrieval_command == "grid":
                return commands.grid_questions(opts, args.questions, args.out)
            return commands.search_questions(opts, args.questions, args.out)
        except RetrievalError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    rv = sub.add_parser("retrieval", help="the vector arm's retrieval: dense index and run files (local)")
    rv.set_defaults(func=run)
    rsub = rv.add_subparsers(dest="retrieval_command", required=True)
    ix = rsub.add_parser("index", help="build or resume the dense index (gitignored); writes its manifest")
    se = rsub.add_parser("search", help="write a run file per question: unit ids and scores per stage")
    se.add_argument("--questions", type=Path, required=True, help="a questions JSONL file (id, question)")
    se.add_argument("--out", type=Path, required=True, help="the folder the run files go to")
    gr = rsub.add_parser("grid", help="measure the declared grid of retrieval settings on dev (no model)")
    gr.add_argument("--questions", type=Path, required=True, help="the dev questions JSONL file")
    gr.add_argument("--out", type=Path, required=True, help="the folder grid.json goes to")
    for p in (ix, se, gr):
        p.add_argument("--index-dir", type=Path, default=paths.REPO / "data" / "index", help="local index")
        p.add_argument("--download", action="store_true", help="fetch a pinned model if not cached")
        p.add_argument("--open-only", action="store_true", help="the open text slice and fact sheets only")
        p.add_argument("--batch-size", type=_positive, default=64, help="texts per embedding batch")
        p.add_argument("--threads", type=_positive, help="CPU threads for the models (default: all)")
        p.add_argument(
            "--config", type=Path, help="a JSON file of retrieval settings (default: the defaults)"
        )


ACCEPT_HELP = (
    "take a source's new bytes where they differ from the manifest (refused by default), and log each change"
    " with this reason in data/manifests/changes.jsonl"
)


def build_parser() -> argparse.ArgumentParser:  # noqa: PLR0915 - one block per subcommand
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
    f.add_argument("--accept-changed", metavar="REASON", help=ACCEPT_HELP)
    f.add_argument(
        "--from-archive",
        type=Path,
        metavar="DIR",
        help="restore the raw cache from an unpacked deposit instead of the network (each file checked)",
    )
    f.set_defaults(func=_fetch)
    ar = sub.add_parser("archive", help="build the open deposit of the raw inputs, redacted (D-016 item 7)")
    ar.add_argument("--out", type=Path, required=True, help="an empty folder for the deposit")
    ar.add_argument("--tarball", type=Path, help="also pack it as a reproducible .tar.gz")
    ar.set_defaults(func=_archive)
    n = sub.add_parser(
        "normalise", help="normalise the raw cache into the committed tables (data/normalised)"
    )
    n.add_argument("--out", type=Path, default=tables.TABLES_DIR)
    n.add_argument("--max-errors", type=_non_negative, default=0)
    n.set_defaults(func=_normalise)
    d = sub.add_parser(
        "documents", help="World Bank project documents: fetch, index and chunk (local-use tier, D-015)"
    )
    d.add_argument("--offline", action="store_true", help="read only from the cache; fail on what is missing")
    d.add_argument("--tables", type=Path, default=tables.TABLES_DIR)
    d.add_argument("--manifest", type=Path, default=wds.MANIFEST)
    d.add_argument("--index", type=Path, default=documents.INDEX)
    d.add_argument("--unavailable", type=Path, default=documents.UNAVAILABLE)
    d.add_argument("--chunks", type=Path, default=documents.CHUNKS_DIR)
    d.add_argument("--accept-changed", metavar="REASON", help=ACCEPT_HELP)
    d.set_defaults(func=_documents)
    o = sub.add_parser("overlap", help="local leak check: no tracked file shares 12 words with a document")
    o.add_argument("--corpus", type=Path, default=RAW_DIR / "worldbank" / "documents" / "text")
    o.add_argument("--tables", type=Path, default=tables.TABLES_DIR)
    o.add_argument(
        "--staged",
        action="store_true",
        help="read the staged blobs (what the next commit holds), not the working tree: the pre-commit hook",
    )
    o.set_defaults(func=_overlap)
    dr = sub.add_parser("doctor", help="check the local setup: leak-check hooks, gitleaks, uv.lock")
    dr.add_argument("--corpus", type=Path, default=RAW_DIR / "worldbank" / "documents" / "text")
    dr.set_defaults(func=_doctor)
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
    s.add_argument("--port", type=_port, default=7878)
    s.set_defaults(func=_serve)
    w = sub.add_parser("site", help="build the static graph explorer (runs in the browser; for GitHub Pages)")
    w.add_argument("--out", type=Path, default=site.OUT_DIR)
    w.set_defaults(func=_site)
    pv = sub.add_parser("preview", help="serve the built explorer on localhost as GitHub Pages would")
    pv.add_argument("--dir", type=Path, default=site.OUT_DIR)
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--port", type=_port, default=8000)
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
    gd = sub.add_parser("gold-dataset", help="the gold dataset, without graph:er, enrich or inferred (D-022)")
    how5 = gd.add_mutually_exclusive_group(required=True)
    how5.add_argument("--write", action="store_true", help="build it and write its summary")
    how5.add_argument("--check", action="store_true", help="fail if it differs from the committed summary")
    gd.set_defaults(func=_gold_dataset)
    fz = sub.add_parser(
        "feasibility", help="the feasibility census: the dev-country draw, design.json and the census (D-022)"
    )
    how6 = fz.add_mutually_exclusive_group(required=True)
    how6.add_argument("--write", action="store_true", help="draw and write data/feasibility/v1")
    how6.add_argument(
        "--check", action="store_true", help="fail if a fresh draw differs from what is committed"
    )
    how6.add_argument(
        "--authoring",
        action="store_true",
        help="the authoring runner (D-026, G6): per template, passing bindings, failed checks, tags, done",
    )
    how6.add_argument(
        "--document-check",
        action="store_true",
        help="(f)'s document check over the local texts, written to document-check.json (D-027, A2.3)",
    )
    how6.add_argument(
        "--headings",
        action="store_true",
        help="(e)'s heading rule over the local texts, written to headings.json (D-027, A1.4)",
    )
    how6.add_argument(
        "--f-audit-draw",
        action="store_true",
        help="draw the owner's (f) audit from the counted census, once: f-audit-pack.json (D-027, A2.4)",
    )
    how6.add_argument(
        "--f-audit",
        action="store_true",
        help="the owner reads the (f) audit's items locally and answers each (D-027, A2.4)",
    )
    how6.add_argument(
        "--log-change",
        metavar="FILE_OR_TEMPLATE",
        help="after the marker: log a frozen file's or a template's new hash in POOL-log.jsonl (D-026, G6)",
    )
    how6.add_argument(
        "--complete-pool",
        action="store_true",
        help="write eval/templates/POOL.json, the pool-complete marker the census needs (D-026, G6)",
    )
    fz.add_argument(
        "--local-check",
        action="store_true",
        help="with --document-check or --headings: recompute from the local text, fail on a difference",
    )
    fz.add_argument("--only", nargs="*", help="with --authoring: templates whose id contains one of these")
    fz.add_argument(
        "--decision", help="with --log-change: the DECISIONS entry that allows it, e.g. 'D-027, A2.4'"
    )
    fz.add_argument("--change", choices=("drop", "defect fix"), help="with --log-change of a template")
    fz.add_argument(
        "--census",
        action="store_true",
        help="also check every template and write the census (instances, anchors, whitelist, table); needs"
        " `kglab all`",
    )
    fz.set_defaults(func=_feasibility)
    c = sub.add_parser("census", help="the cross-source project census (D-002, D-018)")
    how3 = c.add_mutually_exclusive_group(required=True)
    how3.add_argument(
        "--draw", action="store_true", help="draw the candidates, the audit sample and the rater batches"
    )
    how3.add_argument("--check", action="store_true", help="fail if a fresh draw differs from data/census")
    how3.add_argument(
        "--key", action="store_true", help="build the AI key from the two rounds' answers (D-018)"
    )
    c.set_defaults(func=_census)
    pk = sub.add_parser("packs", help="the owner's verification packs: build, check, ingest (D-020)")
    how5 = pk.add_mutually_exclusive_group(required=True)
    how5.add_argument("--write", action="store_true", help="build data/packs/v1/ from the frozen inputs")
    how5.add_argument("--check", action="store_true", help="fail if a fresh build differs from data/packs/v1")
    how5.add_argument(
        "--ingest", type=Path, metavar="FILE", help="check an export of pack.html; write data/gold-links/v1/"
    )
    pk.add_argument(
        "--allow-drop", action="store_true", help="with --ingest: accept an export lacking earlier verdicts"
    )
    pk.set_defaults(func=_packs)
    ad = sub.add_parser("addendum", help="the recall addendum to D-013: draw, check and key (D-019)")
    how4 = ad.add_mutually_exclusive_group(required=True)
    how4.add_argument("--draw", action="store_true", help="draw the pairs and the rater sheets")
    how4.add_argument(
        "--check", action="store_true", help="fail if a fresh draw differs from what is committed"
    )
    how4.add_argument(
        "--key", action="store_true", help="key the two rounds' answers and write the estimates (post hoc)"
    )
    ad.set_defaults(func=_addendum)
    n2 = sub.add_parser("enrich", help="link World Bank sectors and themes to DAC purpose codes (D-014)")
    how2 = n2.add_mutually_exclusive_group()
    how2.add_argument(
        "--pack", nargs=2, metavar=("SPLIT", "DIR"), help="write a labelling pack for dev or test"
    )
    how2.add_argument("--predict", action="store_true", help="freeze the links with the recorded method")
    how2.add_argument("--evaluate", action="store_true", help="build the keys and score the frozen links")
    n2.set_defaults(func=_enrich)
    _eval_parser(sub)
    _questions_parser(sub)
    seal.add_parser(sub, paths.runs_root())
    _retrieval_parser(sub)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command. A file that cannot be read or input that cannot be parsed ends with one ``error:``
    line and exit 2; a source or cache failure with one line and exit 1; a bug still shows its traceback."""
    args = build_parser().parse_args(argv)
    try:
        result: int = args.func(args)
    except (InputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except MissingFromCacheError as exc:  # e.g. `kglab all --normalise` before any fetch
        print(f"error: {exc}; run `kglab fetch` first", file=sys.stderr)
        return 2
    except (FetchError, CacheCorruptError, UpstreamChangedError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return result


if __name__ == "__main__":
    sys.exit(main())
