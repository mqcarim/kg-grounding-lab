NOT YET (fixable before Phase 3)

# Phase 2 audit: engineering, reproducibility, longevity

Audited commit `9ff623c` (HEAD = local `origin/main`, working tree clean) on Windows, read-only, offline.

The core is strong: the build is deterministic and everything committed reproduces byte for byte (see "Checked, no findings"). It is not yet excellent because the things that make it last are missing or unenforced: the raw inputs live on one laptop, the licence guard is not actually installed, the fetcher records error pages as data, and several documents contradict the code. None of this needs a redesign; I estimate one to two days of work.

## Findings, most severe first

### 1. MAJOR. The raw inputs exist on one machine only; nothing is archived, released or citable
- **Defect.** `data/raw/` (634 MB) is gitignored and exists only at `the repository\data\raw`. The World Bank Projects API and the IATI "last known good" URLs serve live data, so a stranger who runs `kglab fetch` gets different bytes, different tables and a different graph. The only path to the reported numbers is the committed tables. The step raw -> tables can be checked by nobody but the owner.
- **Evidence.**
  - `git tag` lists only `100x/*` tags: no `v0.4.0`, no release, although CHANGELOG.md has entries 0.1.0 to 0.4.0.
  - `grep -n -i "zenodo\|doi\b\|backup\|software heritage" README.md DATA_SOURCES.md docs/DECISIONS.md docs/EVAL_DESIGN.md CITATION.cff` returns nothing.
  - `CITATION.cff:8` says `version: 0.2.0`; `pyproject.toml` says 0.4.0. It has no `date-released`, DOI or ORCID. `tests/test_ontology.py:134` (`test_versions_agree`) does not cover it.
  - The 212 MB of local-use World Bank documents also have one copy. DATA_SOURCES.md:110 admits a full rebuild is "best-effort"; if the laptop dies and the World Bank regenerates a text file, Phase 3 gold pointers (document + character offsets) cannot be checked by anyone, the owner included.
- **Fix.**
  1. Deposit the open-licensed raw files on Zenodo with `data/manifests/raw.jsonl`: World Bank Projects JSON (CC BY 4.0), the 18 IATI XML files (cc-by, odc-by, cc-zero), the IATI code lists. Leave out the EU country table, which DATA_SOURCES.md:27 says is not redistributed.
  2. Add `kglab fetch --from-archive <DOI or folder>` that fills the cache and verifies each SHA-256.
  3. Tag `v0.4.0`, cut a GitHub release, connect Zenodo, put the DOI in CITATION.cff and README, and add CITATION.cff to `test_versions_agree`.
  4. Keep an encrypted private off-site backup of `data/raw/worldbank/documents` and `data/interim/chunks`, and record in DATA_SOURCES §2a that it exists (private backup is not redistribution).

### 2. MAJOR. The leak check is not installed on the only machine that can run it
- **Defect.** `kglab overlap` is the sole enforcement of the non-redistribution rule and, by design, cannot run in CI. Three documents say the hooks run it. No hook is installed, and neither `pre-commit` nor `gitleaks` is on this machine.
- **Evidence.**
  - `ls .git/hooks | grep -v sample` prints nothing; `git config --get core.hooksPath` is empty; `which pre-commit gitleaks` finds neither.
  - Claims: README.md:285 ("fails a commit"), README.md:330, DATA_SOURCES.md:91, docs/DECISIONS.md:756.
  - The install command exists only as a YAML comment (`.pre-commit-config.yaml:3`); README never mentions it.
  - No harm so far: I ran `uv run kglab overlap` by hand: "261 files checked against 1512 local documents (1 binary files skipped); 0 file-document overlap(s)", 30 s.
  - Secondary: `overlap.tracked_files` (src/kglab/overlap.py:175-197) reads the working tree, not the index, so a partially staged file is checked in a form that is not what gets committed.
- **Fix.** Install the hooks now. Add a setup section to README. Add a guard that fails where the corpus exists and the hook does not (a test that is skipped in CI, or a `kglab doctor`). Read staged blobs (`git show :path`) in the pre-commit stage. Phase 3 writes gold answers from these documents, so this must be in force first.

