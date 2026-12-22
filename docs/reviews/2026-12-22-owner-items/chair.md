# Chair's ruling: the owner's remaining items (2026-12-22, Fable 5.2)

Chair, members and labellers are all Claude-family: this agreement is not independent evidence.

## 1. Ruling

**(A), in force today. (B) rejected 3 to 0. (C)'s AI-rated arm rejected. (D) rejected.** Expiry: **2026-12-22**.

- Under either reading of the 12-22 message the owner will not sit. The other reading (AI stands in) is (B),
  which changes D-016 item 1 and D-020 and breaks EVAL_DESIGN section 2 ("never over the pipeline's own
  output"). So both readings leave the packs unsat, and only the date is open. "finish up now" answers it:
  `prereg-v1` waits on the in-force commit (D-022 step 7).
- S0 is the least flattering scenario (TABLE.md), and no arm has run: no outcome can have steered the date.
- I adopt the reviewer's point: this is the **council's reading under the D-022 delegation, not the owner's
  words**. The record never says "the owner declined".
- **Reversal window** (new, marked post hoc to D-022): a written word from the owner before the `prereg-v1` tag
  restores the 2027-01-18 expiry by a new marked entry. After the tag, D-022 applies as written (`gold-links`
  v2, descriptive only). The reviewer's dissent (ask first, hold the commit) is recorded.
- (C): D-029 stands ("no figure of the lab uses it"). No AI-rated gold, scenario or trigger count.

## 2. The (f) audit and the D-029 files

- **Optional; blocks nothing.** Standing: none. Label: "AI read, post hoc, Claude-family; not the owner's
  audit". (f) stays "absent by rule and by committed patterns; not audited by the owner"; H-S2 stays not
  assessed (D-027 A2.4, EVAL_DESIGN section 9).
- **A limit all three papers missed: D-001 item 9.** Local-use text goes to a third-party API only once the
  provider's terms are recorded in DATA_SOURCES §2a. They are not (EVAL_DESIGN open item 7). A Claude reader may
  see only items whose shown texts are all open-tier; the rest are "not read (D-001 item 9)", or go to the
  pinned local model (D-003).
- **Storage.** Never `data/feasibility/v1/f-audit-verdicts.json`, never through `--f-audit`. That file has no
  rater field (`faudit.write_verdicts`), and the census scores whatever it holds as the owner's (`run.f_audit`).
  Verdicts go to `labels/f-audit-ai-read/` (gitignored); the prompt is committed first; only counts are public
  while the window is open.
- **It may not** remove an item, set `audit:stated`, head any table "failed its audit", or quote text. Its
  "stated" count is a caveat beside the (f) tables.
- **The D-029 answer files stay local** until the window closes.

## 3. Writes, in commit order

1. **Papers**, unedited: `docs/reviews/2026-12-22-owner-items/`.
2. **D-031** in DECISIONS.md, headed post hoc: both messages verbatim (12-20, 12-22) and the delegation; the
   reading, named as the council's; expiry 2026-12-22; the defaults ((f) not audited by the owner; trigger "not
   ratified by the owner", never widened; the D-016 item 11 signature unsigned); the reversal window; the
   dissent; "no rule, count, floor or criterion changes". Dated "amended by D-031" notes in D-022 and D-029,
   their text otherwise kept. Same commit:
   - **PACKS_DELIVERY.md**: a dated header, "Closed 2026-12-22 as declined, on the council's reading (D-031)";
     reminder withdrawn; original text kept.
   - **EVAL_DESIGN.md**: a changes-table row; open items 2 and 3 closed by D-031; section 9's default in force.
   - **README.md** (Phase 2 and 3 rows, "Not yet measured by a person"): "AI-rated, not independently
     verified; packs closed unsat 2026-12-22 (D-031)"; gold reads `none` and `registry-exact` items only.
   - **CHANGELOG** `[Unreleased]`: one entry.
3. **"Scenario in force"**: its own commit, after 2 is pushed. Only: what came back (0 owner exports; D-029 not
   counted); S0; D-022 trigger rows 3 and 4 fire; not widened; no cross-source stratum; the widened census
   offline, gating nothing; no `gold-links` verdicts; `feasibility --check` unchanged.
4. **Memory** (`packs-delivered.md`): closed 12-22 on the council's reading; reversible by the owner's written
   word until `prereg-v1`; reminder cancelled.

## 4. Must not

- Ingest any AI answer (`kglab packs --ingest`), write `gold-links`, or count AI answers toward the trigger.
- Write the owner's (f) verdict file, or drop an (f) item.
- Sign, ratify or widen for the owner.
- Use "verified", "audited" or "ratified" for any layer in any table (D-022).
- Touch the ladder, floors, trigger table, pool, packs or keys.
- Send local-use text to an API (D-001 item 9), quote World Bank text, or spend money.
- Tag `prereg-v1` before the owner can have read the line below.

## 5. The line to the owner

"I read 'do it all yourself, finish up now' as you not sitting the packs, and closed them today as declined
(D-031). AI answers were not used as your verification, because that would change the pre-registered gold
rule. If you meant otherwise, or want to sit them after all, say so before `prereg-v1` is tagged and I will
reverse it."
