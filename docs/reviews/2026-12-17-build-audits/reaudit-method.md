# Re-audit: method and ruling conformance of D-027 before the pool-complete marker (HEAD 5ef1fc2)

Read-only. An earlier method audit read HEAD 6dec852; this one checks the fixes of fb4ec48, 8b052b8 and d27bbf4
against the ruling and looks for anything new.

**What was run.**
- The test suite: 2336 passed, 1 skipped (the executable-bit test, on Windows).
- `uv run kglab feasibility --check --census`: the empty pool, "unchanged" for all eight files. No marker exists.
- `scripts/logic_mutation.py --only feasibility/run.py` and `--only feasibility/faudit.py`: 51 of 51 and 36 of 36 mutants killed.
- Three synthetic scripts in a scratch folder: the committed (f) patterns over sentences written for this audit;
  `run.census` over a made-up (e) pool with replacements; `faudit.report` over made-up packs.
- Nothing was counted over the pool or the corpus. No text under `data/raw`, `data/interim` or `data/documents`
  was opened. Nothing in the repository was written (`git status` is clean after the runs).

**Not verified.** The local recompute of `headings.json` and `document-check.json` (forbidden here); the real
authoring run and any real count; the mutants of the other feasibility modules; `signature.py`, `goldpy`, the
B4 stand-in internals, `headings.py`, `packb.py`, `whitelist.py`; the delivery of the audit pack with `packs-v1`
and its expiry (no code exists for it); the engineering audit's findings, beyond where they meet the method.

## Findings, most severe first

No BLOCKER: I found no place where the code breaks the letter of D-027 in a way the marker would make
unrecoverable. Two MAJOR items are decisions that are cheap now and are logged changes to frozen files later.

### 1. MAJOR: A1.6, a thin (e) family: the ladder fills from another family's reserve, and that filled anchor can never be rejected
- Where: `<repo>/src/kglab/feasibility/run.py:686-691` (a line for a reserve anchor stops the census),
  `<repo>/src/kglab/feasibility/ladder.py:215` (the usual fill takes the category's lowest-rank reserve
  instance, of any family), `<repo>/docs/FEASIBILITY.md` section 3.
- Ruling: A1.6, "A replacement ... is the next instance of the same family in that family's own queue", "no
  order is skipped", and "A family with none left does not count toward the floor when the ladder runs again
  (R6)". The ruling expects the ladder to run again, so it expects the ladder's fill.
- Shown on a synthetic pool (two test families, planned 2: A with one eligible anchor, B with three). Reject
  A's only anchor. A is thin and leaves the floor, as ruled. The ladder then reports (e) test "2 of 2, filled
  1": the fill is B's lowest-rank reserve anchor, still `drawn: false`, `reserve_rank: 0` in `instances.jsonl`.
  When the gold-writer finds "section not found" for that filled anchor, the line is refused: "is in reserve,
  not drawn ... no order is skipped", and `--census` stops.
- So one of two things is true, and nothing says which:
  - the selected (e) set is the ladder's (drawn plus fill). Then a filled anchor is offered to the gold-writer
    and the tool has no way to reject it; or
  - the selected (e) set is the `drawn` flag only. Then the table's (e) test count and "filled" overstate what
    has gold, and a thin family shrinks (e) with no cross-family fill.
- A real family with few eligible anchors (fewer than its share of the planned count plus its rejections) is
  enough to reach this. I did not count whether one exists; the rule must not depend on it.
- Fix before the marker, in `run.py` (frozen after): either let a line reject a reserve anchor when every
  lower-rank reserve anchor of the category's split is already drawn or rejected and the split's drawn count is
  under the planned count (that is the anchor the fill offers next), or state in DECISIONS and FEASIBILITY that
  (e) takes no cross-family fill and make the (e) rung print the drawn count only. Add the test and a mutant.

### 2. MAJOR (judgement): A2.2 and principle 2: the widened patterns still miss plain statements of the asked value
- Where: `<repo>/eval/templates/f/*.toml`, `document_patterns` (commit d27bbf4).
- The widening is faithful to A2.2: each list holds its first list unchanged (read against
  `patterns-first.json`), one alternative was appended per template, the reasons are in the commit message,
  nothing was removed or narrowed, and the earlier audit's sentences now hit. But A2.2 also says "A wide
  pattern costs only anchors" and "Frozen at the marker", and A2.4 says "Nothing is retuned and nothing is
  rerun". The new alternatives are narrower than the field's own words need.
