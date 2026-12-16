# Vote: research methodology and pre-registration

**Summary:** D1 hybrid (owner verifies only what gold can touch, about 4 owner-hours in all, with decoys and a link-free stratum); D2 (a) plus an oracle-ER sensitivity run; D3 evaluate as written, fix the if-fired rule before the count is known, do not amend the threshold; D4 (c), but 2,000 labels cannot establish 0.60, so narrow the claim whatever the addendum finds; D5 per-currency, projects, full-count with single-country sums, group-level institutions; D6 (a); D7 (a) plus Software Heritage; D8 (b); D9 only hash-affecting items now; D10 trial, not a gate; D11 re-audit by a different model, then owner sign-off.

Disclosure: I am a Claude model, the same family as both ER and enrichment raters and both auditors. My agreement with them is not independent evidence.

## D1. Source of ER and enrichment links for gold (a) to (d): option (d), hybrid

Keep "hand-verified" for everything a gold query can touch, and shrink what gold can touch.
- Tag every gold query with its link dependency: `none`, `registry-exact`, `er-verified`, `enrich-verified`. Report results per tag, and pre-register a sensitivity run of C1 to C5 on the `none` and `registry-exact` items only. That is option (c) as a stratum, not a restriction.
- Pick the anchor organisations and the crossing concepts first, from a frozen whitelist, before any arm exists. The owner verifies the full mention set of each anchor and every whitelisted enrichment decision.
- Option (b) alone fails: a sampled error rate bounds noise on average, but a deterministic gold query needs the complete mention set of its anchor (audit data finding 2), and recall is 0.73 at best.
- The owner's review is of AI proposals, so it is anchored. Plant about 10 known-wrong decoys in each pack and report the owner's catch rate. Say "owner-verified AI proposals" in EVAL_DESIGN, not "hand-labelled".

Owner hours: 115 merge groups plus the 15 known misses, about 1 hour (this is also the only family-independent precision measure for what the arms see); anchor mention sets from a low-threshold candidate list, about 1 hour; enrichment, the whitelisted concepts (all energy, water, transport and climate decisions and the 19 fallback links) plus a random 40 of the rest, about 1 hour. About 3 hours, against 3.5 for option (a).

Evidence: docs/EVAL_DESIGN.md:60-61; docs/DECISIONS.md:164-165, 487-488, 648-651; audit data findings 2, 4, 5.

## D2. ER merges in the main graph: option (a), with two conditions

- The benchmark should measure a KG built by a real pipeline, errors included. Option (b) puts gold links into the system under test; option (c) leaves category (b) empty (CQ02 returns 0 rows) and makes C2 untestable.
- Condition 1: resolver v2 is frozen as it is. The 15 known misses are not fixed (D-013: a version 3 needs a new sample). The owner-verified set lives in a separate graph that is never in any arm's dataset.
- Condition 2: the vector arm's fact sheets carry the same resolved name, rendered from the same links. Otherwise ER is a confound in favour of the KG arm.
- Add a descriptive "oracle ER" run of the KG arm over the verified links. It is re-executed, so it costs nothing, and it separates method error from ER error.

Evidence: docs/DECISIONS.md:156-157, 164-165, 562-563; docs/EVAL_DESIGN.md:17-24; docs/ONTOLOGY.md:44.

## D3. D-002 census and trigger: evaluate as written; do not amend the threshold

- Finding matches: exact references first, then candidate pairs by country, date overlap, title similarity and a participating organisation that is another in-scope institution. Note that the normalised IATI table carries no related-activity or other-identifier field, so the exact-reference step needs a normaliser change first.
- Confirming: write the definition of a match (the same co-financed operation, not a follow-on phase) and freeze the candidate list, commit and push, then two AI raters blind, then the owner confirms every "same" and 30 near-miss "different" pairs. Expected 30 to 80 pairs, under 1 owner-hour.
- The trigger as written says widening "is proposed" and "the owner decides" (DECISIONS.md:81-84; DATA_SOURCES.md:179-183). Declining to widen is therefore within the rule and needs no post-hoc amendment. Changing the 40 would be one, and I vote against it.
- What must happen now, before the count is known: record the if-fired rule in a pushed commit. My recommendation for that rule: do not widen. Widening changes the ER frame (the D-013 holdout no longer covers the population), the enrichment concept set, the document selection and every hash, so it reopens all of Phase 2. Instead, cross-source project questions are capped at the confirmed matches, and the write-up says the trigger fired and what the owner decided.

Evidence: my key census of data/normalised/iati.jsonl (22 activity fields, none for related activities); docs/DECISIONS.md:72-84, 151-153.

