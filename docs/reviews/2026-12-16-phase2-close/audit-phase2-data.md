NOT YET (fixable before Phase 3)

# Phase 2 audit: data and method

Scope: read-only audit of the repository at HEAD 9ff623c (working tree clean). Nothing was edited, committed or fetched. No World Bank document text is quoted below; documents are cited by id and path only.

Summary: the engineering record is strong and almost every number reproduces exactly. Phase 2 is not excellent yet for four reasons. (1) A gate the lab pre-registered for itself (D-002) was never evaluated, and cross-source project matching was never done. (2) Entity resolution is measured but not delivered: the graph still holds 6 organisations, and no hand-verified link exists although the Phase 3 design requires gold over hand-verified links. (3) The headline recall interval is not a valid 95% interval. (4) No human has validated either the ER gold or the enrichment links, while the README still promises human labels. All four are fixable in days, mostly with owner hours.

## Findings, most severe first

### 1. BLOCKER. The pre-registered widening trigger (D-002) was never evaluated; cross-source project matching does not exist

- Claim: docs/DECISIONS.md:78-84 and DATA_SOURCES.md:179-183 fix a trigger "after the Phase 2 census, and before any question is written": widen the scope if there are fewer than 40 confirmed cross-source project matches or fewer than 100 true-match organisation pairs. D-007 (DECISIONS.md:153) promises "Project ER is reported descriptively, with exact counts."
- Evidence: data/build/kg.nq has no `kgl:ProjectMatch`, `kgl:matchedProject` or `kgl:correspondsTo` quad (predicate census of all 159,159 quads). `uv run kglab query --file tests/cq/cq08-cross-source.rq` returns 0 rows. `grep -i "widen\|cross-source\|census"` over README, CHANGELOG and docs finds the rule and no result. The README status row lists everything in Phase 2 as "done" and does not mention project matching. The organisation half of the trigger is met (125 "same" labels in the holdout, 120 in development); the project half is unknown.
- Why it blocks: the lab's own rule puts this before any question is written. Without project links, "project" has no cross-source identity, so counts and sums across sources double-count co-financed operations (GCF records naming ADB, AfDB, World Bank or EBRD as implementer; AfDB records co-financed by the World Bank).
- Fix: run the project census (exact identifiers and references first, then candidate pairs by country, title and dates), have the owner confirm the matches, record the count and the trigger decision as a new DECISIONS entry, and write the accepted matches to the graph so CQ08 answers on the full store.

### 2. BLOCKER. ER is measured but not delivered, and no hand-verified link exists for the Phase 3 gold

- Claim: README status: "entity resolution done". docs/EVAL_DESIGN.md:60-61: gold for (a)-(d) is "deterministic SPARQL over hand-verified entity-resolution links, never over the pipeline's own output". D-012 (DECISIONS.md:487) keeps that rule. README.md:369-370: "Human labels (the entity-resolution gold set and the judge-validation sample) will be the author's own, never model-generated."
- Evidence:
  - README.md:370 is false since D-012: both ER gold sets are labelled by two AI models. EVAL_DESIGN.md:241 still budgets "about 250 entity-resolution pairs" of owner labelling.
  - The graph holds 6 `kgl:Organisation` nodes (the registry). Of 4,036 mentions, 1,956 resolve, all by the exact crosswalks. In the store: World Bank borrowers 277 mentions, 0 resolved; World Bank co-financiers 217, 0 resolved; World Bank implementers 283, 0; AfDB borrowers 87, co-financiers 74, implementers 159, all 0; ADB implementers 829, 7 resolved; EBRD implementers 134, 0. CQ02 (the multi-hop competency question) returns 0 rows on the full graph.
  - The 115 proposed merge groups (data/er/clusters.jsonl) are applied nowhere, and no decision says whether or how they will be.
  - Human evidence on the ER gold is 3 pairs, on one of which the owner differed from both models (DECISIONS.md:485-486).
  - A sample of 413 pairs cannot give the complete mention set of an organisation, which a deterministic gold query for an organisation-anchored question needs.
