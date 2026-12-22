# Maintaining kg-grounding-lab

For whoever keeps this lab running after its author. It says how to set up, what every switch does, how to
release, how to extend the mutation checks, what to do when a source changes, the yearly upkeep and how CI is
organised. The why of each design choice is in [DECISIONS.md](DECISIONS.md); the data rules are in
[DATA_SOURCES.md](../DATA_SOURCES.md). Neither may be edited after the fact: a change is a new entry.

## 1. Setup

1. **uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/)), version 0.11.8 or later; CI pins 0.11.8
   (`UV_VERSION` in `.github/workflows/ci.yml`). uv installs the Python of `.python-version` (3.12) and the
   locked dependencies.
2. **The dependencies, all groups:**
   ```bash
   uv sync --locked --all-groups   # dev (tests, ruff, mypy), er (Splink), enrich (fastembed)
   ```
   `--locked` refuses to run if `uv.lock` no longer matches `pyproject.toml`; never drop it in CI.
3. **Node 22**, for the tests that run the explorer's and the labelling tools' own JavaScript
   (`tests/test_site_parity.py`, `tests/test_labelling_tool.py`, `tests/test_spot_check_tool.py`). Without
   Node they skip locally; in CI they fail. The explorer's pinned engine and Playwright:
   ```bash
   (cd site && npm ci --ignore-scripts)
   (cd site && npx playwright install firefox webkit)   # only for site/tests/engines.mjs
   ```
   `site/tests/browser.mjs` also needs Chrome (see `CHROME` below).
4. **The git hooks:**
   ```bash
   uv tool install pre-commit && pre-commit install
   ```
   This installs both the pre-commit and the pre-push hooks (`.pre-commit-config.yaml`): ruff, ruff format,
   mypy, gitleaks over the staged changes, and `kglab overlap` (over the staged blobs before a commit, over
   the working tree before a push).
