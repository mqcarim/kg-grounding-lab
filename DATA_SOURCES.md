# Data sources, licences and attribution

The licence checks were made on **2026-12-14**; the verification trail (URLs and exact quotes) is in
[docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md) §1. *Revised 2026-12-16:* §2a (the public chunk list of the open
deposit, D-021, and the stated licence risk) and §4 (the document corpus as built, D-015); no licence was
re-checked.

**Inclusion rule.** A source is used only if its terms **explicitly** allow reuse: a named open licence (CC BY,
CC0, ODC-BY, PDDL, UK OGL) or an explicit written reuse grant. If the terms are unclear, the source is excluded.
For IATI the rule is applied **per file**, using the licence each publisher declares.

**What goes into git.** Fetch code and the SHA-256 manifest of every raw file (both committed now); as each
phase lands, a small sample, normalised tables and derived RDF from the open-licensed structured data, and the
benchmark (questions, gold answers, cached model responses). Raw bulk data and **all project-document text** stay
in a local cache (`data/raw/`, gitignored). See §2a.

## 1. Licence table

| Source | Access method | Licence / terms (verified) | Attribution we display | Structured fields used | Documents | Status |
|---|---|---|---|---|---|---|
| **World Bank Projects & Operations** | Projects API v2 `https://search.worldbank.org/api/v2/projects` (JSON, no key, `rows≤500`) | **CC BY 4.0.** Data Catalog dataset 0037800: "This dataset is licensed under Creative Commons Attribution 4.0" (harvest source = the Projects API). Terms of Use for Datasets: CC BY 4.0 "with the additional terms below" (attribution format, no endorsement, no logo use, arbitration clause) | "The World Bank: Projects & Operations: World Bank Projects API (search.worldbank.org/api/v2/projects), accessed <date>. Licensed under CC BY 4.0; terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets" | id, name, country, region, status, approval and closing dates, commitment amounts (IBRD/IDA/grant), lending instrument, sectors and major sectors (with %), themes (3 levels, with %), borrower, implementing agency, environmental assessment category | Via the WDS API (next row) | **IN** |
| **World Bank Documents & Reports** | WDS API v3 `https://search.worldbank.org/api/v3/wds` (JSON metadata; `.txt` and `.pdf` URLs per document) | **No explicit licence.** D&R FAQ: "All reports in the D&R site are for public use." General site terms: "you may make non-commercial uses thereof, but you may not make any derivative work or commercial use". The WDS API has no rights field (all 47 fields checked); sample PAD/ICR texts contain no licence statement | "The World Bank Group authorizes the use of this material subject to the terms and conditions on its website, https://www.worldbank.org/ext/en/legal/terms-conditions" | id, doc type, date, language, title, report number, project ids, page and text URLs (the API always adds `entityids`, `guid`, `pdfurl` and `abstracts`, which stay in the raw cache and are not read; author fields are never requested) | PAD, PID, ICR, ICR Review, Program Document, Project Paper; `.txt` available for almost all | **Local-use tier** (D-001; see §2 and §2a). Fetched and indexed by `kglab documents` (D-015) |
| **Asian Development Bank (ADB)**, IATI | IATI Bulk Data Service `https://bulk-data.iatistandard.org/asdb/<file>.xml` (41 publisher files, ≈288 MB in total, of which 9 are fetched) | `cc-by` (all 41 files). ADB terms: project data "may be copied, downloaded, distributed, adapted … for commercial and noncommercial purposes at no cost", attribution required | "Contains data from the Asian Development Bank (ADB), published via IATI under CC BY." | identifier (+ ADB project number), title, description, status, dates, participating orgs and roles, recipient country, location (point), DAC sectors (with %), transactions (commitments/disbursements), policy markers, document links | Document **links** only (RRP, PCR, …) | **IN** (data). Documents link-only: no licence statement on the documents themselves |
| **African Development Bank (AfDB)**, IATI | Bulk Data Service `…/afdb/<file>.xml` (57 publisher files, ≈168 MB, of which 7 are fetched) | `cc-by` (all 57 files). AfDB *website* terms are non-commercial, so they do not apply to the IATI data, but they do apply to linked documents | "Contains data from the African Development Bank Group, published via IATI under CC BY." | as ADB, plus co-financier orgs (role 1, e.g. OPEC Fund, EIB, World Bank), currency `XDR` (UA) | Document **links** only | **IN** (data). Documents link-only |
| **EBRD**, IATI | Bulk Data Service `…/ebrd/ebrd-activity.xml` (14 MB, 2,368 activities) | `odc-by` (2/2 publisher files; one, `ebrd-activity`, is used). EBRD *website* terms are non-commercial | "Contains data from the European Bank for Reconstruction and Development, published via IATI under the Open Data Commons Attribution License (ODC-BY 1.0)." | as ADB | Document **links** only | **IN** (data). Documents link-only |
| **Green Climate Fund (GCF)**, IATI | Bulk Data Service `…/gcf/gcf-activities.xml` (350 activities) | `cc-zero` | Courtesy credit: "Contains data from the Green Climate Fund (CC0)." | as ADB. **Accredited entities** (ADB, AfDB, World Bank, EBRD, UNDP, …) as implementing orgs; Rio climate markers | Link to GCF project page | **IN**. Gives natural co-financing and entity-resolution links across the banks |
| **IATI code lists** (Sector, OrganisationType, ActivityStatus, FinanceType, Currency, PolicyMarker, DocumentCategory, …) | `https://github.com/IATI/IATI-Codelists`, `…-NonEmbedded` | CC BY 4.0: "attribute as 'IATI Standard (http://iatistandard.org/)'". Excludes "descriptions on externally sourced codelists" | "Code lists: IATI Standard (http://iatistandard.org/), CC BY 4.0." | codes and names, converted to SKOS | – | **IN**. OECD-sourced long descriptions not copied |
| **Country authority** | EU Publications Office `http://publications.europa.eu/resource/authority/country` | "European Commission reuse notice" (licence field on the Publications Office dataset page, checked 2026-12-14; it refers to Decision 2011/833/EU, whose text could not be fetched: EUR-Lex returned an empty response to automated access) | "Country authority table © European Union, Publications Office." | country IRIs (ISO alpha-2/alpha-3 kept as literals) | – | **IN** (identifiers and names only; the table is not redistributed) |
| IDB Open Data | CKAN `data.iadb.org` | CC BY 4.0 (`idb-projects-dataset`) | – | – | – | **Eligible, not in scope** (no regional overlap; alternative region) |
| World Bank IATI feed (`worldbank`) | Bulk Data Service | `other-at` (148/148 files): no named licence | – | – | – | **OUT** (World Bank data comes from its own CC-licensed API instead) |
| IDB IATI, EIB IATI, IFAD IATI | Bulk Data Service | `other-at` | – | – | – | **OUT** (unclear terms) |
| AIIB | website list only | "© AIIB. CC BY-NC-ND 3.0 IGO" | – | – | – | **OUT** (non-commercial, no derivatives) |
| EIB website / open-data page | website | "may not … create derivative works … without the express prior written permission of EIB" | – | – | – | **OUT** |
| IATI Datastore API | `api.iatistandard.org` | free key; exploratory tier "5 calls/minute up to … 100 calls/week" | – | – | – | **Not used** (Bulk Data Service is keyless and cached) |

