# Chair's ruling (Fable 5.2, a subagent; read-only): option A, with no new decision entry

*Its report, as returned. No tests were run for this ruling; its claims come from reading the files.*

**Option.** A: the annotated tag `prereg-v1` plus a Software Heritage save. No GitHub release and no DOI until
the results release 0.6.0. B and C are rejected, as both members ruled.

**Verified.**
- `tests/test_acceptance.py` requires "D-001 to D-035" and fails if `## D-036 ` exists; `acceptance.yaml`
  carries the same range.
- Guard (a) checks only that the local tag exists and is an ancestor of HEAD (`src/kglab/eval/guard.py`,
  `tag_problem`). Commits after the tag are allowed, but guard (d) needs them committed.
- `.github/workflows/deposit.yml` looks for `kglab-sources-${TAG#v}`, so the 0.5.2 assets would not pass under
  `prereg-v1`, and a failure on a release event opens no issue.
- D-033's text in `docs/DECISIONS.md` does not mention a release; the word is only in
  `docs/reviews/2026-12-22-prereg-plan/chair.md`, row 11.
- `src/kglab/eval/guard.py` is in `eval/dev-freeze.json`; `src/kglab/seal.py`, `src/kglab/cli.py`, the README,
  the changelog and the datasheet are not.

**No D-036.** Option A changes no test, design, threshold or decision text. A pre-tag D-036 would edit
`acceptance.yaml` and its test after `docs/reviews/2026-12-24-step10/final-check.md` passed them; no approved
value would move, but it buys nothing.

**Before the tag.** This folder is committed (brief, both rulings, this ruling, README), as guard (d) would
refuse a test run with it untracked. `docs/PREREG_ONE_PAGE.md` gains the paragraph below; it asks nothing, so
the final check's verdict stands.

**After the tag** (one commit, once a Software Heritage visit shows `refs/tags/prereg-v1`): `CHANGELOG.md`, the
README's citation paragraph and `docs/DATASHEET.md` record the tag object's hash, the commit, the release,
revision and snapshot identifiers and the visit date. No entry in `docs/DECISIONS.md`, and no edit to any file
hashed in `eval/dev-freeze.json` or to `docs/EVAL_DESIGN.md`. The full test suite runs before and after.

**The one page**, a new section "Then: the public record": "After your yes, the tag `prereg-v1` is pushed and
Software Heritage keeps a permanent, dated copy. Its identifier goes in the README, and no test question is run
before that visit is confirmed. No new DOI now: it comes with the results release 0.6.0, which cites the tag.
Nothing for you to do."

**The owner.** Nothing new to ask.

**Rejected.**
- Opus, a pre-tag D-036 with edits to `acceptance.yaml` and its test: unnecessary, as above.
- Opus, risk 2 as code now: the guard is frozen, and the tag object's hash does not exist before the tag. A check
  in `seal.py` or `cli.py` would be code added after the final check without an audit. Instead the post-tag record holds
  the hash, the maintainer compares `git rev-parse prereg-v1` with it before each test run, and the ledger
  records each run's commit (`guard.py`, `allow`).
- Sonnet, a post-tag entry in `docs/DECISIONS.md`: it fails `tests/test_acceptance.py`.
- Sonnet, a new `docs/PREREG_RECORD.md`: the three existing files suffice.

**Accepted.**
- Opus, no test call before the visit is confirmed: a written rule, on the one page (inside the tagged tree) and
  here; not in `docs/EVAL_DESIGN.md`, whose hash `acceptance.yaml` pins.
- Sonnet, risk 5: the 0.6.0 bump waits until every test run is complete in the ledger, because guard (e) would
  refuse a run after it.
- Both, a slow or failed save: retry, and record the true date.