- Sentences written for this audit that the committed lists miss (compiled by `frame_kinds.compiled`):
  - `f-wb-actual-start`: "The project started March 2015." (the pattern needs "on", "in" or "date" after
    "started"), "Started: 2015", "Project start: 2015-03-01", "Actual start 2015-03-01", "The operation was
    launched in 2015.", "The loan was declared effective on 3 May 2015.", "Effectiveness: 3 May 2015".
  - `f-wb-planned-start`: "The project will start in January 2017.", "Works will begin in 2017.", "It is to
    commence in 2017.", "due to start in 2016", "Planned start" hits but "Envisaged start: 2016" does not. The
    actual-start list has bare `commenc` and `began`; the planned-start list has neither `begin` nor `commenc`
    outside "scheduled/expected/planned (to)".
  - `f-active-actual-end`: "The project finished in June 2019.", "End: 2019-06-30", "ran until June 2019",
    "It came to an end in 2019.", "The project was cancelled in 2018."
  - `f-iati-esf-risk`: "Categorised B (2014 ESP).", "The project is categorized A.", "Category FI",
    "Category I-2", "Environmental classification: B", "The project is classified as high risk." The category
    letters are `[ABC]` only; financial-intermediary categories and the verb "categorised" are common wordings
    of exactly this field.
  - `f-iati-board-approval`: "Board date: 12 June 2018", "The Board endorsed the proposal in March 2018.",
    "Authorised by the Board on 1 May 2018." A bare `\bboard\b` would cover them.
  - `f-wb-disbursement`, `f-wb-dac`: the misses I could write are paraphrases ("paid out", "drawn down", a bare
    five-digit code); I do not count them as plain wordings.
- Failure scenario: an IATI description reads "Categorised B". The binding passes `document`, is drawn and is
  gold "absent". Audited, it is "stated"; four such of 30 head every (f) table "the document check failed its
  audit", with no retune allowed. Unaudited (a fill, or beyond the 30), it stays as wrong gold that favours the
  KG arm, the direction principle 2 guards.
- This is weaker than the first audit's finding: the owner reads nearly every drawn item, so most misses are
  caught, at the price of a failed audit. It is still the only item with no remedy after the marker.
- Fix before the marker, or decline in writing: per field, the bare stems (`\bstart`, `\bbeg[aiu]n`,
  `\bcommenc`, `\blaunch`, `effective`; `\bend(s|ed|ing)?\b`, `\bfinish`, `cancel`; `categori[sz]`,
  `category\s*:?\s*(FI|I-?\d|[ABC])\b`, `classif\w* [^.\n]{0,40}risk|risk`; `\bboard\b`), reasons in the commit
  message, then `--document-check`, `--write` and `--authoring` again. If the maintainer judges the present
  lists wide enough, D-027 should say so in one line, because the choice is frozen either way.

### 3. MINOR: A2.4 threshold: a failure that is already certain is not labelled, and a stale item with no verdict keeps the audit unscored for ever
- Where: `<repo>/src/kglab/feasibility/faudit.py:252-262`; `<repo>/src/kglab/cli.py:933-936` (stale items are
  "not asked").
- Ruling: "If more than 3 of 30 are stated ... every (f) table is headed 'the document check failed its
  audit'".
- (a) With 10 of 30 answered and all 10 stated, the status is "audit incomplete: 10 of 30 answered" (run on a
  made-up pack). More than 3 of 30 are stated whatever the other 20 say, yet no table is headed. A sitting that
  stops there, or a pack that expires there, never shows the failure. The stated items do leave (f) at once
  (`gold_errors` reads partial verdicts), so gold is safe; only the label is missing.
- (b) A pack item whose template a logged drop removes before it is answered is stale, the sitting skips it, and
  `audited < len(items)` holds for ever: 29 of 30 answered with 12 stated reads "audit incomplete: 29 of 30
  answered". FEASIBILITY section 7 says a stale item's "verdict still counts", which covers only a stale item
  that already has one.
- Fix: score when every non-stale item has a verdict (denominator: the verdicts given), and report FAILED as
  soon as `stated * 10 > len(items)`. Two lines in `faudit.report`, a test and a mutant each.
- The ruling's default ("not returned by its expiry") still has no code path for a partly answered pack: it
  stays "audit incomplete". H-S2 is "not assessed" in every case, so nothing confirmatory moves.

### 4. MINOR: A2.4 "It leaves (f) for every arm, with a log line": a stated item is `drawn: true` in `instances.jsonl`
- Where: `<repo>/src/kglab/feasibility/run.py:800-806`; `<repo>/docs/FEASIBILITY.md` section 1 (the row for
  `instances.jsonl`).
