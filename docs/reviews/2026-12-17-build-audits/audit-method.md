# Audit: method and ruling conformance of D-027 steps 1–13 (HEAD 6dec852)

Read-only audit. Ran only: the test suite (2292 passed, 1 skipped), `uv run kglab feasibility --check --census` (empty pool, "unchanged"), and one synthetic-sentence test of the committed (f) patterns (no corpus read). Nothing counted over `data/` or `build/`; no licensed text opened. Working tree is clean.

Not verified: the logic mutants (M5, not run), the local recompute of `headings.json` / `document-check.json` (forbidden to me), the enrichment stand-in's B4 internals, `signature.py`, the `goldpy` twins, and anything that depends on real counts.

## Findings, most severe first

### 1. BLOCKER (judgement, not a breach of the letter) — A2.2, principle 2: the patterns freeze at the marker and miss the plainest wordings of the asked field
- Where: `eval/templates/f/*.toml` `document_patterns`; each list equals its first list in `eval/templates/f/patterns-first.json` exactly. Nothing was added.
- The lists are faithful to `scripts/pool_document_counts.py` and to A2.2's list for `f-active-actual-end`. But A2.2 says "Patterns may only grow ... A wide pattern costs only anchors" and "Frozen at the marker ... not a defect fix", and A2.4 says "Nothing is retuned and nothing is rerun". This is the one item with no post-marker remedy.
- Synthetic sentences run through `frame_kinds.compiled` with the committed lists:
  - `f-wb-actual-start` (frame: "actually start"): misses "The project started in March 2015.", "Implementation began on 1 July 2016.", "Start date: 2015-03-01". It has no start/began/commenced pattern at all; only effectiveness wordings.
  - `f-wb-planned-start`: misses "scheduled to start in 2016", "Expected start date: 2016-01-01".
  - `f-active-actual-end` (frame: "actually end"): misses "The project ended in June 2019.", "End date: 2019-06-30", "concluded". No `end` pattern.
  - `f-wb-disbursement`: misses "disbursed EUR 5.2 million" and "disbursed 5.2 million" (the `[^.\n]{0,80}` stops at the decimal point and EUR is not listed), "USD 12.5 million was disbursed" (amount before the verb), "Total disbursement: 4,300,000".
  - `f-iati-esf-risk` (frame: "category or risk rating"): misses "Environmental and social risk rating: Moderate", "E&S risk classification: High", "Category: B" (the colon defeats `category\s+[ABC]`).
  - `f-wb-dac`: misses "Sector code 14030".
- Failure scenario: an IATI description says "The project ended in June 2019". The binding passes `document`, is drawn, and is gold "absent". If audited it is "stated"; four such items of 30 head every (f) table "the document check failed its audit" with no retune allowed. If it is a later fill it is never audited and stays as wrong gold that favours the KG arm on (f), the direction principle 2 says to guard.
- Fix before the marker: widen each list by the field's own words (start, began, commenc, end(ed), conclu, bare `disburs`, risk rating/classification, `category\s*:?\s*[ABC]`, sector code), reasons in the commit message, rerun `--document-check` and `--authoring`. Or record in DECISIONS that the lists are deliberately left at the script's.

