# Council vote: knowledge-graph and data engineering lens

**Summary:** D1 (d) verify the anchor closure plus all enrichment, gold in its own named graph; D2 (a) with stable IRIs and a declared arm dataset; D3 pre-specify the census as D-016 before running it, honour D-002 as written (it says "proposed, owner decides"), and price widening offline from the existing cache; D4 (c) plus a clustered interval; D5 per-currency sums only, ADB project number in the graph, membership counts but single-country sums, legal entities with `org:subOrganizationOf`; D6 (a) w3id now; D7 (a) plus a Software Heritage save, an encrypted private backup, and committed chunk lists; D8 (b) after porting the properties into tests; D9 split er.py, pin the embedding revision and fix the sdist now, the rest later; D10 widen only if CI proves identical hashes; D11 a checkable gate, signed off by both a fresh re-audit and the owner; D12 three gaps.

Evidence I checked myself (read-only): both audits in full; docs/EVAL_DESIGN.md; docs/DECISIONS.md D-002 (l.72-87), D-007 (l.149-166), D-009 (l.199-250), D-012/D-013 (l.426-605); docs/ONTOLOGY.md R2, R4, R5 and R7 (l.130-200), §7 (l.291) and §8 (l.296-303); data/er/clusters.jsonl, pairs.jsonl and records.jsonl; data/normalised/iati.jsonl, profiled with `python -I`; counts of elements in the raw IATI XML (counts only, no text quoted).

---

## D1. Gold links for categories (a) to (d): **(d) hybrid**

- The gold is deterministic SPARQL over a frozen named graph, `graph:gold-links`, holding only owner-verified `resolvedTo`, `correspondsTo` and SKOS links. It never runs over `graph:er` or `graph:enrich`, and the arms' dataset excludes `graph:gold-links`, by construction, the same way §6 excludes embargoed graphs. That turns the circularity rule (D-007, EVAL_DESIGN.md:60) into something a script can check, not only a promise.
- **ER, about 1 to 1.5 owner-hours.** Fix the anchor organisations first (about 30). A script lists every candidate name for each anchor: all members of its pipeline cluster, every record in its country that shares a token, and the 15 known misses. The pipeline's cluster ids are hidden, so the owner is not anchored on them. The owner marks the complete mention set. One hour buys gold that is exact for every organisation-anchored question, which a sample cannot give, because an exact-match aggregate fails on a single wrong link.
- **Enrichment, about 1.5 owner-hours:** all 223 decisions. At about 25 s each, the full review costs little more than the scope-sector subset, and it removes the (c) and (d) circularity that data audit finding 4 identifies.
- Category (a) uses only exact identifiers (P-codes, IATI identifiers), as in option (c). I reject (b): a link-level error rate does not bound answer-level error for sets and sums, and AI-consensus links from the same model family and the same guide that shaped resolver v2 (D-013 l.499) are the very output the gold must not use.

## D2. ER merges in the main graph: **(a), with three conditions**

- Apply resolver v2 in `graph:er`, one `resolvedTo` per mention, carrying the `method` and `match_probability` that data/er/pairs.jsonl already holds (for example `canonical-name-2`, 1.0). The ontology already provides for this (ONTOLOGY.md R4, l.152-161; SHACL `OrgMention-resolutionEvidence`). CQ02 then answers.
- Condition 1: an Organisation IRI minted for a cluster must not depend on cluster membership. Today's ids are member-record hashes (`r-…`, clusters.jsonl:1). Use the lowest member record id together with the resolver version in `prov`, and never put minted IRIs into gold answer fields (see D12.1).
- Condition 2: the arms' dataset (the list of named graphs each arm sees) is a hashed part of the pre-registration (see D12.3).
- Condition 3: the gap between `graph:er` and `graph:gold-links` is reported as its own error source for the KG arm. (b) is redundant with D1, and (c) leaves the multi-hop category (b) structurally empty for the KG arm, which would measure the resolver, not the method.

## D3. The D-002 census and trigger: **honour D-002 as written; pre-specify everything first**

- **Before running it**, record a new decision, D-016, that fixes the census algorithm and how matches are confirmed:
  1. Exact references first: the IATI `other-identifier` elements (3,194 in the raw files) are not normalised today, and only one World Bank P-code string appears anywhere in the 18 raw IATI files, so exact references will yield little.
  2. Explicit co-financing evidence next: 13 GCF records name a reporting MDB as the implementing organisation; World Bank co-financier lines name AfDB, ADB, EBRD or GCF about 14 times; AfDB co-financiers name the World Bank or IDA about 9 times.
  3. Then exhaustive candidate pairs, not a sample, blocked by country, an approval window of ±3 years, and title-token overlap.
