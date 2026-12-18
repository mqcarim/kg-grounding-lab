# Engineering re-audit before the pool-complete marker (HEAD 5ef1fc2)

Scope: `<repo>/src/kglab/feasibility/{marker,faudit,run,table,surfaces,world}.py`, the feasibility wiring in
`<repo>/src/kglab/cli.py`, `<repo>/.github/workflows/ci.yml`, `<repo>/scripts/logic_mutation.py`, the tests,
`docs/FEASIBILITY.md` sections 1 and 7, D-026/D-027 and the pool rulings. It re-checks the earlier audit of
6dec852 against what `docs/reviews/2026-12-17-build-audits/README.md` says was done.

## What I ran

Read-only on the repository (the working tree was clean before and after). Nothing was counted over the pool
or the corpus, and no forbidden command was run anywhere.

- Two scratch copies from `git archive HEAD` (LF bytes, no build, no texts, no `.git`).
- Copy 1: wrote `POOL.json` with `marker.write(marker.text(load_pool()))` and ran the whole suite:
  **2272 passed, 65 skipped**. Then walked the lifecycle through the real CLI (`--check`, `--write`,
  `--log-change`; never `--census`): a synthetic audit pack and verdicts, a logged template drop, a twin
  cascade, a defect fix, three `design.json` log lines. Then ran the whole suite again in that state:
  **3 failed** (finding 1).
- A synthetic tree (the test helpers) for about 40 marker and log failure modes, called directly.
- Copy 2 (no marker): 12 ad-hoc mutants of `cli.py` against the six test files that cover it.
- On the repository: `scripts/logic_mutation.py --only feasibility/<file>.py --jobs 6` for marker, faudit,
  run, world, table and surfaces: **181 of 181 listed mutants killed** (38, 36, 51, 17, 28, 11).
- On the repository, boolean checks only (no count printed): the marker text is byte-identical on the
  Windows working tree and the LF archive; static preconditions of the census over the pool; the closure of
  the record maps `world.facts` indexes (with `world.load([])`, the empty pool).
- CI timings of the last green runs, from the public Actions API.

## Verdict on the earlier findings

| # | Earlier finding | Claimed fix | Verified |
|---|---|---|---|
| 1 | Five tests fail once `POOL.json` exists | File list fixed by path | **Yes.** 2272 passed in a copy with the marker. The second time bomb (real pack and verdicts read by a test) is patched out too |
| 2 | `--complete-pool` overwrites | Written once | **Yes**, in `marker.write` and again in the CLI; test and mutant present |
| 3 | Hand-computed hashes | `--log-change`; refusals print hashes | **Yes**, walked end to end through the CLI. But the documented procedure is incomplete (finding 3) |
| 4 | Stale local results frozen | `--complete-pool` reruns both local checks | **By reading and by a stub test only**: it needs the texts. Nothing re-verifies after the marker (finding 9) |
| 5 | Success paths untested | Tests for both audit commands | **Partly.** The audit commands are tested. The success path of `--complete-pool` and all of `--log-change` through the CLI are still untested (finding 6) |
| 6 | (e) replacements change nothing | Computed in order | **Yes** by reading and tests. The sensitivity deal cannot diverge for (e): an (e) outcome holds no item |
| 7 | CRLF hashes | A carriage return is refused | **Yes for the marker's files.** Not for `design.json`'s other inputs (finding 4) |
| 8, 10 | Stated items return | `audit:stated` on the item and its R9 siblings | **Yes.** No family of the pool mixes slot names, so the sibling key matches |
| 9 | A partial audit is scored | "audit incomplete", never scored | **Yes**, but it introduced finding 2 |
| 11 | Tracebacks | One `error:` line | **Partly** (finding 8) |
| 12 | Pack unchecked | Duplicates, separator, shape, stale | **Yes** |
| 13 | Log rules | Each line checked | **Yes**, with small holes (finding 10) |
| 14 | A stated verdict on a gone item blocks the census | "stale", verdict counts | **Yes**, but see finding 2 |

## Findings, most severe first

No BLOCKER: nothing I found corrupts the marker, lets an unlogged change through, or makes the marker commit
red. Findings 1, 2 and 4 need a change to a file the marker freezes, so they are cheap today and a logged
change with a DECISIONS entry tomorrow.

### 1. MAJOR: a logged drop, the one change G6 allows, turns CI red, and the log cannot make it green
- `<repo>/tests/test_feasibility_templates.py:339-345`, `:395-397`, `:291-298`, `:480-488`;
  `<repo>/tests/test_feasibility_doccheck.py:184-192`; `<repo>/src/kglab/feasibility/doccheck.py:219-224`;
  `<repo>/src/kglab/feasibility/templates.py:440-452`, `:354-366`.