## D4. ER recall claim: option (c), and the addendum must be designed honestly

- Narrow the claim now: headline "recall among scored and similar-name pairs 0.855", with the frame-wide point estimate 0.728 and its floor 0.031 printed beside it, and "target met on the point estimate; not established at 95%".
- The proposed addendum is too small for the claim. With zero matches in n labels from 67,534 pairs, the upper bound is about 3/n. Pushing the bound under the 65 pairs that break 0.60 needs n of about 3,100 with zero hits; 2,000 labels with zero hits still allow about 101 missed pairs and recall of about 0.55. So either label about 3,200, or sub-stratify by model-independent rules (same country, Jaccard band) and allocate by stratum size, and state in advance what bound the design can reach.
- Fix the interval method before labelling: a bootstrap gives zero width to a zero-count stratum. Use a per-stratum exact or Beta posterior bound combined by simulation, and commit and push the design before any label.
- Entity-clustered interval: yes. Resample gold entities (components of "same" labels), not pairs; 8 of the 15 misses are one ministry. Report it beside the pair-level interval, both marked post hoc.
- Mark all of it as a post-hoc addendum; D-013's registered result stays as written.

Evidence: docs/DECISIONS.md:365-368, 382-384, 557-563, 600-601; audit data finding 3; my arithmetic above.

## D5. Conventions for the gold

- (i) Currencies: sum per currency only, no conversion. Any rate source and date is an analyst's choice larger than the 0.5% tolerance (EVAL_DESIGN.md:68-69), and ONTOLOGY R7 already says amounts are never converted. Every sum question names its currency. Cross-source comparisons use counts.
- (ii) ADB: add the ADB project number to the graph and count projects. It is already in the normalised table (`parent_project` is set on all 557 ADB activities), so this is a build change only. The fact sheets must show it too.
- (iii) Multi-country: counts include a record in every country it names, and the question says "projects that include Kenya". Country-level sums use single-country records only, and the question says so. No regional total is built by adding country counts. All 31 multi-country records carry percentages (30 GCF, 1 EBRD), so a pro-rata split is possible, but it adds a computation the arms must guess; keep it descriptive.
- (iv) Institutions: one rule, group level. "World Bank" (IBRD and IDA) and "AfDB Group" (AfDB and the African Development Fund) are the anchors; a window is a sub-organisation where the source names it. No confirmatory gold answer depends on telling windows apart.
- For all four: the convention goes in the question text or in a glossary given identically to every arm. A convention only the gold query knows is a hidden advantage for the KG arm.

Evidence: my counts on data/normalised/iati.jsonl (currencies USD 28,007, XDR 4,178, EUR 1,672, KZT 134 transactions; every transaction has a `value_date`); docs/ONTOLOGY.md:195-197, 296, 302; docs/DECISIONS.md:205-207.

## D6. Namespace: option (a), move to w3id.org now

- After the tag, every gold answer and query holds these IRIs. A later move is a post-hoc change to every gold item.
- An IRI is an identifier first. Adopt the namespace when the pull request is opened; the gate needs the request submitted, not merged, since the owner does not control the merge date.
- Do this first in the order of work: it changes every hash.

Evidence: docs/ONTOLOGY.md:21, 291-292; audit engineering finding 11.

## D7. Archiving: option (a), plus Software Heritage

- Zenodo gives what a pre-registration needs and the repository lacks: a dated, immutable, third-party record. Use the same deposit route for `prereg-v1`. Local commit times are today the only evidence of ordering (audit data finding 7).
- Software Heritage "save code now" needs no login; do it as well.
- Private encrypted backup of the local-use documents: yes. A private copy is not redistribution. Use storage the owner already has, so no money is spent; record its existence and a hash manifest in DATA_SOURCES §2a, as the owner's reading of the terms.
- Chunk lists: publish them (ids, offsets, hashes, no text) in the Zenodo deposit and as a release asset before the tag, because category (e) gold points at chunk ids. Put them in git only if Phase 4 replay in CI needs them in the tree.

Evidence: `git tag` shows only `100x/*` tags; docs/DECISIONS.md:744-745; audit engineering finding 1.

## D8. `verify/`: option (b), remove from the repository

- Evidence that cannot be recomputed, with one row that says "holds" for a false claim, lowers credibility.
- What it protects already lives in tests and the mutation harness, which CI runs. Keep a copy in the Zenodo deposit for history.
- Option (a) is acceptable only with an in-repository checker run in CI; that is more work for no scientific gain.

