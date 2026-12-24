# Council member: Opus 5.5 (a subagent; read-only)

*Its report, as returned.*

## Claims checked

- **1 holds.** One wording fix: `kg_sparql` reads the build report's `store_nquads_sha256` through `report_sha()`
  (`src/kglab/eval/kg.py:41`), rather than hashing the report; `hybrid_ppr` uses `corpus_sha` with
  `graph_sha=report_sha()`; `corpus_manifest_sha` is in `runner.FROZEN_SETTINGS`. So 2 arms × 2 models = 4 of
  the 8 `frozen:` hashes would change.
- **1b holds.** `POOL-log.jsonl` is among the 173 files of `eval/dev-freeze.json`, and `freeze.check` would
  report it changed.
- **2 holds as far as the repository shows.** Zenodo's behaviour cannot be checked offline; `CHANGELOG.md`
  records that Zenodo archived v0.5.2.
- **3 holds.** The Croissant test also requires `graph-X.Y.Z.nq.gz` and `kglab-sources-X.Y.Z.tar.gz`.
- **4 holds.** `git diff --stat v0.5.2` is empty on both paths.
- **5 is consistent.** No Zenodo variable or token is referenced anywhere in the repository.
- **Option B's claim is wrong.** Re-attaching the 0.5.2 assets would not pass `deposit.yml`: it looks for
  `kglab-sources-${TAG#v}`, here `kglab-sources-prereg-v1.tar.gz` with its `.sha256` and a top folder of that
  name. A failed run on a release event opens no issue.
- **Two facts the brief misses.** `tests/test_acceptance.py` requires the range "D-001 to D-035" and fails if
  `## D-036 ` exists. Guard (a) requires only that the tag is an ancestor of HEAD (`src/kglab/eval/guard.py`),
  so documentation commits after the tag are allowed.

## Ruling: option A, with two additions

**Before the tag, in the commit that records the owner's answers:** D-036 in `docs/DECISIONS.md`;
`acceptance.yaml`'s `design.decisions` reads "D-001 to D-036"; `tests/test_acceptance.py` expects D-036 present
and D-037 absent. These are pre-tag, so nothing is post hoc; a D-036 added after the tag would fail that test.
`docs/PREREG_ONE_PAGE.md` gains the paragraph below. No dev-freeze source changes, and neither do the 8 frozen
hashes, `pyproject.toml`, the ontology, `.zenodo.json`, `CITATION.cff` or `croissant.json`.

**At the tag:** push the annotated `prereg-v1` and request a Software Heritage save (done before:
`CHANGELOG.md`). Wait for a visit whose snapshot holds `refs/tags/prereg-v1`. A post-tag commit records the
release, revision and snapshot SWHIDs, the tag object's hash and the visit date in `CHANGELOG.md`, the README's
citation paragraph and `docs/DATASHEET.md`. **No test call before that visit is confirmed:** git dates are set by
whoever commits, and the visit date is the only independent proof that the record came before any result.

**The results release 0.6.0:** a normal bump after the run, whose notes and `.zenodo.json` cite the SWHIDs (not
GitHub links, so `tests/test_release_metadata.py` is unaffected).

**Not B:** a label decision, a test change and a re-packed deposit, not the 0.5.2 assets; `prereg-v1` would
become the latest release for the monthly check; the concept DOI would resolve to a record that is not a
version, against the README's "Zenodo archives each release". Software Heritage already gives a permanent,
dated record; the DOI adds a way to find it, and 0.6.0 brings that. **Not C:** confirmed.

**The one page:** "After your yes, the tag `prereg-v1` is pushed and Software Heritage keeps a permanent, dated
copy; its identifier goes in the README before any test question is run. No new DOI now: it comes with the
results release 0.6.0, which cites the tag. Nothing for you to do." No new question for the owner: A mints no
DOI and repeats an earlier kind of save.

**Risks left:**
1. The save may be slow or fail: retry, and say so in the record.
2. The guard checks only a local tag, so a moved tag would pass: add a check against the recorded tag object.
3. The sealed files are git-ignored, so Software Heritage holds only their hashes (in `acceptance.yaml`).
4. A reader who looks only at Zenodo sees nothing until 0.6.0.
5. The monthly deposit check keeps testing v0.5.2, which is valid because claim 4 holds.

Not verified offline: whether Zenodo or `release: published` treats a GitHub pre-release differently; it does
not change the ruling.