### 3. MAJOR. The fetcher records HTTP error pages as source data, and silently replaces recorded checksums
- **Defect.**
  - `PoliteClient._get_with_retries` (src/kglab/fetch/http.py:187-213) handles 401/403/451, 404/410, 429/503 and 5xx, then returns everything else as success: 400, 405, 408, 409, 422, 204, 206. No caller looks at `Response.status` (`grep -rn "\.status\b" src/kglab` finds no fetch caller).
  - Nothing checks content type or shape before caching. `worldbank.fetch_country` caches first and parses after (src/kglab/fetch/worldbank.py:76-78).
  - For the raw sources, `RawCache.put` (src/kglab/fetch/cache.py:71-89) overwrites a manifest entry without comparing it with the recorded SHA-256. Only documents have the stale check. README.md:316 says a later fetch "can be checked against the one used here"; the tool does not check, only `git diff` would show it.
- **Evidence.** Experiment with `httpx.MockTransport` serving an HTML page with status 400 (a short script with `httpx.MockTransport`):
  ```
  document text cached from HTTP 400 -> 08f5ce6122f9 42 text/html
  iati cached: b'<html>Bad Request: maintenance'
  worldbank: JSONDecodeError | poisoned page left in cache: True
  3 manifest entries
  ```
  The same happens with status 200 and an HTML body. `tests/fetch/test_http.py` has no test for an unhandled 4xx, and the 6 mutants of http.py (all killed) do not touch this path. An API retired in three years will answer exactly this way.
- **Fix.** Treat any status but 200 as `FetchError`. Validate before `put` (JSON parses and has the expected keys; XML root is `iati-activities`; a document text is not `text/html`). When a key already has a manifest entry and the new bytes differ, refuse by default and offer `kglab fetch --accept-drift`, which prints old and new hash. Add tests and mutants.

### 4. MAJOR. Documents contradict the code and each other
Each of these is what a new maintainer or a reviewer reads first.
- README.md:369-370: "Human labels (the entity-resolution gold set and the judge-validation sample) will be the author's own, never model-generated." README.md:211 and D-012 say two AI models labelled the entity-resolution gold set. This is a direct contradiction on a point of scientific credibility.
- README.md:28: Phase 2 is "In progress" while every part of it is listed as done.
- README.md:85: CQ05 "0: no chunks yet (they come with the pre-registration)". `data/build/build-report.json` has `"chunks": 2305`. The query still returns 0 rows only because it names fixture project P000001 (`tests/cq/cq05-traceability-chunks.rq`).
- CITATION.cff:8: version 0.2.0 (see finding 1).
- DATA_SOURCES.md:185: "Documents (target 200, range 150-300)"; the corpus is 1,512.
- DATA_SOURCES.md:3: "All checks were made on 2026-12-14", although §2a was rewritten on 12-16.
- docs/ONTOLOGY.md:226: the single offline command is "(planned)"; it is `kglab all --offline`.
- docs/ONTOLOGY.md:291: IRIs "will resolve ... once the repository is public"; it is public.
- docs/DECISIONS.md:483: "a labelling pack is prepared locally"; it sits in `labels/`, which is untracked.
- **Fix.** Correct each line. Add a small test that greps README and CITATION for the version and for the build report's headline counts (projects, quads, chunks, documents), so the numbers cannot drift again.

### 5. MAJOR. `verify/` is 61 tracked files that nothing in the repository explains or can check
- **Defect.** `verify/ledger.tsv` (30 properties), `verify/history.tsv` (558 rows), `verify/red/`, `verify/mutation/`, `verify/edits/` are committed. No tracked file outside `verify/` mentions them, and no tracked tool reads or refreshes them. The tool is outside the repository.
- **Evidence.**
  - `git grep -n "verify/" -- . ':!verify'` and `git grep -n -i "ledger" -- . ':!verify' ':!data'` both return nothing. The README repository map (README.md:352-362) omits `verify/`.
  - The `covers_hash` cannot be recomputed: for `site-graph-pin` (covers `src/kglab/site.py`) the ledger has `7f4b2a4709c13fee`; SHA-256, SHA-1 and git blob hash of that file start `cc34c288`, `f7fa01d6`, `0f5941cc`.
  - One row claims something false: `cli-exits` says "every kglab command returns 2 when its input is missing" with status "holds". See finding 7.
