# Audit of commit 57372ca before the tag `packs-v1`

*2026-12-18. Auditor: Fable 5.2, a Claude-family model, as were the authors and the council; agreement here is
not independent evidence. Nothing in the repo was changed but this file.*

**Verdict: not ready to tag.** One blocker in the page and three major defects. The four pack files and
`key.json` themselves can stay as built: every fix below is in `pack.html`, `packs.py`, the tests and the docs.

## What was checked

- Read in full: `src/kglab/packs.py`, `tools/labelling/pack.html`, `pack-browser.mjs`, `docs/PACKS.md`, D-020,
  D-022, D-018's counting rules, D-028, the chair's and the reviewer's papers, resolution step 6 and 7.
- Run: `kglab packs --check` (unchanged); `tests/test_packs.py` (47 pass); the Chrome test (passes, no error);
  `kglab overlap` on the working tree against the local corpus (882 files, 0 overlaps).
- Scripts outside the repo: every decoy in the key read against the item shown; pack B row order against
  cluster membership; a search of the pack files for record ids, cluster ids and key fields; constructed
  exports ingested into scratch folders; the page driven in Chrome for the cases below.
- **Not checked:** the 27 mutants (not run); the page in Firefox or Safari; CI on the remote (only the
  workflow file was read); the sdist; the delivery note (it does not exist yet, by design).

## Blocker

**B1. In pack B the page tells the owner to press N, and N overwrites a row.**
`tools/labelling/pack.html:492` shows "Every row marked. Next (N)." and line 109 labels the Next button with
N. On an anchor with rows, line 545 binds N to "is not". Run in Chrome on the first anchor: 11 rows marked
*is it*, then N: the last row became *is not*, the item did not move, and the status still said "Every row
marked. Next (N)." This happens at each of the 25 anchors with rows. A flipped row gives an anchor that
settles as **verified** with a wrong mention set (`as_proposed: false`); the cross-check catches it only when
the same record sits in a pack A group the owner called one. The Chrome test presses Enter on anchors and
never compares an export with the keys pressed, so it cannot see this.
*Fix:* on an anchor with rows say "Next (Enter or →)" in the status and on the button; add a browser test
that marks every row, follows the status line's own instruction, and asserts the exported rows.

## Major

**M1. One unfinished "not one" makes the ingest refuse the whole export.** `pack.html:217` exports every
verdict "complete or not: the ingest says which are complete". `packs.py:862-867` instead raises on a
*not one* with no name ticked, or with every name ticked, and the file is refused whole. Reproduced: X on a
group, N, one more answer, export, ingest: "line 3: not one organisation, but no name ticked". The owner
would have to reopen the browser, or someone would have to edit the owner's file by hand.
*Fix:* treat such a line as unanswered in the ingest (keep it in the verdict file as incomplete, count it in
the log, no statement, no state), as a partial anchor already is; test it with a page export.

**M2. "Organisation pairs verified" counts groups the ingest itself leaves unverified, and the figure goes
stale.** `packs.py:1002-1010` counts every group called *one*. D-018 counts pairs "inside one merge group the
owner has verified". Constructed: a group called *one* plus a miss called *same* that joins it to an outside
record settles as `unverified`, and the log still counts its 3 pairs. The pack A log line is also written
only when pack A is ingested: a later pack B export that contradicts a group changes `verified.jsonl` but no
pack A line, so the day-30 commit would read an old count for D-022's trigger.
*Fix:* count pairs only for groups whose settled state is `verified`; at every ingest write both trigger
counts (organisation pairs, census pairs) computed from all packs' current verdicts.

