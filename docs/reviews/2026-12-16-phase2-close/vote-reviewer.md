D1 (d) owner-verified closed link set for what gold touches plus a stratified bound; D2 (a) graph:er with method, probability and a verified flag; D3 run the census now, honour the trigger or amend it only as a signed, marked post-hoc deviation; D4 (c) both plus a clustered interval; D5 per-currency sums, count ADB projects, exclude multi-country from country aggregates, one group-level rule; D6 (a) w3id; D7 (a) Zenodo plus release, private backup yes, commit chunk lists; D8 (b) remove; D9 only the reproducibility items now; D10 keep the pin through Phase 4; D11 checkable gate, fresh-model re-audit AND owner; D12 Croissant/RAI datasheet, closed-book contamination, single-annotator owner labels.

Reviewer lens: the circularity of gold is the main rejection risk. Evidence for the whole vote: audit-phase2-data.md findings 2-5, EVAL_DESIGN.md:60-61 ("hand-verified ... never over the pipeline's own output"), README.md:369-370 (false), `grep -ri croissant|datasheet` over md/json/toml/cff/yml returns 0 hits.

## D1. (d)
- Gold links come only from a closed, owner-verified set. Questions are templated so that they touch only anchor organisations (full mention sets, 953 names searched) and only enrichment concepts in the sectors used. The owner verifies all of that set. Estimate: all 115 groups (1 to 2 h) plus anchor mention sets, and the enrichment decisions in scope (about 100 of 223; 0.75 h). About 2.5 to 3 h in total. An hour buys the one independent check the project lacks.
- On top of that, the owner labels a random 60 ER groups and 60 enrichment decisions from outside the set (about 1 h, can be merged into the same sitting). This gives a measured bound on pipeline noise. It is a result in its own right, not part of gold.
- Reject (b) alone: AI-consensus gold plus an AI-built graph is the circularity a D&B reviewer rejects first. Reject (c) alone: it narrows (b)-(d) and hides the problem. Report owner-vs-AI disagreement as a number. Only 3 owner-labelled ER pairs exist today (audit data #2).
- If hours are tight, the 115-group check is the priority. Enrichment may drop to the sectors used only (all 19 fallback links included).

## D2. (a)
- Apply resolver v2 in `graph:er`, each link carrying method, probability and a `verified` flag. The arms see it, because the system under test should use the best available KG. Gold uses the separate verified set (D1). CQ02 returns 0 rows today because nothing is applied.
- Pre-register one ablation (KG without `graph:er`), so ER noise is a measured effect. Name the resolver version and hash in the freeze.
- (c) leaves the multi-hop competency question dead. (b) alone gives a graph that is not the one the project describes.

## D3. Run it now
- Method: exact references and IDs first; then candidate pairs by country, title and dates; confirmation by two AI raters plus the owner on every disputed pair and a sample of the agreed ones (about 0.5 to 1 h).
- Write the count and the trigger decision into DECISIONS before any question is written. A rule that was pre-registered and never evaluated is itself a rejection reason.
- If it fires, do not silently drop it. Either widen (if the re-fetch is polite, public and under 2 GB), or amend. Any amendment is signed by the owner, marked post hoc, and carries a stated sensitivity (what changes for the claims) in the paper. Silent non-evaluation is the worst of the three outcomes. Evidence: DECISIONS.md:78-84, DATA_SOURCES.md:179-183, CQ08 returns 0 rows.

## D4. (c), plus an entity-clustered interval
- Label 1,500 to 2,000 more pairs and about 300 from `unscored-cannot-link` with model-independent sub-strata (country, Jaccard band), marked as a post-hoc addendum to D-013. State the narrowed claim ("recall among scored and similar-name pairs", 0.855) with the floor printed, whatever the new interval says.
- Report the clustered interval (about 40 effective entities; 8 of 15 misses are one organisation). The current "73%, 63 to 84%" is not a valid 95% interval (30 labels stand for 67,534 pairs; audit data #3). Also drop or hide the repeat-flag kappa of 1.0, which is void.
- Do the same precision disclosure: resolver, guide and labellers are not independent (audit data #5).

## D5.
- (i) Per-currency sums only, no conversion. Conversion adds a rate source and date that a reviewer can dispute, and it creates a hidden free parameter. Questions that need a single number are limited to USD-denominated records.
- (ii) Add the ADB project number to the graph and count projects (557 activities vs 388 projects, audit data #6). Questions name the unit.
- (iii) Exclude multi-country records from country-level aggregate gold, and say so in the question text ("single-country records"). Counting fully double-counts (Kenya 30 vs 19 example). Splitting needs an invented weight. Use multi-country records only in set-membership questions.
- (iv) One rule: questions resolve to the group-level institution (World Bank = IBRD + IDA; AfDB = AfDB + African Development Fund), with the window kept as a `partOf` child for the questions that need it. Record it in D-009's successor.

## D6. (a) Move to w3id.org now
- After the freeze, a namespace change invalidates every gold answer and build hash, and an IRI under a personal github.io name will not survive a rename. The cost is one pull request. The sooner the better; do it before Phase 3 and rebuild once.
- Keep the github.io pages as the redirect target only.

## D7. (a), plus the rest
- Zenodo deposit of the open raw files with `raw.jsonl`, plus a GitHub release (tag `v0.4.0`) and a DOI in CITATION.cff. Without it, raw to tables cannot be checked by anyone but the owner (eng audit #1). Software Heritage can be added free, but it is not a substitute.
- A private encrypted off-site backup of the local-use documents: yes, as a private personal copy, not redistribution; record it in DATA_SOURCES §2a. This is the owner's own reading of the terms and should be stated as such (audit data #11).
- Commit the chunk lists (ids, offsets, hashes, no text), after the leak check passes on them. Without them, no third party can resolve chunk-id citations in the cached answers. 20 to 30 MB is acceptable.
- Install the leak-check hook before any gold is written (eng audit #2).

## D8. (b) Remove `verify/` from the tracked tree
- The hash cannot be recomputed and one row is false (`cli-exits`). Evidence nobody can re-run costs trust, and (a) is effort for a tool outside the project. Keep a copy as a release asset if wanted; git history retains it. (a) is acceptable only if the checker is a real CI gate, not a README.

## D9. Split the work
- Now (they affect reproducibility claims): pin the embedding model by revision and file hash, fix the sdist, and move `labels/` and `.100x/` into `.gitignore`. Also commit the prompts and snapshot ids.
- After the tag: splitting er.py and typing the pipeline state. A refactor of the resolver after gold exists is risk without a reviewer benefit. The hash gates (eng audit #6, once added to CI) make a later refactor safe.

## D10. Keep the pin through Phase 4
- A frozen environment is the stronger reproducibility story for a pre-registered run. Plan the 3.12 to 3.13 move as a dated post-Phase-4 release that has to produce the same build hash. If the owner wants it earlier, widen only if CI shows the identical `kg_nquads_sha256` on both versions and both OSes.

## D11. The gate: all of these, checked by a fresh-model re-audit and the owner
- Declared by both: the fresh audit (different model, no access to these audits' conclusions, instructed to try to break claims) and the owner's sign-off on the DECISIONS entries. Neither alone: the first has the same family blind spots (audit data #5 admits this), the second cannot re-run everything.
- Checkable criteria:
  1. D-002 census run and decision recorded; CQ08 non-empty or the zero explained.
  2. The owner-verified link set exists, with disagreement rates against the AI labels reported; README.md:370, EVAL_DESIGN §2 and §9 say what is AI-labelled and what is not.
  3. Recall claim narrowed or re-estimated, clustered interval printed, floor printed.
  4. Conventions (D5) recorded as decisions; EVAL_DESIGN stale text (PC2, corpus size, budget) updated and logged.
  5. `kglab er`, `er --evaluate`, `enrich --evaluate` gated in CI on both OSes with `git diff --exit-code`.
  6. Fetcher refuses non-200 and drifted hashes, with tests; CLI errors exit cleanly.
  7. Hooks installed; the overlap check reads staged blobs; 0 overlaps.
  8. Release `v0.4.0` tagged, Zenodo DOI in CITATION.cff, w3id namespace live, version test covers CITATION.cff.
  9. Feasibility census per category (family and instance counts with disjoint anchors).
  10. `kglab all --offline` from a fresh clone gives the recorded hash; tests pass.

## D12. What the audits missed
1. **No datasheet or Croissant metadata.** The D&B track expects Croissant with Responsible-AI fields and a datasheet (provenance, collection, labelling, limits, licences). The repository has none (`grep -ri croissant|datasheet` over md, json, toml, cff and yml returns 0 hits). Add them before the freeze, and generate them from the build report so they cannot drift.
2. **Pre-training contamination of the closed-book arm.** World Bank project data and documents are public and probably in the models' training data. EVAL_DESIGN has a seeded `embargoed` flag (line 160) and leakage probes (line 9), but the grounding arms' headline claims need the contamination probe result stated up front, with the per-category effect, or reviewers will read closed-book scores as unfair or meaningless. Add a pre-registered criterion for what counts as contaminated.
3. **One owner is the only human annotator, with no inter-annotator agreement.** Owner-verified gold (D1), the 30-item judge validation and the (f) unanswerability checks all rest on one person, and the models differ on their own family. Say so as a limitation, have a second rater (even an AI of another family) label the owner's 60-item bound sample so agreement can be reported, and keep the owner's labels blind to the AI answer for that sample.