### 2. MAJOR — A2.4 "It leaves (f) for every arm ... The ladder's usual fill applies": a stated item is removed before the deal, so the same anchor can come back and the cap of 8 is passed
- Where: `src/kglab/feasibility/run.py:451-458` (removal before R8, R9 and the deal), `:472-475`; documented the same way in `docs/FEASIBILITY.md:359-361`.
- (a) Same anchor returns. The audit item is `template|slots`. R9 (`_choose`, run.py:265-288) groups by `(family, slots)`. `f-wb-planned-start` and `f-wb-actual-start` are one family with one slot name and the same candidates query, so a World Bank project bound by both is one instance kept by one template. When the owner marks `f-wb-planned-start|P` stated, only that template's binding is skipped; `f-wb-actual-start|P`, the R9 loser, now wins and takes the identical queue position (the instance digest is `family|slot values`). P is drawn again, labelled "not audited", and the pack is drawn once so it never is audited. The owner's "unsure" on P (which "counts as stated") is undone for the sibling question.
- (b) Beyond the cap. Planned test is 40 and (f) has at most 3 test families of at most 8, so every within-cap test instance is drawn and there is no test reserve. The ruling's "usual fill" (the ladder's, from the reserve, R3) would therefore fill nothing and (f) would shrink. The re-deal instead pulls in the family's ninth instance, which FEASIBILITY section 7 says is "listed 'beyond the cap' ... and never offered" and A1.6 states as the principle ("The cap of 8 covers every anchor a family is ever offered").
- `run.py` is hashed by the marker, so a later fix is a logged change made after the counted census was seen. Decide before the marker: remove the anchor from the whole family (or all R9 siblings), and keep stated items counting toward the cap, or record the present behaviour in DECISIONS as the reading of "usual fill".

### 3. MAJOR — M1: `--complete-pool` overwrites an existing marker without refusal
- Where: `src/kglab/cli.py:836-868` (`_feasibility_complete_pool`); `:659-660` runs it before `marker.counted`. No test covers a second run.
- M1: "After the marker, `--check` fails when a hashed file differs, unless a committed log beside the marker names the file, its new hash and its DECISIONS entry". Scenario: after the marker a pattern is edited, `--document-check` and `--complete-pool` are rerun; `POOL.json` is rewritten with the new hashes, `POOL-log.jsonl` stays empty, CI is green. Only `git log` shows it. `write_pack` already has the right guard ("drawn once, never redone"); the marker lacks it.

### 4. MAJOR — A1.6: (e) replacements are counted, not computed or ordered; the tool leaves the outcome to the gold-writer
- Where: `run.py:483-488` (the only check: the `(kind, document)` is among placed (e) instances, drawn or reserve), `run.py:632-656` (`e_families`), `world.py:286-306`.
- A1.6: "A replacement ... is the next instance of the same family in that family's own queue ... A rejected anchor is never offered again. Nothing is taken from beyond the cap, and no order is skipped." and "A family with none left does not count toward the floor when the ladder runs again (R6)."
- What is missing:
  - The census never removes the rejected anchor nor promotes the next one; `instances.jsonl` still shows the rejected anchor as drawn. Which anchor replaces it is worked out by hand from `reserve_rank`, which is a category-wide rank, not the family's queue.
  - A line may reject a reserve anchor that was never promoted (order skipped); the check accepts it.
  - A duplicated line counts twice toward `replaced` and can turn a family "thin".
  - An emptied family still counts in the ladder entries.
- This breaks principle 1 at gold-writing time, and the code that would compute it is frozen by the marker.

### 5. MAJOR — A1.1 / A1.8: the `reference` surface is a name only; nothing prints "its id with its project id or ids and its date"
- Where: `src/kglab/feasibility/surfaces.py:52` (`"reference": "dcterms:identifier"`); `Surfaces.printed` returns the bare id; no other code in the package renders a reference.
- A1.1: "The slot prints the document's id with its project id or ids and its date (a new surface, `reference`)", because "an arm with no index by document id cannot find a document from `wds-...` alone, and PC2 would then fail for a reason that has nothing to do with grounding". A1.8: the (e) path is "implemented and tested on fixtures" before the marker.
- Scenario: the question writer calls `surfaces.printed(type, surface, value)`, as `faudit.question` does (faudit.py:192-201), and every (e) question prints `wds-...` alone. The format (order, separator, date form, several projects) is then fixed after the marker, in a hashed file or outside any freeze.