- A stated item, kept dealt by design, is written with `"drawn": true`, `"reserve_rank": null` and
  `"items": ["audit:stated"]`. Only the item list says it has left. The one consumer today,
  `faudit.drawn` (`faudit.py:90-96`), selects on `drawn` alone; it runs once before any verdict, so it is safe.
  The Phase 3 question builder does not exist yet. If it selects on `drawn`, as the audit draw does, the stated
  item is asked of every arm with gold "absent".
- Fix: write `"audit": "stated"` (or an `unavailable` reason) on the row and say in FEASIBILITY section 1 that
  the selected set is the ladder's under the frozen scenario, never the `drawn` flag. The same sentence would
  settle finding 1's question for (e).

### 5. MINOR: documents against the code
- `<repo>/docs/DECISIONS.md:1614`: "The audit reports are in the maintainer's working notes". They are
  committed in `<repo>/docs/reviews/2026-12-17-build-audits/` (commit 5ef1fc2).
- D-027's "Implementation, after two audits" paragraph lists four fixes (stated item, partial audit, M1, M2) and
  says "none changes a count". It omits the three others the same audits caused: the (f) patterns widened
  (d27bbf4), which did change which (f) bindings pass, the (e) replacements now computed, and the `reference`
  surface (8b052b8). FEASIBILITY and the CHANGELOG record them; the decision log, which the ruling names as
  the place ("with the reason in the commit message" is met), should carry one line each so "none changes a
  count" is not read as covering the widening.
- "Thin" has three wordings: the ruling ("ends with fewer instances than it was dealt"), FEASIBILITY section 3
  ("A family with none left is thin") and section 7 with the code ("more were replaced than its reserve
  holds", `run.py:647`). The code's reading is the ruling's for drawn instances (it ends with fewer drawn than
  dealt exactly when rejections exceed the reserve); section 3's sentence is the odd one.
- The (e) line of `TABLE.md` prints "drawn" and "reserve" as first dealt (`run.py:544` passes `dealt_placed`),
  while the ladder rows above it are after the replacements. Say "as dealt" in the line.
- `run.py`'s module docstring (steps 1 to 6) names neither `mark_stated` nor `apply_replacements`.

### 6. NITS
- `apply_replacements` indexes placed (e) instances by `(kind, document)` (`run.py:671-675`). Two (e) templates
  share a kind across document types (`context-problem`, `appraisal-risks`); a document id under two types
  would silently overwrite one entry. A1.2's stratum check makes this unreachable today; an assertion would
  make it loud.
- A replacement line is validated against today's deal. A later logged drop of an (e) template turns its lines
  into "never offered" errors and stops `--census`; the procedure for that is unwritten.
- A document with no date prints its reference without one (`surfaces.py:124-128`); A1.1 says "and its date".
  Documented in FEASIBILITY section 4; the project id is what A1.1's reason needs.
- `mark_stated` finds siblings from the stated item's own valid outcome (`run.py:716-722`). If a logged change
  makes the stated binding invalid, its R9 sibling is no longer marked and can be dealt. Needs a defect fix on
  an (f) template after the audit; unlikely.
- The failed-audit label is in `TABLE.md` (head, ladder, by-source, sensitivity rows). `table.json` carries it
  only as `reports.f_audit.status`; a reader of the JSON's `categories.f` sees no label.
- `marker.check_line` accepts any existing decision for `design.json`; nothing ties the line to the pack,
  verdict or replacement that caused it. Engineering, noted only.

## Checked and found faithful

**(1) The (f) audit's rule for a stated item (A2.4).**
- `run.mark_stated` runs first in `census`, before pack B, R8, R9 and the deal. A stated or unsure verdict gives
  the item `audit:stated` to the binding and to every other template's binding of the same family and slot
  values, the key R9 groups by. The R9 winner and the queue place are unchanged, so no sibling returns and the
  family's cap of 8 still counts the stated anchor. The existing test holds the placed list identical before and
  after.
- R8's sensitivity block is built from the same marked outcomes (`run.py:526-534`): the stated item is dealt
  and unavailable there too.
- Pack B: no (f) template has an organisation slot (read in all seven files), so a stated item adds no
  eligible anchor. `_items(o, "anchor")` ignores the `audit` layer, so R8 treats the item as before.
- No scenario holds `audit:stated`: `table.pack_items` builds only `er`, `anchor`, `enrich` and `census` items.
  The ladder skips it as drawn and as fill; G7's rerun and the orphan check skip it; the whitelist closure still
  reads its needs, so the whitelist does not move when a verdict arrives.
- The fill is the ladder's own (category reserve in rank order, then fillable reserve families), inside every
  family's cap. On the test side (f) has no reserve by construction, so a stated test item shrinks (f); the
  ruling's "usual fill" gives that.