### Excluded fields (personal data)

Public records still contain personal data:

- **World Bank Projects API:** personal fields (`teamleadname`, `teamleademail`, `teammemfullname` and related
  staff identifiers) are **never requested**: every call names its fields with `fl=`, a test keeps the field
  allow-list and the personal-field deny-list disjoint, and the normaliser reads only allow-listed fields.
- **IATI (ADB, AfDB, EBRD, GCF):** the raw XML is cached locally as published. The IATI normaliser reads only the
  elements it names, so the `contact-info` element (`person-name`, `email`, `telephone`, `mailing-address`) is
  never read; a test checks that none of its values reaches the normalised tables, and sentences of free text
  that name people are dropped (`kglab.normalise.privacy`).

## 2. Document policy

**Finding:** no development-bank *project document* (World Bank PAD/PID/ICR, ADB RRP/PCR, AfDB/EBRD project
pages, GCF funding proposals) carries an explicit open licence. All are publicly disclosed and may be used for
non-commercial purposes. GCF is the most explicit: "Materials may be copied, printed and downloaded for private study,
research and teaching purposes and for non-commercial purposes" (`https://www.greenclimate.fund/terms-and-conditions` ¶6).
But none permits redistribution or derivative works in the way CC BY does. Open-licensed World Bank material
(Open Knowledge Repository, per-item CC BY 4.0 / CC BY 3.0 IGO in `dc.rights`) consists of *publications*, not project documents.