### 6. MINOR — A2.4 threshold and default: a partly answered pack is scored as a finished audit; no expiry exists in code
- Where: `faudit.py:165-186`. `audited = len(verdicts)`; `failed = stated * 10 > audited`; `not_audited = drawn - packed`.
- The arithmetic is right for a complete pack (4 of 30 fails, 3 of 30 passes, 3 of 25 fails). But after `q` at item 5 with 1 stated, the committed table reads "the document check failed its audit"; at 20 of 30 with 2 stated it reads "audited". Pack items with no verdict are in neither `audited` nor `not_audited`. The ruling's default ("not returned by its expiry") has no code path except zero verdicts.
- Suggest a status "audit incomplete (k of n answered)" until every pack item has a verdict, and unanswered pack items listed as not audited.

### 7. MINOR — M1 and item 6: every pack, verdict and replacement commit changes `design.json`, a hashed file; the documented step names the wrong file
- Where: `world.py:141-158` (inputs include `e-replacements.jsonl`, `f-audit-pack.json`, `f-audit-verdicts.json`), `marker.py:45-56`, `docs/FEASIBILITY.md:34-35` and `:59`.
- After `--f-audit-draw`, `--check` fails on `design.json`; after `--write`, every run fails `marker.counted` until `POOL-log.jsonl` carries a line for `data/feasibility/v1/design.json`. FEASIBILITY says "the (f) audit's pack ... is logged the same way", but the pack is not a hashed file; logging it does not clear the error. This repeats after each audit sitting and each (e) replacement. No test walks this path end to end. It works, but write the exact procedure down before step 15.