- **Confirmation:** two blind AI raters label every candidate pair, and the owner confirms every accepted pair and every disagreement (likely fewer than 60 pairs, about 30 minutes). The count is a pre-registered decision quantity, and D-002 says "confirmed" and "the owner decides". Every pair is written as a `ProjectMatch` (accepted, rejected or review), so CQ08 answers.
- **The trigger:** my rough count suggests it will fire (about 30 explicit cross-references, before deduplication). D-002 says only that widening is *proposed* and the owner decides (l.81-84), so honouring it as written does not force a re-fetch. Re-run the same census offline on the widened scope (agriculture and irrigation added) from the existing cache: the World Bank cache holds 2,909 projects (D-008) and the raw IATI files hold 5,562 activities, against 889 in scope. The owner then decides on measured numbers. Amending the trigger now, while we can already guess the outcome, is exactly the forking path the rule was written to prevent.

## D4. The ER recall claim: **(c) both, plus an entity-clustered interval: yes**

- Label 1,500 to 2,000 more AI pairs in `unscored-other`, sub-stratified by model-free rules (same country, Jaccard band), and about 300 in `unscored-cannot-link`. Mark it as a post-hoc addendum to D-013 and report it as a supplementary estimate. D-013's "met on the point estimate" stays as it was decided.
- Narrow the headline now ("recall among scored and similar-name pairs", 0.855), and print the floor and a Clopper-Pearson bound for each unscored stratum beside it.
- Add a cluster bootstrap over canonical entities. D-007 (l.162) already promised one; the 15 misses fall in a few entities, 8 of them in one (D-013 l.587).
- Hide the `repeat` flag and drop the intra-rater kappa (data audit finding 5). The labelling is free, and it closes the most attackable number in the README.

## D5. Conventions the gold depends on

- **(i) Currencies: sum within one currency only. No FX in the gold.** ONTOLOGY R7 (l.195-200) already decides this. An FX rate adds an arbitrary rate date and a new licence to check. Measured commitment currencies: ADB USD (528 commitments) and KZT (2), AfDB XDR (286), GCF USD (219), EBRD EUR (134). Templates name both the currency and the measure ("World Bank total commitment" and "IATI commitment transactions, netted" are not the same quantity); a sum across sources is allowed only in one currency and only for one named measure.
- **(ii) ADB: put the ADB project number in the graph.** `parent_project` is already in the normalised tables for all 557 ADB activities, so this is a small change to the builder. Model it as `dct:isPartOf` to an ADB project node with `dct:identifier`. "ADB projects" counts distinct project numbers. Cross-source counts are worded as "records reported by …", or use accepted `correspondsTo` explicitly. The word "projects" is used only within one source, with that source's own identity.
- **(iii) Multi-country records:** counts use membership ("projects that include Kenya", which is what `locatedIn` means). Country sums exclude multi-country records by default, and the question text says so. This affects 31 records (30 GCF, 1 EBRD). No apportioning in the gold, although the IATI country percentages exist for all 31 and can be a later, derived figure.
- **(iv) Lending windows: model legal entities, with `org:subOrganizationOf` to the group** (W3C ORG, already imported in kgl.ttl:10). IBRD and IDA become members of the World Bank, and AfDB, ADF (and NTF, if it occurs) members of the AfDB Group. The source already tells IBRD from IDA (530 window lines, D-009 l.225). A question about "the World Bank" goes up the hierarchy, and a question about IDA stays answerable. This is one rule for both groups.

## D6. Namespace: **(a) move to `https://w3id.org/kg-grounding-lab/` now**

- An IRI is identity. After the tag, every gold SPARQL text, the build hash and the hashes in `acceptance.yaml` contain the namespace, so changing it later is a post-hoc change to every item. Changing it now costs one rebuild.
- The switch in the repository does not need to wait for the w3id pull request to merge, because an identifier works before it resolves.
- Ask for content negotiation in the `.htaccess`: Turtle to the raw `kgl.ttl`, HTML to the docs. Move `owl:versionIRI` to w3id too (kgl.ttl:36).

## D7. Archiving: **(a) Zenodo plus a GitHub release, and also a Software Heritage save; private backup yes; chunk lists yes**

- Deposit the open raw files with data/manifests/raw.jsonl on Zenodo (a dataset DOI), leaving out the EU country table and the World Bank documents. Connect the GitHub-Zenodo integration so each release gets a software DOI. Software Heritage "save code now" is free, needs no login, and keeps the code if GitHub disappears.
- **Private backup:** allowed, because a private copy for one's own local use is not redistribution. Make an AES-256 archive (age or 7-Zip) of `data/raw/worldbank/documents` and `data/interim/chunks`, store it on the owner's personal cloud or an external drive, keep the key apart from it, and record that it exists in DATA_SOURCES §2a. It covers longevity risks 1 and 2 of the engineering audit.
- **Chunk lists: commit them.** Use one deterministic gzip JSONL holding ids, offsets and a 128-bit truncated hash (about 7 MB). Category (e) gold cites chunk ids, and a third party cannot resolve them otherwise. The per-document digests already committed (ONTOLOGY R6, l.189) let CI verify the file.

## D8. `verify/`: **(b) remove, after porting**