- Fix, before any Phase 3 question template is fixed:
  1. A new decision stating which links enter the graph (resolver version, graph name, probability and method on each link) and that the gold uses a separate, owner-verified set.
  2. The owner verifies all 115 groups (70 hold more than one distinct name, about 250 names; one to two hours) and the 15 known misses, and for each organisation that will anchor a question, searches the 953 names for its complete mention set.
  3. Correct README.md:370 and EVAL_DESIGN.md §2 and §9 to say what is AI-labelled and what is hand-verified.

### 3. MAJOR. The headline recall interval ("73%, 95% interval 63% to 84%") is not a valid 95% interval, and the "recall target met" claim rests on 30 labels standing for 67,534 pairs

- Claim: README.md "it finds 73% of the true matches (95% interval 63% to 84%)"; D-013 "Both criteria are met".
- Evidence (my re-derivation from data/er/gold-v2/design.jsonl and labels.jsonl reproduces the file exactly: precision 1.000, recall 0.7284, TP 221.97, FN 82.79 weighted; unsure as same 0.577; my bootstrap 0.630 to 0.843):
  - Stratum `unscored-other`: 67,534 pairs in the population, 30 labelled, 0 same. A stratum with zero observed matches has zero bootstrap variance, so the interval ignores the largest source of uncertainty.
  - 65 true matches in that stratum (a rate of 0.097%) bring headline recall below the 0.60 target; 139 (0.21%) bring it to 0.50. Thirty labels exclude only rates above 9.5% (exact one-sided 95% bound), which is 6,418 pairs and recall 0.033. Pooling the 40 development labels of the same stratum (0 of 70) still gives recall of at least 0.071 only.
  - `unscored-cannot-link`: 1,113 pairs, 30 labels, 0 same and 1 unsure. Version 1's sample found 1 same in 40 there; that rate adds about 28 missed pairs and gives recall about 0.67.
  - The README gives a rule-of-three floor for precision (0.905) and none for recall. DECISIONS states the recall floor (0.031); the README does not.
  - Clustering: the 105 non-exact "same" pairs in the holdout fall in 40 organisations; 8 of the 15 misses are one organisation (Ethiopia's finance ministry). D-010 says the intervals are "somewhat too narrow"; the effective sample is about 40 entities.
- Fix: AI labels are cheap, so label 1,500 to 2,000 more pairs from `unscored-other` and about 300 from `unscored-cannot-link`, sub-stratified by rules that do not depend on the model (same country, Jaccard band). Until then, state the headline as "recall among scored and similar-name pairs" (0.855, which the data supports), print the floor beside it in the README, and say "target met on the point estimate; not established at 95%". Report an entity-clustered interval.

### 4. MAJOR. The enrichment links are in the graph and behind a published answer with no human validation, and the Phase 3 design has no rule for gold that crosses them

- Claim: README: "enrichment done: 167 ... linked ..., owner spot-check pending".
- Evidence (all counts reproduce from data/enrich: 223 concepts, 65/158 split, 179 exact agreements, kappa 0.855 and 0.768, 113 close and 54 broad links, 56 unlinked of which 31 agreed none and 25 split; baseline 55/123, 96/136, 89/119, 89/116 with the stated Wilson intervals):
  - On the test split, the only split the guide was not tuned on, the two models agree on the exact label for 78% of concepts. "Almost always where both are confident" (README) is 151 of 169, 89%.
  - 19 published links (17 category, 2 group) are a fallback that neither round gave.
  - data/enrich/evaluation.json: `"spot_check": {"drawn": 30, "status": "pending"}`. Thirty judgements cannot say much: 30 of 30 correct gives a Wilson lower bound of 0.886; 27 of 30 gives 0.74 to 0.97. The sample holds 26 agreed and 4 fallback links.
  - EVAL_DESIGN.md §2 guards gold against the pipeline's own ER links only. Any category (c) or (d) question that crosses World Bank and DAC classifications would be scored against `graph:enrich`, the pipeline's own output: the circularity D-007 forbids for ER.
  - Coverage by use, not by concept: linked concepts carry 5,016 of 7,516 classification uses (67%). In the energy scope sector, LZ (84 uses), LP (61) and LC (17) have no link: 162 of 434 energy-sector uses (37%). A cross-source "energy" question through DAC codes therefore misses those World Bank projects.
- Fix: the owner judges all 223 decisions (167 links and 56 non-links, about 1.5 hours), not 30; at the least, every link of the energy, water and transport sectors and all 19 fallback links. Add to EVAL_DESIGN that (c) and (d) gold uses only owner-verified links. Report usage-weighted coverage beside the concept count.

### 5. MAJOR. ER precision of 1.000 is weaker evidence than it reads: resolver, guide and labellers are not independent

- Evidence:
  - D-010 calls the lists rule "the labelling guide's rule 4, in code"; D-013 says the version 2 rules "follow" the guide (rules 1, 3, 5, 9). The labellers apply the same guide. Agreement between the two measures compliance with one convention, written and applied by one model family.
  - D-013: before the holdout was drawn, "all 31 groups that join different canonical names were read; none looked wrong". The developer had already inspected the predicted positives the holdout later scored.
  - The holdout is disjoint from development at pair level (0 shared pairs, checked) but not at record level: 340 of 413 holdout pairs contain a record that appears in a development pair, 166 contain two; 59 of the 125 holdout "same" pairs touch an organisation labelled "same" in development.
  - The score model contributes little: in stratum `wt..10` (above the threshold) 31 of 46 pairs are labelled different and are kept apart only by the cluster rules.
  - data/er/gold*/candidates.jsonl shows the `repeat` flag and the same `pair_id` to the labeller, so the intra-rater kappa of 1.0 is void (DECISIONS says it "says little"; the evaluation still reports it).
- For balance: I read all 70 multi-name clusters in data/er/clusters.jsonl and found no clear false merge. Two are debatable: "International Finance Corporation - Syndicated Loan-Private" joined to IFC (the holdout's one unsure merge), and a state "represented by" its finance ministry joined to the state. I believe precision is high; the claim "1.000 on a fresh holdout" overstates how independent the evidence is. I am a Claude model too, so this read is not a substitute for the owner's.
- Fix: the owner's verification under finding 2 is the missing independent check. In README and D-013, describe the holdout as "fresh pairs over the same 953 records" and drop intra-rater kappa or hide the repeat flag.

### 6. MAJOR. EVAL_DESIGN.md is stale against what Phase 2 built, and Phase 2 leaves data gaps that categories (b), (c) and (d) will hit

- PC2 (EVAL_DESIGN.md:130): "vector beats KG on (e). This is structural, because the KG holds no narrative text." False since D-015: the graph holds 2,305 `kgl:chunkText` literals (abstracts, development objectives, IATI descriptions).
- Documents: DATA_SOURCES.md:185-188 still says "target 200, range 150-300", stratified. D-015 built 1,512 documents and 214,752 chunks by a different rule and does not record the departure from the Phase 0 plan. Budget and runtime figures in EVAL_DESIGN §8 predate this.
- (c) aggregation: financing is in four currencies with no conversion (USD, XDR, EUR, KZT). The World Bank has one USD commitment per project and no disbursement; the IBRD/IDA/grant split is not stored (D-009 "not modelled yet"). 27 ADB activities have no financing.
- Project identity: 557 ADB activities stand for 388 ADB projects, and the ADB project number is not in the graph (4,947 `dct:identifier` quads = 1,404 projects + 3,543 documents). "How many ADB projects" has two defensible answers.
- Multi-country records: 30 of 40 GCF records name several countries, one names 42; each counts fully in every country. Example: the README's "Kenya has 30 [renewable-energy projects], where the IATI sources alone show 19" reproduces, but 18 of the 19 are GCF records (mostly multi-country programmes), 1 is AfDB, 11 are World Bank. docs/ONTOLOGY.md:302 lists this as undecided.
- (d) climate contrast: DATA_SOURCES §4 says World Bank themes against Rio markers is "exactly what category (d) questions need". The graph holds 65 policy-marker classifications, all GCF, all "Principal objective", on 40 records; ADB's markers (vocabulary 99) are skipped.
- Fix: before pre-registration, update EVAL_DESIGN (PC2, §9, corpus size, budget) and log the changes in its table; add a decision on currency, ADB grouping and multi-country counting conventions; add the ADB project number to the graph; run a feasibility census showing each category reaches its family and instance counts with disjoint anchors.

### 7. MAJOR (process). Pre-registration ordering is asserted, not evidenced, for D-014; labelling runs are not reproducible from the repository

- Evidence: commit 863beed adds the frozen baseline, guide versions 1 and 2, development labels and test labels at once, so "frozen before either test round existed" and "changed before the test labels" rest on file times only. For ER version 2 the order is in history (a54de53 at 19:12 adds the design; 4777564 at 19:46 adds labels), but with local commit times only and no tag. The labelling prompts and independence statements are in `labels/`, excluded through .git/info/exclude, so the public repository has no prompt, no transcript and no dated model snapshot (`claude-sonnet-5-5`, `claude-opus-5-5`).
- Fix: commit the prompts and the raters' run notes (they hold no restricted text); record snapshot ids; from Phase 3 on, tag and push every freeze before labels or runs exist.

### 8. MINOR. Numbers and statements in README.md and DECISIONS.md that do not reproduce or are stale

| Where | Says | Found |
|---|---|---|
| README.md:62, CHANGELOG.md:130 | "107 groups" of names to merge | 115 clusters of two or more records in data/er/clusters.jsonl; _site/er/index.html prints 115. 107 dates from before version 2 |
| README.md:166 | "159,159 quads in 523 named graphs" | 159,159 quads, 522 distinct graph names in data/build/kg.nq (513 source, 6 code-list, enrich, er, prov) |
| README.md CQ table, row 05 | "0: no chunks yet (they come with the pre-registration)" | 2,305 chunks are in the graph; CQ05 returns 0 because it names fixture project P000001 |
| README and D-015 | "1,512 ... (48 serve two)" | 39 documents serve more than one project: 31 serve two, 8 serve three or more; 48 is the number of extra index rows (1,560 - 1,512) |
| README ER section | "the estimates cover all 71,771 pairs" | holdout weights sum to 71,411 (the frame less the 360 development pairs), as D-013 says |
| README.md:369-370 | human labels "never model-generated" | see finding 2 |

### 9. MINOR. Registry treats lending windows inconsistently
IBRD and IDA are one organisation ("World Bank"; the 13 World Bank lender names all resolve to it), while the African Development Fund is separate from the AfDB (D-009). Questions that tell IDA from IBRD cannot be answered from resolved organisations. Fix: decide one convention and state it in D-009's successor.

### 10. NIT. The precision "rule of three" floor is a heuristic, not a confidence bound
It allows 3 errors even in strata labelled in full (`w0..t` 27 of 27, `wt..10` 46 of 46), which is conservative, and is ad hoc for a weighted estimate. Call it a heuristic floor. Note also that the floor (0.905) is below the 0.95 target, which D-013 states honestly.

### 11. NIT. Licence reading of "no derivative work"
DATA_SOURCES §1 quotes the World Bank site terms as allowing non-commercial use but no derivative work. Local chunking, committed text and chunk-list digests, and (planned) answers in the lab's own words with quotes of up to 25 words rest on the owner's reading of those terms, not on a verified permission. Carry as a stated risk.

## Checked, no finding

- Build: sha256 of data/build/kg.nq equals `kg_nquads_sha256` in build-report.json; 159,159 quads; 1,404 projects (515, 557, 158, 134, 40); SHACL report 0 violations, 0 warnings; store 194,206 quads per the report. D-009's role counts reproduce from the store (for example AfDB lender 145, co-financier 74, borrower 87; implementing 1,162 in all). I did not rebuild with `kglab all --offline` or run the test suite.
- ER figures: both evaluation.json files reproduce from design and labels (version 1: 355 of 360, kappa 0.970, recall 0.227 and 0.531; version 2: 404 of 413, kappa 0.950, 125/279/9, recall 0.728, 0.844, 0.855, unsure bounds 0.577 and 0.730, precision 0.986). Frame 71,771 and all diagram counts match data/er/summary.json.
- Competency questions on the full store: 0, 0, 2, 219, 0, 0, 535, 0, 0, 68, 0, 1, as the README table says.
- Documents: 1,560 index rows, 1,512 distinct, 484 projects, types as stated, 214,752 chunks, median 1,015 characters, 5th and 95th percentiles 349 and 1,390, 98.3% with a section, 94.2% with a page, 4 documents with no chunks, 212 MB; index and manifest SHA-256 agree for all 1,512; 200 sampled local files match their SHA-256 and size; every local chunk list has the indexed count.
- Data policy (DATA_SOURCES §2a): `uv run kglab overlap` reports 261 files against 1,512 documents, 0 overlaps. My own check (10-word shingles of 253 tracked text files against all 1,512 cached texts, open tables exempt) hit only document titles and URLs in the index, organisation names, World Bank sector names and one line of column letters in a test: no document text. In the store, the 1,512 local-use documents have 0 chunks and 0 text literals; all 2,305 text literals belong to open-tier documents. data/raw, data/interim and data/store are ignored by git. No e-mail address, telephone number or titled personal name in the normalised tables or ER records (pattern scan).

## The documented open items

| Item | Verdict |
|---|---|
| Owner's 30-link enrichment spot-check pending | Blocker as it stands, and too small; replace with full owner review (finding 4) |
| ER third-rater pack pending | Not a blocker by itself, and not enough: a third model does not give hand-verified links. The owner's verification (finding 2) is the blocker |
| IATI link-only documents deferred (5,706 links) | Acceptable to carry, if EVAL_DESIGN says category (e) and the document corpus are World Bank only and the census happens before the tag |
| Local Ollama models not installed | Acceptable to start Phase 3; blocks the `prereg-v1` tag, because the SPARQL floor rule (EVAL_DESIGN §5) and the D-003 feasibility benchmark must be measured on dev before it |

## What Phase 3 will need from Phase 2 that is missing

1. The cross-source project census, the D-002 trigger decision, and accepted project matches in the graph.
2. A decision on applying organisation merges, the merged organisations in the graph, and an owner-verified link set (complete per anchor organisation) for the gold.
3. Owner-verified enrichment links, and a gold rule for questions that cross them.
4. A defensible recall figure (more labels in the two never-scored strata) or a narrower stated claim.
5. Conventions, recorded as decisions: currency handling in sums, ADB activity against project (with the ADB project number in the graph), multi-country counting, IBRD/IDA against World Bank.
6. EVAL_DESIGN brought in line with the built corpus: PC2, §9 labelling burden, 1,512 documents and 214,752 chunks, budget and runtime.
7. A feasibility census per category: enough template families and instances with disjoint anchors, given 65 policy markers (GCF only), 291 co-financier participations and World Bank-only project documents.
8. Committed chunk lists (ids, offsets, hashes; no text) or a stated plan, so chunk-id citations in cached answers can be resolved by a third party.
9. Committed labelling prompts and model snapshot ids, and tagged, pushed freezes from here on.
