# Council resolution: closing Phase 2 and opening Phase 3 of kg-grounding-lab

Date: 2026-12-16. Repository state read: HEAD `9ff623c`, read-only, offline.

**Disclosure.** The chair is a Claude-family model (Fable 5.2), as are the members who stated their family, both auditors and both label raters. Agreement among us is not independent evidence. The owner's verification and the re-audit are the independent checks, and the re-audit is only partly independent unless another family runs it.

**Members.** M = methodology, L = longevity, K = KG engineering, R = reviewer.

**Chair's own checks** (counts only; no restricted text read out):
- D-002 has two wordings. docs/DECISIONS.md:81-84 says widening "is proposed" and the owner decides. DATA_SOURCES.md:179-183 says the scope is widened "only if" the trigger fires and the owner decides first. Neither forces a re-fetch. The dossier's "D-002 says widen" overstates.
- `data/build/kg.nq` holds 522 distinct graph names. The README and the engineering audit say 523; the data audit is right.
- All 557 ADB activities carry `parent_project`; 388 distinct values.
- The normalised IATI table has no other-identifier or related-activity field. The raw IATI XML holds 3,194 `other-identifier` and 0 `related-activity` elements.
- The raw IATI XML holds 5,860 `contact-info`, 2,792 `person-name` and 4,407 `email` elements (L counted 4,718 e-mails with a looser pattern).
- Local chunk lists have the keys `doc, end, id, page, section, start, text_sha256`. Without `section`, with a 128-bit hash: 214,752 rows, 37.6 MB raw, 9.6 MB gzipped (K estimated 7 MB; the dossier 20 to 30 MB).
- Enrichment: 223 decisions; basis agreed 179, split 25, category 17, group 2. Sector codes in the energy, transport and water families: 26. Themes naming climate: 4. With the 19 fallback links the union is 48, below L's 60 to 90 and R's 100.
- No Croissant, datasheet, `.zenodo.json`, `codemeta.json` or ORCID in the repository. `ollama` is not on the PATH.
- The working tree is not clean now: 16 modified files and 1 untracked (fetcher, CLI and document fixes in progress). The audits ran on a clean tree.

---

## 1. Resolution per decision

### D1. Gold links: hybrid (unanimous, 4 of 4 for option d)
**Decision.** Gold for (a) to (d) runs only over a closed, owner-verified link set held outside every arm's dataset. Every gold item carries a dependency tag: `none`, `registry-exact`, `er-verified`, `enrich-verified`.
- Tally: all four chose (d). ER scope: all 115 groups, the 15 known misses and the full mention set of each anchor (all four). Enrichment scope split: K all 223; M whitelist plus a random 40; L links gold can cross; R sectors in scope plus a random 60.
- **Ruling on enrichment: the frozen whitelist in full plus a random 40 of the rest (3 of 4).** Reason: the hand-verified rule needs every crossed link verified, not every link. The pack lists the whitelist first so the owner can continue to all 223 if they wish (about 35 minutes more).
- Executable form:
  1. Anchors (at most 30 organisations) and the enrichment whitelist are frozen in a pushed commit before any pack is built. Non-links are included (energy codes LZ, LP and LC have none).
  2. ER pack A: the 115 groups, the 15 misses and 10 seeded decoys. ER pack B: per anchor, a candidate list with pipeline cluster ids hidden (K).
  3. Verdicts are stored as versioned files (rater, date, guide version, licence) and built into a separate `gold-links` dataset with its own hash.
  4. A test fails if any arm's dataset contains `gold-links`, or if a gold query reads `graph:er` or `graph:enrich`.
  5. Reported: the owner's decoy catch rate and owner-against-AI disagreement. EVAL_DESIGN says "owner-verified AI proposals", not "hand-labelled" (M).
- Correction: R's extra "random 60 ER groups outside the set" has no population, because all 115 groups are verified. The outside population is unmerged pairs, which D4 covers.

