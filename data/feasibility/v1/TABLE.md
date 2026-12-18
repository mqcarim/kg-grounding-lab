# The feasibility census table

Written by `kglab feasibility --write` with `table.json`; `--check` fails on any difference.
Counts and ids only: no answer is written (D-022). The rules are in
[FEASIBILITY.md](../../../docs/FEASIBILITY.md).

## Each category under each scenario

| Category | Scenario | Ladder (F5) | Test families counted (drawn) | Family status | Test | Dev | Anchors (test, dev) | Flags |
|---|---|---|---|---|---|---|---|---|
| (a) | S0 | feasible | 13 (13) | reached with margin | 40 of 40 | 10 | 46, 10 |  |
| (a) | S1 | feasible | 13 (13) | reached with margin | 40 of 40 | 10 | 46, 10 |  |
| (a) | S2 | feasible | 13 (13) | reached with margin | 40 of 40 | 10 | 46, 10 |  |
| (a) | S3 | feasible | 13 (13) | reached with margin | 40 of 40 | 10 | 46, 10 |  |
| (a) | S4 | feasible | 13 (13) | reached with margin | 40 of 40 | 10 | 46, 10 |  |
| (b) | S0 | filled | 10 (10) | reached, no margin | 60 of 60 | 14 | 61, 13 |  |
| (b) | S1 | filled | 10 (10) | reached, no margin | 60 of 60 | 14 | 61, 13 |  |
| (b) | S2 | filled | 10 (10) | reached, no margin | 60 of 60 | 14 | 61, 13 |  |
| (b) | S3 | feasible | 11 (11) | reached, no margin | 60 of 60 | 14 | 64, 15 |  |
| (b) | S4 | feasible | 11 (11) | reached, no margin | 60 of 60 | 14 | 64, 15 |  |
| (c) | S0 | filled | 16 (16) | reached with margin | 40 of 40 | 12 | 29, 15 |  |
| (c) | S1 | filled | 16 (16) | reached with margin | 40 of 40 | 12 | 29, 15 |  |
| (c) | S2 | filled | 16 (16) | reached with margin | 40 of 40 | 12 | 29, 15 |  |
| (c) | S3 | feasible | 16 (16) | reached with margin | 40 of 40 | 12 | 29, 12 |  |
| (c) | S4 | feasible | 16 (16) | reached with margin | 40 of 40 | 12 | 29, 12 |  |
| (d) | S0 | filled | 9 (9) | reached, no margin | 60 of 60 | 14 | 61, 12 |  |
| (d) | S1 | filled | 9 (9) | reached, no margin | 60 of 60 | 14 | 61, 12 |  |
| (d) | S2 | feasible | 14 (14) | reached with margin | 60 of 60 | 14 | 58, 12 |  |
| (d) | S3 | filled | 9 (9) | reached, no margin | 60 of 60 | 14 | 61, 12 |  |
| (d) | S4 | feasible | 14 (14) | reached with margin | 60 of 60 | 14 | 58, 12 |  |
| (e) | S0 | anchors eligible, gold pending | 20 (20) | reached with margin | 40 of 40 | 10 | 37, 10 | source-dominated (by construction) |
| (e) | S1 | anchors eligible, gold pending | 20 (20) | reached with margin | 40 of 40 | 10 | 37, 10 | source-dominated (by construction) |
| (e) | S2 | anchors eligible, gold pending | 20 (20) | reached with margin | 40 of 40 | 10 | 37, 10 | source-dominated (by construction) |
| (e) | S3 | anchors eligible, gold pending | 20 (20) | reached with margin | 40 of 40 | 10 | 37, 10 | source-dominated (by construction) |
| (e) | S4 | anchors eligible, gold pending | 20 (20) | reached with margin | 40 of 40 | 10 | 37, 10 | source-dominated (by construction) |
| (f) | S0 | not assessed, dev short | 3 (3) | short | 24 of 40 | 6 | 24, 4 | source-dominated; 3 test families counted, under 8; 24 test instances, under two thirds of 40 |
| (f) | S1 | not assessed, dev short | 3 (3) | short | 24 of 40 | 6 | 24, 4 | source-dominated; 3 test families counted, under 8; 24 test instances, under two thirds of 40 |
| (f) | S2 | not assessed, dev short | 3 (3) | short | 24 of 40 | 6 | 24, 4 | source-dominated; 3 test families counted, under 8; 24 test instances, under two thirds of 40 |
| (f) | S3 | not assessed, dev short | 3 (3) | short | 24 of 40 | 6 | 24, 4 | source-dominated; 3 test families counted, under 8; 24 test instances, under two thirds of 40 |
| (f) | S4 | not assessed, dev short | 3 (3) | short | 24 of 40 | 6 | 24, 4 | source-dominated; 3 test families counted, under 8; 24 test instances, under two thirds of 40 |

