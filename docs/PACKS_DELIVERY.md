# The verification packs: delivery note (D-020; D-022 plan step 7)

> **Closed 2026-12-22 as declined, on the council's reading of the owner's message (D-031).** No owner export
> came back; AI answers were not used in the owner's place (D-029, D-031). The reminder of 2027-01-09 is
> withdrawn. The (f) audit stands as "not audited by the owner", and the trigger line as "not ratified by the
> owner"; nothing is widened. The owner confirmed the closure in writing the same day (D-032), so the reversal
> window is closed. The note below is kept as delivered.

**Delivered 2026-12-19**, at the tag `packs-v1` (commit `cdfc8d3`). **Reminder: 2027-01-09** (day 21).
**Expiry: 2027-01-18** (day 30). A pack not returned by the expiry counts as declined, unless the owner sets
another date in writing first (D-022). On or after the expiry a "scenario in force" commit records what came
back, and the ladder and the trigger table then apply mechanically. A verdict that arrives later goes into a
marked post-hoc `gold-links` version 2, for descriptive tables only.

## What to do

1. Read the guide of the sitting first: [LABELLING_GUIDE.md](LABELLING_GUIDE.md) (version 2) for packs A and B,
   [ENRICHMENT_GUIDE.md](ENRICHMENT_GUIDE.md) (version 2), [PROJECT_MATCH_GUIDE.md](PROJECT_MATCH_GUIDE.md)
   (version 1) for the census.
2. Open `tools/labelling/pack.html` in a browser (double-click it). It works offline and cannot send anything.
3. Open the pack file of the sitting from `data/packs/v1/`, and choose the sitting in the box at the top.
4. Answer with the keys the page shows. In pack B, N marks a row *is not*; Enter moves to the next
   organisation; to change a row once all are marked, select it with J or K (or click its mark). Verdicts are kept in the browser as you go; keep each pack open in **one tab** only.
   **Export** (E) when you pause, when the page reminds you (every 25 answers) and when a sitting ends.
5. Return the latest export of each pack (`<pack>-verdicts-<date>-<count>.jsonl`: the name carries the date
   and the number of verdicts). `kglab packs --ingest <file>` reads each one; an unfinished verdict is kept
   and counted unanswered.

Do not open a pack file or `key.json` outside the page: some items are checks of attention.

| Sitting | Open | Items | About |
|---|---|---|---|
| 1 | `pack-a.json` | 154 (the first 14 are pairs) | 60 to 75 min |
| 2 | `enrichment.json`, sitting "whitelist" | 91 | 30 min |
| 3 | `pack-b.json` | 30 organisations, 272 rows to mark | 45 to 60 min |
| 4 | `census.json` | 98 project pairs | 60 to 90 min |
| 5 | `enrichment.json`, sitting "random-40" | 40 | 15 min |

About 4.5 hours in all; the times are estimates, not measured. **If only half is possible, sit pack A first**
(D-020).

## What it changes

Gold answers for the questions that need a resolved organisation, a DAC link or a cross-source project match
read only what the owner verifies (D-016, D-020). A pack not returned shrinks those questions as
[TABLE.md](../data/feasibility/v1/TABLE.md) shows by scenario. Pack A and the census pack also decide the D-002
trigger (D-022): with 40 or more project pairs confirmed and 100 or more organisation pairs verified it does
not fire; otherwise it fires, and the scope is still widened only on the owner's written yes. The log of each
ingest gives the running counts (`trigger` in `gold-links/log.jsonl`).

**Disclosed.** The 17 organisations of pack B with several name records are also pack A groups, shown two
sittings earlier; the log reports pack B's agreement for them apart (D-028). The enrichment guide gives the
code for 9 concepts the enrichment pack shows (11 items, 2 of them checks of attention); the log reports them
apart too ([PACKS.md](PACKS.md), section 4).

## The owner's other items, by the same expiry

- **The (f) audit** (D-027, A2.4): 30 items, about 1.5 hours, on this machine:
  `uv run kglab feasibility --f-audit`. Default if not done: "not audited by the owner".
- **One line at the closing signature**: "trigger rule ratified" or "widen" (D-022). Default: "not ratified by
  the owner"; never widened.
- **Optionally, another expiry date**, in writing before 2027-01-18.

Later, not now: the 20 (e) checks with the no-value question (EVAL_DESIGN section 9), which come with the gold
step; the Zenodo login (Ask 6), which no date depends on.
