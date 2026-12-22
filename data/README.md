# data/: what each folder holds, its licence and the attribution it needs

The repository's code is Apache-2.0 ([LICENSE](../LICENSE)). That licence covers the code only. The ontology,
shapes and vocabularies in [`ontology/`](../ontology/) are CC BY 4.0, as each file's `dcterms:license` states
(D-017). The data in this folder is under the licences below, folder by folder. The full licence table, with the evidence for each
licence, is [DATA_SOURCES.md](../DATA_SOURCES.md) section 1; the notices to display are its section 5.

Two kinds of content are mixed here:

- **Source data**: values copied or normalised from a publisher's open data. It stays under the publisher's
  licence, and the publisher must be attributed.
- **The lab's own data products**: labels, hashes, counts, scores, clusters, links and evaluations the lab
  made. The project owner releases these under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute them as: "kg-grounding-lab (Qasim Carim),
  https://github.com/mqcarim/kg-grounding-lab, CC BY 4.0."

A file that holds both (for example, entity-resolution records that quote organisation names as a source wrote
them) needs both attributions.

Not in this folder, and never committed: `raw/` (the downloaded files), `interim/` (chunk lists of the World Bank
project documents), `store/` and the rest of `build/` (rebuilt by `kglab all`). They are gitignored. The text of
the World Bank project documents is never committed or redistributed (DATA_SOURCES.md section 2a).

## Folder by folder