### D2. ER merges in the graph: option (a) (unanimous)
**Decision.** Resolver v2, frozen as it is, is applied in `graph:er`: one `resolvedTo` per clustered mention with method, resolver version and probability. The arms see it; the gold does not.
- Conditions adopted: organisation IRIs do not depend on full cluster membership (K); the 15 known misses are not patched (M); the vector arm's fact sheets render the same resolved names from the same links (M).
- **Ruling: no `verified` flag inside `graph:er`** (R proposed it; M and K keep verified links out of the arms). Reason: a flag puts gold into the system under test.
- **Ruling: both sensitivity runs are pre-registered in Phase 3 as descriptive re-executions** of the cached queries: oracle ER (M) and no ER (R). They need no new model calls.

### D3. D-002 census and trigger: run as written; threshold unchanged (4 of 4)
**Decision.** A new decision (D-016) is committed and pushed before the census runs. The count of 40 is not amended.
- D-016 fixes:
  1. The match definition: the same co-financed operation, not a follow-on phase.
  2. The algorithm: exact references (after `other-identifier` is normalised), then explicit co-financing evidence, then exhaustive candidate pairs blocked by country, approval window of 3 years either side, and title overlap.
  3. Confirmation: two blind AI raters on every candidate. The owner confirms every accepted pair, every disagreement and 30 near-miss "different" pairs.
  4. Every pair is written as a `ProjectMatch` (accepted, rejected or review), so CQ08 answers.
- **Ruling on the if-fired rule** (M: commit "do not widen" now; K and L: price widening offline, then the owner decides; R: widen or sign an amendment). The procedure and a default are fixed in D-016 before the count is known. If the trigger fires, the same frozen census runs offline on the widened scope from the existing cache. The default is not to widen unless that count reaches 40. The owner decides in writing either way. Reason: this uses the discretion D-002 already gives, without a choice made after seeing the count.
- If not widened: cross-source project questions are capped at the confirmed matches, and the write-up says the trigger fired.
- The two wordings of the trigger are reconciled in D-016, marked as a clarification.
- K's rough count (about 30 explicit references before deduplication) suggests it will fire. Not re-verified by the chair.

### D4. Recall claim: option (c), with a clustered interval (unanimous)
**Decision.** Narrow the headline now, and add an AI-labelled post-hoc addendum to D-013 whose design is pushed before any label.
- Headline: "recall among scored and similar-name pairs 0.855". Beside it: frame-wide 0.728, the floor 0.031, and "target met on the point estimate; not established at 95%".
- **Ruling on size: M's correction is adopted; the chair re-did the arithmetic.** With 0 matches in n labels of 67,534 pairs the 95% upper bound is about 3/n. 2,000 clean labels still allow about 101 missed pairs and recall of about 0.55. The bound drops under the 65 pairs that break 0.60 only at about 3,100.
- Executable form:
  1. `unscored-other`: at least 3,200 pairs, sub-stratified by model-free rules (same country, Jaccard band).
  2. `unscored-cannot-link`: all 1,113 pairs, a census, since AI labels cost nothing.
  3. The design states in advance the bound it can reach.
  4. Intervals: exact or Beta bounds per stratum combined by simulation, plus a bootstrap over gold entities. Both are marked post hoc.
  5. The `repeat` flag is hidden and intra-rater kappa is dropped.
  6. Labels go to a new folder (`data/er/gold-v2-addendum/`) with prompts, seed and model snapshot ids. `gold-v2` is never edited.
  7. D-013's verdict stays as written. If the addendum estimate falls below 0.60, the README says so in the same sentence.

### D5. Conventions
- **(i) Currency: sum within one currency, never convert (unanimous).** Each sum question names its currency and its measure. Cross-source comparisons use counts. This matches ONTOLOGY R7.
- **(ii) ADB: add the project number and count projects (unanimous).** Each activity is `dct:isPartOf` an ADB project node with `dct:identifier`. "Projects" is used within one source; cross-source wording is "records reported by".
- **(iii) Multi-country (3 to 1).** M, L, K: counts by membership, sums over single-country records only. R: exclude from all country aggregates. **Ruling: the majority position.** Reason: membership is what `locatedIn` means, and the wording removes the ambiguity. The question text says "projects that include Kenya" or "single-country records". No regional total is built from country counts. This affects 31 records.
- **(iv) Lending windows (compatible positions).** Windows are modelled as legal entities with `org:subOrganizationOf` where the source names them (K, L). Gold anchors at group level, and no confirmatory answer depends on telling windows apart (M, R). "World Bank" means IBRD plus IDA; "AfDB Group" means AfDB plus the African Development Fund. IFC is not part of "World Bank" under this rule. This is a successor to D-009.
- For all four: the convention is in the question text or in a glossary given identically to every arm (M). Each has a competency query that passes.