- Several tests pin the pool to its state at the marker. Verified in copy 1: after a correctly logged drop of
  one (a) template and its (f) twin, with `--check` green, the suite gives 3 failures:
  - `test_the_committed_results_cover_the_committed_index_and_pool`: `document-check.json` still lists the
    dropped (f) template, and `doccheck.load` wants exact equality. The census and `--authoring` refuse for
    the same reason. The file must be regenerated on the machine with the texts and logged (it is frozen).
  - `test_each_f_template_holds_its_committed_first_pattern_list`: `set(first_lists) == set(pool)`. Green
    needs an edit to `eval/templates/f/patterns-first.json`, a frozen file, so one more log line whose only
    purpose is a test.
  - `test_each_f_templates_patterns_find_the_plain_wordings_of_its_field`: `set(PLAIN_WORDINGS) == set(pool)`.
    Green needs an edit to the test.
- By reading and a direct call (the test skips outside a git checkout): after a logged drop of an (e)
  template, `test_the_leak_check_reads_every_b_and_e_template_and_the_drop_list` fails at `check_e_pairs`
  ("neither written nor listed"). `e/dropped.json` accepts only the reason "no eligible anchor", so a drop for
  any other reason cannot be listed truthfully. A (d) drop that removes a family fails
  `test_the_committed_pool_holds_six_d1_families_on_each_side_and_six_d2`.
- The twin rule cascades and the tool gives no hint: dropping an (a) to (d) template that is an (f) twin makes
  `load_pool` refuse, and `--log-change` loads the pool first, so neither change can be logged until both are
  made. A defect fix to a twin's frame forces the same edit in the (f) file (verified both).
- So one (f) drop costs today: two file edits, a local rescan, a census rewrite, four log lines and a test
  edit. None of it is written down. The mutation job also goes red on the same tests (its baseline must pass).
- Fix before the marker: make the pinned tests hold for a pool that has shrunk (`<=` against the first lists
  and `PLAIN_WORDINGS`; run `check_e_pairs` and the d1/d2 counts against the marker's template list, or drop
  them once the marker exists); let `doccheck.load` accept results for a template no longer in the pool, or
  say that a drop needs a rescan; write the drop and fix procedure, with the twin cascade, in FEASIBILITY
  section 1.

### 2. MAJOR: an unanswered pack item that goes stale leaves the audit "incomplete" for good
- `<repo>/src/kglab/feasibility/faudit.py:254-255`; `<repo>/src/kglab/cli.py:933-936`. Introduced by the
  fixes to the earlier findings 9 and 14.
- `--f-audit` never asks a stale item (its template left the pool). `report` scores only when
  `len(verdicts) == len(items)`, stale items included. Verified with the functions: a pack of two, one
  answered, one stale and unanswered: the sitting reports "0 left", the census reports "audit incomplete: 1 of
  2 answered", and stays there.
- Scenario: the owner reads ten items, finds a defective (f) template and drops it by a logged change. Its
  unread pack items can no longer be shown. The audit can never be scored, so H-S2 is never assessed, although
  the owner answered every item the tool will show. The pack is drawn once, so the only way out is a hand edit
  of the verdicts file.
- The same shape, smaller: an item whose anchor has no single printed surface raises in `view`; `sit` stops
  there on every later sitting, so no item after it in pack order can be reached (`cli.py:964-967`).
- Fix before the marker (`faudit.py` is frozen after it): score when every item that is not stale has its
  verdict, and print the stale unanswered ones as "not judged"; in `sit`, skip an item that cannot be shown,
  name it, and go on.

