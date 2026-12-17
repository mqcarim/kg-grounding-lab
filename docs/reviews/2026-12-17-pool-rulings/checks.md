# The maintainer's checks of the votes, for the chair

Each factual claim in the two votes that a ruling could rest on, checked against the files. "Holds" means the
files say so; the evidence is named.

## Claims in both votes

1. **(f) cannot reach its floor.** Holds. Six (f) families give max(2, ceil(6/5)) = 2 dev families and 4 test
   families (FEASIBILITY section 3), so at most 4 × 8 = 32 test questions against the planned 40
   (`allocate.py`: test f 40), and fewer than the floor of 8 test families whatever the draw. The dossier did not
   say so; it should have.
2. **(f) has no confirmatory reading.** Holds. EVAL_DESIGN section 4 lists C1 to C5 only and says "Everything
   else is descriptive, with CIs: ... categories (a) and (f)"; H-S2 is (f)'s secondary hypothesis. The dossier's
   "the confirmatory reading of (f) carries it" is wrong.

## The methodology vote

3. **The actual-start twin joins `a-project-date`.** Holds: the date shortcuts are one class (`class:date`), so an
   IATI actual-start template has the signature of the existing date family. The twins would add 2 (a) families,
   not 3.
4. **CI has no local text.** Holds. `.gitignore` excludes `data/raw/` and `data/interim/`; the World Bank texts
   are in `data/raw/worldbank/documents/text/` (1,512 files, none tracked). CI runs
   `kglab feasibility --check --census`, which could not run the heading rule or a document check. Whatever
   reads local text must commit its results (ids, hashes, outcomes; never text) for CI to reproduce.
5. **All four DAC-side d2 families are anchored on World Bank data.** Holds: `d-sector-dac` (a World Bank
   sector), `d-theme-dac` (a theme), `d-project-sector-dac` (a project's World Bank sectors),
   `d-sector-records-any-source` (a country and a World Bank sector). Their answers are DAC concepts or records of
   any source.
6. **The dossier's counts by publisher were computed outside the authoring runner.** Holds, and is disclosed
   here. They are counts of IATI records whose open text matches a pattern, per publisher, over the whole corpus,
   not over any template's bindings, instances or split; the scripts printed counts only. G6 forbids "any count
   by split, country, lane or source" for the real pool; these are not counts of the pool, but they are counts
   by source, so they break its letter. The scripts will be committed.
7. **The member's own slip.** The member reports starting a command that would have read the document index
   (`data/documents/worldbank.jsonl`, which holds metadata, not text); the permission system stopped it and
   nothing was read.

## The reviewer's vote

8. **"Add a test" for B1.** Already done: `tests/test_feasibility_instances.py` asserts that check 6 fails a
   non-study country on either side and that asking its side raises, and two mutants hold the code
   (`scripts/logic_mutation.py`, killed).
9. **CQ11 is one GCF record.** Holds: the fixture query asks the approval date of `XM-DAC-47000-FP000`;
   `f-iati-board-approval` asks it of every IATI record.
10. **`f-active-actual-end` passes check 2 by construction.** Holds in part: its candidates query requires no
    `actualEndDate` on S4, so check 2 on S4 is guaranteed; check 2 on the bare gold dataset and on the full graph
    is not (it held for every binding).
11. **No corpus count for planned start or the accountable organisation.** Holds; counted since, with the same
    method (patterns over local text, counts only). Of 515 World Bank projects, local text states an expected or
    planned effectiveness date for 201, an actual effectiveness date ("became effective", "effectiveness date",
    "date of effectiveness") for 368, and uses "accountable organisation" or "accountable agency" for none.

## For the chair

The votes agree on A1 (confirm, amended), A3 (confirm), B1, B2 and B6 (ratify), and that (f) as it stands is
short by construction. They differ on:
- A2: the reviewer drops `f-wb-disbursement` and `f-wb-actual-start` and pre-registers a withdrawal threshold
  for H-S2 (more than 3 of the owner's 30 found answerable); methodology keeps them, lets pattern lists only
  grow, and adds the reporting subsets (owner-checked; anchors with no local document).
- (f)'s shortfall: methodology adds families to at least 10 (13 recommended) and has `--complete-pool` refuse a
  category under 10; the reviewer reports (f) as a small descriptive set.
- B3: the reviewer has the loader compute (d)'s side from the answer's scheme; methodology keeps the field and
  counts C3's sides over d1 families only.
- B4: the reviewer records the limit (c) or wants a council before the marker; methodology rules (b) now,
  before the marker, with a test.
- B5: methodology renames `not-published` to `not-in-sources`, moves `f-iati-board-approval` out of
  `false-premise` and makes `false-premise` mechanical; the reviewer logs the departure from D-024 and words
  claims by what the check shows.
- `f-wb-accountable`: methodology doubts it passes the fair-reader test (the borrower is a natural reading of
  "accountable"); the reviewer keeps it on condition of the frame and the check.
