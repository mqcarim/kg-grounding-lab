# The packs design (docs/PACKS.md): the chair's paper

*2026-12-18. Chair: Fable 5.2, a Claude-family model, as were the design's authors; agreement here is not
independent evidence. Nothing in the repo was changed but this file.*

## 1. Numbers checked (read-only Python on the committed files)

- 115 clusters with several records (380 names, 575 within-group pairs). **Only 114 are stand-in merge
  groups**: the African Development Fund cluster is two registry records and resolves no mention.
- D-013 misses 15; D-019 7 misses and 7 split pairs; no overlap. Pack A is 154 items.
- Pack B: 30 anchors (17 with several records), 302 rows, 272 to judge, no cut. **Five anchors have one row,
  the reference only.** 41 records appear under more than one anchor; 13 rows are members of another anchor's
  cluster; 86 of the 231 non-member rows sit in a pack A group. All 17 several-record anchors are pack A groups.
- Two D-019 misses touch an anchor and are also a pack B row. One split pair (`p-519d50905fb1`) touches an
  anchor and is not one of its rows.
- Whitelist 81: 62 sectors, 19 themes, 7 non-links, all 19 fallback links. The other 142 are all themes.
  Whitelist links: 39 three-digit, 35 five-digit. All 55 linked sectors have both AI rounds in the decided
  link's family, and only families 1 to 3; theme links also reach families 4 and 7.
- Census: 34, 24 and 30 (all rejected): 98 with decoys. No candidate is more than 1,096 days apart.
- Not checked: "65 of the 102 left" (the draw of the 40 is not specified); the census decoy candidate count.

## 2. Rulings on each choice

1. **Pack A decoys exclude AfDB with the African Development Fund: yes.** A bank and its own fund are not
   "certainly distinct". 14 pairs, 10 drawn.
2. **Enrichment decoys: option (ii), sectors, not (i).** D-020 says "a sector"; sectors have clean families
   and themes do not (their links reach multisector codes), so a theme decoy is not wrong "by a rule that needs
   no judgment". Narrowed, inside D-020's rule: the decoy code comes from families 1 to 3, from another family
   than the decided link, at the same level (three or five digits) and shown with the same relation; and its
   category is not the category of any decided link of a sector in the same World Bank major sector (first
   letter). The twin is never within 10 positions.
3. **All 10 enrichment decoys sit in the whitelist sitting, none in the random 40.** The random 40 are all
   themes; a sector there marks itself. The random 40's catch rate is reported as "no decoys".
4. **Pack B has no decoys: agreed.** D-020 names none and the row count is frozen. Report "no decoys (D-020)".
5. **Pack A decoys sit after the 14 D-019 pairs: agreed.** Those 14 decide the recall figure and stay as
   D-022 orders them.

## 3. Defects

**Blockers**

- **B1. An anchor can be verified with rows missing.** "Verified only when no row is unsure" passes a partial
  anchor, and passes the five one-row anchors with no act by the owner at all. Rule: an anchor is verified only
  if every row it shows has a definite verdict; a one-row anchor is shown and needs an explicit "seen, no other
  candidate" verdict.
- **B2. An enrichment "wrong" is not a truth gold can read.** It says the proposal is wrong, not what is right
  (another code, or none). Written to `verified.jsonl` it could be read as a verified non-link. Rule: three
  states. *Verified* (correct), *refuted* (wrong: every instance that crosses it is dropped), *unverified*. The
  same for a group called "not one". Census verdicts are truths both ways and stand.
- **B3. No check across items.** The same records are judged in several places. Ingest must compute, and leave
  unverified with the reason logged (never guess a winner):
  - a record ticked as two anchors;
  - a row ticked that sits in another anchor's cluster or in a pack A group whose other names are not ticked;
  - a several-record anchor whose pack A group is "not one", or whose own members are ticked "is not";
  - an anchor or group touched by a pack A pair the owner calls *same* or *unsure* when the other record is not
    ticked or shown (`p-519d50905fb1`; the two D-019 misses that are also rows).
  Verification is recomputed over all exports at every ingest.

**Major**

- **M1. No guide on the page.** The AI raters used guide version 2 (ER), the D-014 guide and the census guide.
  Four of the 7 D-019 misses are renamed ministries; without the rule the owner judges by another standard.
  Each pack shows its guide, tested (as `label.html` is) to show no name the pack judges.
- **M2. The 17 several-record anchors are unblinded by sitting order.** Pack A shows their clusters two
  sittings before pack B hides them. D-020 fixes both the 115 and the order, so this is disclosed, not fixed:
  the note and the report say so, and pack B's disagreement rate is given per stratum.
- **M3. 115 shown, 114 items.** The key must allow a group with no stand-in item. It still counts one D-018 pair.
- **M4. The log lacks the census count.** The trigger needs "project pairs confirmed as the same" (40) as it
  needs the organisation pairs. Add it, with the operations they form.
- **M5. Census decoys can overlap in time.** Start dates ten years apart do not exclude a long project and a
  late co-financing. Narrowed: both units dated; the later unit's first shown date is more than ten years after
  every shown date of the earlier one; one shared country. Use calendar years: 3,653 days can be exactly ten.
- **M6. A later export "replaces in full".** A browser that lost its storage would erase verdicts. Rule: a
  later export may add or change; a dropped verdict is refused without an explicit flag; changes are counted in
  the log.
- **M7. No leak test for the pack files.** They hold project descriptions of up to 600 characters. They must
  pass the census sheets' leak check, value by value, and hold no document text.
- **M8. The gold-isolation test is put off.** D-020 asks for it and the resolution lists it as work that
  proceeds now. It lands before the first ingest.
- **M9. Times.** Pack A, 154 items and 380 names: 60 to 75 minutes. Enrichment: about 30 for the whitelist
  sitting (91 items) and 15 for the random 40. Census, 98 long record views: 60 to 90, not 45. Pack B stands.
  The note gives about 4.5 hours in all, beside D-020's figures, marked as an estimate and not a change of
  D-020.

**Minor**

- Catch rate: *unsure* on a decoy is a miss; the denominator is decoys shown; skipped decoys are listed apart.
- A decoy side always shows a full name, never abbreviations alone ("ADF" is ambiguous).
- A decoy item has the same fields as a real item of its kind, tested.
- The page words the first 14 pairs without saying which the AI raters split on.
- The draw of the random 40 needs its hash key written down.
- Record ids are never shown (a cluster's id is its reference record's id).
- Node is required in CI; "opens offline" is tested on the four committed packs, not only on fixtures.

## 4. What steps 6 and 7 need that the design leaves out

- **The dated delivery note.** It cannot be a deterministic build output. A separate file, written on the day
  of the tag: delivery date, day 21, day 30, the sitting order, "if only half is possible, pack A first", the
  request not to open the key, the M2 disclosure, and the owner's other items with the same expiry.
- **Step 7's order:** commit, CI green, tag `packs-v1`, push, then the note. Ingest refuses a pack file that
  differs from the tagged one.
- **"No cut"** (302 of 600) and the enrichment count (131 of 160), stated in the pack README.
- **The restated figures.** D-020 as amended wants the addendum's recall restated from the 14 verdicts, so the
  ingest keeps those pair verdicts, and D-013's 15, in a form the report reads.
- **The scenario record.** The log gives, per pack, what came back, so the day-30 commit is mechanical.

## 5. Ruling

Build after B1 to B3 and M1 to M9 are written into PACKS.md. No ruling here departs from D-020's text; M2 and
M9 are disclosures. The narrowed decoy rules (choice 2, M5) stay inside D-020's rules and are marked as
narrowings in PACKS.md.
