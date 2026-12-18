# The verification packs (D-020; D-022 plan steps 6 and 7)

*As built, 2026-12-18, after `feasibility-v1` and before any verdict exists. It implements D-020 as amended by
D-022, D-024 and D-027. The draft went to a council (chair: Fable 5.2; reviewer: Sonnet 5.5); their papers are
unedited in [reviews/2026-12-18-packs-design/](reviews/2026-12-18-packs-design/), and every ruling is applied
below. Where a rule narrows D-020's text it is marked **narrowed**; nothing departs from it. The record is
D-028.*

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

## 3. Decoys

D-020: built to be wrong by a rule that needs no judgment, drawn with the seed, shown as ordinary proposals.
Each decoy has the fields of a real item of its kind (tested).

- **Pack A, 10.** Two registry organisations that are certainly distinct, as one group. The candidates are
  pairs of the 6 registry organisations, less AfDB with the African Development Fund (a bank and its own fund):
  14 pairs, the first 10 by `20261216|decoy|pack-a|<a>|<b>`. Each side shows at most two of the names the lab
  holds for it, each of two words or more (no bare acronym). Decoys sit after the 14 D-019 pairs. Every decoy
  joins two development banks, so the catch rate measures attention to an easy pattern: a floor, not a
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

## 5. Ingest and `gold-links`

`kglab packs --ingest FILE` reads one export and refuses the whole file, writing nothing, on any bad line: a
pack or pack hash that is not the committed one, an item the pack does not hold, an item twice, an unknown
verdict, a group *not one* with no name or every name ticked, names ticked on another verdict, rows that are not
the anchor's, an anchor with neither rows nor *seen* as its case needs, a date that is not a calendar date,
seconds that are not a whole number. An export that lacks a verdict an earlier one held is refused unless
`--allow-drop` (the chair's M6), and every log line counts what was added, changed and dropped.

It writes `data/gold-links/v1/<pack>.jsonl` (the verdicts) and, from every pack's verdicts together,
`verified.jsonl`: one line per stand-in item the owner judged, in one of three states (the chair's B2):

- **verified**: gold may read it, with what the owner says is true: a merge group called *one organisation*;
  an anchor with every row *is it* or *is not* (its mention set, and whether it is the resolver's); an
  enrichment decision called *correct*; a census pair called *same* or *different*;
- **refuted**: the proposal is wrong and nothing replaces it, so an instance that crosses it is dropped: a group
  called *not one*, a decision called *wrong*;
- **unverified**, with the reason, when the owner's own verdicts conflict (the chair's B3). The records the
  owner's *same* statements join (groups, pairs and anchors' *is it* rows, by union-find) must be exactly an
  organisation's records, and the owner must call none of them different. A confirmed miss that joins a
  merge group to a record outside it leaves the group's mention set incomplete, so the group stays
  unverified. (The same records appear in several places, measured on the key: 41 records under more than
  one anchor; of the 231 rows that are not their anchor's cluster, 86 inside pack A groups and 5 inside
  another anchor's cluster; 3 records of the D-019 misses among pack B rows. The chair counted 13 for the
  second figure, by another reading; the cross-check covers every case either way.)

An *unsure* or unanswered item gives no line and stays unverified ("dropped, not guessed", D-020).

The verification log, `data/gold-links/v1/log.jsonl`, gets a line per ingest: the date, pack and pack hash; items
and answers; minutes; decoys shown, answered and caught; the AI labels compared and disagreed with; unsure
answers; first and last dates; for pack A the organisation pairs verified (D-018: pairs of distinct name records
inside a group the owner calls one organisation; 575 if all 115 are); for pack B the disagreement by stratum;
for the census the project pairs confirmed as the same (D-022's trigger counts 40); and the states settled.
Together the log lines are the per-pack record the day-30 "scenario in force" commit reads.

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
  refusal of the ingest; the log's counts; the three states and the cross-check; the drop guard; the page's
  SHA-256 against Python's; the page opening every committed pack; its verdicts against the ingest's.
- `tools/labelling/tests/pack-browser.mjs`, in Chrome (plan step 6): each committed pack opened from the file
  system, answered in part by keyboard across every kind of item, exported, reloaded (its answers kept),
  answered further and exported again; both exports ingested in order into a scratch `gold-links`. CI runs it
  in the explorer job; locally the test runs it when the explorer's Playwright is installed.
- Logic mutation: 27 mutants of `packs.py`.

## 8. Delivery (plan step 7)

Commit, CI green, tag `packs-v1`, push; then the dated delivery note
([PACKS_DELIVERY.md](PACKS_DELIVERY.md)), written after the tag: the delivery date, the day-21 reminder and the
day-30 expiry, the sitting order, "pack A first if only half", the disclosure above, and the owner's other
items. The ingest refuses a pack file that differs from its key, so a verdict can only be for the tagged packs.
