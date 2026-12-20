# The verification packs (D-020; D-022 plan steps 6 and 7)

*As built, 2026-12-18, after `feasibility-v1` and before any verdict exists. It implements D-020 as amended by
D-022, D-024 and D-027. The draft went to a council (chair: Fable 5.2; reviewer: Sonnet 5.5); their papers are
unedited in [reviews/2026-12-18-packs-design/](reviews/2026-12-18-packs-design/), and every ruling is applied
below. Where a rule narrows D-020's text it is marked **narrowed**; nothing departs from it. The record is
D-028. An audit of the build before the tag (Fable 5.2, [audit.md](reviews/2026-12-18-packs-design/audit.md))
found the page, the ingest and this text short of the chair's B3 and M4 in places, and a page key that could
overwrite a verdict; every change it led to is marked **after the pre-tag audit**. A second audit of the fixes
(Fable 5.2, [reaudit.md](reviews/2026-12-18-packs-design/reaudit.md)) found them ready, with three page faults
and one census case still open; their changes are marked **after the re-audit**. No pack file changed.*

## 1. What the owner gets

One offline page, `tools/labelling/pack.html`, and four pack files in `data/packs/v1/`. The page opens a pack
file, shows one item at a time, keeps every verdict in the browser as it is given, and exports the verdicts as
a JSONL file the owner returns. Nothing is sent anywhere: the page's Content-Security-Policy forbids every
request, and a browser test fails on any request but the page's own file. `kglab packs --ingest` reads an
export into `data/gold-links/v1/`.

