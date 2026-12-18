# Third engineering audit before the pool-complete marker (HEAD e09bb4d)

Scope: `git diff 5ef1fc2..HEAD`, the fixes to the findings of `reaudit-engineering.md`, and the written
procedure after the marker (`<repo>/docs/FEASIBILITY.md`, "After the marker: the steps, in order", 1 to 7).

## What I ran

Read-only on the repository: the tree was clean before and after, HEAD is still e09bb4d, and no `POOL.json`
exists there. Nothing was counted over the pool or the corpus; no forbidden command was run anywhere; no local
text was read.

- Three copies from `git archive HEAD` under `<scratch>/audit3-copy` (LF bytes, no build, no texts).
- Copy 1: `marker.write(marker.text(templates.load_pool()))`, then the whole suite: **2282 passed, 65 skipped**.
- Copy 2 (marker written the same way), the drop procedure of step 5 by direct calls to
  `marker.log_change`, with the local rescan imitated (the dropped template's entry removed from
  `document-check.json`) and `design.json` written from `cli._feasibility_design` (never `--census`, never
  `--write` through the CLI):
  - a logged (f) drop, its `document-check.json` and `design.json` lines, then the whole suite: **1 failed**
    (finding 1);
  - with that one test patched in the copy: the mutation runner started from the copy: **baseline FAILED**
    (finding 2);
  - then an (e) drop, a (d) drop and a twin pair ((a) with its (f)), copy made a git checkout so the git-only
    tests run: **2284 passed, 63 skipped**.