### D6. Namespace: move to w3id.org now (unanimous)
**Decision.** All IRIs move to `https://w3id.org/kg-grounding-lab/` in one breaking release, 0.5.0, before any other rebuild.
- The scheme is published in docs/ONTOLOGY.md: `ont#`, `ont/<version>`, resource paths, and content negotiation (Turtle to `kgl.ttl`, HTML to the docs). GitHub Pages is the redirect target only.
- **Ruling on timing** (M, K: pull request open; L, R: redirect live). Phase 2 closes with the pull request open. `prereg-v1` waits for the merge and a resolving redirect. Reason: the owner does not control the merge date.
- Before the switch the maintainer checks the name is free and makes the namespace one constant, so a refusal costs one line.

### D7. Archiving: Zenodo, a GitHub release and Software Heritage (4 of 4; R treats Software Heritage as optional)
**Decision.** Two Zenodo records (software through the GitHub integration; a dataset record for the open raw inputs with `data/manifests/raw.jsonl`), the same files on the release, and a Software Heritage save at each release tag. `kglab fetch --from-archive` verifies every SHA-256.
- **Ruling on content: L's finding is adopted.** The IATI XML is deposited with `contact-info` removed, with a second manifest mapping original to redacted SHA-256. CI proves the normalised tables are byte-identical from the redacted files. Left out: the EU country table, the World Bank document metadata, all local-use documents.
- **Private backup: yes (unanimous).** An encrypted archive of `data/raw` and `data/interim/chunks` on storage the owner already has, key kept apart, one restore tested, recorded in DATA_SOURCES §2a as the owner's reading of the terms.
- **Chunk lists (2 to 2).** K, R: commit. M, L: deposit, not git. **Ruling: publish in the Zenodo dataset record and as a release asset; commit only its SHA-256 and DOI.** Reason: per-document digests are already committed, so CI can verify the file without a 9.6 MB blob in history. The file holds ids, offsets, page and a 128-bit hash; the `section` field is dropped because it is heading text from local-use documents. This changes §2a, which now says the list stays local, so the owner must approve it. If there is no Zenodo deposit, the file is committed as K specified.
- Release naming (R v0.4.0, L v0.5.0, K `phase2-final`). **Ruling: tag `v0.4.0` at `9ff623c` and note it was applied later; Phase 2 closes as `v0.5.0`.** Reason: the namespace change is breaking under the ontology's own versioning rule.

### D8. `verify/`: remove after porting (3 to 1)
- M, K, R: remove. L: keep a slim ledger with an in-repository checker, else remove.
- **Ruling: remove.** Reason: the ledger's commands are plain pytest calls, so the properties already live in tests that CI runs; a second register adds upkeep and no evidence.
- Executable form: a table maps each of the 30 properties to a test; any gap gets a test; the CLI fix makes `cli-exits` true; the folder is deleted in one commit. A copy goes into the release archive.

### D9. Refactoring: split by what touches results
- Unanimous, now: a CI gate on both systems that runs `kglab er`, `er --evaluate` and `enrich --evaluate` and diffs `data/er` and `data/enrich`; the embedding model pinned by revision and file hash; the sdist fix; `labels/` and `.100x/` in `.gitignore`; prompts and snapshot ids committed.
- er.py split (K, L: now, under the gate; M: optional; R: after the tag). **Ruling: now, after the CI gate exists, byte-identical outputs required, time-boxed to one work session.** Reason: the project census and the `graph:er` writer are about to be added to this code. If it is not byte-identical in the time box, it is reverted and deferred with a logged reason, and new code goes in new modules.
- Typed pipeline state and central paths: deferred and logged (unanimous).
- For Phase 3 (M): between `prereg-v1` and the test run, no change to a gold-path module unless CI proves identical outputs.

