# Council member: Sonnet 5.5 (a subagent; read-only)

*Its report, as returned. It verified the brief's claims 1 to 3 against the files cited and did not recheck
claims 4 and 5.*

**Ruling: option A, plus a record of the hashes kept beside it.**

Checked and correct: MAINTAINING section 3's bump and its effect on `store_nquads_sha256` (commit `e510031`);
`report_sha()` in `src/kglab/eval/kg.py`, which `kg_sparql.py` uses for `corpus_manifest_sha`; `corpus_sha` in
`hybrid_ppr.py`; `corpus_manifest_sha` in `runner.FROZEN_SETTINGS`, so four of the eight `frozen:` hashes would
change; `POOL-log.jsonl` among the 173 files of `eval/dev-freeze.json`; `tests/test_release_metadata.py` ties
`.zenodo.json` and `CITATION.cff` to the package version; `deposit.yml` runs on every published release and
monthly on the latest one, and needs that release's `kglab-sources-*.tar.gz` and its `.sha256`.

Option C is rejected. Option B costs more than it gives: `prereg-v1` would become the latest release, so the
monthly deposit check would fail unless the 0.5.2 assets were attached again; it needs a test change and a
decision; and it mints a DOI that cannot be withdrawn, under a label the owner has not been asked about.

**Option A.** No frozen file changes.
- At the tag: push the annotated tag `prereg-v1` on the approved commit, request one Software Heritage save and
  wait for the snapshot.
- One commit afterwards: `docs/PREREG_RECORD.md` (the tag, its commit, the SWHIDs of the snapshot and of the
  tagged revision, the date, the sealed hashes already public), an entry in `docs/DECISIONS.md`, and links from
  the README and the site. The SWHID cannot be in the tagged tree; the record says so.
- Check that the commit touches none of the 173 frozen files, nothing `tests/test_acceptance.py` reads, and not
  `docs/EVAL_DESIGN.md`. Run the tests before and after.
- A further copy that cannot be changed (a hand upload to Zenodo outside the GitHub switch) can wait for the
  owner.

**One page:** on yes, the tag is pushed and Software Heritage archives the repository; no GitHub release or
Zenodo DOI is made now; the DOI comes with the results release (0.6.0), which cites the tag and the SWHID.

**Questions for the owner:** none beyond the three.

**Risks left:**
1. The save can be slow or fail: say so in the record and retry. Never backdate it.
2. No DOI until 0.6.0. The SWHID and the pushed tag cover that gap.
3. The tag can be deleted until Software Heritage holds it: save right after the push.
4. After the tag, editing a hashed file breaks a test: post-tag commits add new files and docs only.
5. A 0.6.0 bump changes the four `frozen:` hashes. Decide before it whether the test run's recorded hashes must
   still match the tree after the run.