### 8. MINOR — M1: what the log and the marker do not hold
- `marker.py:73-82`: a log line needs only a string starting `D-ddd`. It is not checked against DECISIONS.md, and it does not say drop or defect fix. A new template id with a hash and "D-027" is accepted (`counted`, `:107-111`), although M1 says "Template files may differ only by a logged drop or defect fix" and the shortfall ruling says any (f) addition goes to a council.
- Not hashed, by the letter of M1, yet they shape the census: `eval/templates/e/dropped.json`, `eval/templates/f/patterns-first.json`, `src/kglab/chunks.py` and `src/kglab/documents.py` (chunk cuts and open text of the `document` check), `src/kglab/cli.py` (the marker's own gate). A change to `chunks.py` changes which (f) bindings hit; `--check` then fails, `--write` regenerates, and no log line is asked for.

### 9. MINOR — M2 / A1.4 / A2.3: `--complete-pool` does not recompute the two results files
- `marker.refusal` (`marker.py:144-148`) checks coverage, index hashes and pattern hashes, as M2 says. It cannot see a file that is stale against the normalised tables' printed ids or the chunker. Run `--headings --local-check` and `--document-check --local-check` immediately before `--complete-pool` and say so in the marker commit. Cheap; the hashes are frozen after.

### 10. MINOR — M6 and the ruling's "the log says" items missing from the documents
- A2.4 last bullet: "The (f) audit and the 20 (e) checks join D-022's list of what needs the owner's own word." `docs/DECISIONS.md:1277` still lists three items; the D-027 mark at `:1271-1275` does not add them.
- A2.5: "`f-iati-board-approval` is wider than CQ11's fixture ... The log says so." Only `docs/ONTOLOGY.md` (CQ11 row) says it; DECISIONS.md does not mention CQ11.
- B6 condition 2: "It says whether any was dropped for having few passing bindings. If one was, it is named." D-027 gives the facts (`f-gcf-dac` no passing binding; `f-wb-marker` "done no") but never makes the statement.
- B4.3: "The log entry gives the number of concepts dropped." The 55 (42 + 13) is in commit be37726 and `gold-dataset.json`, not in D-027's text.
- Shortfall ruling item 5: EVAL_DESIGN section 3 does not carry "(f) hallucination rate in a row of its own, never pooled", the per-family abstention rate with counts, or the sentence "(f) is N questions in M families; descriptive only". DECISIONS has the first two in short; the sentence is nowhere.
- A3.3: "No claim uses the word 'definitional'." `docs/RESEARCH_NOTES.md:61` and `:163` still call (d) definitional.

### 11. NITS
- B3.4: `table.py:204-207` counts sides over every family in the selected test set, reserve-template families included; R6 says a reserve family never counts. No reserve template exists today, so no effect.
- A2.7: the loader checks the twin by signature, not "the same gold query" (`templates.py:347-366`). By reading, all seven pairs have the same gold body.
- B5: nothing checks that a `false-premise` candidates query holds the contradiction.
- After the audit, a logged drop of an (f) template makes its verdicts "stray" and stops `--census` (`run.py:452-454`); the owner's file would have to be edited.
- `--f-audit-draw` (`cli.py:871-889`) reads the committed `instances.jsonl` and does not check it is the first counted run or a fresh one.
- `docs/FEASIBILITY.md:215-216` still says a document slot prints "its id, or its project, type and date"; `:82` omits `narrative` from the answer list.
- ONTOLOGY rows CQ05 and CQ06 are not marked "fixture only" as CQ12 is.
- CI will be red on the marker commit itself (the committed census is the empty pool's) until the first counted census is committed; push the two together or expect it.

## Checked and found faithful
- (f) shortfall: no family gate in `--complete-pool`; planned 40/10 unchanged; 7 templates in 5 families; H-S2 "not assessed" in EVAL_DESIGN section 4.
- A1.1: loader refusals (pair, shared pair, gold/python, one document slot), signature, 25 files, `dropped.json` empty.
- A1.2: candidates held equal to the stratum at every run; a shared document needs every project (`headings.py`, `instances.candidates`).
- A1.3: (e) checks `surface`, `heading`, `split`; tag `none`.
- A1.4: `headings.json` contents, write refusal, load refusals, `--local-check`, test that the census path has no reader of local text.
- A1.5: four fields; drop list; marker needs file or listed drop for each pair.
- A1.7: EVAL_DESIGN states the no-value question and C4/C5 also over (a)–(d).
- A2.1: check order `surface, answer, agree, guard, local-document, document, study-country, split, full-graph`; `local-document` from the index; `document` over own fields and naming chunks; hit never rescued.
- A2.2: first lists equal the script's nine patterns for the kept fields; superset test; convention via `compiled`.
- A2.3: `document-check.json` contents, write refusal, pattern-hash staleness check, hashed by the marker.
- A2.4 draw: pool, both digests, one per template per turn to 30, write-once pack, ids only; "unsure" as stated; Wilson formula; threshold arithmetic; the owner's view shows all text the check read.
- A2.5: `f-wb-accountable` gone; `neighbour` and `neighbour_reason` required.
- A2.6: frames equal the twins', none names the lab or corpus; EVAL_DESIGN sections 1 and 3.
- A2.7: three new (a) templates, ordinary, no "twin" in ids, `a-actual-start-date` in `a-project-date`; table fields per (f) family.
- A3: 14 CQs carried, CQ08 in x, CQ05/06/12 refused by the loader; "(d) taxonomy and code lists" in EVAL_DESIGN sections 2 and 4; ONTOLOGY CQ11 row.
- B1: `study-country` before `split`, fixed list, not "passing", printed apart.
- B3: part and side computed, `cross` for d2, typed mismatch refused, C3 floor of 3 per side in the table.
- B4: unused DAC concepts dropped, refusal test, M2 compares the build's gold to the committed summary.
- B5: two kinds; `f-iati-board-approval` in the date family.
- B6: the four dropped files listed with reasons.
- M1: exactly the listed files hashed; a new module in the package is a difference; logged drop (null) works; line endings pinned to LF by `.gitattributes`, so hashes match across OSes.
- M2: each refusal present and tested; no family-count refusal.
- M4: fields unchanged; new failed-check names listed. M8: wording in EVAL_DESIGN section 4.
- Empty-pool `--check --census` reproduces; test suite green.

## Verdict
Not yet: widen or explicitly ratify the (f) patterns (1), settle what a stated item does (2), and close the marker overwrite (3) first; 4 and 5 should be built or logged as known gaps before the code they live in is hashed. With those done, the pool is ready for its marker.
