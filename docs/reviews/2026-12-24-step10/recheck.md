# Re-check of the step 10 fixes (commit `2411338`), before the owner's question B

*Auditor: Claude Fable 5.2, the maintainer's model family; not independent evidence. Read-only, under the
brief's rules: nothing under `<repo>/data/questions/v1/sealed/` or its copy was opened, listed, searched or
hashed; no World Bank document text was read.*

**Run:** `uv run pytest -q tests/test_acceptance.py tests/test_seal.py` on a `git archive 2411338` export
(`<scratch>/step10/recheck-head`): 35 passed, 1 skipped (the on-disk hash test). `uv run kglab eval freeze`
in `<repo>` (clean tree at `2411338`; the export lacks the enrich group): "the code gives every value of
dev-freeze.json".

**Not verified by me:** `kglab seal check` on test and on the copy; the "0 differ" recomputation of the stored
check codes; that the dev rehearsal still rebuilds byte for byte under the new code. The code items are from reading: a script
calling `seal.py`'s functions was refused by the session's permission rule.

## Verdict: ready after fixes

The 11 findings are fixed as the triage says; the new code and design text hold no blocker. The one page is
not yet fit to carry the setting question. Open: 2 major (both on the page), 6 minor, 1 group of nits.

## 1. The 11 findings

| # | State |
|---|---|
| 1 | Fixed: seeds and draw rules in sections 6 and 7; `acceptance.yaml` mirrors them, tested. One gap, item C. |
| 2 | Fixed: `close-e --default`, tested; section 7 states both paths; the "off" path's code is logged as owed. |
| 3 | Fixed: the test's recomputation of the `qwen2-5-3b` hashes is the runner's (`runner._settings`). |
| 4 | Logged in `triage.md`; accepted. The manifest's `drafts` holds the counts. The sessions' order rests on the maintainer's word. |
| 5 | Fixed, both rules tested; the seven codes equal the verify prompt's. |
| 6 | Fixed: `check_sealed`, `seal check [--copy]`, tested. See item G. |
| 7 | Fixed; "new order" is gone from the tracked files. |
| 8 | Fixed. `dev_freeze.commit` is still unchecked where the tag is absent (nit). |
| 9–11 | Fixed; the tree is clean. |

## 2. Open items

**A. Major. The "off" answer does not say what it sends or brings** (`<repo>/docs/PREREG_ONE_PAGE.md:38-40`).
D-033 records that the first question "did not say that (e) drafting sends World Bank chunks to Anthropic";
the page repeats the gap. Fix: say that "off" sends passages of the local-use World Bank documents to
Anthropic through this Claude session, and that the setting decides whether they may be used for training.
Add what follows later: the judge runs (paid, inside the USD 20 cap) and the owner labels 160 items plus 30
re-labels within 30 days, or (e) is "not assessed" all the same (section 7); the 20 facts may instead keep
the label "(e) gold AI-drafted, AI-verified, not reviewed by the owner" (section 9).

**B. Major. The default does not say it is final** (`PREREG_ONE_PAGE.md:41-42`). Section 7: "A later
confirmation does not reopen this." An owner who answers "don't know", meaning to check later, loses (e)
from the confirmatory record for good. Fix: add that sentence, and that PC2 and H-S1 are then not assessed.

**C. Minor. The new draw rules leave the hash input open** (`<repo>/docs/EVAL_DESIGN.md:587-591, 636-641`).
"SHA-256(seed, "correctness", arm, item id)" names no joining rule (`owner_draw` joins with a NUL byte, in
code). The judge's draw runs after outputs exist. Also undefined: what is taken if fewer than 40 (or 25)
negatives exist under the cap; whether "3 per question" means the base question. Fix: one sentence each;
amend today's Changes row; re-hash.

**D. Minor. "Labels that stand unless you act"** (`PREREG_ONE_PAGE.md:24-26`): not supported for two of the
three. D-032 closed D-031's reversal window by the owner's word, so the (f) audit label and the AI-labelled
entity-resolution gold cannot change now. Only the paraphrase label can (answer 3). Fix: split the line.

**E. Minor. "Disclosed as post hoc"** (`PREREG_ONE_PAGE.md:21-23`) lists three things; the record marks one.
The Changes table marks Anthropic's terms post hoc; the coder branch is "skipped (marked)"; today's row calls
the alias wording "not post hoc". Fix: say so.

**F. Minor. "It costs nothing"** (`PREREG_ONE_PAGE.md:14`) is true of the local `qwen3:8b` run only. The
frozen design also registers `qwen2.5:3b` (runtime not measured), two paid API tiers and, under "off", the
judge, inside a hard cap of USD 20. Fix: one clause.

**G. Minor. The backup goes stale at once; one copy is unnamed** (`PREREG_ONE_PAGE.md:28-33`). `check_sealed`
compares every file of the folder with the copy. `close-e --default` adds `e-state.txt`; `owner-pack` and
`owner-take` add two files; a "different" rebuilds the pair. The page asks for the backup first, so its check
will then print "copy differs". The manifest's status is read from `e-state.txt`: a restore from the old
backup returns it to "provisional". Fix: ask for the backup after the answers are applied (after a new
`seal copy`); have `close-e` print the "then: check, copy" line `owner-take` prints. Add that
the sessions' transcripts are a third plain copy (triage).

**H. Minor. Answer 3 leaves out what "now" involves** (`PREREG_ONE_PAGE.md:43-44`). Add: the file's path
(`owner-pack` prints its name only); open it outside any editor or terminal the maintainer's session is
attached to; a "different" needs the owner's own wording, which must keep every name and id exactly; any
"different" changes the sealed files, their hashes and the backup before the tag; more than 4 of 40 heads
every paraphrase result "paraphrase check failed". State the order: answers 1 and 3 are applied, then the tag
under 2 (under "off" it follows the gold loop "under that yes").

**I. Nits (log, or fix with the rest).**
- `owner-take` can be run again and overwrites the verdicts (section 9 offers the check once); it reports
  failed replacements as a count, with no item number or code.
- `_GROUPED` (`<repo>/src/kglab/seal.py`) also drops a plain space or comma between any digit and three
  digits: "2020 150" and "110,120,130" become one number each, so "gold-added" can miss a value there.
- Verdicts are keyed by (key, draft) without the question hash, and `take_drafts` no longer refuses a second
  draft n: if a base kept its id and its question changed, the old "pass" would cover the new draft. Not
  reachable today (ids hold the anchor); note it for part B.
- Today's Changes row has no D-number; D-033's text in DECISIONS still says "a named snapshot".

## 3. Sound

`close-e` (once, after the pair; the test ties `sealed.status` to the manifest). `check_sealed` (every layer,
unlisted files, the pair's hashes, the rebuild with an owner replacement, the salted list, a copy's missing,
changed and extra files). The owner pack (keys equal the draw; a replacement must pass the deterministic
checks; the verdict file is a hashed layer; the manifest counts `owner_written` and `failed`). `draft_counts`,
`by_key`, `SYNCED`, `layout`'s root. The page's figures match the record: 264, 528, the six counts, dev 66,
39 of 50 (0.78), about 9.8 hours, 3 redrafted, none flagged, 200 for (a) to (d), Holm over 5 tests at 0.05.

**Fixes before B:** A to H: edits to the one page (G also one printed line), and for C three sentences in
EVAL_DESIGN and a re-hash. I may be logged.