- **Fix.** Either commit the checker script with a `verify/README.md` (columns, hash algorithm, how to re-run) and a CI step that fails on a stale `covers_hash`, or delete `verify/` from the repository. Evidence nobody can re-run is worse than none.

### 6. MAJOR. No gate protects the reported entity-resolution and enrichment numbers
- **Defect.** CI diffs only `data/build/build-report.json` (`.github/workflows/ci.yml`, graph job). Nothing re-runs `kglab er`, `kglab er --evaluate` or `kglab enrich --evaluate` on the real store and diffs `data/er/` and `data/enrich/`. No test ties `data/er/gold*/evaluation.json` to the committed labels: `grep -rn "gold-v2\|er_eval.REPORT" tests` finds nothing relevant, and `tests/test_er.py` uses `fake_trainer`. Enrichment has such a test (`tests/test_enrich.py:515`); entity resolution, which carries the README headline (precision 1.000, recall 0.73), has none.
- **Evidence.** I ran all three in a fresh clone on Windows and `git status --short` stayed empty, so they reproduce today, on one OS. Splink's EM on DuckDB has never been shown to give the same clusters on Linux.
- **Fix.** Add to the graph job, on both OSes: `uv sync --locked --group er`, then `kglab er`, `kglab er --evaluate`, `kglab enrich --evaluate`, then `git diff --exit-code -- data/er data/enrich`. Cost: about 10 s.

### 7. MINOR. Common user mistakes end in a Python traceback
- **Evidence** (each run by me; each prints a traceback):
  - `kglab query --file <missing>`: `FileNotFoundError` (src/kglab/cli.py:243).
  - `kglab validate README.md`: `rdflib ... BadSyntax` (cli.py:49).
  - `KGLAB_ROOT=<empty dir> kglab all --offline`: `FileNotFoundError ... tables.json`, and it creates `data/build` first.
  - `KGLAB_ROOT=<empty dir> kglab documents --offline`: `FileNotFoundError`.
  - `KGLAB_ROOT=<empty dir> kglab enrich --evaluate`: `FileNotFoundError ... concepts.jsonl`.
  - `kglab serve --port 99999`: `OverflowError`.
  - `kglab enrich --pack bogus <dir>` exits 0 and writes "0 bogus items" (cli.py:616 has no `choices`).
  - By reading: `_attempt` (cli.py:85-95) catches only `FetchBlockedError` and `LookupError`, so a network error or a 500 after retries (`FetchError`), `LicenceNotAllowedError` and `CacheCorruptError` crash `kglab fetch` in the middle of a run.
  - `kglab all --offline`: the flag does nothing (cli.py:581), and leaving it out prints a note.
- **Fix.** One handler in `main()` that maps `FileNotFoundError`, `FetchError`, `CacheCorruptError` and parse errors to "error: ..." with exit 2 or 1. Add `choices=("dev","test")` to `--pack`. Then correct the `cli-exits` ledger row.

### 8. MINOR. A changed document stops the run at the first one, with a manual remedy
- **Evidence.** `StaleDocumentError` leaves `documents.gather` at the first changed file (src/kglab/documents.py:82-119; cli.py:159). The message tells the user to "remove its manifest entry and record why" (src/kglab/fetch/documents.py:181-185), which means editing a 944 KB JSON Lines file by hand, with nowhere defined to record why. A stranger in 2029 cannot find out whether 3 or 300 documents changed.
- **Fix.** Collect every stale key and report the count and the affected projects before failing. Add `kglab documents --accept-changed <id> --reason "..."`, which writes to a committed `data/documents/superseded.jsonl`.

### 9. MINOR. No scheduled CI, no dependency audit, no link check
- **Evidence.** `grep -n "schedule\|cron" .github/workflows/ci.yml` returns nothing. `.github/dependabot.yml` covers `github-actions` and `npm` only; Python is left out on purpose, so nothing reports a CVE in httpx, rdflib, pyoxigraph or splink. There is no canary for the source APIs, and no check of the roughly 60 external URLs in DATA_SOURCES.md and RESEARCH_NOTES.md. The matrix has no macOS. Not checked by me (no network allowed): the current CI status on GitHub and whether the pinned action SHAs exist.
- **Fix.** A monthly workflow that (a) runs the whole CI, (b) runs `uv export --locked | pip-audit -r /dev/stdin` or `osv-scanner` on `uv.lock`, (c) runs lychee on the Markdown, and (d) makes one polite request per source to compare the response's shape with what the normalisers expect, opening an issue on failure. Remember that GitHub disables scheduled workflows after 60 days without activity.