- A synthetic tree (the tests' helpers), about 40 marker and log cases called directly.
- On the repository (the runner copies the tree itself): `scripts/logic_mutation.py --only <file> --jobs 6`
  for `feasibility/marker.py`, `faudit.py`, `world.py`, `templates.py`, `run.py`, `table.py` and `kglab/cli.py`:
  **287 of 287 listed mutants killed** (44, 43, 18, 61, 55, 30, 36).
- Copy 3 (no marker): 7 ad-hoc mutants of the new lines; 4 killed, 3 survived (finding 5 and two that change
  nothing that matters: a blank line in the log, the item id on the unprintable page).
- One boolean on the repository: the marker text is byte-identical on the Windows working tree and the LF
  archive.

## Verdict on the previous findings

1. A logged drop turns CI red: **partly fixed.** Three of the four pinned tests excuse logged drops; the
   first-pattern test still fails on an (f) drop (finding 1), and the fix to 7 makes every drop fail the
   mutation job (finding 2). The id-prefix rule and the removed duplicate check are sound.
2. A stale unanswered item, or an unshowable one, blocks the audit: **fixed**; tested and mutated. One side
   effect (finding 3).
3. The written procedure leaves CI red: **fixed for steps 1 to 4, 6 and 7**; step 5 is wrong in its last
   sentence (findings 1 and 2).
4. CRLF in `design.json`'s hand-written input: **fixed** for the replacements, the pack and the verdicts;
   tested and mutated. Other hashed inputs are still unguarded (finding 8).
5. The first counted census has never run: **protocol written** (steps 2 and 3); cannot be verified before
   the marker.
6. No CLI test of `--complete-pool` or `--log-change`: **fixed**; both tests check what reaches `Ready`, the
   marker text and the log call.
7. The mutation gate is vacuous after the marker: **fixed as described, and it creates finding 2.**
8. Tracebacks: **mostly fixed** (`--authoring`, `--f-audit`, the census, a non-UTF-8 log). Left: finding 6.
9. Nothing re-verifies the local results: **fixed by procedure** (step 7).
10. Holes in the log and the marker: **fixed**, each verified on the synthetic tree: a dropped template never
    returns (by `log_change` or by a hand-written line); a null line needs a hashed file; a log without its
    last newline is appended to on a new line; the marker and the pack go through a temporary file. Pinning
    `POOL.json` in CI was declined, with a stated reason.
11. Nits: noted in the procedure; nothing to verify.

## Findings, most severe first

No BLOCKER. Nothing found corrupts the marker, lets an unlogged change through, or makes the marker commit or
the first census commit red. Findings 1 and 2 are in unfrozen files (tests, the runner), so they can still be
repaired after the marker without a log line; they should go in before it because the procedure promises
what they break.

### 1. MAJOR: a logged (f) drop still fails one pinned test
- `<repo>/tests/test_feasibility_templates.py:352-353`.
- The set assertion on line 351 excuses the dropped id, but the loop that follows indexes `pool[tid]` for
  every id of `patterns-first.json`, the dropped one included: `KeyError`. The plain-wordings test beside it
  has the `if tid not in pool: continue` this one lacks.
- **Verified** in copy 2: after the drop, its log line, the rescan's `document-check.json` line and the
  `design.json` line, with `marker.counted` accepting the pool, the suite gives 1 failed, 2281 passed.
- Following step 5 literally leaves `tests` red on every runner. The other way out is to edit
  `eval/templates/f/patterns-first.json`, a frozen file, so one more log line that exists for a test.
- Fix: skip an id not in the pool, as the other test does. Correct step 5's last sentence only after the
  suite is green on a copy with an (f) drop.

### 2. MAJOR: after any logged drop the mutation job's baseline fails
- `<repo>/scripts/logic_mutation.py:2733-2737` with `<repo>/src/kglab/feasibility/marker.py:219-224` and
  `<repo>/tests/test_feasibility_templates.py:298, 351, 434`.
- The runner now deletes `POOL.json` and `POOL-log.jsonl` from each copy. `marker.dropped()` returns nothing
  without a marker, so in a copy the pinned tests excuse no drop while the template file is gone.
- **Verified** in copy 2 (with finding 1 patched, so the suite itself is green): the runner prints
  `baseline FAILED (pytest exit code 1)` on `test_each_f_template_holds_its_committed_first_pattern_list`
  and exits 2. By reading: the plain-wordings test fails the same way for an (f) drop, and the six-six-six
  test for a (d) drop that removes a family. The (e) pairs test skips in a copy (no git).
- Effect: every shard of the mutation job whose test list holds `tests/test_feasibility_templates.py` is red
  from the first drop on, with the unit tests green. This is the previous finding 1 again, moved to another
  job.
- Fix (no frozen file): keep `POOL-log.jsonl` in the copy and delete only `POOL.json`; have the tests take
  the dropped ids from the log's `drop` lines through a small test helper, not through `marker.dropped()`.
  Add a test that runs the pinned tests against a tree with a log and no marker.

### 3. MINOR: the forced "unsure" on an unprintable item counts against the audit, while the census calls the same item stale
- `<repo>/src/kglab/feasibility/faudit.py:358-363`; `<repo>/src/kglab/cli.py:933-938`;
  `<repo>/src/kglab/feasibility/run.py:743-758`.
- By reading. A valid instance always prints (`surfaces.unique` requires `printed`), so an item whose
  question cannot be printed is one with no valid instance now: the census lists it as stale and, unanswered,
  takes it out of the count expected. The sitting uses another test for stale (the template left the pool),
  still asks it, and accepts only `u` or `q`. `u` is a gold error: it adds one to `audited` and one to
  `stated`. Four such items in a pack of 30 fail the audit on a data change, not on the document check.
- The owner cannot pass it: `q` ends the sitting before every later item, which is the block the fix was
  meant to remove.
- Fix: in `cli.py` (not frozen), leave out of `asked` every item with no valid (f) instance now, as the
  census does. If the ruling is that such an item must count as stated, write that in D-027; if `sit` should
  skip it, that is a change to `faudit.py` and must go in before the marker.

### 4. MINOR: the first counted census reports any `ValueError` as one line with no traceback
- `<repo>/src/kglab/cli.py:989`, `:1000`.
- By reading. `except ValueError` now covers `run.census` and `run.evaluate_pool` whole. That catches the
  intended refusals, and also every programming error of that type (`zip(strict=True)`, `min()` of an empty
  list, a failed `int()`). The counted census has never run on the real pool; step 3 says a failure is fixed
  in the open and the marker stays. A one-line message with no location is the worst evidence for that.
- Fix (`cli.py`, not frozen): print the exception's class with the message, and re-raise when an environment
  variable or `--debug` is set; or catch the named error classes only.

### 5. MINOR: the `--f-audit` error path is untested
- `<repo>/src/kglab/cli.py:939-944`.
- **Verified**: replacing `except ValueError` by `except KeyError` there survives the four feasibility test
  files; the listed mutant covers the same line in `--authoring` only.
- Fix: one assertion in `test_a_refused_input_is_an_error_line_never_a_traceback`, and a mutant.

### 6. NIT: tracebacks left in the marker module (frozen after the marker)
- **Verified** on the synthetic tree: a `POOL.json` that is not UTF-8 gives `UnicodeDecodeError`
  (`marker.py:131`; only the log was fixed); a log line whose `template` is a list gives `TypeError`
  (`marker.py:165`); a missing `docs/DECISIONS.md` gives `FileNotFoundError` (`marker.py:125`). By reading: a
  replacement line that is not an object gives `AttributeError` (`world.py:301`).
- All refuse; none passes silently. Fixing them later costs a log line each, so decide now.

### 7. NIT: lines the log accepts that say nothing
- **Verified**: a `defect fix` line for a template whose hash has not changed is written; a second `drop` of
  a dropped template is refused with the words "never returns"; a null line for a fixed file that existed
  (the index, `design.json`) is accepted, after which `counted` passes with the file absent. The last is by
  design (a decision is cited); it is worth one sentence in the procedure.

### 8. NIT: the carriage-return guard is not on the hash
- `<repo>/src/kglab/feasibility/world.py:160-166`. By reading: `world.hashes` still hashes any bytes. The
  refusal for `e-replacements.jsonl` sits in `world.replacements`, reached only through `world.load`, so
  `kglab feasibility --write` without `--census` writes a `design.json` with the CRLF hash; the census that
  follows refuses, so it is caught if step 4 is followed. Hand edits to the other hashed inputs
  (`tests/cq/*.rq`, `data/normalised`) are unguarded, as before.

### 9. NIT: procedure wording
- Step 6 says to log a rewritten module "as a defect fix"; `--change` applies to templates only, and a file
  line carries no change field.
- Step 5 covers the rescan for an (f) drop only. A defect fix to an (f) template's patterns needs it too, and
  a fix to a twin's frame needs the same edit in the (f) file. The tool refuses both with a clear message.
- The append to the log is not atomic: a write cut short leaves a partial last line and every run refuses,
  naming the line, until it is removed by hand.

## Checked and found sound

- `marker._apply` and `expected`: a dropped template stays dropped through `log_change` and through a
  hand-written line; null only for a hashed file; a file taken away may return with a hash; a module added,
  logged and removed is accepted; refused lines are never written. 44 of 44 mutants.
- `marker.write` and `faudit.write_pack`: temporary file then replace; no temporary left; a stale `.tmp`
  blocks nothing; a second marker is refused.
- The log: CRLF line ends are read and the next line is appended with LF; a BOM, UTF-16, a partial last line,
  a wrong hash shape, an unknown decision and a template named by its path each give one `MarkerError`.
- `marker.dropped()`: empty with no marker; the ids with a null hash otherwise.
- `faudit`: the carriage-return refusal reads bytes; `report`'s count expected, the early failure and the
  table line agree at completion; `sit` on an unprintable item. 43 of 43 mutants, plus two ad-hoc.
- `run.apply_replacements`: the queue rule is consistent for a drawn anchor, the family's next reserve, one
  behind it and an all-reserve family; "thin" equals fewer drawn than dealt in every order of lines I tried
  by hand. The (kind, document) collision check cannot trip on a pool that passes `--authoring`: `load_pool`
  refuses two (e) templates of one pair, and `check_candidates` holds each template to its stratum's
  documents, which have one type each. 55 of 55 mutants.
- `templates.load`: with the id equal to the file name, the folder equal to the category and the id beginning
  with the category, no two files can share an id; the removed duplicate check was redundant.
- The suite with a marker and no log: green. With logged (e), (d), twin and (f) drops and the one-line patch
  of finding 1: green, the git-only tests included. `allocate.families` accepts the pool after those drops.
- Steps 1 to 4 by reading and by the copy: `design.json` is what the marker found (the `--check` test passes
  with the marker present), so the first census leaves it alone; "change, log, write, log `design.json`"
  never deadlocks; `--log-change` and both local commands run before `counted`. No pre-commit hook runs the
  tests, so the marker commit alone is not stopped locally.
- The sdist carries `docs/DECISIONS.md`, which a log line's check needs.

## Verdict

**Safe to write the marker: yes**, on the evidence above: written once, atomic, byte-stable across the two
trees, the suite green with it, every rule of the log holding under test and mutation, and no change since
5ef1fc2 that can make the marker commit or the first census commit red.

Change first, in the same commit as the marker's preparation: finding 1 (one line in a test) and finding 2
(the runner and a test helper), then correct step 5's last sentence. Without them the first legal drop turns
`tests` and the mutation job red. Decide finding 3 now if its answer is a change to `faudit.sit`, and finding
6 if the tracebacks are to go: both files freeze. Findings 4, 5, 7, 8 and 9 can follow.

## Not verified

- `--complete-pool`, `--census`, `--authoring`, `--document-check` and `--headings` were not run. The counted
  census, the real rescan after an (f) drop (I imitated its result) and `--write --census` after a drop are
  by reading and by the stubbed tests.
- Finding 2 for a (d) drop and the plain-wordings test: by reading. The (e) pairs test in a mutant copy: it
  skips there.
- Byte equality of a counted census across systems and Pythons; CI run time after the marker.
- CI itself: I ran no workflow. The site, explorer and package jobs were not run.
