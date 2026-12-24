# Brief: D-033 step 10, the independent audit before the owner's question B and the tag `prereg-v1`

Repo `<repo>` (public): a pre-registered comparison of four QA arms over a development-finance knowledge graph.
The plan (`docs/reviews/2026-12-22-prereg-plan/chair.md`, section 2) has 12 steps. Done: 1 to 9. Step 10 is
yours: "Independent audit (Fable), disclosed as Claude-family. Done means: findings fixed or logged. Gate:
audit closed." Step 11 is the owner's yes on a one-page summary, then the tag; step 12 builds leakage under a
second tag.

## What to audit

The range `907fd40..HEAD` (steps 7 to 9; `git log --oneline 907fd40..HEAD`), against the committed design.
In particular:
1. **`acceptance.yaml` and `tests/test_acceptance.py`** (step 9: "acceptance.yaml and its test against
   EVAL_DESIGN and table.json"). Does it freeze everything the plan and EVAL_DESIGN say the tag freezes
   (chair.md Q1 lists, among others, the arm-configuration freeze, counted totals from `table.json`, the
   test-split guard, the judge's selection rule, substitute rule and sampling seed, and section 6 as text with
   the embargo seed and metric definitions)? Is any value stated but not checked, or checked against the wrong
   source? Is it read correctly by `src/kglab/eval/guard.py` (`flat_keys`, `seal_problem`, `frozen_problem`)?
2. **`src/kglab/seal.py`** (step 8) against the ruling (`docs/reviews/2026-12-24-step8/ruling.md`) and D-035
   (EVAL_DESIGN sections 2, 4, 7, 9; DECISIONS D-035): the choice rule, the stop rules, opaque keys, what is
   printed on test, the scan, the copy, the manifest, the salted list, `score_with_gold`. Bugs, gaps, or a rule
   the code does not enforce.
3. **The step 8 record**: `data/questions/v1/test-manifest.json`, `test-drafting-log.jsonl`, the dev rehearsal
   (`data/questions/v1/rehearsal/`), the CHANGELOG and README text. Do the counts and claims match the files?
   Is anything disclosed that should not be, or not disclosed that should be (three test paraphrases reuse only
   the question's words in a new order; the first rehearsal was discarded; the verifier passed 264 of 264 on
   test)?
4. **Readiness for the tag**: what is still open before step 11 (the owner's yes) can be asked, and is the
   one page's content clear from the record (the (e) confirmation item, the backup request, the post hoc
   disclosures)?

## Rules for you

- Read-only: edit no file, commit nothing, run no `kglab seal`, `kglab questions` or `kglab eval run` command.
  You may run `uv run pytest -q tests/test_acceptance.py tests/test_seal.py`, `uv run kglab eval freeze` and
  read-only git commands.
- **Never open anything under `data/questions/v1/sealed/`** or any copy of it: the test instances are sealed
  and no one before the run may read them. Counts and hashes in the committed manifest are fine. Dev files
  (including `data/questions/v1/rehearsal/`) are fine.
- Read no World Bank document text (the local corpus); the committed documents are fine.
- You are the maintainer's model family (Claude), so your audit is not independent evidence; say so.

## Your answer

A paper with: a verdict ("ready for the owner's question B", "ready after fixes", or "not ready"); numbered
findings, each with a severity (blocker, major, minor, nit), the file and line, the evidence, and the fix; and
what you checked and found sound. Write it to `<scratch>/step10/audit.md` (the absolute path is in your task),
under 2,000 words.