## Test instances by source and by country, under S4

| Category | By source | By country |
|---|---|---|
| (a) | adb 7, afdb 7, ebrd 1, gcf 5, worldbank 20 | BGD 13, ETH 12, KEN 12, KGZ 2, LKA 1 |
| (b) | adb 25, afdb 6, gcf 2, mixed 6, worldbank 33 | BGD 11, ETH 8, KEN 8, KGZ 11, LKA 11, NPL 6, TJK 3, UZB 2 |
| (c) | adb 6, none 30, worldbank 4 | BGD 15, ETH 14, KEN 6, KGZ 3, LKA 2 |
| (d) | none 55, worldbank 5 | BGD 5, ETH 5, KEN 5, KGZ 5, LKA 3, none 37 |
| (e) | worldbank 40 | BGD 20, ETH 20 |
| (f) | adb 15, afdb 8, gcf 1 | BGD 3, ETH 3, KEN 3, KGZ 3, LKA 3, NPL 3, TJK 3, TZA 3 |

## What each pack unlocks

| Pack | Items | Owner minutes | Alone: families, instances | Last: families, instances | Alone: instances per minute |
|---|---|---|---|---|---|
| A | 114 | 45 to 60 | 2, 5 | 2, 5 | 0.08 to 0.11 |
| B | 30 | 45 to 60 | 5, 31 | 5, 31 | 0.52 to 0.69 |
| enrichment | 81 | 45 to 60 | 6, 48 | 6, 48 | 0.8 to 1.07 |
| census | 88 | 30 to 45 | 0, 0 | 0, 0 | 0.0 to 0.0 |

## Further reports (D-022 F2 and F5)

