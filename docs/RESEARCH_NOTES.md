# Research notes: verifying the input research report

**Input:** an AI-generated deep-research report, *"Technical Design Brief for an Open Development-Finance
Knowledge Graph and Grounding Evaluation Lab"* (kept privately; not redistributed because most of its claims
are second-hand and several turned out to be wrong).

**Rule:** treat the report as *input, not truth*. A claim only drives a design decision after it has been checked
against the **original** source (paper, licence text, API response, official repo), never a blog summary of that source.
All checks were made on **2026-12-14** unless noted. "API probe" means a live request made from this machine
(the URL probed is given in each row).

Legend: ✅ verified as stated · ⚠️ partly right / needs rewording (the correct version is given) ·
❓ could not verify (not used as evidence) · ❌ wrong / misattributed

Each table has three columns: **what the report claimed**, **what the original source says** (verdict
and URL), and **how it influenced the design**.

---

## 1. Data sources and licences (Phase 0)

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| D1 | World Bank Projects API v2 has ~22,575–22,729 projects; no API key; paged `rows=500`. | ✅ API probe: `total: "22729"`, no key, `rows=500` paging works. `https://search.worldbank.org/api/v2/projects?format=json&rows=2` | Primary World Bank source. Fetch with ≤1 req/s and cache raw JSON with SHA-256. |
| D2 | ~81 fields per project. | ❓ Our probe of 2,909 records found ~55 distinct keys, many sparse (e.g. `impagency` present on ~55% of in-scope records). The "81" figure came from a third-party Hugging Face dump, not the API. | Ingestion is driven by an explicit field map with per-field coverage stats, not by assumed fields. |
| D3 | World Bank project records include sector, theme, borrower, implementing agency, environmental category. | ✅ API probe: `sector_namecode`, `mjsector_namecode`, `theme_list` (3-level, with percentages), `borrower`, `impagency`, `envassesmentcategorycode` (A/B/C/F/U), `lendinginstr`. | Maps directly to `Sector`, `Theme`, `Organisation` roles and `SafeguardOrRiskCategory`. |
| D3b | *(not in report)* | ⚠️ New finding: World Bank records carry `teamleadname` (staff personal names), and IATI files from ADB/AfDB carry `contact-info` with `person-name`, email and phone. | **Personal data is dropped at ingestion** (allow-list field mapping). A test asserts no `person-name`/email/phone strings reach normalised tables or RDF. |
| D4 | World Bank Projects dataset licence is CC BY 4.0 plus Terms of Use for Datasets. | ✅ Data Catalog dataset 0037800: "This dataset is licensed under Creative Commons Attribution 4.0"; harvest source `https://search.worldbank.org/api/v2/projects` (`https://datacatalog.worldbank.org/search/dataset/0037800`, metadata updated 2025-04-11). Dataset terms: "Unless specifically labeled otherwise, these Datasets are provided to you under a Creative Commons Attribution 4.0 International License (CC BY 4.0), with the additional terms below" (`https://www.worldbank.org/ext/en/legal/terms-conditions/datasets`). | World Bank structured data is **in** and redistributable with attribution in the required form ("The World Bank: Dataset name: Data source"). No endorsement and no logo use. |
| D5 | World Bank documents are mixed per document: CC BY 3.0 IGO / CC BY 4.0 / CC BY-NC; filter per document. | ⚠️ True for **Open Knowledge Repository publications** (per-item `dc.rights`), but **not for project documents**. Documents & Reports (PAD/PID/ICR) carry **no licence**: FAQ "All reports in the D&R site are for public use"; no rights field among the WDS API's 47 fields; three sample texts contain no licence statement. General site terms: "you may make non-commercial uses thereof, but you may not make any derivative work or commercial use". OKR holds publications, not the PAD/ICR corpus. | The report's "redistribute WDS docs confirmed CC BY" plan does not work: there are none to confirm. Adopted as the **local-use tier** (D-001; `DATA_SOURCES.md` §2): fetch and index locally, never redistribute, commit only pointers and our own gold facts. |
| D6 | IATI Datastore needs a free account and subscription key; max 1,000 rows per call. | ✅ API probe returned `401 … missing subscription key`. Docs: "A maximum of 1000 rows can be returned per API call." The API Gateway's exploratory tier is "5 calls/minute up to a maximum of 100 calls/week". `https://iatistandard.org/en/iati-tools-and-resources/iati-datastore/how-to-use-the-datastore-api/` | **The Datastore is not used.** Instead we use the IATI **Bulk Data Service** (`https://bulk-data.iatistandard.org/`), which needs no key, serves per-file XML with a per-file `licence_id` and hash, and does not hit publisher servers. |
| D7 | *(implied)* The IATI Registry (iatiregistry.org CKAN) is the place to check licences. | ⚠️ Outdated. "The IATI Registry was permanently replaced by a new site, IATI Account, in December 2025" (`https://docs.account.iatistandard.org/en/latest/registry/`). A CKAN-compatible shim still answers `package_search`. | Licences are read from the Bulk Data Service index (`/datasets-minimal`, 13,833 files, `licence_id` per file). We cross-checked it against the shim and the two agree exactly for every publisher we use. |
| D8 | IATI licence varies per publisher (CC0, PDDL, CC-BY, ODC-BY, OGL, "Other"); files with no licence are not open. | ✅ "IATI requires you to publish your data under an open licence … Without a licence, your data isn't considered 'open'". `https://iatistandard.org/en/guidance/publishing-data/what-data-to-publish/how-to-license-your-data/` | Per-file licence filter: **allow** `cc-by`, `cc-zero`, `odc-by`, `odc-pddl`, `uk-ogl`. **Deny** `other-at`, `other-open`, `other-pd`, `notspecified`, blank, any `-nc`/`-nd`. "Other (Attribution)" points to no licence text, so it fails the "terms must be explicit" rule. |
| D9 | *(not in report)* Licence per publisher. | ✅ Bulk-data index: ADB (`asdb`) 41/41 `cc-by`; AfDB (`afdb`) 57/57 `cc-by`; EBRD 2/2 `odc-by`; GCF 2/2 `cc-zero`; **World Bank (`worldbank`) 148/148 `other-at`**; IDB 28/28 `other-at`; EIB 2/2 `other-at`; IFAD 126/126 `other-at`. | ADB, AfDB, EBRD and GCF IATI data are **in**. The World Bank's own IATI feed, plus IDB/EIB/IFAD IATI, are **out**. World Bank data comes from its Projects API instead. |
| D10 | ADB: publications mixed CC BY 3.0 IGO / CC BY-NC-ND; structured project API terms unverified. | ⚠️ `https://www.adb.org/terms-use` (updated 18 Aug 2026): "ADB project data … may be copied, downloaded, distributed, adapted … for commercial and noncommercial purposes at no cost", attribution required, no endorsement. **"Project data" is not defined.** Publications solely by ADB are CC BY 3.0 IGO; joint ones CC BY-NC-ND; "All other materials are published as 'All Rights Reserved'". Two ADB project documents we read (RRP, PCR) contain **no licence statement**, only "disclosed to the public in accordance with ADB's Public Communications Policy". | ADB IATI data is in (it is CC BY in IATI and also covered by the project-data grant). **ADB project documents are unclear, so they are link and metadata only**: never redistributed and not in the committed document corpus. |
| D11 | AfDB, EBRD, AIIB terms could not be verified. | ✅ now verified. **AfDB site:** "exclusively for personal and non-commercial use" (`https://www.afdb.org/en/terms-and-conditions`). **EBRD site:** "personal, non-commercial use, without any right to … redistribute" (`https://www.ebrd.com/home/terms-and-conditions.html` §4.1). **AIIB:** "CC BY-NC-ND 3.0 IGO" (`https://www.aiib.org/en/general/copyright/index.html`). But the **AfDB and EBRD IATI files are `cc-by` and `odc-by`**. | AfDB and EBRD are used **only through their IATI files**; their documents are link-only. AIIB is excluded (non-commercial, no derivatives, not in IATI). |
| D12 | IDB Open Data catalogue is CC BY 4.0, with linked portals under their own terms. | ✅ CKAN API `package_show?id=idb-projects-dataset`: `license_title: "Creative Commons Attribution 4.0 International"`. | Eligible, but **not in the proposed scope** (no regional overlap with the chosen countries). Listed as an alternative region. |
| D13 | EIB, IDB, IFAD etc. *(not covered)* | EIB site: "may not … create derivative works … without the express prior written permission"; EIB IATI is `other-at`. | Excluded. |
| D14 | Redistribute only WDS docs confirmed CC BY, ADB docs confirmed CC BY 3.0 IGO, and IATI document-link targets from open publishers. | ⚠️ We agree with the principle but go stricter. An IATI data licence covers the **IATI metadata**, not the PDFs it links to (AfDB/EBRD documents fall under non-commercial site terms). | Three document tiers (open / local-use / link). No *project* document turned out to be open-licensed (D5), so category (e) uses **local-use** World Bank documents. They are indexed locally and never committed; gold answers are stored as pointers (char offsets) plus facts in our own words (DATA_SOURCES §2a, decision D-001). The CC BY `project_abstract` and `pdo` fields of the Projects API (returned only when requested via `fl=`; checked 2026-12-14) and IATI descriptions form a redistributable open text slice. |