### D10. Python: 3.12 stays the reference; 3.13 is a trial
- M: trial, not a gate. L, K: widen only if hashes match. R: keep the pin through Phase 4.
- **Ruling.** Python 3.12 is the named reference interpreter for `prereg-v1` and Phase 4 in every case. A 3.13 CI job is tried now on both systems. `requires-python` widens only if the build hash, `data/er` and `data/enrich` are byte-identical and the re-lock leaves every 3.12 pin unchanged. Otherwise the pin stays and the reason is logged. Reason: this gives R the frozen environment and L and K the proof. It is not a gate item.
- A yearly "bump and prove the same hash" task goes into the maintainer document.

### D11. Order and gate (unanimous on who declares)
**Decision.** A fresh re-audit by a different model, then the owner's signature. Order in section 4; gate in section 5.
- **Ruling on what the re-auditor sees** (M: no council votes; L, R: no earlier conclusions). It gets the repository and the gate checklist only, with the instruction to try to break claims. Reason: independence.

### D12. See section 2.

---

## 2. Consolidated D12 list: what the audits missed

Ranked by cost if left alone. Each was checked against the repository.

1. **Personal data in the raw IATI files would be republished permanently (L).** Counts above. Phase 2. Fix in D7.
2. **Gold and the KG arm share one graph and one implementation (M).** EVAL_DESIGN.md:54-55, 60. Fix: recompute every gold answer a second way, from the normalised tables without SPARQL, and require equality before the tag. Test that every gold answer's facts appear in the vector arm's fact sheets. Phase 3.
3. **No arm dataset is specified (K; M's fact-sheet condition).** EVAL_DESIGN names no named graphs per arm, so "the arms see the same facts" (lines 22-24) cannot be checked. Fix: a hashed list of named graphs per arm, read by the fact-sheet renderer. Phase 3; the graph layout it needs is Phase 2.
4. **Gold answer fields must not hold minted IRIs (K).** Cluster ids derive from member records, so a correct answer can fail exact match. Fix: gold fields are source identifiers or literals, and scoring maps arm IRIs to them. Phase 3; the stable IRI rule is Phase 2.
5. **The authoring model family is not excluded from the evaluated systems (M).** EVAL_DESIGN.md:33-38 picks API tiers by price, which can select a Claude model. Lines 52-53 and 62 ask only for "a model that is not evaluated". Fix: exclude the family from the evaluated tiers, or report it as a flagged stratum outside every confirmatory test. Phase 3.
6. **The pre-registration has no independent timestamp (L).** `git tag` shows only `100x/*` tags. Fix: archive the `prereg-v1` release on Zenodo and request a Software Heritage save the same day. From now on every freeze is tagged and pushed before labels exist. Phase 3.
7. **No errata protocol for the single test run (M).** EVAL_DESIGN.md:58. Fix: adjudication blind to which arm benefits, both results reported, the primary one named in advance, and the hash of the scoring code. Phase 3.
8. **No machine-readable dataset metadata; licences unset (L, R).** The ontology declares Apache-2.0 (ontology/kgl.ttl:39) and the label files state none. Fix: a datasheet, Croissant and `.zenodo.json` generated from the build report, and licences chosen before the first DOI. Phase 2. Not verified offline: that the NeurIPS track requires Croissant; L flagged the same doubt.
9. **One human annotator, no inter-annotator agreement (R).** Fix: state it as a limitation and keep the owner blind where the design allows. A second rater from another family only at no cost. Phase 2 and 3.
10. **Closed-book contamination has no stated criterion (R, narrowed).** Correction: the `embargoed` flag and the probes R cites (lines 160 and 9) belong to the access-policy experiment. The relevant control is the memorisation re-run at lines 140-141, which exists. What is missing is a pre-registered threshold and the per-category result reported up front. Phase 3.

K's item "fix the census decision before the census runs" is adopted in D3.

---

## 3. Owner asks

Ordered by what they unblock. Total: about 1.5 hours of decisions and about 3 to 3.75 hours of verification, some 5 hours in all. If every verification ask is declined: about 1 hour, with the narrower results stated below.

**Ask 1. Approve this resolution (20 minutes of reading; one yes, or a yes per line).**
- It changes decisions you approved: the namespace, the D5 conventions, the D-016 census protocol with its if-fired default, the §2a change that lets chunk lists without text be published, the removal of `verify/`, and licences (proposed: CC BY 4.0 for labels and for the ontology; code stays Apache-2.0).
- Why you: these are your policies, and a licence on a deposited version cannot be withdrawn.
- If declined: each declined line keeps its current state, the gap is recorded as an accepted risk, and the matching gate line is marked "waived by owner".

**Ask 2. A yes to a pull request to the w3id.org repository from your GitHub account (10 minutes).**
- The maintainer prepares the files; you submit, or allow it to be opened with your credentials.
- Why you: it is published under your identity. It goes first because the namespace changes every hash.
- If declined: IRIs stay on github.io, recorded as a named longevity risk, and no namespace rebuild happens.

**Ask 3. ER verification, two packs in one sitting (about 2 hours).**
- Pack A (45 to 60 minutes): the 115 merge groups (70 hold more than one name), the 15 known misses and 10 decoys.
- Pack B (45 to 60 minutes): the full mention set of up to 30 anchor organisations.
- Why you, although D-012 chose AI labels: D-012 kept the rule that gold is never the pipeline's own output. Only 3 owner-judged pairs exist, and the resolver, the guide and the raters share one model family. These two hours are the project's only independent evidence on ER.
- If declined: gold uses only `none` and `registry-exact` items (6 registry organisations). Category (b) shrinks; the feasibility census reports by how much. Precision stays "AI-rated, not independently verified".
- If only half: do Pack A.

**Ask 4. Enrichment verification (45 to 60 minutes; replaces the pending 30-item spot-check of D-014).**
- The frozen whitelist (expected 50 to 100 decisions, the 19 fallback links included), a random 40 of the rest, and 10 decoys.
- Why you: categories (c) and (d) cross these links; 30 judgements bound the error only loosely (30 of 30 correct gives a lower bound of 0.886).
- If declined: you do the 30 you agreed to (about 15 minutes), no confirmatory gold crosses an enrichment link, and such questions sit in a flagged descriptive stratum.

**Ask 5. Census confirmation and the trigger decision (30 to 45 minutes, plus one written decision).**
- Every accepted project match, every rater disagreement and 30 near-miss pairs. Then widen or not, on the measured counts.
- Why you: D-002 says "confirmed" and "the owner decides".
- If confirmation is declined: "confirmed" is read as two AI raters agreeing, marked post hoc. The trigger decision cannot be delegated; without it no question may be written under D-002.

**Ask 6. Zenodo and Software Heritage (about 25 minutes).**
- Log in to Zenodo, enable the GitHub integration, and publish the dataset record the maintainer prepares (redacted IATI, World Bank Projects JSON, code lists, chunk list; well under 2 GB). A yes to a Software Heritage save request.
- Why you: it is a permanent deposit under your name.
- If declined: files go on the GitHub release only, with no DOI and no third-party timestamp. The chunk list is committed to git. The limitation is stated in the README.

**Ask 7. Private backup (15 minutes).**
- Name storage you already have and hold the passphrase. The maintainer builds the encrypted archive (under 1 GB) and tests one restore.
- Why you: your storage, your key, and your reading of the World Bank terms.
- If declined: the single-copy risk is recorded in DATA_SOURCES §2a and the gate line is waived by you. This is the one loss that cannot be undone.

**Ask 8. A yes to install qwen3:8b (about 5.2 GB; no time).**
- Also Ollama itself if absent, and a conditional yes for qwen2.5-coder:7b (about 4.7 GB), which is needed only if the SPARQL floor rule triggers.
- This does not gate Phase 2. It gates `prereg-v1`.
- If declined: Phase 3 can be drafted but not tagged, or you choose another primary model, which reopens D-003.

**Ask 9. Sign the closing decision (15 minutes)** after the re-audit passes. If declined: Phase 2 stays open.

**Ask 10, optional (10 minutes).** If you have free access to a model from another family, paste the re-audit brief into it. If not: the re-audit is run by a different Claude model and the record says so.

---

## 4. Work plan for the maintainer

Rules for the whole plan:
- A protocol, sample design or pack definition is committed, tagged and pushed before any label under it exists.
- The namespace and the conventions go before any committed rebuild.
- Committed build hashes change at most twice: after stage 2, and after stage 4 adds the confirmed project matches.

**Stage 0. Safety and plain defects (no owner needed).**
- Commit the fixes now in the working tree. Fetcher: any status but 200 is an error, validate before caching, refuse drift. One CLI error handler. Document-change survey.
- Install the hooks; the overlap check reads staged blobs; add `kglab doctor`.
- Add the CI gate on `data/er` and `data/enrich` for both systems.
- Fix the README and CITATION numbers (115 groups, 522 graphs, 39 shared documents, 71,411 weighted pairs, the false line 369-370) with a test that ties them to the build report.
- Tag `v0.4.0` at `9ff623c`.
- Done when: CI is green on both systems with the new gates, `kglab overlap` reports 0, and the guard fails without the hook.

**Stage 1. Protocols and safe refactors (parallel with Asks 1 and 2).**
- Write D-016 (census), the D4 addendum design, the D5 conventions decision, the ER-links decision, the namespace scheme and the owner-pack protocol (decoys, seeds, blinding).
- Make the namespace one constant. Split er.py under the gate. Pin the embedding revision and file hash. Fix the sdist. Update `.gitignore`. Commit prompts, run notes and snapshot ids.
- Port and remove `verify/`.
- Done when: all protocols are pushed and tagged, and CI shows `data/er` and `data/enrich` unchanged after the split.

**Stage 2. One breaking rebuild, 0.5.0 (needs Asks 1 and 2 answered).**
- The w3id namespace; `other-identifier` normalised; ADB project nodes; sub-organisation registry; `graph:er` links with stable IRIs; a competency query per convention.
- Done when: a fresh clone reproduces the new hash on both systems, SHACL reports 0 violations, CQ02 returns rows, and no `mqcarim.github.io` IRI remains in the ontology, queries or data.

**Stage 3. AI labelling and censuses under the pushed protocols.**
- Project census with two blind raters. On the widened scope too, offline, if the trigger fires.
- Recall addendum (at least 3,200 pairs plus the 1,113 census) and its intervals.
- Feasibility census per category with disjoint anchors. Then freeze the anchors and the enrichment whitelist. Build the owner packs.
- Done when: results are committed in new versioned folders; the feasibility table shows each category's family and instance counts, or names the category that falls short.

**Stage 4. Ingest the owner's verdicts (needs Asks 3 to 5).**
- Build `gold-links`; write `ProjectMatch` records; second rebuild; record the trigger decision.
- Report decoy catch rates, owner-against-AI disagreement and usage-weighted enrichment coverage.
- Done when: CQ08 returns its stated count, and the test proves no arm's dataset holds `gold-links`.

**Stage 5. Documents and metadata.**
- EVAL_DESIGN brought in line with the build (PC2, §2, §8, §9, corpus size), each change logged. Its change log lists the Phase 3 items from section 2 (items 2 to 7, 9, 10) and from D2 and D9 as open.
- README claims narrowed. `data/README.md` with a licence per folder. `docs/MAINTAINING.md`. Datasheet, Croissant, `.zenodo.json`. DATA_SOURCES §2a amended. Scheduled monthly CI with a dependency audit and a link check.
- The 3.13 trial, with its outcome logged.
- Done when: the number tests pass, and a table maps every audit finding to a commit or to an owner-approved deferral.

**Stage 6. Release and archive (needs Asks 6 and 7).**
- Redacted IATI files with the second manifest and the CI proof; `kglab fetch --from-archive`; release `v0.5.0`; Zenodo records; Software Heritage save; backup with one tested restore; DOIs and SWHID in CITATION.cff and the README.
- Done when: the archive verifies against the manifest from a clean machine path.

**Stage 7. Re-audit, then Ask 9.**

---

## 5. The Phase 2 gate

Declared by both: a fresh re-audit by a different model (repository and this checklist only) reports no blocker and no major finding; then the owner signs a "Phase 2 closed" decision and `v0.5.0` is pushed. A line may be marked "waived by owner" only through an ask above.

1. A fresh clone on Linux and Windows CI rebuilds the committed `kg_nquads_sha256`, `data/er` and `data/enrich` with an empty `git diff --exit-code`; tests pass.
2. Every headline number in the README and CITATION.cff is checked by a test against the build and evaluation reports; the CITATION version equals pyproject.
3. `graph:er` holds a `resolvedTo` with method, version and probability for every clustered mention; SHACL reports 0 violations; CQ02 returns rows.
4. D-016 predates the census in pushed history. Every candidate pair is a `ProjectMatch` with a decision. The count and the owner's trigger decision are recorded. CQ08 returns its stated count, or the zero is explained.
5. `gold-links` holds the owner-verified groups, anchor mention sets and whitelisted enrichment decisions, with a verification log (dates, counts, decoy catch rate, disagreement with the AI labels). A test proves no arm dataset contains it.
6. The README recall claim is the narrowed one, with the floor, the addendum estimate and the entity-clustered interval, all marked post hoc. Intra-rater kappa is gone. The holdout is described as fresh pairs over the same 953 records.
7. Usage-weighted enrichment coverage is reported beside the concept count.
8. The D5 conventions are decisions, each with a passing competency query. ADB project numbers and the sub-organisation registry are in the graph.
9. No github.io IRI remains; the w3id pull request is open or merged.
10. EVAL_DESIGN matches the build, with changes logged and the Phase 3 open items listed. The README and EVAL_DESIGN say what is AI-labelled and what is owner-verified.
11. The feasibility table shows each category reaching its family and instance counts with disjoint anchors, or records the owner's decision on a shortfall.
12. Labelling prompts, run notes and model snapshot ids are committed. `labels/` and `.100x/` are in `.gitignore`. Every freeze from stage 1 on is a pushed tag that predates its labels.
13. The fetcher refuses non-200 responses and drifted hashes, with tests. CLI errors exit cleanly.
14. Hooks are installed; the overlap check reads staged blobs and reports 0; a guard fails where the corpus exists without the hook.
15. `verify/` is removed with the property-to-test table; the embedding revision is pinned; the sdist tests pass; the er.py split is done or its deferral is logged.
16. Release `v0.5.0` is tagged. Software and dataset DOIs and the SWHID are in CITATION.cff and the README. The deposit verifies against the manifest through `kglab fetch --from-archive`. The deposited IATI files contain no `contact-info`.
17. The private backup exists and one restore matched the manifest.
18. `data/README.md` names a licence for every folder, labels included. The datasheet and Croissant file exist and are generated from the build report.
19. Every finding of both audits maps to a commit or an owner-approved deferral.
20. The re-audit reports no blocker and no major finding.

Not in this gate (they gate `prereg-v1`): the qwen3:8b install and the SPARQL floor measurement, the w3id merge, and the Phase 3 items of section 2.

---

## 6. Dissent and risks

- **Anchored owner review (M).** The owner checks AI proposals. Decoys measure attention; they do not remove anchoring. Pack B hides cluster ids; Pack A cannot.
- **One family, one human (M, R).** Design, labels, audits, this council and probably the re-audit are Claude-family. The owner is the only human rater, with no agreement figure. Neither is resolved without a no-cost rater from another family.
- **Enrichment outside the whitelist stays AI-consensus (K dissents; wanted all 223).** A Phase 3 question may not cross an unverified decision. The dependency tags and the test enforce this.
- **Recall may fall below target.** The cannot-link census will probably find matches (version 1 found 1 in 40). The resolver stays frozen, so the README may have to say the 0.60 target is not met.
- **The trigger will probably fire.** If the owner does not widen, cross-source project questions are few. If the owner widens, ER, enrichment, the document selection and every hash reopen (M).
- **Feasibility may fail for category (d).** Policy markers exist for 40 GCF records only, and 37% of energy-sector uses have no DAC link. The census in stage 3 may force a redesign, which is an owner decision this resolution cannot pre-empt.
- **Project links are not measured as an error source.** Confirmed project matches enter the main graph and also serve the gold, unlike organisation links. No member addressed this. It should be stated in the write-up.
- **Multi-country counting (R dissents).** A record still counts in up to 42 countries. Only the wording guards against misreading.
- **er.py split before the freeze (R dissents).** The byte-identical gate and the time box limit the risk.
- **Licence reading.** Local chunking, published offsets and hashes, and the private backup rest on the owner's reading of the World Bank terms, not on a verified permission (data audit, finding 11).
- **w3id timing.** IRIs are hashed before the pull request merges. A refusal of the name after stage 2 costs another rebuild.
- **Not re-verified by the chair:** K's co-financing counts, L's claim that widening is mostly a configuration change, the Croissant requirement, the mapping of all 30 ledger properties to tests, and whether Ollama is installed.