5. **gitleaks v8.30.1** on `PATH` ([github.com/gitleaks/gitleaks](https://github.com/gitleaks/gitleaks)); the
   gitleaks hook calls it directly. CI checks the same version by SHA-256.
6. **Check the setup:** run `uv run kglab doctor` after setup; it fails where the documents are and the hooks
   are not.

**Why the hooks matter.** `kglab overlap` is the leak check of DATA_SOURCES.md section 2a: it fails if any file
git tracks or would track shares 12 words in a row with a cached World Bank project document. It needs the
documents in `data/raw/worldbank/documents/text/`, and CI never has them, so **this check runs only on a machine
that holds the documents, through these hooks**. Skipping the hooks (`--no-verify`) on that machine skips the
only guard against committing licence-restricted text. On a machine without the documents the hook passes
trivially; run `uv run kglab documents` first if the change touches anything document-derived.

**First run.** `uv run pytest -n auto`, then `uv run kglab all --offline` (a few minutes; it must reproduce
`data/build/build-report.json` exactly, so `git diff --exit-code data/build/build-report.json` stays clean).

## 2. Environment variables

Every variable the code, tests, scripts and the explorer's checks read:

| Variable | Read by | Effect |
|---|---|---|
| `KGLAB_ROOT` | `src/kglab/paths.py` | The project root that holds `config/` and `data/`. Unset: the source checkout `kglab` was imported from, else the current directory. Set it when running an installed wheel against a checkout elsewhere. `scripts/logic_mutation.py` removes it from each mutant's environment. |
| `KGLAB_MODELS` | `src/kglab/paths.py` (`model_cache`) | Where local models (the fastembed embedding model of `kglab enrich --predict`) are stored. Unset: `%LOCALAPPDATA%\kglab\models`, else `$XDG_CACHE_HOME/kglab/models`, else `~/.cache/kglab/models`. Never inside the repository. The model is loaded only at its pinned revision, every file at its pinned SHA-256 (`MODEL_REVISION`, `MODEL_FILES` in `src/kglab/enrich.py`); other files are refused. |
| `LOCALAPPDATA`, `XDG_CACHE_HOME` | `src/kglab/paths.py` | Only the fallbacks for `KGLAB_MODELS`, in that order. |
| `KGLAB_REQUIRE_RAW` | `tests/test_trace_truth.py` | Any non-empty value turns the skip into a failure when `data/raw`, its manifest or the store is missing. Use it on the machine with the raw cache: `KGLAB_REQUIRE_RAW=1 uv run pytest -q tests/test_trace_truth.py` proves each explorer trace shows the true source file. |
| `KGLAB_REQUIRE_ENGINE` | `tests/test_site_parity.py` | Any non-empty value turns the skip into a failure when the explorer's engine (`site/node_modules/oxigraph`) is not installed. CI's explorer job sets it. |
| `CI` | `tests/test_site_parity.py`, `tests/test_labelling_tool.py`, `tests/test_spot_check_tool.py` | Any non-empty value (GitHub Actions sets `CI=true`) makes a missing Node a failure instead of a skip. |
| `HYPOTHESIS_PROFILE` | `tests/conftest.py` | `ci`: derandomised, so a red build reproduces exactly; prints the failing example's blob. `dev` (default): new random examples on each run. CI sets `ci`; so does `scripts/logic_mutation.py` for every mutant. |
| `GITHUB_SHA` | `src/kglab/site.py` (`source_commit`) | The commit `kglab site` records in the explorer's manifest. Unset: `git rev-parse HEAD`; outside git, none. |
| `CHROME` | `site/tests/browser.mjs` | Path to a Chrome binary, tried after `--chrome` and before the usual install paths. |
| `KGLAB_SITE` | `site/tests/browser.mjs`, `site/tests/engines.mjs` | Names the built site to serve in place of `--dir` (for a copy of the repository with no `_site/` of its own). |
| `KGLAB_SITE_MODULES` | `site/tests/engines.mjs` | The `node_modules` folder to load Playwright from, for the same case. |

CI also sets `PYTHONUTF8=1` and `FORCE_COLOR=1` for Python itself; the code does not read them.
`tests/test_pipeline.py` sets `PYTHONIOENCODING=cp1252` and `PYTHONUTF8=0` for one subprocess, to prove the
command line survives a legacy Windows console. No variable holds a secret: no job needs a key.

## 3. Release checklist

The release version is one string, `X.Y.Z`, in all of these places. `tests/test_ontology.py::test_versions_agree`
checks items 1 to 5 and the CHANGELOG heading, and `tests/test_doc_numbers.py` checks item 7 and the README's
build figures against item 11; the rest are checked by nothing, so go through the list.

1. `pyproject.toml`: `[project] version`.
2. `src/kglab/__init__.py`: `__version__`. It is also `kglab --version` and the fetcher's User-Agent
   (`kg-grounding-lab/X.Y.Z`).
3. `ontology/kgl.ttl`: `owl:versionInfo "X.Y.Z"` and `owl:versionIRI <https://w3id.org/kg-grounding-lab/ont/X.Y.Z>`;
   `owl:priorVersion` names the previous release's version IRI and `dcterms:modified` the release date.
4. `ontology/shapes.ttl`: `owl:versionInfo "X.Y.Z"` and `owl:versionIRI <https://w3id.org/kg-grounding-lab/shapes/X.Y.Z>`.
5. `ontology/vocab/geography.ttl`, `mappings.ttl`, `schemes.ttl`: `owl:versionInfo "X.Y.Z"` (every vocabulary
   file under `ontology/vocab/`).
6. `CHANGELOG.md`: rename `## [Unreleased]` to `## [X.Y.Z] - YYYY-MM-DD` and open a new `## [Unreleased]`.
   The versioning rule (major, minor, patch for the ontology) is at the top of that file.
7. `CITATION.cff`: `version: X.Y.Z` (tested since it read `0.2.0` while the package was `0.4.0`).
8. `docs/ONTOLOGY.md`: the title, `# Ontology (KGL) vX.Y.Z`.
9. `README.md`: the Phase 1 row of the status table names the ontology version.
10. `uv.lock`: run `uv lock`; the lock records the project's own version, and every CI job runs `--locked`.
11. `data/build/build-report.json`: run `uv run kglab all --offline` and commit the report, with
    `data/feasibility/v1/gold-dataset.json` from `uv run kglab gold-dataset --write` (it names the graph's hash). The store holds the
    ontology, so its version triples change `store_nquads_sha256`; `kg_nquads_sha256` and every count stay the
    same (checked on a trial bump to 0.4.1, 2026-12-16). Any other change in the report means the release
    changed the graph: find out why before releasing. Since `feasibility-v1` the pool-complete marker pins
    `gold-dataset.json`, so its new hash is logged as D-030 says: `uv run kglab feasibility --log-change
    data/feasibility/v1/gold-dataset.json --decision "D-030"`, then `uv run kglab feasibility --write --census`
    (only `design.json` may change, in that one hash), then the same `--log-change` for `design.json`.
12. Then the usual gates (section 8) and, after merging to `main`, the explorer republishes itself.
13. The open deposit (D-021): `uv run kglab archive --out ../kglab-sources-X.Y.Z --tarball
    ../kglab-sources-X.Y.Z.tar.gz`, on the machine that holds the raw cache and the chunk lists. It rewrites
    `data/manifests/archive.jsonl`; commit it if it changed (it changes only when a source file does). Write
    the tarball's SHA-256 to `kglab-sources-X.Y.Z.tar.gz.sha256` (`sha256sum` format) and attach both files to
    the GitHub release. Publishing the release runs `.github/workflows/deposit.yml`, which rebuilds the tables
    from the asset and must pass.
14. The published graph and the dataset metadata: copy `_site/graph.nq.gz` (from `uv run kglab site`) to
    `graph-X.Y.Z.nq.gz`; its unpacked N-Quads must hash to the build report's `store_nquads_sha256`. After the
    release commit, run `uv run python scripts/make_croissant.py --tag vX.Y.Z --graph ../graph-X.Y.Z.nq.gz
    --deposit ../kglab-sources-X.Y.Z.tar.gz` and commit `croissant.json` on its own, so the tag's blobs are the
    ones it hashed. Attach `graph-X.Y.Z.nq.gz` to the release with the deposit. `tests/test_release_metadata.py`
    checks that CITATION.cff, `.zenodo.json` and `croissant.json` name the version and pin every link to the tag.

Component versions are separate from the release version. Bump each when its output changes, never with a
release alone: `BUILDER_VERSION` (`src/kglab/build.py`, recorded in the build report), `TABLES_VERSION`
(`src/kglab/tables.py`, when a row's shape changes), `NORMALISER` and `CHUNKER` (`src/kglab/chunks.py`; they
are hashed into every chunk id, so a bump changes every chunk id), `GUIDE_VERSION` (`src/kglab/enrich.py`).

## 4. Mutation checks

Two scripts prove the tests guard what they claim to; CI's `mutation` job runs both, the logic mutants split over
three runners (`--shard 1/3` to `3/3`), because one runner no longer finished both inside 45 minutes.

- **Shape mutants** are generated from `ontology/shapes.ttl` (delete, weaken, flip each constraint):
  `uv run python scripts/shape_mutation.py --jobs 4`. A new constraint needs a test case that kills its
  mutants; nothing to register by hand.
- **Logic mutants** are written by hand in `scripts/logic_mutation.py`, list `MUTANTS`. Each one replaces one
  exact snippet of one source file in a temporary copy of the repository and runs the tests that should notice.

**To add a logic mutant**, append to `MUTANTS`:

```python
(
    Mutant(
        HTTP,
        "        if not state.robots.can_fetch(self.user_agent, url):",
        "        if False:",
        ("tests/fetch",),
    ),
)
```

- the path (a constant at the top, such as `HTTP`, or a new one for a new file);
- `old`: a snippet that occurs **exactly once** in that file, with its indentation (otherwise the mutant is an
  ERROR, never a kill);
- `new`: the broken version: a guard turned off (`if False:`), a boundary moved, a branch removed;
- `tests`: the test files or folders that must turn red. Keep it narrow: each mutant runs only these.

A mutant counts as killed only if pytest exits 1 (test failures). Any other exit code is an ERROR. The targeted
tests must pass on the unmutated copy first (the baseline). If the tests read a file the copy lacks, add it to
`COPY` at the top of the script.

```bash
uv run python scripts/logic_mutation.py --list            # every mutant
uv run python scripts/logic_mutation.py --only robots     # those whose snippet or path contains "robots"
uv run python scripts/logic_mutation.py --jobs 4          # all; exit 1 if any survives
uv run python scripts/logic_mutation.py --shard 2/3       # every third, from the second, as one CI runner does
```

A survivor means a missing test: write the test, do not delete the mutant. The README's Quality gates table
states the number of logic mutants; update it when it changes (`--list | wc -l`).

## 5. When a source changes

The raw cache never swaps bytes silently. A file the manifest already records is fetched again only when it is
missing from disk (a new machine, a cleared cache). If the source now serves other bytes, the cache keeps the
record and raises `UpstreamChangedError` (`src/kglab/fetch/cache.py`): `kglab fetch` reports the file as not
fetched; `kglab documents` reports every changed file, fails and does not rewrite its index. Live APIs update
their records, so a fetch into an empty cache months later should be expected to meet changes; the refusal is
the guard working.

To take the new version, deliberately:

```bash
uv run kglab fetch --accept-changed "<reason>"        # project data, code lists, IATI files
uv run kglab documents --accept-changed "<reason>"    # World Bank project documents and their lists
```

Each accepted change is appended to `data/manifests/changes.jsonl`: key, old and new SHA-256, old and new
retrieval times, when it was accepted and the reason. An empty reason is refused. Then rebuild what depends on
the files and look at the differences:

1. `uv run kglab normalise`, then `git diff --stat data/normalised`.
2. `uv run kglab all --offline`; the build report's hashes and counts will change. Then
   `uv run kglab gold-dataset --write`: the gold dataset's summary names the graph's hash (D-022).
   `uv run kglab feasibility --check --census` will fail if the tables, the census key or the resolver's
   clusters changed: the dev-country draw is never redone (D-022, D-023), and `--write` refuses to change
   `countries.json` or (e)'s frame kinds in `design.json` (D-025). Record in DECISIONS.md which combinations'
   counts moved and whether the dev countries would still qualify; once the draw is unchanged,
   `kglab feasibility --write --census` refreshes `design.json`'s input hashes and the census files.
3. `uv run --group er kglab er`, `kglab er --evaluate`, `kglab enrich --evaluate`; `git diff data/er data/enrich`.
   Entity-resolution clusters drawn from changed names can move, and the gold sets were labelled on the old ones.
4. For documents: the index's chunk digests change for each changed document; run `uv run kglab overlap`.
5. Commit the manifests, `changes.jsonl` and the rebuilt outputs together.

**Templates (D-022 step 4; D-026, G6).** Write a template in `eval/templates/<category>/` and its twin in
`kglab.feasibility.goldpy`, then run `uv run kglab feasibility --authoring --only <id>` (after `kglab all`): it
prints only what G6 allows while the pool is written. Never run `--census` on the pool and read its output until
`uv run kglab feasibility --complete-pool` has written `eval/templates/POOL.json` and it is pushed; until then
the census counts no template. After that commit, a change to a template is a drop or a defect fix, logged in
DECISIONS.md with the tables before and after, and the marker is written again in the same commit.

**Record it in [DECISIONS.md](DECISIONS.md)** as a new entry (never by editing an old one): which source and
files changed, the date, the old and new SHA-256 (or "see changes.jsonl, rows of DATE"), what changed in the
outputs (counts, build hashes, clusters, metrics), whether any pre-registered number or gold set is affected and
what follows from it. The reason given to `--accept-changed` is a one-line summary of that entry.

A source that **refuses access** (401, 403, 451, robots.txt, a CAPTCHA, a login) is a different case: it is never
worked around (D-005). Record it as unverified, and decide in DECISIONS.md what the lab does without it.

## 6. Scheduled checks

`.github/workflows/scheduled.yml` runs on the 3rd of every month (and by hand: Actions, "scheduled", "Run
workflow"). Each job that fails opens an issue titled "Scheduled check failed: ..." with its output, or adds a
comment to the open issue of the same title. Close the issue when the cause is fixed. **GitHub disables
scheduled workflows after 60 days without repository activity**; the Actions tab then shows it, and the
workflow must be re-enabled there.

| Job | Fails when | What to do |
|---|---|---|
| dependency audit | `osv-scanner` finds a known vulnerability in a package of `uv.lock` or `site/package-lock.json` | Read the advisory. If it affects how the lab uses the package, upgrade that package alone (`uv lock --upgrade-package NAME`, or `npm update NAME` in `site/` and then `site/vendor.json`) and prove the outputs unchanged (section 7). If it does not, record why in DECISIONS.md; osv-scanner reads an ignore list from `osv-scanner.toml` with a reason per entry. |
| link check | a link in README.md, DATA_SOURCES.md or docs/*.md is broken (config: `.github/lychee.toml`) | Fix the link. A site that refuses automated checks is never worked around: exclude it in the config with a comment and the date, and check it by hand. |
| deposit (`.github/workflows/deposit.yml`, also on every published release) | the latest release's deposit no longer rebuilds `data/normalised` byte for byte, or its tarball or a file fails its SHA-256 | A failing checksum means the asset was replaced or damaged: restore it from the release machine and say so in the release notes. A table difference at the release's own tag means the normaliser no longer reads the deposited files as it read the originals; that is a bug in the redaction or the normaliser, to fix before the next release. |
| source canary | `scripts/source_canary.py` finds a source whose response the fetcher's parsers refuse, a scope file whose publisher or licence changed, a missing in-scope country or document list, or a block | Run the canary locally (`uv run python scripts/source_canary.py`). A changed API needs a fetcher change with tests; a changed licence is a decision (DATA_SOURCES.md, DECISIONS.md) before anything is fetched again; a block is recorded and never worked around. The canary never writes to the cache. |

## 7. Yearly: dependencies and Python

Once a year, bump the dependencies and Python, and keep the bump only if the lab's numbers do not move.

1. Before: note `kg_nquads_sha256` and `store_nquads_sha256` in `data/build/build-report.json`, and make sure
   `git status data/` is clean.
2. Bump: the exact pins in `pyproject.toml` (`rdflib`, `pyshacl`, `pyoxigraph`, `httpx`; `splink` in group
   `er`; `fastembed` in group `enrich`), then `uv lock --upgrade`. For Python: `.python-version`,
   `requires-python`, the classifiers, `[tool.ruff] target-version`, `[tool.mypy] python_version`, and the
   `--python 3.12` of the package job in `ci.yml`. The explorer's engine (`site/package.json`, `oxigraph`)
   should move with `pyoxigraph`; `npm install` in `site/`, then record the new file hashes in
   `site/vendor.json` (CI fails until they match). The pinned CI tools (uv, ROBOT, gitleaks, osv-scanner,
   lychee, Node, Java) are bumped by hand with their SHA-256; Dependabot only proposes the GitHub Actions and
   npm updates.
3. Prove nothing moved:
   ```bash
   uv sync --locked --all-groups
   uv run kglab all --offline
   git diff --exit-code data/build/build-report.json    # same kg_nquads_sha256, same store hash and counts
   uv run kglab er && uv run kglab er --evaluate && uv run kglab enrich --evaluate
   git diff --exit-code data/er data/enrich             # same clusters, scores and evaluations
   uv run pytest -n auto
   uv run python scripts/shape_mutation.py --jobs 4 && uv run python scripts/logic_mutation.py --jobs 4
   ```
   On the machine with the raw cache, also `uv run kglab normalise` with `git diff --exit-code data/normalised`,
   and `uv run kglab documents --offline` with `git diff --exit-code data/documents`.
4. If all are identical, commit the bump. **If anything differs, keep the old pins** (or bump only the
   packages that change nothing) and record in DECISIONS.md which package and version moved which output, and
   why the pin stays.

The 2026-12-16 trial is the model: `requires-python` widened to `>=3.12,<3.14`, `uv lock` left every 3.12 pin
unchanged (only Python 3.13 wheels were added), and under Python 3.13 `kglab all --offline`, `kglab er`,
`kglab er --evaluate` and `kglab enrich --evaluate` reproduced `data/build`, `data/er` and `data/enrich`
byte for byte, and the test suite passed. Development stays on 3.12 (`.python-version`); CI's tests and graph
jobs run on both 3.12 and 3.13, on both operating systems, and the graph job requires the same bytes under each.

## 8. How CI is organised

`.github/workflows/ci.yml` runs on every pull request, every push to `main`, by hand, and once a month on
`main` (the 3rd, 05:47 UTC), so an unchanged repository is still rebuilt and tested; a failed scheduled run
is e-mailed to the owner by GitHub. Every job is offline
after installing dependencies: none fetches source data, calls a model or needs a secret. Actions are pinned
to commit SHAs (Dependabot, `.github/dependabot.yml`, proposes updates monthly); downloaded tools are pinned by
version and SHA-256. A newer push cancels an older run of the same pull request, never a run on `main`.

| Job | What it proves |
|---|---|
| `lint` | `ruff check`, `ruff format --check`, `mypy` (strict, over src, tests and scripts) |
| `test` (Ubuntu, Windows; Python 3.12 and 3.13) | the test suite, with branch coverage of at least 95%; the fixture validates through the command line |
| `graph` (Ubuntu, Windows; Python 3.12 and 3.13) | `kglab all --offline` reproduces the committed build report byte for byte; `kglab er`, `er --evaluate` and `enrich --evaluate` reproduce `data/er` and `data/enrich`; `kglab gold-dataset --check` reproduces the gold dataset's summary; `kglab feasibility --check --census` reproduces the country draw, `design.json` and the census files; on Ubuntu with Python 3.12, `kglab feasibility --authoring` fails if a template has no instance or its two implementations disagree on any binding (D-026, G6); `census --check` and `addendum --check` reproduce their draws; the store answers a query |
| `explorer` | the page's WebAssembly engine answers every competency question as pyoxigraph does; `kglab site`; headless Chrome (desktop and phone), Firefox and WebKit |
| `ontology` | OWL 2 DL profile and the ROBOT quality report |
| `mutation` | every shape mutant and every logic mutant is killed |
| `package` | the wheel validates without a checkout; the sdist holds nothing private (`scripts/check_dist.py`) |
| `secrets` | gitleaks over the full history |
| `pages` | on `main` only, after every other job passes: publishes the explorer to GitHub Pages |

What CI cannot check, because it has no downloaded data: the leak check (`kglab overlap`, the hooks of section
1), `tests/test_trace_truth.py` (run with `KGLAB_REQUIRE_RAW=1`), and reproducing `data/normalised` and
`data/documents` from the raw cache. Run those locally before a release.

`.github/workflows/scheduled.yml` holds the monthly checks of section 6.

## 9. Known limits, accepted

The Phase 2 engineering audit (docs/reviews/2026-12-16-phase2-close/audit-phase2-eng.md) named these. The
resolution deferred two and ruled on none of the others. Each is accepted here, by the maintainer under the
owner's delegation (D-022), with its reason and what would reopen it. The owner can overrule any of them.

| Audit row | Limit | Why it stays | Reopen when |
|---|---|---|---|
| 13b | `pipeline.run_all` passes state between steps in an untyped `holder` dict | Its steps and outputs are pinned by the byte-identical build in CI, so a typing slip cannot change a result silently | Phase 4 adds a step to the pipeline: type the steps' returns first |
| 13c | Paths are fixed at import (`paths.REPO` and the folders built from it); tests patch module globals | Only tests suffer, and `pipeline.Locations` already carries the paths a run writes to | A second data folder or a library user needs other paths |
| 13f | SHACL validation is most of `kglab all` (about 133 of 142 s) | CI's graph jobs finish well inside their 20 minutes; a faster validator would have to give the same report | The scope widens (D-002 trigger) or the graph job nears its timeout |
| 14a | `RawCache.put` rewrites the sorted manifest on every file | A whole rewrite keeps the manifest sorted and complete after a crash; a documents run spends seconds on it, against the hours the crawl delay takes | A fetch run's own time, not the crawl delay, becomes the limit |
| 14c | `scripts/` is outside coverage; the two mutation harnesses have no tests of their own | Each harness checks itself: the unmutated baseline must pass, every mutant's text must exist exactly once, and a test ties the README's count to the mutant list | A harness gains logic that no run exercises |