Three-tier policy (decision record D-001 in [docs/DECISIONS.md](docs/DECISIONS.md)):

| Tier | Rule | Use in the lab | Committed to git |
|---|---|---|---|
| **Open** | The document carries an explicit open licence (e.g. OKR items with `dc.rights` = CC BY) | Indexed; gold spans may be quoted | Metadata, URL, checksum, licence; text in the small sample |
| **Local-use** | Publicly disclosed; site terms permit non-commercial use but no open licence (World Bank D&R project documents) | Fetched by script into the local cache, chunked and indexed **locally** for non-commercial research; **never redistributed** | Metadata, URL, SHA-256, licence statement, gold-answer **pointers** (document + character offsets) and gold answers written as *facts in our own words*; no document text |
| **Link-only** | Disclosed, but terms are non-commercial *and* the lab does not need the text (ADB, AfDB, EBRD project documents; GCF funding proposals, which are third-party authored) | `Document` node with URL and licence statement only | Metadata, URL |

Every document chunk keeps its document, and through it the source URL and licence, and its page or section
(PROV lineage); the SHACL shapes require this. Cached model answers (to be committed for offline replay) will cite by chunk id and keep any
verbatim quotation short (§2a).

The open-licensed structured data also contains free text: IATI `description` narratives (CC BY, ODC-BY, CC0) and
World Bank project abstracts (CC BY). These **are** redistributable. They form the *open text slice*: each field is an open-tier
document whose chunks carry their text in the graph (D-015), so CI rebuilds the chunking (and, in Phase 4,
indexing and retrieval) end to end without the local-use documents.

## 2a. Non-redistribution policy for local-use documents

**World Bank project documents are never committed to this repository or redistributed in any form.** They are
used for non-commercial research only. Anyone reproducing the lab will fetch them from the World Bank directly
with `kglab documents` (D-015), which checks each file against the committed SHA-256.

| Artefact | May contain | Must never contain |
|---|---|---|
| Document manifest (`data/manifests/documents.jsonl`) | cache key, URL, SHA-256, byte length, fetch date, licence statement | text |
| Document index (`data/documents/worldbank.jsonl`) | WDS id, project, type, title, date, page and text URLs, SHA-256, size, number of chunks and a digest of the chunk list | text; the chunk list itself is not in git (below) |
| Public chunk list (in the open deposit, D-021; not in git) | per chunk: document id, chunk id, character offsets, page, SHA-256 of the text; checked against the index's digests | text; section headings (they are the documents' own words) |
| Gold answers (category e) | document id + character offsets; the answer as a fact in our own words | copied passages |
| Retrieval run files | per question and stage: ordered chunk ids, scores | chunk text, chunk embedding vectors |
| Cached model responses | the answer, with citations as chunk ids and **verbatim quotes of at most 25 words each and 50 words in total per answer** | prompts containing passages (stored as chunk ids + template hash) |
| Cached judge / support verdicts | verdict, chunk ids, evidence as **char offsets** | verbatim evidence |
| Logs, test fixtures, SHACL reports, CI artefacts | – | any document text (fixtures use synthetic text) |

