# Datasheet: kg-grounding-lab data products, release 0.5.0

This datasheet follows Gebru et al., "Datasheets for Datasets" (Communications of the ACM, 2021). It covers the
data products of release 0.5.0 (tag `v0.5.0`). Four files were added on `main` after the tag and are covered too:
`data/census/labels.jsonl`, `data/census/summary.json`, `data/er/gold-v2-addendum/labels.jsonl` and
`data/er/gold-v2-addendum/evaluation.json`. The machine-readable form is [`croissant.json`](../croissant.json).

Every number below names the file or decision it comes from. "D-0xx" is an entry in [DECISIONS.md](DECISIONS.md).

**The products**

| Product | Where | Format |
|---|---|---|
| The graph | Rebuilt by `kglab all --offline` (`data/build/kg.nq`, not committed); published with inferred quads and the ontology as `graph.nq.gz` on [the project site](https://mqcarim.github.io/kg-grounding-lab/). The committed record is [`data/build/build-report.json`](../data/build/build-report.json) | N-Quads (the build writes no TriG); the ontology is Turtle |
| Normalised tables | [`data/normalised/`](../data/normalised/) | JSON Lines, JSON |
| Entity-resolution outputs and gold sets | [`data/er/`](../data/er/): `gold/` (v1), `gold-v2/` (holdout), `gold-v2-addendum/` (recall addendum) | JSON Lines, JSON |
| Enrichment links | [`data/enrich/`](../data/enrich/) | JSON Lines, JSON |
| Cross-source project census | [`data/census/`](../data/census/) | JSON Lines, JSON |

## Motivation

**For what purpose was the data created?** To build an institutional knowledge graph from open
development-finance records, and then to measure when vector retrieval, LLM-written SPARQL over the graph, or a
hybrid best grounds an LLM's answers (README). The gold sets measure how well the graph's entity resolution
(D-010, D-013) and sector-to-DAC links (D-014) work. The census counts how many projects two sources both
describe, which decides whether the scope is widened (D-002, D-018).

**Who created it?** Qasim Carim, the project owner, with an AI coding assistant (Claude); the labels come from
two AI models (README, "How this was built").

**Who funded it?** No funding is recorded in the repository. It is a non-commercial research project (README,
"Licence").

## Composition

**What do the instances represent?**

- *The graph:* 1,404 project records (World Bank 515, ADB 557 activities of 388 projects, AfDB 158, EBRD 134,
  GCF 40), their organisations, sectors, amounts and documents, as 168,245 quads in 522 named graphs, one per
  source file (README "The graph so far"; build-report.json `projects`, `quads`). The rules infer 37,222 more
  quads; with the ontology the store holds 206,740 (build-report.json `inferred_quads`, `store_quads`). The graph
  holds 4,036 organisation mentions, each resolved by a recorded method (build-report.json `mentions`,
  `resolved_mentions`), 167 enrichment links (`enrichment_links`), 1,983 open-text documents with 2,305 chunks,
  and metadata only for 1,512 World Bank project documents (`documents`, `chunks`; D-015).
- *Normalised tables:* one row per in-scope World Bank project (`worldbank.jsonl`, 515 rows) or IATI activity
  (`iati.jsonl`, 889 rows), and 298 code-list entries (`codes.jsonl`); counts per source in
  [`tables.json`](../data/normalised/tables.json).
- *Entity resolution:* 953 organisation name records covering 2,080 mentions, 2,289 scored pairs, 265 exact and
  233 rule pairs, and 688 clusters at p >= 0.95 ([`data/er/summary.json`](../data/er/summary.json)). The frame is
  71,771 pairs in 9 strata (README; `summary.json` `frame`).
- *ER gold v1* (`data/er/gold/`, D-012): 360 distinct pairs plus 30 repeats shown with sides swapped. Key: 120
  same, 233 different, 7 unsure (`gold/evaluation.json` `labels`). Since D-013 these are development data.
- *ER gold v2, the holdout* (`data/er/gold-v2/`, D-013): 413 distinct pairs plus 30 repeats. Key: 125 same, 279
  different, 9 unsure (`gold-v2/evaluation.json` `labels`).
- *ER recall addendum* (`data/er/gold-v2-addendum/`, D-019): 4,613 pairs, 3,500 drawn from the 67,534
  never-scored pairs and all 1,113 cannot-link pairs. Key: 8 same, 4,598 different, 7 unsure
  (`gold-v2-addendum/evaluation.json` `labels`).
- *Enrichment* (`data/enrich/`, D-014): 223 World Bank concepts (62 sectors, 161 themes) and 345 DAC targets,
  split 65 development and 158 test. 167 concepts get a link (113 close, 54 broad); 56 get none (31 that both
  labellers call `none`, 25 they split on) (D-014; [`enrich/evaluation.json`](../data/enrich/evaluation.json)).
- *Census* (`data/census/`, D-018): 1,235 units (ADB activities grouped by project), 9,692 pairs in the country
  and date block, 2,494 candidates and 300 random audit pairs, 2,794 rated in all
  ([`census/design.json`](../data/census/design.json), D-018). AI key: 34 accepted, 24 review, 2,436 rejected
  candidates; all 300 audit pairs rejected ([`census/summary.json`](../data/census/summary.json)).

**Is it a sample?** The graph and tables hold every record in scope: 13 countries in 3 regions, 3 sectors
(energy, water, transport), approved or started from 2000 (DATA_SOURCES.md section 4). The gold sets are seeded,
stratified samples of their frames, each with its weights (D-010, D-013, D-019). The census rates every
candidate and a random 300 of the 7,198 pairs the title filter drops (`census/summary.json`).

**What does each instance consist of?** Field names and types are listed per record set in
[`croissant.json`](../croissant.json). Label files hold ids, the key label and both rounds' labels, not the
records themselves; join them to the design or candidate files by pair id.

**Is there a label?** Yes, in the gold sets, the enrichment labels and the census. All are AI labels (see
"Labelling" below).

**Is any information missing?** The build reports values it did not store, for example 389 World Bank
financing lines of a generic category and 10 environmental assessment categories recorded as "U"
(build-report.json `not_stored`). Records excluded from scope are counted by reason in `tables.json` `excluded`. World Bank
project document text is not included in any form (DATA_SOURCES.md section 2a).

**Are there recommended splits?** ER gold v1 is development data and gold v2 the holdout (D-013). Enrichment
has a seeded development split (65) and test split (158) (D-014).

**Are there errors or noise?** Measured, not removed. Resolver version 2's known misses (15 on the holdout) are
not patched (D-013, D-017). The addendum found 7 more cannot-link pairs the resolver misses (D-019). The two AI
rounds disagree on 9 holdout pairs and 7 addendum pairs (D-013, D-019), agree on 179 of 223 exact enrichment
labels (README), and leave 24 census candidates in review (D-018). Source records carry their publishers' own errors; amounts are never converted
between currencies (D-017).

**Is it self-contained?** The products are. The graph links each named graph to its source file's URL,
licence and SHA-256 in `graph:prov` (README). Rebuilding from raw data needs a fetch (about 427 MB; DATA_SOURCES.md
section 4) checked against [`data/manifests/raw.jsonl`](../data/manifests/raw.jsonl).

**Confidential or personal data?** Personal fields are never requested from the World Bank API; the IATI
`contact-info` element is never read; free-text sentences that name people are dropped (DATA_SOURCES.md section
1). Organisation names appear as the sources wrote them. No instance is a person.

## Collection process

**How was the data acquired?** By script, from the World Bank Projects API and the IATI Bulk Data Service (ADB,
AfDB, EBRD, GCF), plus the IATI code lists and the World Bank country list (DATA_SOURCES.md section 1). Sources
were checked on 2026-12-14 (DATA_SOURCES.md). Each raw file's URL, licence, size and SHA-256 is in
`data/manifests/raw.jsonl` (39 rows).

**Sampling.** Scope rules in the hashed `config/scope.toml` (scope SHA-256 `4f38c719...` in build-report.json).
Gold samples: seeded and frozen before labelling, each with its seed and sample id (D-010, D-013, D-019).

**Who collected it, and was anyone paid?** The owner ran the scripts. No crowd workers took part.

**Timeframe.** Records are of projects approved or started from 2000 (DATA_SOURCES.md section 4). Fetched once
and cached; a later fetch that meets changed bytes fails until a change is accepted and recorded
(docs/MAINTAINING.md section 5).

**Ethics.** The fetcher names the project, obeys robots.txt and rate limits, and never works around a block
(D-005; DATA_SOURCES.md section 3). Source licences were checked per file before inclusion (DATA_SOURCES.md).

## Preprocessing, cleaning, labelling

**Preprocessing.** The normalisers read allow-listed fields only, apply the privacy filter, and write typed
tables; 0 normalise errors (`tables.json`). The builder's mapping rules are D-008 and D-009; graph conventions are
D-017. Entity resolution reduces names to canonical forms, applies fixed rules, scores the rest with a
Fellegi-Sunter model, and clusters at 0.95 (D-010, D-013).

**Labelling.** All labels are AI labels. No label in this release has been checked by a person.

- *Raters.* Round 1 Claude Sonnet 5.5 (`claude-sonnet-5-5`), round 2 Claude Opus 5.5 (`claude-opus-5-5`). Each
  rated in a fresh session given only the guide and the items, blind to scores, designs and the other round
  (D-012, D-013, D-014, D-018, D-019). The owner chose AI labels over hand labels (D-012).
- *The key.* Both rounds agree: their label. They differ: *unsure* (ER), review (census), or no link or a shared
  broader link (enrichment) (D-012, D-018, D-014).
- *Guides.* [LABELLING_GUIDE.md](LABELLING_GUIDE.md) (version 2), [ENRICHMENT_GUIDE.md](ENRICHMENT_GUIDE.md),
  [PROJECT_MATCH_GUIDE.md](PROJECT_MATCH_GUIDE.md) (version 1).
- *Agreement.* ER gold v1: 355 of 360, kappa 0.97 (D-012). ER holdout: 404 of 413, kappa 0.95 (D-013). Addendum:
  4,606 of 4,613, kappa 0.73 (D-019). Enrichment exact label: kappa 0.85 development, 0.77 test (D-014). Census:
  kappa 0.77 (D-018). Agreement measures consistency, not correctness: both raters are Claude models and may
  share blind spots (D-012).
- *Audit.* Census and addendum sessions were audited by counting their tool calls; a session that ran a program
  was to be discarded. 112 census and 94 addendum sessions passed (D-018, D-019). Three census batches rated
  under the first prompt were discarded and kept unused in `data/census/discarded/` (D-018).
- *Post hoc.* The recall addendum (D-019) was designed after D-013's result was known; its estimates are marked
  post hoc, and D-013's verdict stands as written.
- *No owner verification.* D-020 set packs for the owner to verify ER merges and misses, the anchor
  organisations' names, an enrichment whitelist plus 40 random links, and the census accepted, review and near-
  miss pairs, each with decoys (tag `packs-v1`). They were closed unsat on 2026-12-22, on a council's reading of
  the owner's message (D-031): no person has verified these layers, the census key stays the AI's, and
  `data/gold-links/`, where verdicts would go (D-020), does not exist. An AI rater's answers on the packs are
  reported apart and count for nothing (D-029). The first enrichment spot-check of 30 links was
  drawn (`enrich/evaluation.json` `spot_check`); D-020's enrichment pack replaced it and was closed unsat with
  the others. The links carry 67% of the projects' uses of a sector or theme (`usage`). The census count is the
  number of pairs the owner confirms, which is 0; the 34 is the AI key's count, not the census count (D-018).
  Phase 3 gold answers read only owner-verified links (D-016 item 1), so none reads these layers.

**Headline measures** (AI key, not verified by hand).

- *ER holdout* (D-013; `gold-v2/evaluation.json`): precision 1.000; frame-wide recall 0.728 (0.628 to 0.842);
  recall among scored and similar-name pairs 0.855 (README).
- *ER addendum* (D-019, post hoc; `gold-v2-addendum/evaluation.json`): frame-wide recall 0.729, clustered 95%
  interval 0.604 to 0.885, exact floor 0.620; 0.578 if the 7 split pairs are all matches.
- *Enrichment baseline* (D-014): a frozen embedding matcher puts the right DAC category first for 0.706 of test
  concepts; it is a baseline, not the published links.
- *Census* (D-018; `census/summary.json`): 34 accepted pairs form 17 operations; the title filter misses at most
  71.5 matches at 95%.

**Is the raw data saved?** Raw files stay in a local, gitignored cache; their hashes are committed
(`data/manifests/raw.jsonl`). Both AI rounds are committed beside every key.

**Is the software available?** Yes: the `kglab` package in [`src/kglab/`](../src/kglab/) (Apache-2.0).

## Uses

**Intended.** The lab's pre-registered comparison of grounding methods (Phase 3 and 4, not started; README
"Status"); measuring entity resolution and enrichment; reuse as an open, traceable development-finance graph.