### 3. MAJOR (documentation; not frozen): the written procedure after a pack, a sitting or a replacement leaves CI red
- `<repo>/docs/FEASIBILITY.md:41-44`: "run `kglab feasibility --write` and then `--log-change
  data/feasibility/v1/design.json` ... and commit the three files together".
- `table.json` and `TABLE.md` change as soon as a pack exists (`reports.f_audit` goes from `{}` to the
  report; `table.py:274`, `:441-458`), and again with verdicts or a replacement; `instances.jsonl` changes
  with a stated verdict or a replacement. `--write` without `--census` rewrites only `countries.json` and
  `design.json`. CI's graph job runs `--check --census` on four runners and fails on the stale table. The
  right command is `--census --write`, on a machine with the build, and five or six files are committed.
- Also unwritten: the marker commit alone is red by construction (the committed census is the empty pool's),
  so it must be the same push as the census commit: CI then runs once, on the head. Pushed alone, the
  marker commit gets a red run on main unless another run is still going and a later push replaces it in the
  queue (seen today: the queued run for d27bbf4 was cancelled that way and never ran).
- Fix: correct the sentence; add the order "change, log it, `--census --write`, log `design.json`, commit";
  say that an unlogged `design.json` blocks every later `--write` until it is logged or restored from git.

### 4. MAJOR: the CRLF guard covers the marker's files, not `design.json`'s other inputs, and one of them is written by hand
- `<repo>/src/kglab/feasibility/world.py:163-169` hashes raw bytes with no refusal; `:60`
  (`e-replacements.jsonl`) has no tool that writes it.
- Verified: `world.hashes` gives different digests for the CRLF and LF copies of the same replacement line,
  and `world.replacements` parses both.
- Scenario: the gold-writer creates `e-replacements.jsonl` in an editor on Windows, which saves a new file
  with CRLF. Locally `design.json` hashes CRLF bytes, the census reproduces, the log line is written. Git
  commits LF (`* text=auto eol=lf`). CI computes `design.json` from LF bytes: `--check` fails on four runners.
  The repair is a second `design.json` log line with a DECISIONS cite for nothing. The same holds for any
  hand-edited input under `data/` or `tests/cq/`.
- Fix before the marker (`world.py` is frozen after it): refuse a carriage return in `world.hashes`, as
  `marker.file_sha256` does; or add a small command that appends a replacement line with LF.

### 5. MAJOR (cannot be verified before the marker): the first counted census has never run, on any OS
- `<repo>/src/kglab/cli.py:972-1003`; `<repo>/src/kglab/feasibility/run.py:418-569`.
- What I could rule out without counting: no family mixes slot names or slot types (so no shared instance id
  and no missed R9 sibling); none mixes reserve and planned templates; every (e) template has exactly one
  slot, a document; no (f) template has an organisation slot; every record `world.facts` indexes has its
  countries and its source; a slot value cannot hold `|` (ids are percent-encoded); every valid outcome gets
  a placed row or an `unplaced` reason; a synthetic census is byte-stable over eight hash seeds; no unsorted
  set reaches an output file that I could find.
- What remains: pack B's draw, the whitelist closure and cut, the ladder and G7's rerun have only ever run on
  synthetic pools. `WhitelistError` (the closure cannot be cut to 110) and G7's refusal stop the census by
  design, and nobody can know before the marker whether the real pool trips them. Byte equality between the
  owner's Windows run and Ubuntu, and between 3.12 and 3.13, is untested for a non-empty pool.
- Nothing says what happens if the first census raises after `POOL.json` is written and before it is pushed.
- Fix (procedure, no code): before pushing, run `--census --check` again under a second `PYTHONHASHSEED` and
  under Python 3.13; decide and write down now whether an unpushed marker may be deleted if the first census
  refuses, and who rules on it.

### 6. MINOR: the irreversible write and the log command have no test through the CLI
- `<repo>/src/kglab/cli.py:861-888`. No test reaches "pool complete:" or "logged in". Of the 34 listed
  mutants of `cli.py`, one touches the feasibility command.
- Ad-hoc mutants in copy 2, against `tests/test_feasibility_{marker,faudit,world,countries,frame_kinds}.py`
  and `tests/test_cli.py`: 8 of 12 survive, among them a `Ready` whose `gold` or `e_dropped` is a tautology
  and a `--log-change` that ignores `--decision` or `--change` (table at the end of this report).
- The functions underneath are well covered (38 of 38 marker mutants killed), and a wrong marker fails loudly
  at the next run (`counted` refuses), so the risk is a confusing first run, not a silent wrong marker. The
  exception is the wiring of `Ready`: a field fed from the committed file instead of the build would void
  that M2 rule without any test noticing.
- Fix: one CLI test that stubs the build, lets `refusal` pass and asserts the marker's templates and files;
  one for `--log-change` of a file and of a template; mutants for both.

### 7. MINOR: after the marker the mutation gate is vacuous for 41 mutants
- `<repo>/scripts/logic_mutation.py:30-41` copies `eval/`, so every mutant copy holds `POOL.json`.
- Verified in copy 1: with the marker present, appending a comment to `ladder.py` fails five CLI tests
  (`test_the_census_needs_the_build`, `test_write_never_redraws...`, `test_cli_writes_and_checks_the_draw`,
  `test_the_committed_draw_reproduces`, `test_the_command_fails_when_design_json_changes`), because the
  module no longer matches the marker. Every mutant of a frozen file whose test list holds one of those
  files is then "killed" whatever its tests check: 41 of the 532 mutants of frozen files (all of `world.py`,
  `countries.py`, `frame_kinds.py`, and `draw.py`).
- Fix: have the runner delete `POOL.json` and `POOL-log.jsonl` from each copy, or have those five tests
  patch `marker.counted`.

### 8. MINOR: error paths that still end in a traceback
- `<repo>/src/kglab/cli.py:937`: `world.load` in `--f-audit` is outside any `try`; a refused results file or
  replacement line is a traceback. Same at `:758` for `--authoring`, which CI runs, and which a logged (f)
  drop will trip until the rescan (finding 1).
- `<repo>/src/kglab/cli.py:996`: only `RunError` is caught around `run.census`; `LadderError` and
  `TableError` are `ValueError`s raised inside it. They are invariants, so a traceback is defensible; the
  README's "one `error:` line" is not strictly true.
- `<repo>/src/kglab/feasibility/marker.py:129`, `:174`: a marker or log that is not UTF-8 (PowerShell 5.1
  `>>` writes UTF-16) is a `UnicodeDecodeError` (verified). `:163`: a log line whose `template` is a list is
  a `TypeError` (verified).
- `<repo>/src/kglab/feasibility/templates.py:443-450`: a drop-list row without `log` is a `KeyError`.

### 9. MINOR: nothing re-verifies the local results after the marker
- `--complete-pool` recomputes `headings.json` and `document-check.json` once. Afterwards a logged change to
  `chunks.py`, `doccheck.py`, `headings.py` or the normalised records leaves both files loading cleanly
  (`doccheck.load` checks the index and the pattern hashes only), and CI has no texts.
- Fix: say in the procedure that such a change is followed by both `--local-check` runs; or have
  `--log-change` print that reminder for those names.

### 10. MINOR: small holes in the log and the marker
- `marker.py:162-165`: a dropped template can be brought back by a later "defect fix" line with any content
  (verified). G6 allows drops and fixes; a return is neither.
- `marker.py:243`: `--log-change` of a frozen name that does not exist writes `sha256: null` (verified for a
  mistyped module and for a deleted `design.json`, after which `counted` passes with the file absent).
- `marker.py:245`: the line is appended without checking that the log ends with a newline; after a hand edit
  two objects share a line and every run refuses until it is repaired by hand (verified). The existing log is
  not validated before the append.
- `marker.py:116`, `faudit.py:138`: the marker and the pack are written in place. A write cut short leaves a
  file that both refuses to load and refuses to be rewritten ("written once", "drawn once"); the remedy is
  to delete the uncommitted file, and no message says so. `write_verdicts` is atomic.
- Nothing pins `POOL.json` or forbids removing a log line; git history is the only witness. A CI step that
  fails when `git log --follow --diff-filter=MD -- eval/templates/POOL.json` is non-empty would close it.
- The census outputs and the unfrozen code they depend on (`build.py`, `tables.py`, the lock file) can change
  the counts with no log line: CI only asks that the committed files reproduce. A rerun after a dependency
  bump re-baselines silently. Consistent with M1's list; worth one sentence in FEASIBILITY.

### 11. NIT
- A `ruff` or `mypy` upgrade that reformats or re-types a frozen module is a logged change with a DECISIONS
  entry. Hold those two back in Dependabot until `feasibility-v1`, or record one standing entry for
  tooling-only changes.
- With the build present, `test_the_committed_census_reproduces` runs the full counted census inside every
  local `pytest` after the marker (several minutes).
- `tests (windows-2025)` took 10 to 11 minutes of its 20-minute limit on HEAD; it was 7 to 9 one push
  earlier. Not caused by the marker, but the margin is thinning.
- A stray `.py` in `src/kglab/feasibility/` (an editor backup) stops every local run; correct, but the
  message suggests renormalising or logging rather than deleting.
- `TABLE.md` prints "k stated so far" during an incomplete audit, so a running tally is public before the
  audit ends.
- `--complete-pool --census` and `--log-change --census` ignore `--census` silently.
- `file_sha256`'s advice (`git add --renormalize`) fixes the index, not the working file that was refused.

## Checked and found sound
- `marker.counted`: nothing before the marker; after it the whole pool; refuses an unlogged template change,
  an added template (which cannot be logged), a template still present after its drop, an unlogged file
  change, a module added or removed, a carriage return; accepts a logged drop, fix, file change and removed
  module; the last line for a name holds. Each has a test and a mutant.
- `check_line`: the decision must start with an id that heads an entry of DECISIONS.md (`D-0271`, `d-027`,
  `see D-027`, ` D-027` refused); the hash is 64 hex or null; a template path is not taken for a template; a
  BOM, a truncated marker and a non-object line give one clean error.
- No hash cycle: `design.json` hashes neither `POOL.json` nor the log nor any census output, so the first
  counted census leaves it as the marker found it, and the order "change, log, write, log" never deadlocks.
- `--log-change` runs before `counted`, so a change can always be logged; the two local commands and
  `--authoring` also run before it, so a rescan is never blocked by the marker.
- The marker text is the same on the Windows tree and the LF archive; `.gitattributes` forces LF on checkout;
  every frozen file is LF today; `__pycache__` and non-`.py` files are not hashed.
- The whole suite passes with the marker present (no git, no build). Without the build, no test reads the
  real pack or verdicts.
- `mark_stated`, `apply_replacements`, `f_audit`, `instances_jsonl`: as documented; a rejected (e) anchor gets
  its reason; reserve ranks keep their order; a line for a reserve anchor, an anchor never offered or one
  rejected twice stops the run with one line.
- `faudit`: write-once pack, id and shape checks, atomic verdicts, the 1-in-10 threshold, Wilson guard.
- `surfaces.printed` for `reference`: id, projects and date; check 1 still on the id.
- Ignore rules: none of the new files is ignored; the leak check reads every tracked and untracked file, so a
  replacement's justification is covered.
- CI time: the authoring step, which evaluates every binding including the slow sub-scenario queries, takes
  5.5 to 6.5 minutes on Ubuntu 3.12; whole graph jobs take 3 to 11 minutes of 45. A counted census on each
  runner, and both steps on Ubuntu 3.12, should stay under half the limit. Estimated, not measured.
- CI on HEAD 5ef1fc2 finished green. The run for d27bbf4 alone was cancelled in the queue; HEAD's run covers it.

## Verdict
The marker itself is safe to write: it is written once, it is byte-stable across OSes, the suite is green
with it, every rule of `counted` and the log holds under test and mutation, and the logged-change cycle works
end to end through the CLI. What is not ready is living with it. Before `--complete-pool`, change the three
things that sit in or behind frozen files: the audit's completeness rule and the sitting's stop on an
unshowable item (finding 2), the carriage-return refusal for `design.json`'s inputs (finding 4), and the
pool-pinned tests with `doccheck.load`'s exact coverage (finding 1). Correct the procedure text (finding 3)
and write down the first-census protocol (finding 5) in the same commit; neither needs code. Findings 6 to 11
can follow, at the price of a log line for any that touch `src/kglab/feasibility/`.

## Not verified
- `--complete-pool`, `--census`, `--authoring`, `--document-check` and `--headings` were not run, on the
  repository or on a copy: the success path of the marker command, the two local rescans and the counted
  census are checked by reading and by the stubbed tests only.
- Byte equality of a counted census across Windows and Ubuntu and across Python 3.12 and 3.13; its run time
  on CI (estimated from the authoring step).
- The (f) drop cost in finding 1 beyond the three failing tests: the rescan and the census refusal are from
  reading `doccheck.load`, since the copy has no build.
- The git-only tests (`test_the_leak_check...`, `test_git_tracks_no_old_base_iri...`) with a marker present:
  they skip outside a checkout. I read them; only the first is affected, and only after an (e) drop.
- The site, the explorer and the package jobs with the new files present.
- Note on my own conduct: my mutation logs were written as `mut-<module>.log` in the shared scratch folder,
  which already held files from other work; if files of those names existed they were overwritten.

## Ad-hoc mutants of `cli.py` (copy 2)

All run with `pytest -x` over the six files; "killed" means a test failed.

| Mutant | Result |
|---|---|
| A. `marker.write(marker.text(written[:1]))`: the marker lists one template | **survived** |
| B. `Ready.design` built from an empty pool | **survived** |
| C. `--log-change` passes no pool to `marker.log_change` | **survived** |
| D. `pool = written`: the census counts without the marker | killed |
| E. `Ready.e_dropped` set to every pair (the A1.5 rule void) | **survived** |
| F. `Ready.gold` read from the committed file (the B4 rule void) | **survived** |
| G. `marker.refusal` ignored | killed |
| H. the two local checks skipped | killed |
| I. `--change` never passed on | **survived** |
| J. `--decision` replaced by a constant | **survived** |
| K. `--f-audit-draw` skips the fresh-census comparison | killed |
| L. `Ready.codes` empty | **survived** |

Eight of twelve survive. A, B, I, J and L fail safe on the real run (a refusal, or a marker that `counted`
rejects at once). E and F would let a pool through that M2 refuses, and C would refuse every defect fix;
none of the three is in the code today, and nothing would catch its arrival.