- Evidence that cannot be recomputed in the repository (the `covers_hash` matches no standard hash, engineering audit finding 5) adds no value to the evidence the repository can recompute: 1,524 tests, 527 SHACL mutants and 147 logic mutants.
- Port any property the test suite does not already cover into a test, fix the false `cli-exits` claim through the CLI fix, then delete the folder. Git history and the release archive keep the old record.

## D9. Refactoring: **partly now, in a fixed order**

- **Now:**
  1. First, the CI gate that diffs `data/er` and `data/enrich` on both operating systems; this makes refactoring safe.
  2. Split er.py, because project ER and the `graph:er` writer are about to be added to it. The acceptance test is byte-identical clusters and evaluation.
  3. Pin the bge-small revision and its file hash. It is the vector arm's embedder too (EVAL_DESIGN §1), so it decides whether the index can be reproduced.
  4. Fix the sdist.
- **Later:** typed pipeline state and centralised paths. The freeze covers questions, gold and criteria, not code structure, and the determinism gates allow those changes at any time.

## D10. Python: **widen to 3.12 and 3.13 only if CI proves the same hashes**

- Add a 3.13 job on Ubuntu and Windows. It must reproduce the `kg.nq` SHA-256, `data/er` and `data/enrich` byte for byte. If it does, widen before the tag; if not, keep the pin and log why.
- Phase 4 runs may happen later, on a newer interpreter, so cross-version determinism is worth proving before the freeze.
- Add a yearly task: raise the version and prove the same hash.

## D11. The gate: **both. A fresh re-audit (a new session, a model other than the implementer's) returns PASS with evidence, then the owner signs a "Phase 2 closed" decision, and a `phase2-final` tag is pushed.**

These criteria can be checked:
1. A fresh clone runs `kglab all --offline` on Ubuntu and Windows (Python 3.12, and 3.13 if D10 is adopted). The `kg.nq` SHA-256 equals the build report, and CI diffs `data/er` and `data/enrich` cleanly.
2. `graph:er` holds a `resolvedTo` with method and probability for every clustered mention. SHACL reports 0 violations. Every competency question returns the count the README states, enforced by a test; CQ02 > 0.
3. D-016 (written before the census ran) and the census result: every candidate pair is a `ProjectMatch` with a decision. The owner records the trigger decision, and CQ08 returns its stated count.
4. `graph:gold-links` (or committed source files for it) holds the owner-verified anchor closure and all 223 enrichment decisions, with a committed verification log (date, counts, AI-against-owner disagreements). A test proves that no arm's dataset contains the graph.
5. ER claim narrowed, addendum labels scored, and the clustered interval reported (D4).
6. The D5 conventions recorded as a decision. The ADB project number and the legal-entity registry are in the graph.
7. EVAL_DESIGN brought up to date (PC2, §2 gold rule, §8, §9, corpus). A committed feasibility census script shows that each category reaches its family and instance targets with disjoint anchors.
8. Zenodo DOIs (data and software) in CITATION.cff and the README, `kglab fetch --from-archive` verifies every SHA-256, the owner attests the private backup exists, and a test checks the CITATION version.
9. The w3id namespace is in every IRI, and the w3id pull request is open or merged.
10. Hooks installed, `kglab doctor` green, data/README.md licences, labelling prompts and model snapshot ids committed, and labels/ and .100x/ in .gitignore.
11. A table that maps every finding in both audits to a commit or an explicit, owner-approved deferral.

(The qwen3:8b install and the SPARQL floor measurement gate the `prereg-v1` tag, not the close of Phase 2.)

## D12. What the audits missed

1. **Gold answers must not contain minted IRIs.** Cluster ids are hashes of member records (data/er/clusters.jsonl), so a resolver change renames them, and the arms see `graph:er` while the gold uses `graph:gold-links`. If a gold answer field holds minted Organisation IRIs, a correct answer can fail exact match on a technicality. Rule: gold answer fields for (a) to (d) are source identifiers (P-codes, IATI identifiers, ADB project numbers, registry ids) or literals (verified canonical name, amount plus currency, date). Scoring maps each arm's IRIs to these values. This also limits how much the namespace matters (D6).
2. **The census decision must be fixed before the census runs.** My counts suggest the trigger fires: 13 GCF records with an MDB implementer, about 14 World Bank co-financier lines and about 9 AfDB co-financier lines naming another reporting institution, and only one P-code string in all 18 raw IATI files (`grep -o` counts over data/raw/iati). That makes the analytic choices made after this point open to forking paths. Neither audit says the algorithm and the owner's decision criteria must be written down first, or that widening can be priced from the cache without a re-fetch.
3. **No arm dataset is specified.** Neither EVAL_DESIGN nor either audit says which named graphs each arm queries: the source graphs, `inferred`, `er`, `enrich`, `prov`, the code lists, and now `gold-links`. Nor do they say whether the fact sheets for the vector arm (EVAL_DESIGN §1) are rendered with or without ER and enrichment. Without this, "the arms see the same facts" (EVAL_DESIGN l.22-24) cannot be checked. Pre-register an explicit, hashed list of named graphs per arm, and a fact-sheet renderer that reads the same list.