### 10. MINOR. Nothing tells a new maintainer how to work on this
- **Evidence.** There is no CONTRIBUTING, maintainer or release document (`ls CONTRIBUTING* SECURITY*`: none). Not written down anywhere: how to cut a version (pyproject, ontology `versionIRI`, CHANGELOG, CITATION, build report), how to add a logic mutant, how to update the ledger, how to install the hooks, which environment variables exist (`KGLAB_ROOT`, `KGLAB_MODELS`, `KGLAB_REQUIRE_RAW`, `KGLAB_REQUIRE_ENGINE`, `HYPOTHESIS_PROFILE`). `labels/` and `.100x/` are ignored only through `.git/info/exclude` (`git check-ignore -v labels .100x`), which a clone does not carry; on a second machine `git add -A` would commit them.
- **Fix.** Add `docs/MAINTAINING.md` with setup, hooks, the release checklist, the env vars and "when a source changes". Move `labels/` and `.100x/` into `.gitignore`.

### 11. MINOR. Every IRI and the citation depend on one GitHub user name
- **Evidence.** The namespace is `https://mqcarim.github.io/kg-grounding-lab/ont#`. It is hashed into `kg_nquads_sha256` and written into every query and, from Phase 3, every gold answer. docs/ONTOLOGY.md:291-292 calls a w3id.org redirect "future work".
- **Fix.** Register `https://w3id.org/kg-grounding-lab/` before Phase 3. After questions and gold answers are frozen, changing the namespace invalidates them.

### 12. MINOR. Committed data carries no licence notice beside it
- **Evidence.** `ls data/*.md data/LICENSE*`: none. `data/normalised/*.jsonl` is World Bank CC BY 4.0 and IATI cc-by / ODC-BY material; the root LICENSE is Apache-2.0 "code only". The attribution text exists only in DATA_SOURCES.md §5. The AI-written label files in `data/er/gold*` and `data/enrich/gold-*` state no licence at all.
- **Fix.** Add `data/README.md` with a licence and attribution per folder, and name a licence for the labels (CC BY 4.0 or CC0).

### 13. MINOR. Code structure
The code is clean; these are the weak spots.
- `src/kglab/er.py` is 1,247 lines holding name canonicalisation, rules, Splink training, clustering, sampling and file output. Split it into `er/names.py`, `rules.py`, `model.py`, `sample.py`.
- `pipeline.run_all` passes state between steps through `holder: dict[str, Any]` (src/kglab/pipeline.py:91-150), which strict mypy cannot check. Return typed values from each step.
- Paths are fixed at import (`paths.REPO`, then `RAW_DIR`, `STORE_DIR`, `ENRICH_DIR`, `ER_DIR`, `INDEX`), so tests monkeypatch about 15 module globals. Only `pipeline.Locations` does this properly.
- The baseline embedding model is pinned by name only (`enrich.MODEL = "BAAI/bge-small-en-v1.5"`, src/kglab/enrich.py:41, 250): no revision, no file hash. The committed `baseline.jsonl` replays, but cannot be regenerated once the upstream file changes.
- The sdist ships `tests/` without `data/` or `docs/ENRICHMENT_GUIDE.md` (pyproject.toml:63-68), so its tests cannot pass from the sdist (`tests/test_enrich.py:482` reads the guide).
- SHACL validation takes 133 s of the 142 s `kglab all` run (my fresh-clone log). The pre-registered scope widening would make it worse.

### 14. NIT
- `RawCache.put` rewrites the whole manifest on every file (src/kglab/fetch/cache.py:102-111): about 2,000 rewrites of a 944 KB file in one documents run.
- `kglab serve` does not check `Host`, so `--host 0.0.0.0` or a DNS-rebinding page can read the store. The data is public and the docstring says local use only.
- `scripts/` is outside coverage (`[tool.coverage.run] source = ["kglab"]`); the two mutation harnesses (1,147 lines) have no tests of their own. The ledger waives them.
- `requires-python = ">=3.12,<3.13"`: see the risks below.