Enforcement. Built so far:
- The SHACL rules `kgs:Chunk-noTextUnlessOpen` (no text literal on a chunk whose document is not open-tier) and
  `kgs:Chunk-minimumSpan` (see `docs/ONTOLOGY.md`). The build writes no chunk of a local-use document at all.
- **`kglab overlap`** (D-015), run by the pre-commit and pre-push hooks (`.pre-commit-config.yaml`): it fails if
  any file git tracks or would track shares 12 words in a row with a cached local-use document. It skips the
  `quotes` field of cached model responses, which is capped separately (above). *Added with D-015, narrowing
  what it flags:* words that also occur in a string of the open tables (`data/normalised`, open-licensed: a
  project's objective often reappears in its appraisal document) and the titles in the document index (a
  title is the document's citation). CI has no corpus, so this check is **local-only**; the README says so.
  Its first run found one real overlap: the lab's definitions of the environmental assessment categories
  quoted the policy's wording, which also appears in appraisal documents. They were rewritten in the lab's own
  words.
- A document whose bytes changed upstream is not re-indexed: `kglab documents` fails closed (D-015).

Requirements for Phases 3–4, each to be tested when it is built:
- Quote caps will be checked when a cache record is **written**, and a record that fails will not be written.
- The RDF exporter will write only an allow-list of graphs.
- Chunk embeddings of local-use text will not be committed (embeddings are partly invertible); only question
  embeddings and ranked chunk ids will be.
- When a document's checksum has changed upstream (the fetcher already fails closed, above), the affected questions
  will be reported as not locally reproducible. The committed replay stays valid.

**Two tiers of reproducibility.** (1) *Exact replay* (planned): one offline command will reproduce every committed
number from the caches, on any machine, without document text. (2) *Full rebuild*: best-effort, because it depends
on the World Bank still serving byte-identical files.

**Personal data in documents.** PADs and ICRs name staff, officials and consultants. No benchmark question or gold
answer will target a person. Committed answers and judge outputs will be scanned for person names before they are
cached, with a test.

**Third-party model APIs.** Sending a chunk to a model provider is processing, not publication. It is still the
least defensible step, so local-use text will go only to providers whose own terms state no training on API inputs
and limited retention. Those terms will be recorded here, with URL and date, before the first paid run. If a provider's
terms cannot be verified, local-use documents run on local (Ollama) models only.

**Recorded: Anthropic, through the owner's Claude Code session** (2026-12-22, D-033; *post hoc*, see below).
The channel is a consumer Claude Max plan used through Claude Code; the owner reported on 2026-12-22 that the
"use my data to improve models" setting is off. Read on 2026-12-22:
- [Consumer Terms](https://www.anthropic.com/legal/consumer-terms) (effective 8 October 2025), section 4:
  Anthropic may use materials for training "unless you opt out of training through your account settings";
  even then, it will train on materials the user gives feedback on or that are "flagged for safety review".
- [Privacy Policy](https://www.anthropic.com/legal/privacy) (effective 10 December 2026), section 2: the same
  two exceptions (feedback on materials, or a safety flag).
- [The privacy centre's retention article](https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-personal-data)
  (dated 1 July 2026): with the setting off, chats and coding sessions are not used for future training.
- [The announcement of 28 August 2025](https://www.anthropic.com/news/updates-to-our-consumer-terms): it covers
  Free, Pro and Max "including when they use Claude Code"; with the setting off, the existing 30-day retention
  applies (the 30-day figure is from this announcement; it was not confirmed on the retention article). The
  retention article keeps flagged content up to 2 years and feedback 5 years.

So the channel meets the rule only conditionally: the terms allow training by default, and the no-training
condition rests on the owner's reported setting, which the lab has not verified. It holds while the setting
stays off, the sessions that process local-use text send no feedback or rating, and nothing is flagged; the
30-day retention is the limited retention. These are public policy pages, not a contract.

*Post hoc.* Claude models processed World Bank document text before this record:
- the maintainer tuned D-015's heading rule on fetched documents (40, then 300 after an independent review);
- the maintainer read heading names and a sample of 40 matched pairs from the local documents when building
  D-025's census of frame kinds ([evidence](docs/reviews/2026-12-16-feasibility-tool/frame-kinds-evidence.md),
  section 3);
- two Opus 5.5 readers judged the items of D-025's precision audit, and the maintainer checked four;
- a research agent read published World Bank documents of two vintages online for the same evidence paper.

This was contrary to D-001 item 9, which required this record first (the reason D-031 gives for not doing an AI
(f) audit). When the owner's setting was turned off is not recorded. No document text was found in D-029's
packs or in D-027's document check, which a script runs. The evaluated API tiers' terms are recorded in Phase
4, before any paid run.

**A stated risk: the reading of the World Bank's terms** (D-016 audit, finding 11). The site terms allow
non-commercial use "but you may not make any derivative work" (§1). Fetching and chunking locally, publishing
chunk offsets and text hashes (D-021), and (planned) answers in the lab's own words with short quotes rest on the
owner's reading that this is research use, not a derivative work; it is not a permission verified with the World
Bank. If the World Bank objects to any of it, the lab withdraws what it names (for example the chunk list or
cached quotes) rather than argue. The graph, the open tables and the open text slice do not depend on this
reading.

**Licence of this repository.** Apache-2.0 covers the code only. It grants no rights in any source data or
document, which remain under their original terms (§1).

## 3. Fetching etiquette

- At most 1 request per second per host, single-threaded, with a `User-Agent` that names the project and links to
  this repository (no email address).
- **No circumvention of access controls, ever.** A 401/403, a CAPTCHA, a login wall, a paywall, a robots.txt
  `Disallow`, or terms that forbid automated access are all treated as a block. Blocked sources are recorded as
  *unverified* or skipped, never retried by other means: no user-agent spoofing, no proxies or IP rotation, and no
  mirrors or archive copies used to get around a block. The fetcher records every block (URL, status, reason,
  time), reports the source as not fetched and never retries it; tests cover this. Persisting blocks to the
  manifest is planned.
- `429` and `Retry-After` are honoured with a capped number of retries. robots.txt (`Disallow`, `Crawl-delay`) is
  checked for every host before fetching.
- IATI data comes from the **Bulk Data Service cache**, not publisher servers. The manifest records each file's
  licence and our SHA-256; the bulk index (with each file's `hash` and `licence_id`) is cached beside it.
- Raw responses are cached once: a re-run requests only what is missing, and `--offline` forbids any request and
  fails on anything missing.

## 4. Scope (D-002)

**13 countries in 3 regions, 3 sectors, projects approved or started from 2000 onward.** Each region is covered by
**at least two sources**, which creates the cross-source entity-resolution and co-financing cases the lab needs.

| Region | Countries | Sources overlapping |
|---|---|---|
| Eastern Africa | Kenya, Tanzania, Uganda, Ethiopia, Rwanda | World Bank + AfDB + GCF |
| South Asia | Bangladesh, Nepal, Sri Lanka, Pakistan | World Bank + ADB + GCF |
| Central Asia | Uzbekistan, Kyrgyz Republic, Tajikistan, Kazakhstan | World Bank + ADB + EBRD + GCF |

**Sectors:** Energy (WB major sectors LX and historic PX; DAC 230xx–236xx), Water supply, sanitation and water
resources (WX; DAC 140xx), Transport (TX; DAC 210xx).

Climate adaptation/mitigation is used as a **cross-cutting definitional dimension**, not a fourth sector.
World Bank theme codes and IATI/OECD Rio markers classify "climate" differently, which is exactly what
category (d) questions need.

| Source | In-scope projects | Basis |
|---|---|---|
| World Bank | **515** | measured: all 2,909 projects in the 13 countries, filtered (not dropped, approved 2000 or later, LX/PX/WX/TX), with sector codes as set in D-008 (`scripts/profile_worldbank.py`) |
| ADB | **557** activities (**388** ADB projects) | measured: ADB publishes one activity per loan or grant; the ADB project number in the identifier groups them (`scripts/profile_iati.py`) |
| AfDB | **158** | measured: 840 multinational activities name only a region (Africa), never a country, and fall out of scope |
| EBRD | **134** | measured: 4 Central Asian countries × 3 sectors |
| GCF | **40** | measured: 13 countries × 3 sectors (38 energy, 9 transport; one activity can be in both) |
| **Total** | **1,404 project records** (1,235 if ADB loans are grouped) | plus an estimated 1,000–1,500 organisation mentions resolving to a few hundred canonical organisations |

The Phase 0 estimates for the IATI sources (ADB ≈ 500–550, AfDB ≈ 180–280, EBRD 135, GCF ≈ 70) came from quick
probes. They are replaced above by the counts of the normaliser and the scope filter, run over every cached
activity; the scope itself (`config/scope.toml`) is unchanged.

To enlarge the corpus beyond about 1,500 projects, the cheapest lever is to drop the year filter for the World Bank
(+330 projects, older and sparser records) or to add agriculture/irrigation as a fourth sector (+~600).
**Decision: keep the 3-sector core (~1,500)**, since quality of the gold data matters more than volume. The whole
scope is defined in one hashed file, `config/scope.toml`.

**Pre-registered widening trigger** (D-002). After the Phase 2 census, and before any question is written, the
scope is widened **only if** there are fewer than 40 confirmed cross-source *project* matches or fewer than 100
true-match *organisation* pairs. The lever is fixed in advance: add agriculture/irrigation (World Bank AX; DAC
311xx), because it adds cross-source cases, whereas dropping the World Bank year filter adds only one source. If
the trigger fires, the project owner decides before anything is widened.

**Documents.** *Planned in Phase 0:* a target of 200 (range 150–300) World Bank project documents from the
**local-use tier** (§2a), stratified by country, sector, document type and project status; in a 20-project
sample of in-scope projects, 15/20 had an ICR, 10/20 a PAD and 16/20 a PID, almost all with a `.txt`
rendition. *As built (D-015; a departure from that plan, recorded 2026-12-16):* no stratified sample but one
rule for every project in scope: per project and core type, the latest English document with a text version.
That gives 1,560 selections, 1,512 distinct documents for 484 of the 515 projects, cut into 214,752 chunks
locally. Taking every project avoids choosing documents by hand; the question set, not the corpus, is sampled
(D-022).

**Download volume** (measured from `data/manifests/raw.jsonl`): 246 MB of World Bank JSON (85% of it
repeated `themedata`, RESEARCH_NOTES F3), 165 MB of IATI XML (18 files) and a 16 MB IATI bulk index: 427 MB in
total. Documents will add an estimated 40–400 MB (`.txt` preferred over PDF). This is well under the lab's
self-imposed 2 GB download budget.

## 5. Attribution notice (to be shown in generated reports; the README links here)

- **World Bank:** The World Bank: Projects & Operations: World Bank Projects API. CC BY 4.0. Terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets. Project documents: The World Bank Group authorizes the use of this material subject to the terms and conditions on its website, https://www.worldbank.org/ext/en/legal/terms-conditions.
- **Asian Development Bank:** Contains ADB project data published via IATI (CC BY). Source: Asian Development Bank.
- **African Development Bank Group:** Contains AfDB data published via IATI (CC BY).
- **EBRD:** Contains EBRD data published via IATI under the Open Data Commons Attribution License (ODC-BY 1.0).
- **Green Climate Fund:** Contains GCF data published via IATI (CC0). Documents: First published by the Green Climate Fund, https://greenclimate.fund.
- **IATI Standard (http://iatistandard.org/):** code lists, CC BY 4.0.
- **EU Publications Office:** Country authority table, European Commission reuse notice (Decision 2011/833/EU).

No endorsement by any of these institutions is implied. No institutional names or logos are used to brand this lab.