| Sitting (F6 order) | Pack file | Items | Owner time (estimate, not measured) |
|---|---|---|---|
| 1 | `pack-a.json` | 154: the 14 D-019 pairs first (7 misses, 7 split pairs, without the models' labels), then 115 merge groups, 15 D-013 misses and 10 decoys, mixed | 60 to 75 min |
| 2 | `enrichment.json`, sitting `whitelist` | 91: the 81 whitelist decisions and the 10 decoys | about 30 min |
| 3 | `pack-b.json` | 30 anchors, 302 rows (272 to mark; 5 anchors have no row and ask only "seen") | 45 to 60 min |
| 4 | `census.json` | 98: 34 accepted, 24 review, 30 near misses, 10 decoys | 60 to 90 min |
| 5 | `enrichment.json`, sitting `random-40` | 40 decisions | about 15 min |

About 4.5 hours in all, not the 3 to 3.75 hours D-020 and EVAL_DESIGN §9 first gave (both reviewers, M9). If
only half is possible, pack A comes first (D-020). Pack B's rows are 302 of the cap of 600 (no cut); the
enrichment pack is 131 of the cap of 160.

## 2. Items and verdicts

An item's id is `<A|E|B|C>-` and the first 10 hex digits of SHA-256 of `20261216|pack|<pack>|<what it is>`; a
name or row inside an item has the id of its item, a dot and 6 more digits. No id, field or position says
what an item stands for or whether it is a decoy, and no record id is shown (a resolver cluster's id is one of
its record ids).

- **Group** (pack A merge groups and decoys). The names of one proposed organisation, each with publisher,
  country, roles, mentions and project titles, in an order drawn by the seed. The page says the items are
  proposals. Verdicts: *one organisation*; *not one*, then the owner ticks (keys 1 to 9) each name that is not
  the same organisation as the rest, at least one and not all; *unsure*.
- **Pair** (pack A's D-019 and D-013 pairs). Two name records, sides drawn by the seed. *Same*, *different*,
  *unsure*. These verdicts verify no stand-in item; they restate the recall estimates (D-013, D-019) and feed
  the cross-check of section 5.
- **Anchor** (pack B). The reference record (the record the resolver names the organisation after; it is the
  anchor by definition), then every other candidate record in an order drawn by the seed, so the cluster's
  own records do not lead. Anchors are in seeded order too: the draw's order would say which hold several
  records. Each row: *is it*, *is not*, *unsure*; every row must be marked. An anchor with no row asks for
  *seen* (the chair's B1).
- **Link** (enrichment). A World Bank sector or theme as the labellers saw it, and the proposed DAC link as a
  reader of the graph meets it, or *no DAC code proposed*. *Correct*, *wrong*, *unsure*. A wrong strength of
  match is *wrong*, with a note. How the link was reached is never shown.
- **Project pair** (census). The two units as the census raters saw them (`census.describe`), sides drawn by
  the seed. *Same operation*, *different*, *unsure*.

Each pack names the guide its AI raters followed, to be read first (the chair's M1):
[LABELLING_GUIDE.md](LABELLING_GUIDE.md) version 2 for packs A and B, [ENRICHMENT_GUIDE.md](ENRICHMENT_GUIDE.md)
version 2, [PROJECT_MATCH_GUIDE.md](PROJECT_MATCH_GUIDE.md) version 1. Every verdict takes a note. The page
keeps the date (never a time of day) and the seconds an item is on screen while the page is visible, at most
300 a visit; their sum is the log's time taken.

The page reminds the owner to export every 25 answers and at the end of a sitting, shows the date of the last
export, and imports an earlier export (the later date wins; a bad file changes nothing).

**After the pre-tag audit.** On an anchor with rows N marks a row *is not*, so the page names Enter (or →) as
the key that moves on, on the Next button and in the status line; a browser test presses the key the status
line names and compares the exported rows with the keys pressed (the audit's B1). A verdict key pressed within
0.4 seconds of an item appearing does nothing, so a double press answers nothing unseen. A pack is kept open in
one tab: a second tab on the same pack that sees the first give a verdict stops, says why, and writes nothing
(the audit found two tabs lost a verdict). An export is named `<pack>-verdicts-<date>-<count>.jsonl`, so an
older copy is not returned by mistake. The date is the local one; a clicked button keeps no focus.

**After the re-audit.** Once every row of an anchor is marked, no row is selected: Y, N and U change nothing
until J, K or a click selects a row, and a row marked again is named in the status line ("Row 3 changed from
is it to is not"), so N pressed out of habit to move on cannot change a row unseen (its N1). The 0.4-second
guard covers a click as well as a key, so a double click answers nothing unseen (N2). A tab that has gone
stale exports and imports nothing either, and opening the pack again in it reads the current verdicts (N3).

## 3. Decoys

D-020: built to be wrong by a rule that needs no judgment, drawn with the seed, shown as ordinary proposals.
Each decoy has the fields of a real item of its kind (tested).

- **Pack A, 10.** Two registry organisations that are certainly distinct, as one group. The candidates are
  pairs of the 6 registry organisations, less AfDB with the African Development Fund (a bank and its own fund):
  14 pairs, the first 10 by `20261216|decoy|pack-a|<a>|<b>`. Each side shows at most two of the names the lab
  holds for it, each of two words or more (no bare acronym). Decoys sit after the 14 D-019 pairs. Every decoy
  joins two differently named institutions (development banks, and in six of the ten the Green Climate Fund
  or the African Development Fund), so the catch rate measures attention to an easy pattern: a floor, not a
  measure on plausible groups (reviewer, 8).
- **Enrichment, 10, narrowed (the chair's ruling 2).** A sector, as D-020 says, shown a second time with a
  wrong code. The whitelist holds all 62 sector decisions, so the owner meets the sector twice. The code is
  from DAC's social (1), economic infrastructure (2) or production (3) families; in none of the families its
  decision or either labelling round reached; at the same level as its decision (so the same relation shown);
  in no category that a decision of a sector of its World Bank major sector, or of a sector sharing a content
  word with its name, links to; and sharing no content word with its name. All 10 sit in the whitelist
  sitting, none within 10 places of the sector's real item (the chair's ruling 3: every other item is a
  theme, so a sector there would mark itself).
- **Census, 10, narrowed (the chair's M5).** Two units of different publishers in one study country that
  share a title word, that no tier of the census pairs, and whose shown dates are more than ten years apart:
  the later unit's first date falls more than ten calendar years after every date the earlier one shows
  (approval, closing, each operation's start and end). No unit in two decoys.
- **Pack B, none.** D-020 names none; the log says "no decoys (D-020)".

An *unsure* or unanswered decoy is not caught: the rate is over the decoys shown.

## 4. The key

`data/packs/v1/key.json` is never read by the page. Per item it gives what the item is, the stand-in item it
verifies (`standins.Item`: `er:<organisation>`, `anchor:<organisation>`, `enrich:<concept>`,
`census:<pair>`; none for a pair, a decoy, or the one merge group of two registry records that resolves no
mention), the record ids behind each name and row, and the AI label the disagreement rate compares with: a
group's *one organisation*, a miss's *same*, a split pair's two rounds (no single label; not compared), a pack B
row's cluster membership, an enrichment decision as decided, a census pair's *same* (accepted), *different*
(near miss) or none (review). It records the SHA-256 of each pack file and of every input.

The pack files and the key are public from `packs-v1` on; the decoys can be derived from the seed. The measure
rests on the owner not looking (resolution, risks), and the delivery note asks the owner not to open
`key.json` or a pack file outside the page.

**Disclosed (the chair's M2).** The 17 pack B anchors of several records are also pack A merge groups, shown
two sittings earlier with their cluster whole. D-020 fixes both packs, so this stays; the log reports pack B's
disagreement for those anchors and for the 13 of one record apart.

**Disclosed (after the pre-tag audit, its minor 2).** The frozen [ENRICHMENT_GUIDE.md](ENRICHMENT_GUIDE.md)
quotes by name 9 concepts the enrichment pack shows, and gives the code, or the rule that gives it, for each:
Health, Primary Education, Social Protection, Public Administration, Public Administration - Financial Sector,
Public Administration - Social Protection, Rural Development, Other Transportation, Other Energy and
Extractives. They are 11 items, 2 of them decoys (Primary Education, Public Administration - Financial Sector).
The guide stays as frozen; the log reports these items apart (`named_in_guide`), and its other enrichment
figures leave them out. A test derives the 9 from the guide; the other guides quote no name their packs show.

## 5. Ingest and `gold-links`

`kglab packs --ingest FILE` reads one export and refuses the whole file, writing nothing, on any bad line: a
file that is not an export, a pack or pack hash that is not the committed one, an item the pack does not hold,
an item twice, an unknown verdict, names ticked on a verdict other than *not one*, rows that are not the
anchor's, an anchor with neither rows nor *seen* as its case needs, a date that is not a calendar date, seconds
that are not a whole number. A group called *not one* with no name or every name ticked is kept, stored as
the verdict `unfinished` with its ticks, and counted unfinished, as an anchor with rows still to mark is: it says nothing and settles nothing (**after the
pre-tag audit**, its M1: the page exports unfinished verdicts, and one of them refused the whole file). An
export that lacks a verdict an earlier one held is refused unless `--allow-drop` (the chair's M6), and every
log line counts what was added, changed and dropped.

It writes `data/gold-links/v1/<pack>.jsonl` (the verdicts) and, from every pack's verdicts together,
`verified.jsonl`: one line per stand-in item the owner judged, in one of three states (the chair's B2):

- **verified**: gold may read it, with what the owner says is true: a merge group called *one organisation*;
  an anchor with every row *is it* or *is not* (its mention set, and whether it is the resolver's); an
  enrichment decision called *correct*; a census pair called *same* or *different*;
- **refuted**: the proposal is wrong and nothing replaces it, so an instance that crosses it is dropped: a group
  called *not one*, a decision called *wrong*;
- **unverified**, with the reason, when the owner's own verdicts conflict or leave a question about its
  records open (the chair's B3). An organisation (a group called one, or an anchor) stays unverified when:
  - the records the owner's *same* statements join (groups, pairs and anchors' *is it* rows, by union-find)
    are more than its records: a confirmed miss that joins a merge group to a record outside it leaves the
    group's mention set incomplete;
  - the owner calls two of its records different;
  - it is an anchor that takes a row in another anchor's resolver cluster; or an anchor of several records
    whose own cluster's records the owner marks *is not*, or whose pack A group the owner calls *not one*;
  - a question the owner has left open joins one of its records to another: a pack A merge group not settled
    (unsure, unfinished or unanswered) that holds one of its records and names it does not hold; a pack A pair
    not settled (unsure or unanswered) whose other record it neither holds nor showed and had marked; a pack B
    row marked *unsure* likewise. Unanswered pack B rows are candidates, not doubts: an anchor itself verifies
    only with every row marked.

  A census pair stays unverified when the owner's census verdicts contradict each other: a pair called
  *different* whose two projects the owner's *same* pairs join into one operation, and every *same* pair of
  that operation (**after the re-audit**, its N4; the committed pack holds one such triangle, a review pair
  across an operation its accepted pairs already form).

  **After the pre-tag audit** (its M3): the built cross-check had dropped *unsure* pairs, unsettled groups
  and the anchor rules of the third point. It now covers each case of the chair's B3, and widens "a pair the
  owner calls *unsure*" to an unanswered one, as the audit asked; each case has a test. Measured on the key:
  41 records under more than one anchor; of the 231 rows that are not their anchor's cluster, 86 inside pack A
  groups and 13 (8 records, under 5 anchors) inside another anchor's cluster, the chair's figure; 3 records of
  the D-019 misses among pack B rows. One consequence: a merge group that a D-019 or D-013
  pair touches verifies only once that pair is answered *same* or *different*.

An *unsure* or unanswered item gives no line and stays unverified ("dropped, not guessed", D-020).

The verification log, `data/gold-links/v1/log.jsonl`, gets a line per ingest: the date, pack and pack hash; items,
verdicts complete (`answered`) and `unfinished`; minutes; decoys shown, answered and caught; the AI labels
compared and disagreed with (complete verdicts only); unsure answers; first and last dates; for pack B the
anchors with an unsure row, the rows marked and unsure, and the disagreement by stratum; for the enrichment
pack the items the guide names, apart (section 4); the states settled; and **D-022's trigger counts**,
recomputed at every ingest from every pack's settled items (**after the pre-tag audit**, its M2: they were
written per pack, counted groups the cross-check had left unverified, and went stale when a later pack
unsettled an item). They are the organisation pairs verified (D-018: pairs of distinct name records inside a
merge group verified as one organisation; at most 574, as the one group of two registry records has no
stand-in item), the census pairs verified as the same (the
trigger counts 40), and the operations those pairs form (D-018 reports both; the chair's M4). The last log
line's counts are the ones the day-30 "scenario in force" commit reads; the earlier lines are the per-pack
record.

Until the gold step exists, a test requires that no module but `packs.py` and the command line names the folder
(the chair's M8); the gold step changes that test on purpose.

## 6. `kglab packs`

- `--write` builds the four pack files and `key.json` from the frozen inputs; refused once a verdict has been
  ingested.
- `--check` builds in memory and compares bytes; in CI on every system.
- `--ingest FILE [--allow-drop]`: section 5.

Inputs: `data/feasibility/v1/anchors.json` and `whitelist.json`; `data/er/records.jsonl`, `clusters.jsonl`,
`pairs.jsonl`, `gold-v2/` and `gold-v2-addendum/`; `data/enrich/links.jsonl`, `concepts.jsonl`, `targets.jsonl`;
`data/census/candidates.jsonl`, `labels.jsonl`, `summary.json` and the normalised tables through
`census.describe` and `census.draw`. The random 40 are the first 40 of the 142 decisions outside the whitelist
by `20261216|enrichment|random-40|<concept>`. Nothing in `data/er`, `data/enrich` or the build changes.

The pack files pass the corpus-overlap check like every committed file: the census pack shows only the open
fields of `census.describe`, as the committed census sheets do.

## 7. Tests

- `tests/test_packs.py`: the committed packs are what the build writes; the counts; every key item in its pack
  and every hash; the stand-in items (114 groups, 121 decisions, 88 pairs, 30 anchors); no field outside the
  shown set, no record id, no rater field; decoys with the fields of real items and meeting their rules; every
  refusal of the ingest, and an unfinished verdict kept; the log's counts, and the trigger counts following
  `verified.jsonl` across packs; the three states and each case of the cross-check (a group the owner left open
  blocks an anchor that shows it whole until the anchor takes it whole); the guide-named items;
  the drop guard; the page's SHA-256 against Python's; the page opening every committed pack; its verdicts
  against the ingest's.
- `tools/labelling/tests/pack-browser.mjs`, in Chrome (plan step 6): each committed pack opened from the file
  system, answered in part by keyboard across every kind of item, exported, reloaded (its answers kept),
  answered further and exported again; both exports ingested in order into a scratch `gold-links`. On the way
  (after the pre-tag audit): on each anchor it presses the key the status line names and requires the item
  to move on and the exported rows to be the keys pressed; it exports a group left unfinished; it requires a
  double key press to answer nothing unseen, and a second tab to stop rather than overwrite. After the
  re-audit: N on a fully marked anchor changes no row, a row changed after K is named, a double click answers
  nothing unseen, and a stale tab neither exports nor imports until the pack is opened again. Each of these
  checks was shown to fail on a page with the fault put back. CI runs it in the explorer job; locally the test
  runs it when the explorer's Playwright is installed.
- Logic mutation: 40 mutants of `packs.py`, all killed. One (a union-find root written without `find`) makes
  the code loop forever; the runner gives each mutant five times what its own test files took in the
  baseline (at least two minutes) and counts a hang as killed.

## 8. Delivery (plan step 7)

Commit, CI green, tag `packs-v1`, push; then the dated delivery note
([PACKS_DELIVERY.md](PACKS_DELIVERY.md)), written after the tag: the delivery date, the day-21 reminder and the
day-30 expiry, the sitting order, "pack A first if only half", the disclosure above, and the owner's other
items. The ingest refuses a pack file that differs from its key, so a verdict can only be for the tagged packs.
