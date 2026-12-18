# Third method audit: the re-audit fixes against D-027 and D-026, before the pool-complete marker (HEAD e09bb4d)

Read-only. Scope: `git diff 5ef1fc2..HEAD` (commits 9328e4e and e09bb4d), each fix read against the finding it
answers in `<repo>/docs/reviews/2026-12-17-build-audits/reaudit-method.md` and against the ruling
(`<repo>/docs/DECISIONS.md`, D-026 and D-027; `<repo>/docs/reviews/2026-12-17-pool-rulings/resolution.md`;
G6's stages in `<repo>/docs/reviews/2026-12-17-tool-readings/resolution.md`).

## What I ran

- Unit tests, eight files: `test_feasibility_faudit.py`, `_run.py`, `_templates.py`, `_marker.py`, `_table.py`,
  `_world.py`, `_doccheck.py`, `_ladder.py`: 242 passed.
- Three scratch scripts outside the repository, on made-up inputs only:
  - the committed (f) patterns (through `frame_kinds.compiled`) over sentences I wrote, and each list against
    `patterns-first.json`;
  - `faudit.report` and `faudit.sit` over made-up packs and verdicts;
  - `run.apply_replacements` and `ladder.climb` over a made-up (e) deal of three families.
- `git status` is clean after the runs. Nothing in the repository was written.

**Not run, not verified.** The whole suite (2,346 claimed); `scripts/logic_mutation.py` (1,075 mutants
claimed; I read the 22 new ones, did not run them); any census, authoring, heading or document-check command;
`kglab feasibility --check`; the local recompute of `headings.json` and `document-check.json`; the 26 changed
lines of `document-check.json` (not tabulated, by rule); the engineering fixes beyond where they meet the
method (the log's holes, CRLF, temporary files, tracebacks). No file under `data/raw`, `data/interim` or
`data/documents` was opened. Docker and Ollama were not touched.

## Findings, most severe first

No BLOCKER. Three MAJOR items: one is the re-audit's finding 1 half fixed in a module the marker freezes, one
is a procedure step that departs from G6's letter, one is the last chance to widen patterns.

### 1. MAJOR: A1.6, a fill anchor that is second in its family's reserve still cannot be rejected

- Where: `<repo>/src/kglab/feasibility/run.py:695-701` (the refusal), with
  `<repo>/src/kglab/feasibility/ladder.py:164-178, 215` (the fill takes the category's reserve by rank, of any
  family, as many as the split is short).
- Ruling: A1.6, "A replacement ... is the next instance of the same family in that family's own queue ... no
  order is skipped", and "A family with none left does not count toward the floor when the ladder runs again
  (R6)": the ladder's fill is expected. Re-audit finding 1: "that filled anchor can never be rejected".
- The fix lets a line reject a family's *next* reserve instance. The fill can take two or more reserve
  instances of one family, and the second is still refused.
- Shown on a made-up deal (planned 4; A: two drawn, no reserve; B: one drawn, reserve b2 and b3; C: one drawn):
  both of A's anchors are rejected, A is thin with none left, and the ladder selects `b1, c1, b2, b3` ("filled
  2"). The gold-writer writes b2 and finds no section for b3. The line for b3 stops the census: "is in reserve
  behind its family's next instance ... no order is skipped". The only way through is to reject b2 as well,
  which would be a false line.
- This is reachable whenever a split is short by more places than there are families with reserve left. The
  reserve is dealt one per family per turn, so once the small families are exhausted the lowest ranks all
  belong to the few large ones. Thin families are exactly the small ones.
- After the marker the repair is a logged change to a frozen module, made with (e)'s counts on screen.
- Fix, before the marker: decide by the selected set, not by the family's first place. (e) instances need no
  item, so the selected set is the same in every scenario: the drawn instances plus the lowest-rank reserve
  instances of the split up to the planned count. Accept a line if and only if its instance is in that set as
  it stands after the lines before it; a drawn rejection still promotes the family's next reserve. Add the
  two-from-one-family case to `test_a_replacement_takes_its_familys_queue_in_order` and a mutant. This also
  closes finding 5.

### 2. MAJOR (procedure, no code): the first counted census runs before the marker is pushed

- Where: `<repo>/docs/FEASIBILITY.md:57-61` (step 2: "Push the two commits together") and `:62-64` (step 3:
  "even before it is pushed").
- Ruling: D-026, G6: "Until a **pushed** 'pool complete' commit ... No split, draw, whitelist, scenario, ladder
  or pack figure is computed or read for the real pool." Stage 2, item 1: "The maintainer pushes a 'pool
  complete' commit". D-027's order of work, step 15: "push the marker commit ... Run the first counted census
  on that commit." A change to G6 "goes back to a council".
- The written procedure computes and reads the whole table while the marker exists only on one machine. The
  push is the one thing that lets an outsider see the pool was fixed before any count. Step 3's promise ("never
  deleted, rewritten or written again, even before it is pushed") is the right rule, and nothing can check it.
- Failure scenario: the census shows a category one family short; the unpushed marker commit is amended with
  one template changed; the public history is indistinguishable from an honest one. I do not suggest this
  would be done; the ruling exists so that nobody has to take that on trust.
- The reason given (CI is never red on a marker without its census) does not need the delay. CI runs on pushes
  to `main` and on pull requests only (`<repo>/.github/workflows/ci.yml:6-11`).
- Fix: in step 1, push the marker commit to a ref that is not `main` before step 2 (a tag such as
  `pool-complete`, or a branch), then run the census, then push `main` with both commits. One sentence in
  FEASIBILITY step 1 and in D-027's "G6, after the marker" line. Otherwise this needs a council's word, since
  it changes G6.

### 3. MAJOR (judgement): A2.2, the second widening is not the bare stems it says it is

- Where: `<repo>/eval/templates/f/f-wb-actual-start.toml:10`, `f-wb-planned-start.toml:10`,
  `f-iati-esf-risk.toml:10`, `f-active-actual-end.toml:10`; the claim in `<repo>/docs/DECISIONS.md` (D-027,
  "then to the fields' bare stems") and in the audits' README.
- Ruling: A2.2, "A wide pattern costs only anchors", "Frozen at the marker"; principle 2, the stricter reading
  where a doubt would favour the KG arm; A2.4, "Nothing is retuned and nothing is rerun".
- The mechanics are faithful: each list holds its first list entry for entry and in order, one alternative was
  appended to five templates, nothing was removed or narrowed, the reasons and the sanctioned authoring lines
  are in 9328e4e's message, and every sentence of the re-audit now hits.
- What the new alternatives still miss, on sentences written for this audit:
  - *begin.* The re-audit asked for `\bbeg[aiu]n`; the files hold `\bbeg[aiu]n\b`. The closing boundary drops
    "begins" and "beginning": "Implementation begins in March 2015.", "Beginning in 2017, the project will
    finance roads." miss in both start templates. This is an inflection of a stem the log says is covered.
  - *risk.* The frame asks for the "category or risk rating". The re-audit offered `...|risk`; the file took
    `\bclassif\w*` only. "The project is rated high risk.", "Risk: Substantial", "Environmental risk: B",
    "Substantial risk.", "The risk is rated Moderate." all miss. Also "Cat. B" and "Category 1 project."
  - *close.* The first list has `closing` and `closed`, not the stem: "Project closure: June 2019." and "The
    project closes in 2020." miss; so does "The project concludes in 2019." (`conclu(ded|sion)` only).
  - *ranges.* "Implementation period: 2015-2019.", "Duration: March 2015 to June 2019.", "under implementation
    since 2015" state a start (and an end) with no stem at all. These are nearer paraphrase; I list them so the
    choice is made knowingly.
  - Board approval, disbursement and DAC: the misses I could write are paraphrases ("Authorised on ...", "paid
    out", a bare five-digit code). No change asked.
- Failure scenario: as in the re-audit. An IATI description reads "rated high risk"; the binding is gold
  "absent"; audited, it is "stated", and four such of 30 fail the audit with no retune allowed; unaudited (a
  fill), it stays as wrong gold in the KG arm's favour.
- Weight: lower than last round. The owner reads nearly every drawn item and H-S2 is "not assessed" in any
  case. It is still the only item with no remedy after the marker, and the fix costs one appended alternative
  per file, a local rescan and one authoring run.
- Fix before the marker: append `\bbeg[aiu]n\w*` (both starts); `\brisk\w*|\bcat\.?\s*[ABC]\b|\bcategory\s*\d\b|\brated\b`
  (E&S); `\bclos\w*|\bconclud\w*|\bexpir\w*` (end); and decide in writing on `\bsince\b|\bperiod\b|\bduration\b`
  for the dates. Add the sentences to `PLAIN_WORDINGS`. Or record in D-027, in one line, that the present
  lists are final by choice and which of these wordings were declined. "Bare stems" should not stand as the
  description of `\bbeg[aiu]n\b`.

### 4. MINOR: A2.4, the "unsure"-only rule forces a "stated" verdict on an item that has already left (f), and contradicts the stale rule of the same commit

- Where: `<repo>/src/kglab/feasibility/faudit.py:358-369` (`sit`), `:254` (`expected`);
  `<repo>/src/kglab/cli.py:933-938` (stale by template) against `<repo>/src/kglab/feasibility/run.py:756-757`
  (stale by valid instance); `<repo>/docs/FEASIBILITY.md` section 7.
- Ruling: A2.4, the owner "reads all of it and answers one of" three; the threshold measures the document
  check ("the document check failed its audit").
- There are two meanings of "stale". The sitting skips an item only when its template left the pool or its
  slots changed. The census calls an item stale when it is no valid (f) instance now. An item whose question
  cannot be printed fails check 1 (`surface`, the same `Surfaces.printed`), so the census already counts it
  stale: it has left (f) without any verdict, and by the new rule "one never answered leaves the count".
- The sitting nevertheless stops at it and accepts only "u" or "q". "q" ends the sitting, and the next sitting
  meets the same item first, so the only way on is "u". That verdict is a "stated": it adds one to `stated`,
  `audited` and `expected` (shown on a made-up pack). The owner read nothing, and the item says nothing about
  the patterns.
- Failure scenario: after a logged defect fix, four packed bindings lose their printed surface. The owner must
  answer "u" four times to finish; every (f) table is headed "the document check failed its audit" and
  "nothing is retuned and nothing is rerun", for a fault of surfaces. The same two meanings also let an audit
  read "audited" (scored, passed) while the sitting still holds an askable item that the census calls stale; a
  later "stated" on it can turn a passed audit into a failed one.
- The table's words "stale before an answer, never asked" (`<repo>/src/kglab/feasibility/table.py:451`)
  are then untrue of such an item.
- Fix before the marker (`faudit.py` is frozen after): in `sit`, skip an item whose question cannot be printed
  (print one line, go on); it is stale by the census's rule and leaves the count. One meaning of "stale" in
  FEASIBILITY section 7: no valid (f) instance now. Test and mutant.

### 5. MINOR: A1.6 and principle 1: a line may reject a reserve anchor that nothing selected

- Where: `<repo>/src/kglab/feasibility/run.py:695-706`.
- Ruling: principle 1, "the tool, not the maintainer, decides each outcome"; A1.6, "no order is skipped"; the
  table "prints replacements per kind and per stratum".
- The code accepts a line for any family's next reserve instance, whether or not the fill took it. Shown: with
  no drawn anchor rejected, a line for b2 is accepted; a later rejection of b1 then promotes b3. The order b2
  then b3 has been skipped by a line about an anchor no gold-writer was given. The line also counts in
  "replaced", by kind and by stratum, and toward "thin".
- The harm is bounded: each line is committed with a reason and a justification, and the same judgement exists
  for drawn anchors. But after the first census the maintainer can see every reserve anchor, and the rule as
  built lets a person choose which to inspect.
- Fix: finding 1's rule (only an instance in the selected set may be rejected).

### 6. MINOR: the steps after the marker leave out three of G6 stage 2's limits

- Where: `<repo>/docs/FEASIBILITY.md:62-67` (step 3), `:82-87` (steps 6 and 7), `:89-92` (what is not frozen).
- Ruling: G6 stage 2: "Every `--census` run from then on is a commit that holds its `TABLE.md` and
  `table.json`. No run is thrown away"; "A change to what is asked, or to which bindings are candidates, is
  not a defect fix"; "Each change is logged in DECISIONS with its reason and the commits of the tables before
  and after. A fix to the tool is logged the same way."
- (a) Step 3 covers "a check that differs". Such a run has produced a table, and the step commits only the
  census made after the fix. The first table is thrown away. Say: a census that wrote its files is committed
  as it is, before the fix, and the DECISIONS entry names both commits.
- (b) Step 7: a change to `chunks.py`, `doccheck.py`, `headings.py` or `frame_kinds.py` whose rescan differs
  "is rescanned, logged and committed with the change". A different `document-check.json` or `headings.json`
  is a different set of candidates, which G6 says is not a defect fix and A2.2 says of patterns in terms. The
  step should say that a rescan that differs goes to a council, unless the change is one of G6's named
  defects.
- (c) Step 6 logs a formatter's rewrite "as a defect fix". It is not one of G6's defects. "Leave the module as
  it is" should be the rule; the other branch needs its own word in the log or a council's leave.
- (d) "A change there that moves a count needs no log line ... recorded in the CHANGELOG". G6 asks for a fix
  to the tool to be logged in DECISIONS with the tables before and after; `build.py` is the tool.
- Fix: four sentences in section 1. No code.

### 7. MINOR: step 5 drops an (f) template with its twin, where A2.7 rules `answerable = "none"`

- Where: `<repo>/docs/FEASIBILITY.md:75-76`.
- Ruling: A2.7, a twin with no instance "is dropped, and its (f) template takes `answerable = "none"` with the
  reason 'the twin had no instance'".
- The step says "drop both". Three (f) families hold one template each, so a twin's defect in (a) would cost
  (f) a family of its at most three test families, for a reason that has nothing to do with (f).
- Fix: follow A2.7 (the (f) file takes `answerable = "none"` and its reason, logged, citing A2.7), or record
  in D-027 that after the marker the stricter course is taken and why.

### 8. MINOR: one pinned test does not excuse a logged (f) drop

- Where: `<repo>/tests/test_feasibility_templates.py:351-353`.
- The claim (README, engineering re-audit 1; D-027, M1): the pinned tests "excuse exactly the logged drops".
- Line 351 subtracts the dropped ids; the loop under it still reads `pool[tid]` for every id of
  `patterns-first.json`, so the first logged (f) drop raises `KeyError`. The plain-wordings test beside it has
  the `continue`; this one does not. Read, not run (it needs a marker).
- The (d) test after a drop asserts only "at most 6 a cell, at least 18 less the drops": it no longer holds
  B3's six-six-six, which is right after a drop, but it would also pass if a (d) file changed side.
- Fix: `if tid not in pool: continue`. Tests are not frozen, so this can also wait; the claim cannot.

### 9. NITS

- Carried over, unanswered: a pack partly answered at its expiry stays "audit incomplete" for ever. A2.4's
  default ("not returned by its expiry ... Nothing waits") has no code path for it, and no delivery or expiry
  code exists.
- `faudit.report` scores a pack whose other items all went stale: one "not stated" of one expected reads
  "audited". The counts are printed beside it, so a reader can see it.
- A logged drop can turn a passed audit into a failed one (3 stated of 30 passes; one unanswered item goes
  stale, 3 of 29 fails). This follows the ruling's "more than one in ten, when fewer than 30 are audited" and
  is the strict direction; FEASIBILITY could say so in a clause.
- `e_families` counts a family's replacements by kind and by the documents of its first deal
  (`run.py:644`); correct because the census now refuses two placed (e) instances of one kind on one document.
- D-027's implementation paragraph says "None changes a threshold or a criterion". The stale rule changes the
  audit's denominator. It is the ruling's own reading, so the sentence holds, narrowly.

## Checked and found faithful

- **(e) queue, the part that was fixed.** A line for a family's next reserve instance is accepted, nothing is
  promoted, the instance is written `unplaced` with the reason, and the fill moves on by rank; a line one
  further back is refused; a drawn rejection promotes the family's lowest-rank reserve; a second line for the
  same anchor and a line for an anchor never offered stop the census. The same lines are applied to R8's
  alternative deal.
- **"Thin".** `family_rejected > reserve` is exactly "fewer drawn than first dealt" for any order of lines
  (each rejection uses up one reserve place, directly or by promotion, until none is left). One wording now in
  DECISIONS, FEASIBILITY sections 3 and 7, the docstrings and the table ("as first dealt"). A family with none
  left has no entry and R6 does not count it (made-up deal: counted test families fell from 3 to 2).
- **Two (e) instances of one kind on one document** stop the census loudly; tested, with a mutant.
- **Audit status.** `expected` is the pack less the stale items never answered; an answered stale item still
  counts; no drop can remove a "stated". Complete at `audited == expected`, then `stated * 10 > audited`: 3 of
  30 passes, 4 of 30 fails, 3 of 29 fails. Before that, "failed" as soon as `stated * 10 > expected`, which is
  certain because `stated` only grows and `expected` only shrinks; never scored (no share, no interval);
  3 stated of 10 answered stays "incomplete". No verdict at all is the ruling's default sentence. The table
  prints each case, and a failed audit heads `TABLE.md` and labels (f). The boundary mutant (`>=`) is in the
  gate.
- **`stated_in_audit`.** Set on every row whose items hold `audit:stated`: the stated binding and each R9
  sibling, placed or not. FEASIBILITY section 1 now says `drawn` is the deal and the question set is the
  ladder's. Tested, with a mutant.
- **Patterns, mechanics.** Seven lists, each a superset of its first list in the same order
  (`patterns-first.json` unchanged in this range); the superset test stands; `design.json` follows the five
  template hashes and the new `document-check.json`; `test_the_committed_results_cover_the_committed_index_and_pool`
  passes, so the committed scan carries the present pattern hashes. The commit message gives the reasons and
  only the sanctioned authoring fields.
- **Id begins with its category.** The loader refuses any other id; with "id is the file name" and "folder is
  the category" it makes a duplicate id impossible, so removing the duplicate check loses nothing. A logged
  drop's id names its category. `marker.dropped()` reads only null template lines; a dropped template cannot
  return; a null file line needs a hashed file. The plain-wordings, (e)-pairs and (d) tests excuse logged
  drops (finding 8 is the one that does not).
- **Steps 1, 2 (apart from the push), 4 and 5 (apart from the twin).** The marker commit holds `POOL.json`
  alone with the authoring lines (M7); every later census is a commit with its table; a pack, a sitting or a
  replacement is input, census and `design.json` line in one commit; an (f) drop is followed by a local rescan
  and its line; an (e) drop takes its replacement lines with it.
- **Documents.** D-027's implementation paragraph lists both rounds and says which change moves which bindings
  pass; the four reports are committed and the README's rows match the code, except where findings 1, 3, 4
  and 8 say a row claims more than was done.

## Verdict

**Not yet.** The round's fixes are real and mostly faithful, and I found no breach that would corrupt a count
the day the marker is written. Three things should be settled first, because each is cheap today and is
either impossible or a logged change to a frozen file tomorrow:

1. `run.py`: let a line reject any (e) instance the ladder has selected, and only those (findings 1 and 5).
   As built, the re-audit's own failure returns as soon as the fill takes two anchors of one family.
2. The procedure: push the marker commit to a ref before the first counted census, as G6 and D-027's step 15
   say (finding 2). One sentence; no code.
3. The (f) patterns: one more appended alternative for begin, risk and close, or one line in D-027 that the
   lists are final by choice (finding 3). After the marker neither can be done.

Finding 4 is three lines in `faudit.py`, which also freezes, and belongs in the same commit. Findings 6 to 8
are sentences in FEASIBILITY and one `continue` in a test; they are not frozen, but 6 governs the first hours
after the marker and should be written before it. With 1 to 4 closed, and the two local checks and the
authoring run repeated as `--complete-pool` already does, the marker may be written.
