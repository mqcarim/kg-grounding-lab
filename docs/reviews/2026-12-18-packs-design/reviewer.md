# Reviewer paper: the verification packs (D-022 plan step 6), design of docs/PACKS.md

Numbers I checked against the data: 115 merge groups (sizes 2 to 8: 51, 22, 18, 12, 6, 4, 2); 575 record pairs inside them, 276 if
identical name strings count once; six groups hold registry records (names listed below); the whitelist holds 81 concepts (62
sectors, 19 themes), the other 142 hold 93 links and 49 non-links, 56 non-links in all 223; pack B has 30 anchors and 302
rows (so 272 non-reference rows, as the draft says), with row counts per anchor of 1 (five anchors), 2 (four), then 5 to 28;
the census has 34 accepted, 24 review and 30 near misses (summary.json); the largest candidate gap in the census is 1,096
days. Not checked: the "65 of the 102 left" (it depends on the random 40, which is not drawn yet; before the draw the
number is 93 of 142).

## Blockers

1. **Five of the 30 anchors have nothing to judge.** Their only row is the reference row (rows = 1); four more have one
   row. Section 5 says an anchor is verified when no row is *unsure*, and section 2 says it is done "when every row has
   one". For the five this is true with no verdict at all, so an unverified item passes into `verified.jsonl`. It also
   passes when some rows have no verdict. Rule needed: verified only if every non-reference row has a definite verdict, and
   for a zero-row anchor either an explicit "this name stands alone" confirm item or drop it and log the cut (it is a cut
   against the 30, which the plan step must report).
2. **"wrong" in the enrichment pack becomes gold it cannot support.** Section 5 says *wrong* means "the AI's link is
   refused; no link is supplied" and lists it as verified. The owner saying a code is wrong does not show that the
   concept has no link, and for a shown non-link, *wrong* means a link exists that nobody named. A verified non-link must
   come only from *correct* on a "no DAC code proposed" item. *Wrong* must leave the item unverified (dropped from gold),
   or the page must ask for the right code. Also the page shows "close or broad match": add a verdict (or a second tick)
   for "code right, strength wrong", because closeMatch and broadMatch answer different queries.

## Major

3. **Row ids may be cluster ids.** In `data/er` a cluster id is a member's record id (`clusters.jsonl`: cluster equals one
   record_id; for all 115 groups the cluster id is a member). A pack B file that carries record ids names the cluster of
   every row that is a representative, and the test "no cluster id anywhere" cannot see it because the ids look like
   record ids. Give pack B rows opaque ids (as items have) and keep the record id in the key only. The reference row is
   told to the owner, so it can carry its own marker; no other row may.
4. **Decoy codes are not all wrong by rule.** "First digit differs" allows family 4 (multisector, including environment
   410 and rural development 430) and 5 (programme assistance) as the wrong code for a theme such as environment, rural
   or trade, and 7 (humanitarian, 720, 740 disaster) for a disaster-risk theme. A careful owner can call these right.
   Draw wrong codes only from families that cannot touch the concept (for example 6xx debt, 9xx admin and refugees in
   donor countries, and 1xx versus 2xx/3xx for a clearly productive sector), vetted by an explicit exclusion table in the
   build, and in the log list every decoy the owner called *correct* by name, not as a bare rate. Show decoys with the
   same match strength mix and code level (3-digit and 5-digit) as the real links, or the format gives them away.
5. **No way to resume from an export.** Resume depends on browser storage keyed to one file path and one profile. A new
   browser, a moved file, cleared data or private mode loses hours. Add "load an earlier export" into the page, an export
   reminder every 25 items and at each sitting end (`label.html` counts items since export; reuse it), and a visible
   "last exported" time. If the pack file is ever rebuilt its hash changes and stored verdicts orphan: say so on the
   page and never rebuild after delivery (the draft refuses `--write` only after a verdict file exists).
6. **Time is understated.** Census: 98 pairs in 45 minutes is 28 seconds a pair for two multi-operation project records
   with descriptions. Enrichment: 131 items in 30 minutes is 14 seconds. Pack A: 154 items in 45 to 60 minutes is
   about 20 seconds, with 115 groups of up to 8 names. I expect about 4 to 5 hours in all, not 3 to 4. Tell the owner the
   range, and make each sitting stoppable at any item with a clean partial export (the ingest already takes partials).
7. **Organisation pairs for D-018 are counted loosely.** "Pairs of distinct name records" is 575 on records and 276 on
   name strings (64 groups repeat a name). Fix one reading in the build (records, as D-018 words it). The draft counts no
   pair from a *not one* group, which is the safe reading; say so. On name strings only about 36 percent of the pairs need
   to pass to reach 100, so the choice can matter if many groups fail.
8. **Decoy variety is small.** Ten decoys are drawn from 14 bank pairs of six organisations, and every decoy is a group
   of two registry banks, while only six real groups hold registry names. Everything in pack A that is two banks is a
   decoy; after two or three the owner stops reading them. The catch rate then measures that the page loaded, not
   attention on plausible groups. Say so in the report; D-020 names this decoy, so it stays, but do not call the rate
   an attention measure for real groups. Real group 'World Bank' also joins IBRD with IDA, a legitimate "not one" call
   that the key's expected "one organisation" will count as disagreement; fine, but note it in the delivery note.
9. **Census decoy by start date only.** A unit has one date (`dated_by` differs by publisher), and long programmes can
   run 10 years. A decoy is wrong by rule only if no shown operation date of either side lies within ten years of any
   of the other. Use that (all dates shown), not the single date.

## Minor

10. Census sides: candidate pairs are stored publisher-ordered (the left is always the earlier publisher). Draw sides by
    the seed there too, as for pairs in pack A.
11. Sitting boundaries in the enrichment pack: the file must carry a sitting per item, which reveals whitelist versus
    random 40. That is harmless; the 7/3 decoy split makes the two sittings 88 and 43 items.
12. Keyboard: pack B needs one key per row (up/down to move, y, n, u) with no "rest are not" default; offer "mark the
    rest *is not*" only after a confirm, and store the rows as individual verdicts. Groups: number keys toggle names.
13. Active seconds capped at 300 a visit will undercount a long deliberation; fine, say "at least".
14. Items kinds are visible (group versus pair): a pair in pack A always means the resolver did not merge it. Inherent;
    the draft already says pack A cannot hide it.
15. Pack A misses and split pairs give no gold item; the draft should say they feed rates only (it does so implicitly).

## The [choice]s

- AfDB with African Development Fund excluded: **agree** (one could call it one group; 14 pairs remain).
- Enrichment decoy (i), a theme shown nowhere else: **agree**; a sector shown twice teaches the owner the trick. Keep
  it, after point 4.
- Seven decoys in the whitelist sitting, three in the random 40: **agree**, in proportion (6.7 and 3.3).
- No decoys in pack B: **agree**, D-020 names none; report "no decoys". Do not add one: it would be a
  judgment call.
- Pack A decoys placed after the 14 D-019 pairs: **agree**; those 14 are the highest-value minutes.
- At most two names a side: **agree**, but sample only registry-record names, not resolver-joined records such as
  "Green Climate Fund" from a country row, which show a country and titles and make the decoy side look real.

## Done when

The design omits: a pack B total of 302 reported with "cut: none" in the delivery note; a test that the delivery note
dates are present (day 21, day 30); a test that a pack file's items hold no field the key holds (ids, decoy flag, AI
label); and the ingest test must feed a *partial* pack B anchor and confirm it stays unverified (point 1).
