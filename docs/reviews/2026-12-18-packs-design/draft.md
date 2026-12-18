# The verification packs (D-020, D-022 plan steps 6 and 7)

*Design draft, 2026-12-18, written after `feasibility-v1` and before any pack exists. It implements D-020 as
amended by D-022, D-024 and D-027; where it has to choose, the choice is marked **[choice]** and is put to
review before the build.*

## 1. What the owner gets

One offline page, `tools/labelling/pack.html`, and four pack files in `data/packs/v1/`. The page opens a pack
file, shows one item at a time, keeps every verdict in the browser as it is given, and exports the verdicts as
one JSONL file the owner returns. Nothing is sent anywhere (the page's Content-Security-Policy forbids every
request, as `label.html`'s does). The verdicts are read by `kglab packs --ingest`, which writes
`data/gold-links/`.

| Pack | File | Items | Sitting (F6 order) | Time |
|---|---|---|---|---|
| ER pack A | `pack-a.json` | 115 merge groups, 15 D-013 misses, 7 D-019 misses, 7 D-019 split pairs, 10 decoys: 154 | 1 (the 14 D-019 pairs first) | 45 to 60 min |
| Enrichment | `enrichment.json` | the whitelist (81 decisions), a random 40 of the other 142, 10 decoys: 131 | 2 (whitelist), 5 (random 40) | about 30 min |
| ER pack B | `pack-b.json` | 30 anchors, 302 rows (272 to judge; each anchor's reference row is given) | 3 | 45 to 60 min |
| Census | `census.json` | 34 accepted, 24 review, 30 near misses, 10 decoys: 98 pairs | 4 | about 45 min |

The page shows the sittings in this order across packs, from a fixed list in the delivery note; each pack
file names its sittings.

## 2. Items and verdicts

Every item has an opaque id, `<pack>-` and the first 10 hex digits of SHA-256 of
`20261216|pack|<pack>|<what it is>`, so an id says nothing about the item's kind, decoy or not.

- **Group** (pack A merge groups and decoys). The names of one proposed organisation, each with publisher,
  country, roles, mentions and project titles, in an order drawn by the seed (not the resolver's). The page
  says that these are a proposal. Verdicts: *one organisation*, *not one* (then the owner ticks the names that
  are not the same organisation as the rest; at least one), or *unsure*.
- **Pair** (pack A misses and split pairs). Two name records, sides drawn by the seed, as `label.html` shows
  them. Verdicts: *same*, *different*, *unsure*.
- **Anchor** (pack B). The anchor's reference record (the record the resolver names the organisation after; it
  is the anchor by definition and is not judged), then every other candidate row in an order drawn by the seed,
  with no cluster id and no score. Each row gets *is the anchor*, *is not*, or *unsure*; the anchor is done when
  every row has one.
- **Link** (enrichment). A World Bank sector or theme as the labellers saw it (name, kind, broader concept,
  projects using it, examples) and the proposed DAC link as a reader of the graph meets it (code, name,
  category, codes under it, close or broad match), or *no DAC code proposed* for a non-link. Verdicts:
  *correct*, *wrong*, *unsure*. How the link was reached (agreed, category, group) is never shown.
- **Project pair** (census). The two units as the census raters saw them (`census.describe`, the sheet's
  record view: source, project, operations with title, dates, status and commitments, countries, sectors,
  organisations, description). Verdicts: *same project*, *different*, *unsure*.

Every verdict takes an optional note. The page records the date (never a time of day) and the active seconds
spent on the item (the page counts while it is visible and the item is shown, at most 300 seconds a visit),
which make the log's "time taken".

## 3. Decoys (D-020: built to be wrong by a rule that needs no judgment)

Drawn in the build, by SHA-256 of `20261216|decoy|<pack>|<candidate>`, smallest first, then placed at
positions drawn the same way. The pack file does not say which items are decoys; the key does.

- **Pack A, 10.** Two registry organisations that are certainly distinct, presented as a group. The candidates
  are pairs of the 6 registry organisations (World Bank, ADB, AfDB, EBRD, GCF, African Development Fund)
  **[choice]** excluding AfDB with the African Development Fund, which one could call one group: 14 pairs,
  10 drawn. Each side shows the names the lab holds for it (its registry records and the publisher records
  the resolver joined to it), at most two a side, drawn by the seed, so a decoy looks like the six real groups
  that hold a registry organisation.
- **Enrichment, 10.** A World Bank sector linked to a DAC code of another sector family. A fact the rule
  meets: the whitelist holds all 62 sector decisions (D-022 F2: "all 62 sector decisions once a
  cross-taxonomy template survives"), so every sector already appears in the pack as a real item. **[choice]**
  Two ways: (i) a theme in neither the whitelist nor the random 40 whose decision is a link (65 of the 102 left),
  shown with a wrong code, so no concept appears twice, but it is a theme, not the "sector" D-020 says; or
  (ii) a sector shown a second time with a wrong code, as D-020 says, so the owner meets that sector twice. The
  draft takes (i). Either way the code shown is drawn from the 3-digit DAC categories whose first digit differs
  from that of the decided link (DAC's families: 1 social, 2 economic infrastructure, 3 production,
  4 multisector, 5 to 9 the rest). **[choice]** 7 sit among the whitelist and 3 among the random 40, in
  proportion.
- **Census, 10.** Two records of one country that share a title word and are dated more than ten years apart,
  presented as a match. Candidates: pairs of units of different publishers, sharing a study country and at
  least one title word (`census.title_words`), whose start dates are more than 3,652 days apart, and which are
  not candidate pairs of the census.
- **Pack B, none.** D-020 names decoys for pack A, the enrichment pack and the census only. **[choice]** The
  catch rate for pack B is reported as "no decoys (D-020)".

**[choice]** Decoys in pack A sit among the items after the 14 D-019 pairs.

## 4. The key and the answer to "what did the AI say"

`data/packs/v1/key.json` maps every item id to what it stands for and is not read by the page:

- the stand-in item it verifies (`er:<org>`, `anchor:<org>`, `enrich:<concept>`, `census:<pair>`;
  `standins.Item`), or `decoy` with the rule's expected verdict;
- the AI label the disagreement rate compares with: a merge group's *one organisation* (the resolver's
  proposal); a miss's *same* (the AI key); a split pair's two rounds (no single AI label; excluded from the rate,
  reported apart); a pack B row's cluster membership; an enrichment decision as decided; a census pair's
  *same* (accepted), *different* (near miss) or none (review).

The pack files and the key are public from `packs-v1` on. The decoys can be derived from the seed; the measure is
of attention and rests on the owner not looking (resolution, risks). The delivery note asks the owner not to
open `key.json` or the pack files outside the page.

## 5. Ingest and `gold-links`

`kglab packs --ingest FILE` reads one export:

- refuses a file whose `pack` or `pack_sha256` is not that of a committed pack file, an item id the pack does not
  hold, an unknown verdict, a group *not one* with no name ticked or a ticked name the group does not show, an
  anchor row the anchor does not show, a line with no date;
- writes `data/gold-links/v1/<pack>.jsonl` (the verdicts, sorted by item id) and appends a line to
  `data/gold-links/v1/log.jsonl`: date of ingest, pack, pack SHA-256, items in the pack, items with a verdict,
  minutes taken (the sum of the active seconds), the decoy catch rate (decoys given the rule's verdict, of decoys
  with a verdict), the disagreement with the AI labels (of items with an AI label and a definite verdict), and
  the organisation pairs verified in pack A (D-018: pairs of distinct name records inside one group the owner
  calls one organisation);
- writes `data/gold-links/v1/verified.jsonl`: one line per stand-in item the owner settled, with what the owner
  says is true: an `er` item verified only on *one organisation*; an `anchor` item with the rows ticked *is the
  anchor* (verified only when no row is *unsure*); an `enrich` decision *correct* (the link or non-link stands)
  or *wrong* (the AI's link is refused; no link is supplied); a `census` pair *same* or *different*. Skipped
  and *unsure* items stay unverified (D-020: "a gold item that would need it is dropped, not guessed").

A later export of the same pack replaces the earlier one in full (the page always exports everything it holds)
and adds a log line. Gold answers read only `data/gold-links/`; the test D-020 asks for (no arm's dataset holds
it) comes with the gold step, which waits for verdicts.

## 6. `kglab packs`

- `--write`: builds the four pack files, `key.json` and `README.md` (the delivery note's frame) from the frozen
  inputs, each input's SHA-256 recorded in `key.json`. Refused once a verdict file exists in `data/gold-links/`.
- `--check`: builds in memory and compares bytes; in CI on both systems.
- `--ingest FILE`: section 5.

Inputs: `data/feasibility/v1/anchors.json` (pack B) and `whitelist.json`; `data/er/records.jsonl`,
`clusters.jsonl`, `pairs.jsonl`, `gold-v2/` and `gold-v2-addendum/` (pack A, pack B rows); `data/enrich/links.jsonl`,
`concepts.jsonl`, `targets.jsonl`; `data/census/labels.jsonl`, `summary.json` and the normalised tables through
`census.describe` (census). Nothing in `data/er`, `data/enrich` or the build changes.

## 7. Tests (plan step 6's "done when")

- Python: each pack's counts (pack B rows at or under 600, enrichment at or under 160), ids unique and opaque,
  no cluster id, score, match weight, basis, round or confidence anywhere in a pack file, decoys meet their
  rule, the build is deterministic and `--check` passes, ingest refuses each bad line and writes the log.
- Node, on a fixture of each kind: open, give verdicts, save, reload (resume), export part of the pack, then
  ingest that export into a scratch `gold-links` with Python.
- The page cannot reach the network (as `test_labelling_tool.py`).