- "Not audited" lists every placed (f) instance outside the pack, drawn or reserve, so any fill is in it.
- "Unsure" is stated (`gold_errors`). The threshold is `stated * 10 > audited` on a full pack: 4 of 30 fails,
  3 of 30 passes, more than one in ten below 30. The Wilson interval is the score interval.
- The draw: drawn (f) rows of both splits, both digests as ruled, one per template per turn to 30, written once,
  ids only, refused unless a fresh census equals the committed `instances.jsonl`.

**(2) (e) replacements (A1.6).** `run.apply_replacements`, line by line:
- "the next instance of the same family in that family's own queue": the family's reserve instance of lowest
  rank. The deal takes each family's queue in order, so within a family reserve rank order is queue order.
- "The cap of 8 covers every anchor a family is ever offered": nothing is dealt again; the rejected anchor's
  place is not refilled from beyond the cap. "Never offered again": it leaves `placed`, is written `unplaced`
  with the reason, and a second line for it is refused (in `world.replacements` and in the census).
- "no order is skipped": a line for a reserve anchor is refused. (Finding 1 is where this meets the ladder.)
- "thin": rejections above the dealt reserve, which is when the family ends with fewer drawn than dealt.
- "A family with none left does not count toward the floor": such a family has no entry, and R6 counts a
  family only by a selected instance (seen on the synthetic pool: test families counted fell from 2 to 1).
- One line per replacement with document, kind, reason (one of D-025's two) and a non-empty justification; the
  table prints them by kind and by stratum; a document whose projects give different strata is refused.
- The same lines are applied to R8's alternative deal, so the sensitivity block agrees.

**(3) The widened patterns (A2.2).** Each list is a superset of its first list, entry for entry; a test holds
it; the convention is `frame_kinds.compiled`; reasons are in d27bbf4's message; `document-check.json` carries
each template's pattern hash and the loader refuses a stale one. See finding 2 for what they still miss.

**(4) The reference surface (A1.1).** `Surfaces.printed` gives "wds-1 (project P123456; 2015-03-01)", several
projects sorted and plural; check 1 reads the id (`PRINTED["reference"]` is `dcterms:identifier`); a document
with no project or two dates has no reference and fails `surface`. The loader allows the surface on (e)'s one
document slot only. `faudit.question` and any later writer get the full reference from the same call.

**(5) Audit status and labels (A2.4).** A partial pack is "audit incomplete: k of n answered", with no share,
no interval and no pass or fail; zero verdicts give the ruling's default sentence; a failed audit heads
`TABLE.md` in bold with "H-S2 is not assessed; nothing is retuned or rerun" and labels (f) in the ladder,
by-source and sensitivity rows. See finding 3 for the two gaps.

**(6) Documents.** FEASIBILITY sections 1, 3, 4 and 7 describe the code as it is (the write-once marker, the
log rules, `--log-change`, the reference, the computed replacements, the stated item, the incomplete audit).
EVAL_DESIGN sections 2 to 4 and 9 agree with the ruling and the code. D-022's list of the owner's word has the
(f) audit and the 20 (e) checks. D-027 now carries the CQ11 note, B6's statement and B4's 55 concepts.

**Earlier findings, re-read.** Method 2 (stated item), 3 (marker written once: `marker.write` and the CLI both
refuse a marker or a log), 4 (replacements computed), 5 (reference), 6 (partial audit), 7 (`--log-change` and
the written procedure), 8 (checked log lines; `chunks.py`, `documents.py`, the drop list and the first patterns
hashed), 9 (`--complete-pool` reruns both local checks), 10 (the log's missing statements) and the C3 sides nit
(`table.py:203-206`) are fixed as the README says. Method 1 is fixed for the sentences it named; finding 2 is
what remains.

## Verdict

The build does what D-027 rules, and every fix the README claims is in the code and tested. I found no breach
of the ruling's letter that the marker would lock in. The pool is not quite ready for its marker, for two
reasons that cost an hour now and a logged change to a frozen file later. First, `run.py` must say what happens
when a thin (e) family's place is filled from another family: either let the filled anchor be rejected in
order, or rule in DECISIONS that (e) takes no cross-family fill and print it so (finding 1). Second, the (f)
patterns should take one more widening to the bare stems of each field, or D-027 should record in one line that
the present lists are final by choice (finding 2); after the marker neither is possible. Finding 3 is two lines
in `faudit.py`, also frozen, and is best done in the same commit. Findings 4 and 5 are documentation and one
field of `instances.jsonl`; they can go in with the others or be logged. With findings 1 and 2 closed either
way, and the authoring run and both local checks repeated as `--complete-pool` already does, the marker may be
written.