## Checked, no findings

- **Deterministic rebuild from a fresh clone.** `git clone` into a scratch folder, `uv sync --locked --offline`, `uv run kglab all --offline`: PASS in 2 m 28 s, `git status` empty, `kg.nq` SHA-256 `b6ac48f9...` equal to the committed build report (159,159 quads, 523 graphs, 194,206 in the store).
- **Raw to tables.** `kglab normalise --out <scratch>` from the local cache: all four files byte-identical to `data/normalised/`.
- **Document index.** `kglab documents --offline` into scratch paths: index and manifest byte-identical; 1,560 rows, 1,512 distinct, 214,752 chunks.
- **Entity resolution and enrichment.** `kglab er`, `kglab er --evaluate`, `kglab enrich --evaluate` in the fresh clone change no tracked file. Printed recall 0.728 (CI 0.628-0.842) and precision 1.000 match the README.
- **Tests.** Main checkout: `uv run --group er pytest -q -n 6`: 1524 passed in 45 s, none skipped. Fresh clone, as CI runs it (`--all-groups --cov --cov-fail-under=95`): 1473 passed, 51 skipped (no raw cache, no npm engine), branch coverage 98.94%. Test names describe behaviour; 30 Hypothesis properties; warnings are errors; no flaky test seen in two runs.
- **Static checks.** `ruff check .`, `ruff format --check .` (87 files) and `mypy` strict (78 files) are clean. One `type: ignore` in `src`; every `noqa` has a reason.
- **Mutation harness.** `--list` gives 371 mutants, as README says. I ran only the http.py subset: 6/6 killed in 6 s. The full run was not done.
- **Packaging.** `uv build` and `scripts/check_dist.py dist` pass; the wheel has 52 files and includes the ontology.
- **Hygiene.** 262 tracked files, largest 7.2 MB (`data/normalised/iati.jsonl`); no binaries but one PNG; no e-mail address in `data/normalised`, `data/er`, `data/documents`; no document text tracked (leak check: 0 overlaps); runtime dependencies pinned with `==`, `uv.lock` has hashes; actions pinned by SHA; ROBOT and gitleaks pinned by SHA-256; engine pinned in `site/vendor.json`.
- **Not checked.** gitleaks (not installed here), the browser tests, CI status on GitHub, Linux behaviour, the JavaScript in `site/` beyond its pins.

## Longevity risks over 5 years, ranked

1. **Loss of the single local copy of the raw cache and documents** (finding 1). Probability high over five years, and the damage is permanent: raw -> tables and every document-based gold answer become unverifiable.
2. **Upstream drift of World Bank document text.** The Bank regenerates `.txt` renditions; the SHA check then fails closed, and without a kept copy the chunk ids and gold offsets point at nothing. Mitigation is the private backup, plus the drift survey of finding 8.
3. **API retirement or reshaping** (`search.worldbank.org/api/v2/projects`, `api/v3/wds`, `bulk-data.iatistandard.org/datasets-minimal`). Today the fetcher would cache the error page (finding 3), and nothing watches for it (finding 9).
4. **GitHub user-name namespace** (finding 11): a renamed account or moved repository breaks every IRI, the explorer links and the citation.
5. **Python 3.12 pin.** 3.12 reaches end of life in October 2028. The range `<3.13` plus exact pins on pyoxigraph 0.5.14, pyshacl 0.40.2, splink 5.0.0 and duckdb means the project then installs only while old wheels and uv's standalone 3.12 builds stay hosted. Add a yearly "bump and prove the same hash" task; the determinism gates make that cheap.
6. **CI rot without commits.** `ubuntu-24.04` and `windows-2025` images, Node 22 (end of life April 2027) and the pinned action SHAs will be retired; with no scheduled run the first sign is a red build years later.
7. **Evidence only its author can refresh** (`verify/`, finding 5) and process knowledge held in untracked `.100x/` and `labels/` (finding 10).
8. **Unreproducible labellers.** The gold labels come from `claude-sonnet-5-5` and `claude-opus-5-5`; those models will be retired. The label files are committed, which is the right mitigation; the exact prompts and packs are in untracked `labels/` and should be committed or archived with the Zenodo deposit.
9. **Embedding model availability** for the enrichment baseline (finding 13).