- (d) test families under S0: d1 DAC side 3, d1 World Bank side 6, d2 0; C3 assessed.
- (d) test families under S1: d1 DAC side 3, d1 World Bank side 6, d2 0; C3 assessed.
- (d) test families under S2: d1 DAC side 3, d1 World Bank side 6, d2 5; C3 assessed.
- (d) test families under S3: d1 DAC side 3, d1 World Bank side 6, d2 0; C3 assessed.
- (d) test families under S4: d1 DAC side 3, d1 World Bank side 6, d2 5; C3 assessed.
- (d1) through the ladder alone: S0 filled; S1 filled; S2 filled; S3 filled; S4 filled.
- (b) without `er-verified` families: S0 not assessed (56 test, 7 families); S1 not assessed (56 test, 7 families); S2 not assessed (56 test, 7 families); S3 not assessed (56 test, 7 families); S4 not assessed (56 test, 7 families).
- Dev families sharing a test signature: 0.
- Test instances whose answer touches a dev entity, under S4: a 3, b 10, c 0, d 0, e 0, f 0.
- F2's concept split against D-014's own (65 dev, 158 test): dev: d014-dev 12, d014-test 38; test: d014-dev 53, d014-test 120.
- Pack B: 17 of 30 drawn anchors hold several records, against 58 of 147 in the frame; 302 rows; the cut takes 0 anchors (0 rows) and costs b 0, c 0; (b) test instances under S4 by stratum: one 4, several 5.
- Instances answered with an unmerged organisation's printed name, under S4: a 3, b 0, c 0, d 0, e 0, f 0.
- Slot instances lost to unmerged organisations: b 939, c 328.
- Pack A verifies that a registry cluster's merge is right, not that no mention of it was missed.
- The census pack's items are every pair it shows: the AI-accepted pairs, the review pairs and the near misses (D-026, R2). It verifies the pairs shown, not that no match was missed.
- (f) test instances by absence kind, under S4: absent-from-corpus 16, false-premise 8.
- (f) family f-date-absent-from-corpus (absent-from-corpus): bindings pending the document check 968, hit 101, clear 850; twin a-actual-start-date, a-approval-date, a-planned-start-date with 482 instances; twin family dev, so no test items: a-project-date; publishers adb, afdb, the twin's adb, ebrd, worldbank.
- (f) family f-date-false-premise (false-premise): bindings pending the document check 142, hit 117, clear 343; twin a-actual-end-date with 86 instances; twin family dev, so no test items: a-project-date; publishers adb, afdb, gcf, the twin's adb, ebrd, worldbank.
- (f) family f-iati-esf-risk (absent-from-corpus): bindings pending the document check 0, hit 93, clear 796; twin a-safeguard-category with 345 instances; publishers adb, afdb, the twin's worldbank.
- (f) family f-wb-dac (absent-from-corpus): bindings pending the document check 484, hit 0, clear 31; twin a-dac-code with 170 instances; twin family dev, so no test items: a-dac-code; publishers worldbank, the twin's adb, afdb, ebrd.
- (f) family f-wb-disbursement (absent-from-corpus): bindings pending the document check 484, hit 1, clear 30; twin a-disbursed-amount with 521 instances; publishers worldbank, the twin's adb, afdb, ebrd, gcf.
- The owner's audit of (f) (D-027, A2.4): 30 items drawn; absent by rule and by committed patterns; not audited by the owner; placed (f) instances outside the pack, not audited, 0; stale items 0.
- Bindings failing `study-country`, apart from the wrong side (D-027, B1): (a) 0, wrong side 9602; (b) 324, wrong side 5512; (c) 781, wrong side 3272; (d) 500, wrong side 1725; (e) 0, wrong side 1645; (f) 0, wrong side 522.
- (e) family e-icr-achievement: 167 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-bank-performance: 172 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-completion-lessons: 171 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-compliance: 36 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-implementation-factors: 36 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-me-quality: 169 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-achievement: 169 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-bank-performance: 37 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-completion-lessons: 169 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-compliance: 37 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-me-quality: 169 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-review-sustainability-risk: 165 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-icr-sustainability-risk: 171 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pad-appraisal-risks: 226 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pad-context-problem: 229 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pad-design-lessons: 218 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pad-implementation-arrangements: 220 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pad-safeguards-design: 54 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pid-context-problem: 226 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pid-implementation-arrangements: 217 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-pid-safeguards-design: 37 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-program-document-appraisal-risks: 41 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-program-document-context-problem: 36 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-project-paper-change-description: 199 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) family e-project-paper-change-rationale: 167 anchors eligible; as first dealt 2 drawn, reserve 6; replaced 0.
- (e) replacements by kind: none; by stratum: none.
- (f) instances tagged `none` whose gold query names a link predicate (R4): none.
- Full-graph instances per competency question a template carries (the full graph gives the gold answer): CQ01 8, CQ02 0, CQ03 8, CQ04 0, CQ07 8, CQ08 0, CQ09 0, CQ10 0, CQ11 0, CQ13 6, CQ14 8, CQ15 0, CQ16 8, CQ17 8; the full graph gives a different answer: CQ01 0, CQ02 0, CQ03 0, CQ04 0, CQ07 0, CQ08 0, CQ09 0, CQ10 0, CQ11 0, CQ13 0, CQ14 0, CQ15 0, CQ16 0, CQ17 0. CQ05, CQ06, CQ12 are fixture tests only (D-027, A3).
- Instances discarded before the deal, their anchor not drawn or cut (R8): (b) organisation slot not drawn 939, other not drawn 919; (c) organisation slot not drawn 328.
- Instances that need an anchor for an organisation filling no slot (R1): (b) 941, 22 surviving R8; such an instance survives only when its organisation was also drawn as a slot anchor.
- Bindings given by two templates of one family (R9): (a) 525, 469 with differing answers or tags; (b) 2197, 2196 with differing answers or tags; (f) 26, 0 with differing answers or tags.
- Instances beyond a family's cap of 8, never offered (R3): a 12687, b 8446, c 3004, d 2119, e 3338, f 1472, x 41.
- Instances dropped at the whitelist cap, available in no scenario (R10): none.
- Anchors disjoint between dev and test: in every category.
- Cross-source questions (x), outside every ladder (G-F4): 3 test and 2 dev families; 24 test and 9 dev instances; under S4 33 available, on 26 anchors and 23 census pairs; by lane ETH 3, KAZ 2, KGZ 1, PAK 4, RWA 3, TJK 2, TZA 6, UZB 12; Uzbekistan holds 12 of 33.

## R8's sensitivity (D-026)

Each category's status had the instances R8 discards been dealt and left unavailable.

| Category | S0 | S1 | S2 | S3 | S4 |
|---|---|---|---|---|---|
| (a) | feasible | feasible | feasible | feasible | feasible |
| (b) | filled | filled | filled | filled | filled |
| (c) | filled | filled | filled | filled | filled |
| (d) | filled | filled | feasible | filled | feasible |
| (e) | anchors eligible, gold pending | anchors eligible, gold pending | anchors eligible, gold pending | anchors eligible, gold pending | anchors eligible, gold pending |
| (f) | not assessed, dev short | not assessed, dev short | not assessed, dev short | not assessed, dev short | not assessed, dev short |