**Not intended, or with care.**

- Do not treat the AI keys as human-verified ground truth. Report them as AI-labelled.
- Do not report 34 as the confirmed census count (D-018).
- Do not use the graph to rank or judge institutions or projects: it covers 13 countries, 3 sectors and the
  fields the sources publish.
- Do not sum amounts across currencies or measures (D-017).

**Could the composition affect future uses?** Coverage follows what each publisher puts in IATI or its API.
Scope choices (regions, sectors, years) shape what a question can reach (DATA_SOURCES.md section 4).

## Distribution

**How?** The GitHub repository [mqcarim/kg-grounding-lab](https://github.com/mqcarim/kg-grounding-lab), raw
files pinned by tag or commit (see `croissant.json`), and the graph on [the project
site](https://mqcarim.github.io/kg-grounding-lab/). Software Heritage archives the repository
([origin](https://archive.softwareheritage.org/browse/origin/?origin_url=https://github.com/mqcarim/kg-grounding-lab);
saved 2026-12-18, a new save requested 2026-12-21). Zenodo archives each GitHub release as a software record
(D-016 item 7, Ask 6): DOI [10.5281/zenodo.25520727](https://doi.org/10.5281/zenodo.25520727) for all versions,
[10.5281/zenodo.25520728](https://doi.org/10.5281/zenodo.25520728) for v0.5.2, published 2026-12-22. The record
holds the source tree at the tag; the source-file deposit stays a GitHub release asset, and no separate Zenodo
dataset record exists yet.

**Licence.** The lab's own labels and data products are CC BY 4.0; the ontology, shapes and vocabularies too
(D-016, D-017). Attribution: "kg-grounding-lab (Qasim Carim), https://github.com/mqcarim/kg-grounding-lab, CC BY
4.0." Source data keeps its own licence: World Bank CC BY 4.0, ADB and AfDB CC BY 4.0, EBRD ODC-BY 1.0, GCF CC0
1.0, IATI code lists CC BY 4.0 ([data/README.md](../data/README.md); DATA_SOURCES.md section 1). A file that holds
both needs both attributions. Code is Apache-2.0.

**Restrictions.** World Bank project document text is used locally only and never redistributed; the repository
holds metadata and hashes only (DATA_SOURCES.md section 2a). `kglab overlap` checks every commit for copied
document text. No endorsement by any source institution is implied.

## Maintenance

**Who maintains it?** The project owner, through the GitHub repository. Issues and pull requests are the
contact route. [docs/MAINTAINING.md](MAINTAINING.md) is written for whoever keeps the lab running later.

**Updates.** Each release is tagged; the CHANGELOG lists changes. Frozen samples are tagged before labelling
(`census-v1.2`, `er-addendum-v1`). A decision is never edited after the fact; a change is a new entry
(docs/MAINTAINING.md). A changed source is accepted only on purpose, logged in `data/manifests/changes.jsonl`
and recorded in DECISIONS.md (docs/MAINTAINING.md section 5).

**Older versions.** Earlier tags stay in the repository. ER gold v1 is kept as the record of version 1 (D-013).

**Errata.** Corrections go in a new DECISIONS.md entry or a marked clarification, as D-015 and D-017 show.

**Contributions.** Through pull requests; CI rebuilds the graph and must reproduce the build report (README
"Quality gates").