**M3. The cross-check is narrower than the chair's B3, and PACKS.md says it "covers every case".**
(a) B3 leaves a group or anchor unverified when a pack A pair that touches it is called *same or unsure*.
`packs.py:884-892` drops *unsure*; constructed, the group stays `verified`. 16 pack A pairs touch a merge
group. (b) B3 also names "a row ticked that sits in a pack A group whose other names are not ticked". If
that group is unanswered or unsure, the anchor is `verified` with part of a resolver cluster and the rest
never judged: 16 rows can do this; constructed, it verifies. Unanswered pairs behave like unsure ones.
*Fix:* implement both (an unsure or unanswered pair or group that touches the item leaves it unverified, with
the reason), or mark the rule **narrowed** in PACKS.md §5 and D-028 and delete "covers every case either
way". The first is safer: gold must not read a mention set the owner said they were unsure about.

## Minor

1. **A double key press answers an item unseen.** `choose` (`pack.html:453-465`) advances at once; two S
   presses answered two pairs (Chrome). Ignore verdict keys for about half a second after a new item shows.
2. **The enrichment guide answers pack items by name.** `docs/ENRICHMENT_GUIDE.md` lines 25, 53-54 and 58-59
   give the code for "Primary Education", "Public Administration - Financial Sector", "Public
   Administration - Social Protection" and one theme; the first two are also decoy sectors. The chair's M1
   asked for a test that a guide shows no name its pack judges; only the ER guide has one. The guide is
   frozen, so disclose it in PACKS.md and the delivery note and report those items apart.
3. **Pack B's log line misstates.** `packs.py:1036`: *unsure* is always 0 for pack B (an anchor's verdict is
   `done` or `partial`); count unsure rows. A partial anchor counts as answered and as compared (lines 1025,
   995); report anchors complete and rows marked.
4. **The chair's M4 is half done.** The log has the census pairs called same, not "the operations they form"
   (D-018 reports both).
5. **Two tabs on one pack lose verdicts** (three given, two kept, in Chrome): each tab saves its whole copy.
   Say "one tab" on the page and in the delivery note. Every export has the same file name; put the answer
   count in the name so an older copy is not returned by mistake (the drop guard does not see changed-back
   verdicts).
6. **Tests.** Besides B1 and M1: no test builds a page export with an unfinished item and ingests it; none
   checks that the log's trigger counts follow `verified.jsonl`.

## Nits

- `packs.py:1065` and `:803`: a first line that is not JSON, or an item that is a list, ends in a traceback,
  not a refusal (nothing is written either way).
- `docs/PACKS.md:72`: "every decoy joins two development banks"; six of the ten include the Green Climate
  Fund or the African Development Fund.
- `pack.html:148`: the date is the UTC date; after midnight local time it is the day before.
- After a click on Next, Enter or Space moves on again (the button keeps focus).
- Three census decoys' earlier unit shows an approval date only; the ten-year rule holds on the dates shown,
  and all ten are plainly different operations on their content.

## What holds

- **Blinding.** No record id, cluster id, score, rater field or key field is in any pack file. Pack B's rows
  are in seeded order (cluster members fall at a mean relative position of 0.53), anchors are mixed, and the
  reference row is the anchor by definition, not a leak. Item and row ids are hashes.
- **Decoys.** All 30 are wrong without judgment; a careful owner would call none right. Pack A's are easy to
  spot (each joins two differently named institutions, and the same few records recur), which PACKS.md
  states as a floor. An enrichment decoy shows a sector twice, so one of each pair is known to be a check;
  the chair ruled this.
- **Ingest.** A refuted or unsure item never settles as verified; a decoy gives no stand-in line; a record
  marked under two anchors leaves both unverified; a group called one against an anchor that rejects a
  member leaves both unverified; the drop guard and the hash guard work.
- **CI.** `kglab packs --check` runs in the main job; the Chrome test and the ingest of its exports run in
  the explorer job.
- **Counts.** 154, 91 + 40, 30 anchors with 302 rows, 98; caps met; resolution step 6's "done when" is met.
- **Line endings.** `.gitattributes` forces LF, so the page's hash matches the key on a Windows checkout.

## Before the tag

Fix B1, M1, M2 and M3 with their tests; apply minors 1 to 3 and 5 (small, and 1 and 5 protect the sitting);
correct PACKS.md and D-028 where they say every ruling is applied. No pack file needs to change.
