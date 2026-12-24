# Brief: how to release at `prereg-v1` without moving what it freezes

*For a council (two members, then a chair). Written by the maintainer on 2026-12-25. Read-only: nobody opens
`data/questions/v1/sealed/` or the sealed copy outside the repository.*

## The question

D-033's plan, step 11 (`docs/reviews/2026-12-22-prereg-plan/chair.md`, row 11): after the owner's yes, "the tag,
a release and a Software Heritage save". What should "a release" be?

## What the maintainer found (each checkable)

1. **The usual release changes frozen values.** `docs/MAINTAINING.md` section 3 bumps one `X.Y.Z` across
   `pyproject.toml`, `src/kglab/__init__.py`, the ontology (`owl:versionInfo`, `owl:versionIRI`,
   `owl:priorVersion`, `dcterms:modified`), the shapes and vocabularies. Those triples are in the store, so
   `store_nquads_sha256` changes (the 0.5.2 release commit `e510031` says so: "only store_nquads_sha256
   changes").
   - `kg_sparql` hashes the build report into its corpus hash (`src/kglab/eval/kg_sparql.py`, `report_sha()`),
     and `hybrid_ppr` hashes `graph_store_nquads_sha256` (`src/kglab/eval/hybrid_ppr.py`, `corpus_sha`). Both
     enter `runner.frozen_sha256`, so a bump changes 4 of the 8 frozen hashes in `acceptance.yaml` (`frozen:`)
     and the test run would no longer match them.
   - The bump also changes `gold-dataset.json`, whose new hash D-030 logs in `eval/templates/POOL-log.jsonl`,
     one of the 173 files `eval/dev-freeze.json` hashes, so `kglab eval freeze` would fail.
2. **A published GitHub release triggers two things.** Zenodo's GitHub integration (switched on by the owner)
   archives every published release as a new version under concept DOI 10.5281/zenodo.25520727, taking its
   metadata from `.zenodo.json`. `.github/workflows/deposit.yml` runs on every published release, and monthly on
   "the latest release": it downloads that release's deposit assets (`kglab-sources-X.Y.Z.tar.gz`) and rebuilds
   `data/normalised` byte for byte.
3. **The metadata names one version.** `tests/test_release_metadata.py` requires `.zenodo.json` and
   `CITATION.cff` to name the `pyproject.toml` version and every GitHub link in `.zenodo.json` to be pinned to
   `v<version>`; `croissant.json` must pin its files to the same tag and list two assets.
4. `data/normalised` and `data/manifests/archive.jsonl` are unchanged since `v0.5.2` (`git diff --stat v0.5.2`
   is empty), so the 0.5.2 deposit still rebuilds today's tables.
5. No Zenodo API token exists in this repository's environment; Zenodo is reached only through the GitHub switch.
   The maintainer spends nothing and never uses the owner's accounts beyond `gh` as `mqcarim`.

## Options the maintainer sees (add others)

- **A. Tag plus Software Heritage only.** Push the annotated tag `prereg-v1`, request a Software Heritage save
  of the repository (its anonymous save API), and record the snapshot's SWHID in the repository. No GitHub
  release, so no Zenodo version and no deposit run. The DOI-bearing archive comes with the results release
  (0.6.0, a normal bump after the test run), whose notes cite `prereg-v1` and the SWHID.
- **B. A GitHub release of `prereg-v1` with no version bump.** `.zenodo.json` and `CITATION.cff` name a
  pre-registration label and pin their links to `prereg-v1`. This needs a decision on the label and a change to
  `tests/test_release_metadata.py`, plus the 0.5.2 deposit assets attached again so `deposit.yml` passes.
  Zenodo mints a version DOI for the pre-registration.
- **C. A normal 0.6.0 release at the tag.** It changes four frozen hashes and the freeze record after the owner's
  yes: rejected unless the council sees a way the maintainer does not.

## What to weigh

- What a reader needs from a pre-registration: a public, timestamped and unchangeable record made before any
  test result exists. A git tag can be deleted by the repository's owner; Software Heritage and Zenodo cannot be
  changed afterwards.
- Nothing frozen may change. Every changed file is listed, and any change to a test is a decision in
  `docs/DECISIONS.md`.
- Longevity and how a reader finds the record (the README, the site, the Zenodo concept record).
- Work and failure modes after the yes, including the monthly deposit check on "the latest release".
- Whether the owner must be asked anything beyond the three questions already on the one page
  (`docs/PREREG_ONE_PAGE.md`). The owner has delegated decisions to councils and Fable; publishing is
  outward-facing and a Zenodo DOI cannot be withdrawn.

## What to return

A ruling of at most 400 words: the option (or a new one), each file it changes, what happens at the tag, what
the one page should say about it, and the risks left. Cite file paths for every factual claim you rely on.