| Folder | What it holds | Licence | Attribution |
|---|---|---|---|
| [`normalised/`](normalised/) | `worldbank.jsonl`: World Bank projects (allow-listed fields) | CC BY 4.0 (World Bank) | World Bank, below |
| | `iati.jsonl`: IATI activities of ADB, AfDB, EBRD and GCF | Each publisher's declared licence: ADB `cc-by` (CC BY 4.0), AfDB `cc-by` (CC BY 4.0), EBRD `odc-by` (ODC-BY 1.0), GCF `cc-zero` (CC0 1.0) | Each publisher, below |
| | `codes.jsonl`: IATI code lists (Sector, SectorCategory, Country, Currency, PolicyMarker) and the World Bank country list | IATI code lists: CC BY 4.0. World Bank country list: CC BY 4.0 | IATI Standard; World Bank, below |
| | `tables.json`: counts, scope hash and table version | the lab's own, CC BY 4.0 | the lab |
| [`build/`](build/) | `build-report.json`: the graph's N-Quads hashes, quad and record counts, SHACL result, values not stored | the lab's own, CC BY 4.0 | the lab |
| [`census/`](census/) | The cross-source project census (D-018): `design.json`, `candidates.jsonl` (candidate pairs with their blocking evidence), `batches/` and `sheets/` (what the raters were shown: each record's titles, descriptions, countries, dates, amounts and organisations, from the normalised tables), `rounds/` (each AI rater's answers and run notes), `PROMPT.md`, `labels.jsonl` (the AI key; the owner's census pack closed unsat, D-031), `audit.jsonl`, `discarded/` (a round set aside, with its reason) and `summary.json` | Pairs, labels, prompts, run notes and summaries: the lab's own, CC BY 4.0. Titles, descriptions and names quoted from the sources stay under each source's licence (see `normalised/`) | the lab; and the source of each record, below |
| [`documents/`](documents/) | `worldbank.jsonl`: one row per World Bank project document: WDS id, project, type, title, date, page and text URLs, and the lab's SHA-256, size, chunk count and chunk-list digest. `unavailable.jsonl`: documents the source did not serve, and why. **Metadata only, no text** | The descriptive fields come from the World Bank Documents & Reports API, which states no open licence; they are used, as citations, under the World Bank's terms ([terms-conditions](https://www.worldbank.org/ext/en/legal/terms-conditions)). The lab's hashes, sizes and chunk counts: CC BY 4.0 | World Bank documents notice, below; the lab |
| [`er/`](er/) | Entity resolution: `records.jsonl` (organisation names as each source wrote them, with source, country and roles), `pairs.jsonl`, `clusters.jsonl`, `model.json`, `summary.json`; `gold/`, `gold-v2/` and `gold-v2-addendum/` (D-019): the drawn pairs, the two AI labellers' rounds, their prompts and reports (`rounds/`), the labels and the evaluations | Labels, scores, clusters, model and evaluations: the lab's own, CC BY 4.0. Organisation names and titles quoted from the sources stay under the source's licence | the lab; and the source of each name (World Bank, ADB, AfDB, EBRD, GCF), below |
| [`enrich/`](enrich/) | World Bank sectors and themes linked to DAC purpose codes: `concepts.jsonl` (World Bank sector and theme codes and names), `targets.jsonl` (DAC codes and names), `links.jsonl`, `baseline.jsonl`, `method.json`, `evaluation.json`; `gold-dev/`, `gold-test/`: the AI labellers' rounds, their prompts and reports (`rounds/`), the labels and evaluations; `spot-check/`: the sample for the owner's check | Links, labels, baseline scores and evaluations: the lab's own, CC BY 4.0. World Bank sector and theme names: CC BY 4.0 (World Bank). DAC code names: from the IATI code lists, CC BY 4.0 (only codes and IATI's names, not the OECD descriptions) | the lab; World Bank; IATI Standard, below |
| [`feasibility/`](feasibility/) | The feasibility census of D-022. `v1/countries.json`: the dev-country draw, every combination with its counts and digest, and the inputs' hashes (D-023). `v1/gold-dataset.json`: the summary of the gold dataset (the build without `graph:er`, `graph:enrich` and `graph:inferred`, with the exact link layer regenerated and its own inferences): counts, hashes, no data. `v1/design.json`: (e)'s frame kinds, strata and rules with their hashes (D-025); `v1/frame-kinds-*.json`: the section census as consulted, the check on the final strata, and the precision audit's draw and verdict counts: ids, line numbers and counts, no text | the lab's own, CC BY 4.0 | the lab |
| [`questions/`](questions/) | The question set under the scenario in force (D-033). `v1/dev.jsonl`: the 66 dev questions, each with its template, slots, tags, the question as an arm reads it and its gold answer (normalised values, and for an entity its names and codes from the gold dataset); (e)'s gold is pending, (f)'s is absence. `v1/dev-bench.jsonl`: the 20 questions of the dev benchmark. `v1/dev-manifest.json`: counts and SHA-256s. The test split is sealed, out of git, until its run (D-033) | The lab's questions and gold: CC BY 4.0. Names and codes quoted from the sources stay under each source's licence (see `normalised/`) | the lab; and the source of each name, below |
| [`runs/`](runs/) | Model runs (D-001): per run, `manifest.json` (commit, model and digest, arm, prompt hashes, counts) and `cache/`, one record per answer keyed by D-001's key, with no prompt or chunk text; `bench.json` for a benchmark run | the lab's own, CC BY 4.0 | the lab |
| [`manifests/`](manifests/) | `raw.jsonl`: every downloaded source file (cache key, source, URL, SHA-256, size, media type, retrieval time, licence IRI). `documents.jsonl`: the same for each World Bank document and document list (no text). `archive.jsonl`: per source file, the SHA-256 of the copy in the open deposit and the redaction applied (D-021). `changes.jsonl`, once a run accepts a changed source: old and new SHA-256, times and the reason | the lab's own records, CC BY 4.0 | the lab |

Every normalised row names its `source_file` (a cache key). `manifests/raw.jsonl` gives that file's URL and
licence, so the licence of any row can be looked up, not guessed.

## The open deposit

The source files themselves are not in git, but they are published, with personal data removed, as a deposit
attached to each GitHub release from 0.5.1 on (D-021): the 39 files of `manifests/raw.jsonl`, each under its
publisher's licence, and the public chunk list of the World Bank project documents (no text). Every `contact-info`
element is cut from the IATI files (5,860 of them), and sentences naming staff are dropped from three World Bank
pages; the lab never reads either. To rebuild from it without the network:

```bash
uv run kglab fetch --from-archive kglab-sources-<version>   # each file checked against manifests/archive.jsonl
uv run kglab normalise && git diff --exit-code data/normalised
```

The project documents are not in the deposit; `kglab documents` fetches them from the World Bank.

## Known data issues

Found by the labellers of the recall addendum (D-019) and checked against the code; recorded, not patched, so
the frozen resolver and its gold sets stay as evaluated.

- **A name's country is the country of the projects that name it** (`kglab.er.records`). A publisher that
  splits a regional operation into one record per country can name another country's agency in it, so a few
  organisations carry a neighbour's country: in the addendum, Tajikistan's customs service under Kyrgyzstan
  (a CAREC road corridor) and a Sikkim (India) tourism department under Bangladesh and Nepal (a South Asia
  tourism project); a "Ministry of Water and Power" under Kyrgyzstan is probably Pakistan's. The resolver never merges names of two different countries, so such a
  name stays apart from its namesake: one of the 7 matches the addendum found missed (Tajikistan's customs
  service) is this.
- **An IATI organisation reference can be shared by distinct bodies.** `UG-COA-008` is on both Uganda's
  electricity transmission company and a Ugandan finance ministry, and `TZ-COA-49` on five Tanzanian water
  bodies; they look like budget-vote codes. The resolver uses a shared reference to compare two names
  (blocking) and as one model feature, never as a rule on its own; it merged none of these.

## Attribution the sources require

Copy these with any reuse of the source data above (DATA_SOURCES.md section 5; the World Bank's terms set its
format).

- **World Bank (projects, country list, sector and theme names):** "The World Bank: Projects & Operations: World
  Bank Projects API (search.worldbank.org/api/v2/projects), accessed 2026-12-14. Licensed under CC BY 4.0;
  terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets". The country list is the World Bank
  API's (api.worldbank.org/v2/country), CC BY 4.0 under the same terms. The World Bank's terms add: no
  endorsement implied, no use of its logo.
- **World Bank project documents (the metadata in `documents/`):** "The World Bank Group authorizes the use of
  this material subject to the terms and conditions on its website,
  https://www.worldbank.org/ext/en/legal/terms-conditions."
- **Asian Development Bank:** "Contains data from the Asian Development Bank (ADB), published via IATI under
  CC BY."
- **African Development Bank Group:** "Contains data from the African Development Bank Group, published via IATI
  under CC BY."
- **EBRD:** "Contains data from the European Bank for Reconstruction and Development, published via IATI under
  the Open Data Commons Attribution License (ODC-BY 1.0)."
- **Green Climate Fund:** "Contains data from the Green Climate Fund (CC0)." CC0 needs no attribution; the lab
  gives it as a courtesy.
- **IATI code lists:** "Code lists: IATI Standard (http://iatistandard.org/), CC BY 4.0."

No endorsement by any of these institutions is implied.

## Licence texts

- CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
- ODC-BY 1.0: https://opendatacommons.org/licenses/by/1-0/
- CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/
- World Bank terms of use for datasets: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets
- World Bank website terms: https://www.worldbank.org/ext/en/legal/terms-conditions