### 1a. Other licence facts checked (not in the report)

- **World Bank site terms** (`https://www.worldbank.org/ext/en/legal/terms-conditions`, amended 25 Jul 2025): APIs may not be used "in a manner that exceeds reasonable request volume". No numeric rate limit is published. → ≤1 request/s, cached once.
- **GCF website terms** (`https://www.greenclimate.fund/terms-and-conditions` ¶6): "Materials may be copied, printed and downloaded for private study, research and teaching purposes … and for non-commercial purposes"; no sale, redistribution or derivative works "for commercial purposes" without consent. Attribution: "First published by the Green Climate Fund". ¶7: third-party materials need the owner's permission (funding proposals are authored by accredited entities). → Link-only tier (third-party authored; D-001, amendment 9).
- **IATI Bulk Data Service** (`https://bulk-data.iatistandard.org/`): full ZIP 802,900,750 bytes, index rebuilt 2026-12-14; site terms cover only its code (AGPL) and docs (CC BY 3.0). Data keeps each publisher's licence.

---

## 2. State of the art: when does each grounding approach win?

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| S1 | Han et al. (arXiv 2502.11371), MultiHop-RAG: dense RAG 92.16 on inference and 96.01 on null queries; Community-GraphRAG Global 19.27 on null; KG-GraphRAG triplets-only 41.24 overall (48.51 with text); HippoRAG 2 70.27 vs RAG 67.02 vs GraphRAG Local 69.01 overall. | ✅ All values match Table 2. "RAG vs. GraphRAG: A Systematic Evaluation and Key Insights", v1 17 Feb 2025, v4 Nov 2026, no venue stated. `https://arxiv.org/html/2502.11371` | Category (f) **unanswerable** gets its own stratum and refusal metric for every arm, because graph-summary methods are known to fail here. The hybrid arm **keeps source text next to triples** (triplets-only loses ~19–26 points). |
| S2 | GraphRAG-Bench (arXiv 2506.05690, ICLR 2026): reranked RAG beats Microsoft GraphRAG on Novel Fact Retrieval (60.92 vs 49.29); Microsoft GraphRAG wins Complex Reasoning (50.93 vs 42.93) and Contextual Summarization (64.40 vs 51.30); indexing ~655k vs ~330k tokens (GraphRAG vs HippoRAG 2). | ✅ Table values verified. ICLR 2026 poster confirmed on the ICLR site (`https://iclr.cc/virtual/2026/poster/10007992`). Table 10: 654,673 vs 329,993 indexing tokens on one ~56k-token novel. Watch out: Microsoft GraphRAG *global* also uses ~331k tokens **per query**, an easily confused number. Repo licence MIT. | **No universal winner is assumed.** Results are always reported **per question category**, which is the lab's headline output. The vector baseline is **reranked** (avoids the strawman). |
| S3 | HippoRAG 2 (arXiv 2502.14802): NV-Embed-v2 dense retrieval beats Microsoft GraphRAG on MuSiQue (45.7 vs 38.5 F1) and HotpotQA (75.3 vs 68.6). | ✅ Table 2 (Llama-3.3-70B reader). ICML 2025. | Strong dense baselines matter. Our laptop-scale embedder (bge-small) is weaker than NV-Embed-v2; this is stated as a limitation and offset with BM25 hybrid plus a cross-encoder reranker. HippoRAG 2's **personalised PageRank over an entity–passage graph** is adopted as a *transparent, self-implemented* retrieval option in the hybrid arm (the official package is stagnant; see T8). |
| S4 | ORAN study (arXiv 2507.03608): Hybrid GraphRAG +8% factual correctness, GraphRAG +11% context relevance, both +4% faithfulness over vector RAG. | ⚠️ Misframed. These are **absolute score-point** gaps against **different baselines**: factual correctness Hybrid 0.58 vs GraphRAG 0.50 vs Vector 0.48 (the +8 is over GraphRAG; over Vector it is +10); context relevance "GraphRAG outperforms Hybrid GraphRAG by 11%" (over Vector only +5); faithfulness 0.59 vs 0.55. | Cited in Related Work only with the corrected wording. Also shows why we report **absolute differences with paired CIs** and name the comparator. |
| S5 | Sequeda et al. (data.world, arXiv 2311.07509): GPT-4 16.7% on SQL vs 54.2% with a KG; 0% vs 35.7–38.5% on high-schema-complexity questions. | ✅ Technical report (Nov 2023, no venue). Table cells 35.7% and 38.5%; the paper's prose says 38.7% for the latter (internal inconsistency; cite the table). | Motivates the KG arm's **schema-in-prompt** design (ontology classes, properties, domains and ranges in the prompt) and category (c) aggregation questions where structured querying should shine. Treated as a hypothesis to test, not an assumption. |
| S6 | LiteRAG (arXiv 2609.10239): GraphRAG DRIFT $0.7901/query and 142.04 s; LiteRAG ~$0.0003–0.0006/query. | ✅ with context: DRIFT figures are on **DistComp only** (on UltraDomain-Mix DRIFT is $3.93/q, 207.66 s). Unreviewed preprint (Sep 2026). | Microsoft GraphRAG **Global/DRIFT are out of budget** under the USD 20 cap (the lab's self-imposed API budget). Optional Microsoft GraphRAG runs are restricted to local search on a small subset, with community-summary cost reported separately. |
| S7 | Microsoft GraphRAG is "largely in maintenance mode as of October 2026". | ⚠️ The notice exists but dates from **14 Aug 2026** (commit "Add notice. (#2486)"). README: "largely in maintenance mode, and won't be accepting new PRs or implementing new features". Latest release v3.3.0 (2026-10-08), MIT, `requires_python >=3.11,<3.14`. | Python is pinned to **3.12** (compatible with every candidate tool). Microsoft GraphRAG is an *optional* comparison, never a core dependency. |
| S8 | LazyGraphRAG indexing costs 0.1% of full GraphRAG. | ✅ as a **vendor claim**: "LazyGraphRAG data indexing costs are identical to vector RAG and 0.1% of the costs of full GraphRAG" (Microsoft Research blog, 25 Nov 2024). Not peer-reviewed. | Not used as evidence; mentioned in Related Work as a vendor claim only. |
| S9 | Practitioner claims (TianPan: 0% vs 90% on aggregations; OG-RAG cuts hallucination by 40%; "GraphRAG costs 1000× to index"). | ❓ Blog posts with no underlying dataset named. | **Not cited.** These are exactly the claims this lab measures for itself. |
| S10 | No published benchmark isolates "definitional" queries as a category. | ❓ Absence claim; our own searches also found none, but absence cannot be proven. | Category (d) **definitional/taxonomy** questions are a deliberate contribution. *(Post hoc, D-027 A3: the pool's (d) asks labels, parents, children, siblings and crosswalks, so it is named "taxonomy and code lists"; no claim uses the word "definitional".)* Several are built on **two schemes that disagree** (World Bank theme taxonomy vs IATI/OECD Rio climate markers), so semantic or definition mismatch can be measured as a failure cause. |

## 3. Text-to-SPARQL: generation, validation, repair

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| Q1 | SPARQL-LLM ranked 1st of 8 in TEXT2SPARQL 2026 at ~$0.01/question by grounding prompts in endpoint schema, validating queries and feeding execution output back. | ⚠️ "ranks first overall among eight competing approaches" ✅ (arXiv 2610.13648). "$0.01/question" comes from the authors' earlier evaluation (arXiv 2512.14277). **No validation or execution-feedback loop**: the paper says there is "no agent loop". | Supports **schema-grounded prompting**. *Not* cited as evidence for repair loops. |
| Q2 | LAST-CQ (arXiv 2609.12746, Text-to-Cypher): 20.9% naive exact match; recovers 91.7% of single-pass failures over 2,471 queries and 6 backbones; raw error strings work about as well as LLM-synthesised hints; parallel sampling hurts 10–11%; LLM judge 9 points optimistic vs blind human labels. | ⚠️ All verified **except** the framing of 20.9%. It is not a naive baseline; it compares feedback types ("20.9% vs. 19.9% naive exact match"). | Directly supports the design choice to **retry once with the raw error message** and the decision **not** to use parallel sampling. The 9-point judge optimism supports **mandatory judge validation against human labels**. (Cypher, not SPARQL: cited as analogous evidence.) |
| Q3 | SchemaForge (arXiv 2508.01815): 64.18% execution accuracy on Spider4SPARQL (from 54.86%); +11.50 pp average; accepts empty answers only when every required predicate and type is in the WHERE clause and resolves against the schema. | ✅ | Our SPARQL validator adds an **empty-result admissibility check**: when a query returns nothing, check that every class and property it uses exists in the ontology and that domains and ranges are consistent before accepting "no answer". |
| Q4 | QRAKEN (arXiv 2610.08095): LLMs fail mainly at the data-model layer, not syntax. | ⚠️ Stated qualitatively ("the dominant failure mode … is not syntax but graph-grounded correctness"). No per-layer counts; small benchmark (CK25). | Our error taxonomy separates **syntax / unknown term / wrong data-model path / wrong filter or aggregation / correct query, wrong verbalisation**, and so *measures* this instead of assuming it. |
| Q5 | SAGA (arXiv 2607.14494): type and domain/range pruning improves F1 by 2.4–20.3 on Wikidata. | ✅ ("Relative to SPINACH … improves F1 by 2.4–20.3 points across the six datasets"; Freebase +0.2–11.2). | The validator checks **domain/range consistency** of triple patterns against the ontology, and the prompt lists domains and ranges. |
| Q6 | FAULT (ISWC 2026) provides an operator-level NL2SPARQL error annotation layer. | ❓ Not checked yet (Phase 5). | To be checked before use in the error taxonomy. |

## 4. Evaluation: hallucination, citations, judge validation

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| E1 | Agreement Metrics for LLM-as-Judge (arXiv 2606.00093): coding of abstentions shifts agreement by ~34 points (e.g. 0.73 → 0.87); report the 2×2 table and φ/MCC. | ⚠️ The 34-point spread is **0.874 (abstentions excluded) → 0.534 (abstention as a third verdict)**; 0.73 → 0.87 is only ~14 points. Recommendations are verified: "Always show the per-criterion 2×2 tables", "ϕ/MCC is the most direct", report human and judge base rates with every κ. | `acceptance.yaml` will **pre-register the abstention/invalid-output coding rule**. Judge validation reports the full 2×2 table, κ, φ/MCC and both base rates, not κ alone. |
| E2 | Citation faithfulness (arXiv 2607.20527): unsupported-citation rate swings ~3% → ~18% with verifier strictness; κ is depressed by the base-rate paradox; use negative-specific agreement and split-conformal calibration. | ✅ ("ranges from about 3% to about 18%"; the paper says "base-rate paradox"). | The **traceability verifier's strictness is fixed in pre-registration** (claim-to-source support rule written down before any run). Judge agreement on *unsupported* claims is reported as **negative-specific agreement**. Split-conformal thresholding is an optional extra if the human-labelled sample is large enough. |
| E3 | The κ paradox. | ✅ Original statistics references: Feinstein & Cicchetti, *J Clin Epidemiol* 1990;43(6):543–549, doi:10.1016/0895-4356(90)90158-L; Cicchetti & Feinstein, ibid. 551–558, doi:10.1016/0895-4356(90)90159-M (positive/negative specific agreement). | Cited as the methodological basis for E1/E2, rather than the 2026 preprints alone. |
| E4 | A faithfulness judge that agrees with humans still certifies wrong answers when the retrieved context is wrong (Preprints.org, Nov 2026). | ❓ Preprint not opened yet. The principle is uncontroversial and also follows from S1. | **Correctness, faithfulness/traceability and refusal are scored separately** (never faithfulness as a proxy for correctness). |
| E5 | AI Evals blog: calibrate judges on ≥100 human labels toward ≥0.90 TPR/TNR. | ❓ Blog guidance, not evidence. | The evaluation design already requires validation against human labels; the target sample size is set in pre-registration with a power/CI-width rationale, not from this blog. |

## 5. Access control and leakage

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| A1 | Retrieval Pivot Attacks (arXiv 2602.08668): metadata-prefiltered vector RAG RPR = 0.0; KG with app-layer RBAC RPR = 0.95 on benign queries via shared-entity pivots; per-hop authorisation (the paper's defence "D1") gives RPR = 0 with negligible latency. | ✅ with caveats. RPR = "fraction of evaluation queries whose context contains at least one sensitive item"; Leakage@k = "number of unauthorized items in the context". 0.954 = 334/350 benign queries, caused by 40 shared entities, under a **synthetic tenant-label model** (not production RBAC). D1 "re-checks access control predicates on every node reached during graph expansion", adds <1 ms, but is "functionally equivalent to disabling entity traversal". | **Adopted RPR and Leakage@k** alongside the grounded-qa-lab leak metrics (context / citation / answer leak). Enforcement is **at retrieval**, not in the prompt: restricted documents and fields live in **separate named graphs**, vector search is metadata-prefiltered, and graph expansion is filtered per hop. Unlike D1, we also measure the **utility cost** of the filter (accuracy for authorised roles). A prompt-only ACL is run as a negative control. |
| A2 | arXiv 2612.15113: prompt-level authorisation leaks 2.38–9.23% single-turn and up to 71.92% over 50 turns. | ❌ Misattributed. 9.23% is the *vanilla* condition; 2.38% is one directive variant; **71.92% is an ablation of the authors' own method**, not a prompt-level baseline. Correct prompt-level 50-turn figure: Policy Refresh 74.91% (Qwen3-8B). | Cited (if at all) only with the corrected figures. Multi-turn leakage is **out of scope** (single-turn questions). |

## 6. Tools

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| T1 | Oxigraph/pyoxigraph: Apache-2.0/MIT, SPARQL 1.1, embedded Python, no OWL reasoning, optimiser immature. | ✅ pyoxigraph 0.5.14 (2026-12-09), MIT OR Apache-2.0, SPARQL 1.1 Query/Update/Federated, TriG/N-Quads, abi3 Windows wheels. README: "SPARQL query evaluation has not been optimized yet"; no reasoner. | **Chosen triple store** (embedded, no JVM, identical on Windows and Ubuntu CI). With no reasoner, the inferences we need (shortcut properties, superclass types, labels) are **materialised by rules** and tested; SKOS hierarchies are traversed with property paths (`skos:broader*`). Fine at our scale (~10⁵–10⁶ triples). |
| T2 | Jena Fuseki: mature, heavier JVM. | ✅ Fuseki 6.3.0, Apache-2.0, "Jena6 requires Java 21". | Rejected as the default (JVM plus Docker in CI). May be offered later as an optional profile for anyone wanting a SPARQL HTTP endpoint with a UI. |
| T3 | rdflib for tests; pySHACL licence and version unverified. | ✅ rdflib 7.6.0 (BSD-3); pySHACL 0.40.2 (Apache-2.0), SHACL-SPARQL and SHACL-AF "status-complete". | pySHACL validates shapes (including SPARQL-based constraints such as "sector shares sum to no more than 100.5"). |
| T4 | Splink: unsupervised Fellegi–Sunter on DuckDB, interpretable, actively maintained. | ✅ but the **current major is 5.0.0** (2026-09-18), not 4.x. MIT, DuckDB backend, very active. Built-in label evaluation: `accuracy_analysis_from_labels_table` (ROC / PR / threshold selection). | **Chosen** for ER, layered after deterministic ID crosswalks. Pin Splink 5.x. Precision/recall against our gold set are computed in our own tested scoring code (`kglab.er_eval`), not with Splink's built-in analysis: that treats the labelled pairs as a simple random sample, and ours is stratified, so its unweighted figures would be biased (D-010). |
| T5 | Splink F1 0.728 on DBLP-ACM vs RecordLinkage 0.923 (dev.to comparison). | ❓ The benchmark was written by the author of a competing tool (GoldenMatch). Not independently verified. | Not cited as evidence. Our ER quality is measured on our own gold set. |
| T6 | RecordLinkage unmaintained since July 2023; Dedupe unstable. | ✅ RecordLinkage last release 0.16 (2023-07-20, PyPI). Dedupe last release 3.0.3 (2024-08-15). "Unstable" not verified. | RecordLinkage rejected (unmaintained). Dedupe rejected (active-learning labelling loop is awkward for reproducible CI). |
| T7 | Microsoft GraphRAG: see S7. | | Optional only. |
| T8 | HippoRAG 2 / LightRAG recommended. | ⚠️ HippoRAG repo MIT but stagnant (PyPI 2.0.0a4, Jun 2025). LightRAG 1.5.8 (Nov 2026), MIT, active. | Implement a **transparent PPR-based hybrid** ourselves (small, testable) rather than depend on HippoRAG's alpha package. LightRAG is a possible optional comparison if budget allows. |
| T9 | *(not in report)* Embeddings and rerankers. | ✅ fastembed 0.10.0 (Apache-2.0) ships `BAAI/bge-small-en-v1.5` and cross-encoders `Xenova/ms-marco-MiniLM-L-6-v2` (Apache-2.0) and `BAAI/bge-reranker-base` (MIT). **Avoid `jina-reranker-v2-base-multilingual` (CC BY-NC 4.0).** bm25s 0.3.17 is MIT. | Vector arm: bge-small + bm25s hybrid + MiniLM cross-encoder, model revisions pinned. |
| T10 | *(not in report)* Mutation testing on Windows. | ✅ mutmut 3.9+ "Run natively on Windows" (spawn-based); 3.10.0, BSD-3. | Considered; the lab uses a small hand-written mutant list (`scripts/logic_mutation.py`) instead, run in CI on Ubuntu. |
| T11 | *(not in report)* gitleaks. | ✅ v8.30.1, MIT, standalone Windows zip. | Pre-push secret scan (needs installing locally). |
| T12 | *(found in Phase 1)* Tool behaviour that shaped the ontology. | ✅ Checked in this repo's tests: (1) pySHACL treats `sh:datatype` strictly, so a Turtle integer (`xsd:integer`) fails `sh:datatype xsd:nonNegativeInteger`; (2) a `sh:severity` on a `sh:SPARQLConstraint` is ignored, because severity comes from the shape (as in the SHACL spec); (3) rdflib 7.6.0's SPARQL parser raises `TypeError` on a bare negative decimal (`-1.00`) and mishandles `DELETE WHERE` with `GRAPH ?g`. | (1) Offsets and pages are `xsd:integer`, with bounds enforced by `sh:minInclusive`. (2) The source-data warnings sit on their own node shape. (3) Tests use typed negative literals and `DELETE … WHERE`; the parser bug is a candidate upstream report. |

## 7. Ontologies and standards (Phase 1 input)

| # | Report claim | Verdict and original source | Design influence |
|---|---|---|---|
| O1 | No maintained official IATI RDF/OWL ontology exists; publish a minimal schema mapped to IATI 2.03 plus SKOS codelists. | ❓ Absence claim (only the legacy 2013-era IATI linked-data work was found). | We publish our own small ontology and **reuse IATI codelists as SKOS concept schemes**. |
| O2 | IATI codelists reusable. | ✅ Codelist **data** is CC BY 4.0, attributed as "IATI Standard (http://iatistandard.org/)"; repo code MIT; "the license does not apply to descriptions on externally sourced codelists" (`https://github.com/IATI/IATI-Guidance/blob/master/en/license.rst`). The DAC 5-digit Sector list is an OECD-sourced "Replicated" list. | Codes and IATI-provided names are reused with attribution. **OECD-sourced long descriptions are not copied** until the OECD terms are verified (the OECD terms page returned 403 to our checks). |
| O3 | W3C ORG, PROV-O, DCAT, SKOS; Dublin Core and PROV-O "unverified". | ✅ ORG (REC 2014), PROV-O (REC 2013), SKOS (REC 2009), DCAT 3 (REC 2024) under the W3C document licence; **DCTERMS is a DCMI Recommendation (2020) under CC BY 4.0.** | All five reused: `org:` for organisations and roles, `prov:` for lineage, `dcterms:`/`dcat:` for document metadata, `skos:` for code lists. |
| O4 | FIBO: import selected FBC/LOAN/BE modules only. | ✅ FIBO is MIT (`master_2026Q3`). `CreditFacility` sits in FBC/DebtAndEquities/Debt, not LOAN. | **We disagree with importing FIBO** (see §8). Optional `skos:closeMatch` alignment triples only. |
| O5 | *(not in report)* ISO 3166 country IRIs. | ⚠️ ISO restricts redistribution of the standard. The EU Publications Office **Country authority table** (v20261209-0, "correlated with ISO 3166", alpha-3) is published under the European Commission reuse notice (Decision 2011/833/EU). Confirmed in the dataset metadata (`https://data.europa.eu/api/hub/search/datasets/country`: licence id `COM_REUSE`, resource `http://data.europa.eu/eli/dec/2011/833/oj`); the dataset page `https://op.europa.eu/en/web/eu-vocabularies/dataset/-/resource?uri=http://publications.europa.eu/resource/dataset/country` (version 20261209-0) shows License: "European Commission reuse notice" (checked 2026-12-14). ❓ The decision text was **not verified**: both EUR-Lex URLs returned an empty HTTP 202 to an automated fetch, and were not retried by other means (D-005). UN M49 states no licence and has no RDF. | Country IRIs reference the EU Publications Office authority table; ISO alpha-2/alpha-3 codes are kept only as literals. Only the IRIs (as identifiers) and country names are used; the table itself is not redistributed. Attribution is given as the reuse notice asks. |
| O6 | RDF/OWL + SHACL as the canonical store rather than an LPG. | ✅ Agree (reasoning in `docs/ONTOLOGY.md` §5). FalkorDB SSPLv1 licence claim not checked (not relevant). | Decision record "RDF vs labelled property graph" in `docs/ONTOLOGY.md` (Phase 1). |

---

## 8. Where the lab departs from the report

1. **FIBO import.** The report recommends importing selected FIBO modules. FIBO models commercial credit agreements in great depth, but sovereign development lending (IDA credits, grants, results-based financing, co-financing) maps onto it only loosely. Oxigraph has no reasoner, so imported axioms would be decoration that bloats the schema shown to the LLM in the KG arm (prompt tokens) without adding answerable facts. **Decision:** a small domain ontology plus optional `skos:closeMatch` alignments to FIBO and IATI terms, documented as a rejected alternative.
2. **Microsoft GraphRAG as a main arm.** The report's own cost table shows Global/DRIFT search is unaffordable at a USD 20 cap, the project is in maintenance mode, and it does not support Python 3.14. **Decision:** a transparent self-implemented hybrid (router plus PPR graph expansion plus chunk retrieval) is the main hybrid arm. Microsoft GraphRAG local search on a small subset is optional and budget-gated.
3. **The IATI Datastore as the access route.** It needs a key and its exploratory tier is 100 calls/week. The Bulk Data Service is keyless, cached and carries per-file licences and hashes. **Decision:** bulk data.
4. **Document redistribution.** The report treats IATI-linked documents from open publishers as redistributable. The IATI licence covers the metadata, not the linked PDFs (AfDB/EBRD/ADB document terms are non-commercial or unstated). **Decision:** three-tier document policy (open / local-use / link-only; §1, row D14).
5. **Blog-sourced numbers.** About a third of the report's quantitative claims rest on blogs or vendor posts (TianPan, Beri, DigitalSense, AlgoMindset, 360 Digital Transformation, dev.to). These are not cited. Where a blog pointed to an original paper, the paper was checked instead.
6. **Misattributed numbers** (A2, E1, S4, Q1, Q2 framing). Corrected above; anything cited later uses the corrected value.

## 9. Common-mistakes checklist

From the report's §7 "common evaluation mistakes", plus items added here (marked +).

| # | Mistake to avoid | Guard in this lab | Status |
|---|---|---|---|
| M1 | Using faithfulness as a proxy for correctness | Correctness, traceability and refusal scored separately; pre-registered | Design noted |
| M2 | Accepting silent empty or underspecified SPARQL | Validator: syntax, allowed terms, domain/range, LIMIT, empty-result admissibility; validity rate reported | Design noted. Phase 1: CQ09 fixes "empty result ≠ error"; shortcut layer (ONTOLOGY R2) keeps generated queries short |
| M3 | Unvalidated judge scores or raw κ on skewed labels | Human-label validation; 2×2 table, κ, φ/MCC, base rates, negative-specific agreement; abstention coding pre-registered | Design noted |
| M4 | Strawman baselines or unbounded DRIFT/Global runs | Reranked hybrid dense+BM25 baseline; no Global/DRIFT; per-run cost estimate under a hard USD 20 cap | Design noted |
| M5 | Redistributing non-commercial or unverified content | Per-file licence filter (row D8); three-tier document policy (row D14); exclusions listed in `DATA_SOURCES.md` | **Applied.** Phase 1: SHACL rule `Chunk-noTextUnlessOpen`, plus the non-redistribution policy (DATA_SOURCES §2a, D-001) |
| M6+ | Personal data in the corpus | World Bank fields are never requested (`fl=` allow-list); IATI `contact-info` dropped by the normaliser (row D3b) | World Bank allow-list tested; IATI test pending its normaliser |
| M7+ | Template leakage: retrieval wins on question wording | Paraphrase split (Phase 3) | Pending Phase 3 |
| M8+ | Tuning on the test split | Dev/test split; test run once after `prereg-v1` tag | Pending Phase 3 |
| M9+ | Unpinned models and indexes | Model ids/revisions, embedding model, chunking params and package versions pinned; responses cached as JSONL | Pending Phase 2/4 |
| M10+ | Lumping latency or cost across modes | Retrieval, generation, indexing and community-summary cost and latency logged separately | Pending Phase 4 |
| M11+ | Scoring the KG arm against its own pipeline | QA gold derived from hand-verified ER links, not Splink output (D-007) | Design noted (D-007) |

## 10. Key findings, and the gap this lab fills (Phase 0 summary)

**What the verified evidence says.** No grounding approach wins everywhere. Reranked dense retrieval beats
Microsoft GraphRAG on single-fact retrieval and handles unanswerable questions far better (null-query accuracy
96.01 vs 19.27, Han et al., arXiv 2502.11371; 60.92 vs 49.29 on fact retrieval, GraphRAG-Bench, ICLR 2026).
Graph methods win on complex reasoning and summarisation (50.93 vs 42.93; 64.40 vs 51.30, same benchmark).
Querying a knowledge graph instead of raw relational tables raised GPT-4 accuracy from 16.7% to 54.2% on enterprise
questions (Sequeda et al., arXiv 2311.07509). On the security side, graph expansion can leak restricted content
that a metadata-prefiltered vector index does not (RPR 0.95 vs 0.0 in a synthetic tenant setting, arXiv 2602.08668).

**The gap.** These studies each test one side of the problem: GraphRAG benchmarks use text-only corpora with no
authoritative graph (2502.11371, 2506.05690), while KG-QA studies test executable queries with no long-form documents
(2311.07509). Earlier IATI linked-data work (VU Amsterdam, ~2013) built a triple store but evaluated no LLMs.
This lab runs **vector RAG, LLM-written SPARQL and a hybrid on the same facts**: a SHACL-validated RDF graph
built from several sources with measured entity resolution, plus the project documents those facts come from.
Results are reported **per question type** (including taxonomy and code-list questions where two taxonomies
disagree, and unanswerable questions; *"definitional" renamed post hoc, D-027 A3*) with pre-registered thresholds, access-control leakage and judge validation. We found no
published benchmark doing this in the sources we checked, though absence cannot be proven.

Sources: `https://arxiv.org/html/2502.11371`, `https://arxiv.org/html/2506.05690`,
`https://iclr.cc/virtual/2026/poster/10007992`, `https://arxiv.org/abs/2311.07509`, `https://arxiv.org/html/2602.08668`,
IATI linked data: `https://link.springer.com/doi/10.1007/s13740-014-0048-2` (not yet opened; to be verified before
citing in Phase 5). A full Related Work section follows in `docs/METHODOLOGY.md` (Phase 5).

## 11. Implementation findings (Phases 1–2)

Facts found while building, each checked by a reproduction rather than taken from documentation.

**F1. Oxigraph stores derived integer types as `xsd:integer`.** In pyoxigraph 0.5.14, a literal loaded as
`"5"^^xsd:nonNegativeInteger` reads back as `"5"^^xsd:integer`. A SHACL `sh:datatype xsd:nonNegativeInteger`
constraint therefore passes on the raw data and fails after a store round trip. The shapes use `xsd:integer`
with `sh:minInclusive 0` instead, and a test validates the materialised store, not only the input
(CHANGELOG 0.2.0).

**F2. pyoxigraph has no reasoner.** Entailments the lab relies on (shortcut properties, superclass types, labels)
are materialised by SPARQL CONSTRUCT rules (`ontology/rules/`) into a separate `inferred` graph that is rebuilt
on every run. Rebuilding, rather than adding, is required because a rule uses negation (`shortcut-theme.rq`,
`FILTER NOT EXISTS`), so a conclusion can become false when the data changes.

**F3. World Bank `themedata` is a repeated, delimited string.** Measured on the cached Projects API pages for
the 13 study countries (2,909 projects):
- `themedata` is either absent (1,289 projects) or a single string (1,620), not a JSON list;
- the string holds records of 7 `$`-separated fields (theme code, theme name, percent, level-1 code and name,
  level-2 code and name), separated by commas. Theme names can themselves contain commas ("Water Institutions,
  Policies and Reform"), so records are split only at a comma followed by a six-digit code and `$`;
- records repeat: 209.3 MB of `themedata` holds 1.35 MB of distinct records, and one project (P041887) repeats
  a record 1,557 times. This is 85% of the 246 MB World Bank cache;
- no project gives one theme code two different percentages, so exact de-duplication loses no information.
The raw pages are kept as fetched (the cache is checksummed and never rewritten); the normaliser de-duplicates.

**F4. OWL 2 DL profile.** ROBOT 1.9.8 `validate-profile --profile DL` passes on ontology 0.2.0; 0.1.0 had 41
profile violations. The ROBOT `report` gives 0 errors, 96 `missing_definition` warnings (an OBO convention,
`IAO:0000115`; this ontology defines terms with `rdfs:comment`) and 4 `missing_superclass` notes, for the n-ary
relation classes `Participation`, `Financing`, `Classification` and `Milestone`, which have no standard
superclass. CI runs both checks.


**F5. World Bank field formats.** Measured on the 2,909 cached World Bank projects; every rule is enforced by the
normaliser (`src/kglab/normalise/worldbank.py`) and pinned by a test. `scripts/profile_worldbank.py` reproduces
the counts:
- dates come in two forms: `boardapprovaldate` is ISO 8601 at UTC midnight, `closingdate` is US
  `M/D/YYYY 12:00:00 AM`;
- amounts are strings with thousands separators; a zero financing line can be written `.00`;
- financing-plan lines (`fincr_usd_amt`) are in the currency named in `fincr_curr_id`, **not** US dollars as the
  field name suggests: 874 projects have a line in another currency (914 lines in XDR, others in 20 more codes,
  including `XXF`, which is not an ISO 4217 code);
- theme records give the theme's level-1 and level-2 ancestors, with `NA` for a level the theme lacks (of the
  15,516 de-duplicated project-theme records, 6,774 lack a level-2 ancestor and 170 lack both); two records have an empty theme name;
- sector shares: see decision D-008;
- 8 of 8,100 text fields contain U+FFFD, a replacement character from an upstream encoding error; text is kept
  as published.
- free text can name staff although the personal fields are never fetched: four development objectives say
  "Mr. <name> is the co-task leader of this project" (three of them in scope), and one implementing agency is a
  person. The sentence is dropped whole (`src/kglab/normalise/privacy.py`); the IATI normaliser applies the
  same rule, which removes one EBRD sentence naming a private sponsor. Nothing else matches the rule.
All 2,909 records normalise without error.

**F6. IATI activity formats.** Measured on every cached activity of the four IATI publishers (5,562 activities,
IATI 2.01 and 2.03); every rule is enforced by the normaliser (`src/kglab/normalise/iati.py`) and pinned by a
test. `scripts/profile_iati.py` reproduces the counts:
- **ADB publishes one activity per loan or grant** (`XM-DAC-46004-35242-013-LN2188`), so one ADB project has
  several activities: the 557 in-scope activities belong to 388 ADB projects. The normaliser keeps the project
  number so they can be grouped;
- **text is escaped twice** by three publishers: titles and descriptions carry `&amp;amp;` (EBRD 116 activities,
  GCF 15) or `&amp;apos;` (ADB 909). Narratives are decoded once more, for an allow-list of entities only, so
  "R&DD;" in an ADB title stays as written;
- **a DAC5 sector code can repeat** within one activity (39 ADB activities: `43060` at 33% and at 34%), because
  ADB maps its own finer sectors to DAC codes. Repeated shares are added; after that, the sector shares of every
  activity sum to 100. A single sector without a percentage (all of AfDB's, 897 of ADB's) has the whole activity;
- **currencies differ by publisher**: AfDB reports transactions in XDR (Special Drawing Rights), EBRD in EUR,
  ADB and GCF in USD, with 134 ADB transactions in KZT. ADB has negative transaction values (171 in scope:
  reversals), which the normaliser keeps; the ontology nets them per flow type;
- **AfDB multinational activities name only a region** (`298`, Africa) and no country: 840 of 1,702, all out of
  scope, since no study country can be read from them;
- **policy markers**: of the in-scope activities, only GCF's carry an OECD Rio marker (vocabulary 1, code 6 or 7)
  as significant or principal, and all 40 do. ADB's markers are free text under vocabulary 99 and are not
  mapped. Climate questions therefore rest on World Bank themes and GCF markers;
- **ADB names no funding organisation** (all 557 in-scope activities). It names itself as accountable (role 2)
  and as the `provider-org` of every commitment transaction (530 activities; the other 27 have no commitment).
  The builder takes the funder from the commitment providers where no funding organisation is named (D-009);
  AfDB, EBRD and GCF always name one;
- **contact details appear in all four publishers' data** (`contact-info`, 5,510 activities). The normaliser never
  reads `contact-info`, `location` or `result`; a test checks that no text from them survives normalisation;
- AfDB titles are bilingual (1,484 activities, English and French); English is taken.
All 5,562 activities normalise without error; 889 are in scope.