Evidence: audit engineering finding 5.

## D9. Refactoring: split by whether it touches results

- Now, before the freeze: the CI gate that diffs `data/er` and `data/enrich`, the embedding model revision pin, the sdist fix.
- The er.py split, typed pipeline state and central paths: not a gate. Do them only after the diff gate exists and only with byte-identical outputs. If they do not fit before the tag, do them after Phase 4.
- Pre-register a rule: between `prereg-v1` and the test run, no change to a module on the gold path unless CI proves identical outputs.

Evidence: audit engineering findings 6 and 13; docs/DECISIONS.md:329-330.

## D10. Python pin: trial 3.13 in CI, time-boxed; not a gate

- The reported numbers are defined by committed artefacts and one reference environment. Keep 3.12 as that reference through Phase 4.
- Add a 3.13 job that must give the same build hash and the same `data/er` and `data/enrich`. Widen only if it does; if Splink or DuckDB floats differ, keep the pin and record why.

Evidence: audit engineering risk 5; docs/DECISIONS.md:166.

## D11. Order of work and the gate

Order: (1) install the leak hook and fix the plain defects; (2) namespace; (3) D5 conventions, ADB project number and ER links in the graph, then rebuild; (4) project census under a pushed protocol, then the trigger decision; (5) recall addendum under a pushed protocol; (6) owner verification packs; (7) EVAL_DESIGN update and the per-category feasibility census; (8) release, Zenodo, Software Heritage; (9) re-audit; (10) owner sign-off.

Gate, each item checkable:
1. A fresh clone on both CI systems rebuilds the committed build hash, `data/er` and `data/enrich` with an empty `git diff`.
2. Every headline number in README and CITATION is checked by a test against the build and evaluation reports.
3. The D-002 census is recorded as a decision with the count, the protocol commit that precedes the labels, and the owner's trigger decision. CQ08 returns rows on the full store.
4. ER links are in `graph:er` with method and probability; CQ02 returns rows; the owner-verified set exists in its own graph with the decoy catch rate reported.
5. The README recall claim is the narrowed one, with floor and entity-clustered interval, and the addendum is marked post hoc.
6. Owner-verified enrichment decisions cover the whole whitelist; usage-weighted coverage is reported.
7. D5 conventions are decisions, and each has a competency query that passes.
8. EVAL_DESIGN matches the build (PC2, §2, §8, §9), with each change logged, and a feasibility table shows each category reaches its family and instance counts with disjoint anchors.
9. Labelling prompts, run notes and model snapshot ids are committed.
10. A tagged release has a DOI; the raw deposit verifies against `data/manifests/raw.jsonl`; the leak hook is installed and a guard fails without it.
11. The re-audit reports no blocker and no major finding.

Who declares: both. A fresh re-audit by a different model with no access to this council's votes, ideally from another model family if the owner can run one at no cost; if it is another Claude model, say so in the record. Then the owner signs a DECISIONS entry that closes Phase 2. The owner's time for this is about 15 minutes.

Total owner time asked for across D1, D3 and D11: about 4 to 4.5 hours.

## D12. What the audits missed

1. **The gold for (a) to (d) is built from the graph the KG arm queries, with one implementation.** A template family is defined as "one gold-query shape" and the gold is "deterministic SPARQL" (docs/EVAL_DESIGN.md:54-55, 60), so every such question is by construction expressible in the ontology, and any builder error is shared by the gold and the KG arm. C1 and C3 predict KG over vector on exactly these categories. Fix: recompute every gold answer a second way, from the normalised tables without SPARQL, and require equality before the tag; add a test that every gold answer's supporting facts appear in the vector arm's fact sheets; state the limit in the write-up.
2. **One model family runs through design, labels, question drafting and audit, and nothing keeps it out of the evaluated systems.** The API tiers are chosen as "the cheapest model by blended list price" (docs/EVAL_DESIGN.md:33-38), which can select a Claude model. Paraphrases and (e) spans need only "a model that is not evaluated" (lines 52-53, 62), not another family. Fix: pre-register that the authoring family is excluded from the evaluated tiers, or is reported as a flagged stratum outside every confirmatory test.
3. **No protocol for errors found after the single test run.** The test split "is run once" (docs/EVAL_DESIGN.md:58), and nothing says what happens when a gold answer or a graph defect proves wrong afterwards, which is likely with about 350 items. Fix: pre-register an errata rule (adjudication blind to which arm benefits, both the as-registered and the corrected results reported, the primary one named in advance), item exclusion rules, and the hash of the scoring and statistics code, run on dev before the tag.
