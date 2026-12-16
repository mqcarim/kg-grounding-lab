# Gate 19 evidence: audit findings mapped to commits or deferrals

This table is the evidence for gate 19 of the Phase 2 close resolution (`docs/reviews/2026-12-16-phase2-close/resolution.md`, section 5): "Every finding of both audits maps to a commit or an owner-approved deferral." It was compiled on 2026-12-16. Statuses were checked against the working tree at HEAD `70494bd`, which is 2 commits ahead of the local `origin/main` (`1eacafb`). For each fix, the commit was confirmed by its diff (`git show --stat`, `git log -S`) or by the current file. A commit title alone was not taken as evidence. Graph counts come from the local `data/build/kg.nq`. Offline and read-only, so these were not checked: GitHub releases and their assets, whether tags are pushed, CI status, Zenodo. "Deferred" is used only where the resolution (approved in full by D-016) or a later decision (D-017 to D-023) names the owner or a later phase. Finding 13 of the engineering audit holds six separate defects with different outcomes, so it is split into 13a to 13f. Finding 14 is split into one row per nit.

*Compiled by a read-only Opus 5.5 agent. Kept unedited apart from this line.*

## Table 1. Data and method audit (`audit-phase2-data.md`)

| # | Severity | Finding (short) | Fix called for | Commit(s) | Status | Evidence (file:line or test name) |
|---|---|---|---|---|---|---|
| 1 | BLOCKER | D-002 census never run; no cross-source project matching | Protocol pushed before the census (D-018); two blind AI raters; owner confirms; every pair a `ProjectMatch`; owner's trigger decision | ee6dc73 (D-018), f37716a (tag census-v1), f5997e8 + 541afb5 (census-v1.2), 9ac65a6 (rated) | Partly fixed; rest deferred to owner | Draw and AI key done: 34 accepted, 24 review (DECISIONS.md:1005; README:234-245). Still open: owner confirmation, 0 `ProjectMatch` in kg.nq, CQ08 still 0 (README:90), trigger decision. Deferral: DECISIONS.md:819-821 ("the verification packs (items 1 and 3)"), :1239-1241 ("What waits: ... the `ProjectMatch` rebuild"), :1250-1252 |
| 2 | BLOCKER | ER measured but not in the graph; no hand-verified link | Decision on links (D-017); resolver v2 in `graph:er` with method, version, probability; owner packs A and B; gold isolated; fix README:370 and EVAL_DESIGN §2, §9 | 9c9e8fc (D-017), 3f6496a (graph:er), ee6dc73 (D-020), 6f5317c (gold dataset), 14dbf86 (README), 08d9c54 (EVAL_DESIGN) | Partly fixed; packs deferred to owner | 4,036 `resolvedTo` in kg.nq (1,956 exact + 2,080 ER); CQ02 returns 2 (README:84); `test_the_gold_dataset_holds_no_excluded_graph` (tests/test_gold_dataset.py:110); README:396-401; EVAL_DESIGN.md:69, :250-252. Packs A and B not built (no `packs-v1` tag; tools/labelling has only label.html, spot-check.html). Deferral: DECISIONS.md:819-821 |
| 3 | MAJOR | Headline recall interval is not a valid 95% interval | Narrow the headline (0.855 scored; 0.728 frame; floor 0.031; "not established at 95%") in README **and ER page**; D-019 addendum pushed before labels; clustered interval | ee6dc73 (README, D-019), 5d16143 (tag er-addendum-v1), 560bfbc (labels: 0.729, 0.604-0.885, floor 0.620) | Partly fixed | README:218-229 narrowed. The ER merges page still prints "73% ... (95% interval 63% to 84%)": src/kglab/er_page.py:104-114, 151-155 (built `_site/er/index.html`). D-019 requires README and ER page (DECISIONS.md:1027) |
| 4 | MAJOR | Enrichment links not checked by a person; no gold rule for crossing them | Owner verifies frozen whitelist + random 40 + decoys; EVAL_DESIGN: (c)/(d) gold uses owner-verified links only; report usage-weighted coverage | ee6dc73 (D-020), 08d9c54 (EVAL_DESIGN) | Partly fixed | Gold rule: EVAL_DESIGN.md:69. Whitelist not frozen, pack not built (deferred: DECISIONS.md:819-821). Usage-weighted coverage reported nowhere (README:271-286; data/enrich/evaluation.json); no deferral. README:260 and :285-286 still describe the replaced 30-link spot-check |
| 5 | MAJOR | Precision 1.000 is not independent evidence | Owner pack A; README and D-013 say "fresh pairs over the same 953 records"; hide repeat flag / drop intra-rater kappa | ee6dc73 (README, D-019), 5d16143 (addendum sheets without repeat flag) | Partly fixed; pack A deferred to owner | README:213. D-013 text not changed (DECISIONS.md:490-606). Repeat flag gone for the addendum (DECISIONS.md:1045); gold-v2 is frozen and still reports `intra_rater` (data/er/gold-v2/evaluation.json:138). Pack A deferral: DECISIONS.md:819-821 |
| 6 | MAJOR | EVAL_DESIGN stale; data gaps for (b)-(d) | Update PC2, §8, §9, corpus size; log changes and list Phase 3 open items; conventions decision; ADB project number in graph; feasibility census | 9c9e8fc (D-017, ADB `SourceProject`), 08d9c54 (EVAL_DESIGN §2, §9, log), 1eacafb + 70494bd (feasibility, first parts) | Partly fixed | Done: D-017 (DECISIONS.md:865-886); 557 `partOfSourceProject` in kg.nq; EVAL_DESIGN.md:243-264. Open: PC2 still says "KG holds no narrative text" (EVAL_DESIGN.md:140); 1,512 documents / 214,752 chunks absent from EVAL_DESIGN; §8 budget and runtime unchanged (:222-241); no list of Phase 3 open items; DATA_SOURCES.md:186 "target 200"; no competency query per convention (tests/cq unchanged since 08e36cf); feasibility has no templates (eval/ holds only models.json) |
| 7 | MAJOR (process) | Pre-registration order not shown in history; prompts not committed | Commit prompts, run notes, model ids; tag and push each freeze before labels | ee6dc73, f37716a, 541afb5, 5d16143, 9ac65a6, 560bfbc; 14dbf86 (.gitignore) | Partly fixed | New runs: data/census/PROMPT.md, data/census/rounds/*/RUN.md, data/er/gold-v2-addendum/PROMPT.md and rounds/*/RUN.md. Tags census-v1, census-v1.2 and er-addendum-v1 predate label commits 9ac65a6 and 560bfbc. Open: prompts and run notes of the D-012, D-013 and D-014 runs the audit named are still only in ignored `labels/` (none under data/er/gold*, data/enrich/gold-*). Tag push not checked |
| 8 | MINOR | Stale numbers in README and DECISIONS | 115 groups, 522 graphs, CQ05 row, 39 shared documents, 71,411 pairs, README:369-370 | 14dbf86 | Fixed | README:62, :168, :87, :295, :216, :396-401; DECISIONS.md:705-706 (marked correction); CHANGELOG.md:321 annotated |
| 9 | MINOR | Lending windows treated inconsistently | One convention in D-009's successor; a passing competency query (resolution D5) | 9c9e8fc | Partly fixed | D-017 lending windows (DECISIONS.md:870-878); 4 `org:subOrganizationOf` in kg.nq. No competency query added for it |
| 10 | NIT | Rule-of-three floor is a heuristic, not a bound | Call it a heuristic floor | none | Not addressed | README:219 and src/kglab/er_page.py:136-137 still say "by the rule of three"; resolution has no ruling |
| 11 | NIT | Licence reading of "no derivative work" | Carry as a stated risk | 9c9e8fc (adds resolution.md) | Partly fixed | Stated only at resolution.md:272. Not in DATA_SOURCES §2a (DATA_SOURCES.md:72-126) or docs/DATASHEET.md |

## Table 2. Engineering and longevity audit (`audit-phase2-eng.md`)

| # | Severity | Finding (short) | Fix called for | Commit(s) | Status | Evidence (file:line or test name) |
|---|---|---|---|---|---|---|
| 1 | MAJOR | Raw inputs on one machine; nothing archived or citable | Zenodo records; `fetch --from-archive`; tag v0.4.0; release; DOI in CITATION and README; CITATION in version test; encrypted private backup noted in §2a | fc063cf (archive, `--from-archive`), 4719b51 (.zenodo.json), 9c9e8fc (CITATION test), 10a7e19 (0.5.1, metadata test), df9fd86; tags v0.4.0 = 9ff623c, v0.5.0, v0.5.1 | Partly fixed; rest deferred to owner | src/kglab/archive.py; tests/test_release_metadata.py:32; tests/test_doc_numbers.py:40-42; .github/workflows/deposit.yml. No DOI or SWHID in CITATION.cff or README; no backup note in DATA_SOURCES. Deferral: DECISIONS.md:819-821 (Zenodo login, backup storage), :1184; resolution.md:161-169 (Asks 6, 7) |
| 2 | MAJOR | Leak-check hook not installed | Install hooks; overlap reads staged blobs; guard that fails without hooks | bc950a8, 683c04f | Fixed | .git/hooks/pre-commit and pre-push present (pre-commit generated); .pre-commit-config.yaml:36-38 (`overlap --staged`); tests/test_overlap.py:211; tests/test_doctor.py:70. Setup is in docs/MAINTAINING.md:28, :35, not in README; the resolution did not ask for a README section |
| 3 | MAJOR | Fetcher caches error pages; overwrites checksums | Non-200 is an error; validate before caching; refuse drift unless accepted; tests | 14dbf86 | Fixed | `test_any_other_final_status_than_200_is_an_error_never_a_body` (tests/fetch/test_http.py:300); tests/fetch/test_cache.py:77, :95; tests/test_documents.py:491; CHANGELOG.md:187-195 |
| 4 | MAJOR | Documents contradict code and each other | Correct each line; a test tying README and CITATION figures to the build report | 14dbf86, 9c9e8fc, 73f799d | Partly fixed | Fixed: README:396-401, README:87, CITATION version (tests/test_doc_numbers.py:40-42); ONTOLOGY "once public" removed. Still stale: DATA_SOURCES.md:3 (checks dated 2026-12-14); DATA_SOURCES.md:186 ("target 200"); docs/ONTOLOGY.md:240 ("(planned)"); DECISIONS.md:483-484 (pack "prepared locally"); README:28 (addendum "designed", 30-link spot-check). The number test covers quads and projects, not chunks, documents or graphs (tests/test_doc_numbers.py:21-33) |
| 5 | MAJOR | `verify/` unexplained and uncheckable | Map properties to tests; make `cli-exits` true; delete `verify/` | 2eb6c0a, 14dbf86 | Fixed | `git ls-files verify` = 0; docs/PROPERTIES.md:32 (`cli-exits`) |
| 6 | MAJOR | No gate on ER and enrichment numbers | CI on both OS: `er`, `er --evaluate`, `enrich --evaluate`, then `git diff --exit-code data/er data/enrich` | 14dbf86 | Fixed | .github/workflows/ci.yml:76 (Linux and Windows), :91-96 |
| 7 | MINOR | User mistakes end in tracebacks | One handler in `main()`; restrict `--pack`; correct `cli-exits` | 14dbf86, 9c9e8fc | Fixed | tests/test_cli.py:345, :386; src/kglab/cli.py:461 (`--pack` check), :943 (port type), :932 (`all --offline` documented); docs/PROPERTIES.md:32 |
| 8 | MINOR | Changed document stops at first; manual remedy | Report every stale key; `--accept-changed` with a reason, logged | 14dbf86 | Fixed | tests/test_documents.py:446 ("2 file(s) changed upstream"), :466, :484. Log is data/manifests/changes.jsonl (cli.py:48), not `superseded.jsonl` |
| 9 | MINOR | No scheduled CI, dependency audit or link check | Monthly: the whole CI, dependency audit, link check, source canary, issue on failure | 14ba802, a6383e7 | Partly fixed | .github/workflows/scheduled.yml:14-17, :35 (osv-scanner), :65 (lychee), :93 (canary); deposit.yml:11-12. ci.yml:6-10 has no schedule, so build and tests are not re-run monthly |
| 10 | MINOR | No maintainer guide; `labels/` and `.100x/` ignored only locally | docs/MAINTAINING.md; move both into .gitignore | 14ba802, 14dbf86 | Fixed | docs/MAINTAINING.md sections 1-8 (setup, env vars, release, mutants, source changes); .gitignore:10-11 |
| 11 | MINOR | Every IRI depends on one GitHub user name | Move to w3id.org; one constant | 08e36cf, 73f799d | Fixed (merge pending; it gates prereg-v1) | src/kglab/namespaces.py:12; 0 `mqcarim.github.io` in kg.nq, ontology/, tests/cq, src/. PR perma-id/w3id.org#7558 open; merge gates prereg-v1, not Phase 2 (resolution.md:257) |
| 12 | MINOR | Committed data has no licence notice | data/README.md with a licence per folder; licence for labels | 14ba802, 71e7f8f | Partly fixed | data/README.md:26-37 covers normalised, build, documents, er, enrich, feasibility, manifests. No row for the tracked data/census/ (labels, prompts, run notes) |
| 13a | MINOR | er.py is 1,247 lines | Split under the CI gate, byte-identical | b399b62 | Fixed | src/kglab/er/ package; ci.yml:91-96 |
| 13b | MINOR | Pipeline state in an untyped `holder` dict | Deferred and logged | none | Deferred (no phase named) | resolution.md:95; DECISIONS.md:814; still at src/kglab/pipeline.py:93 |
| 13c | MINOR | Paths fixed at import | Deferred and logged | none | Deferred (no phase named) | resolution.md:95 only; not logged in D-016 or MAINTAINING |
| 13d | MINOR | Embedding model pinned by name only | Pin revision and file hashes | 294fea7 | Fixed | src/kglab/enrich.py:47, :55 |
| 13e | MINOR | sdist tests cannot pass | Ship what the tests read | 3709a35 | Fixed | pyproject.toml:61-67; CHANGELOG.md:149 |
| 13f | MINOR | SHACL takes 133 of 142 s | No ruling | none | Not addressed | Resolution is silent |
| 14a | NIT | Manifest rewritten on every `put` | No ruling | none | Not addressed | src/kglab/fetch/cache.py:148, :163-172 |
| 14b | NIT | `kglab serve` has no Host check | No ruling | none | Not addressed | src/kglab/serve.py:209-210; handler reads no Host header |
| 14c | NIT | scripts/ outside coverage; harnesses untested | No ruling | none | Not addressed (waiver restated) | pyproject.toml:110-111; docs/PROPERTIES.md:56-57 |
| 14d | NIT | `requires-python <3.13` | 3.12 stays reference; 3.13 CI job on both OS; widen only on identical hashes (D10) | c3941e8 | Partly fixed | pyproject.toml:9 `>=3.12,<3.14` after a local trial (docs/MAINTAINING.md:239-242). No 3.13 CI leg (MAINTAINING.md:242; ci.yml matrix is OS only) |

## Open

Every row whose status is not "fixed", and what would close it:

- **Data 1:** owner confirms the census pack, then `ProjectMatch` rebuild with CQ08 answering, then the owner's trigger line. All three are deferred to the owner (DECISIONS.md:819-821, :1239-1241, :1250-1252).
- **Data 2:** freeze anchors, build packs A and B, owner returns verdicts into `gold-links`. Deferred to the owner (DECISIONS.md:819-821).
- **Data 3:** narrow the recall sentence on the ER merges page (src/kglab/er_page.py) as D-019 requires.
- **Data 4:**
  - Report usage-weighted enrichment coverage beside the concept count (gate 7). No deferral exists.
  - Update README:260 and :285-286 to the D-020 pack.
  - Enrichment pack: deferred to the owner.
- **Data 5:**
  - Add "fresh pairs over the same 953 records" to D-013, as a marked note.
  - Pack A: deferred to the owner.
- **Data 6:**
  - Fix EVAL_DESIGN PC2, corpus size and §8.
  - List the Phase 3 open items in its change log.
  - Fix DATA_SOURCES.md:186.
  - Add one competency query per D-017 convention.
  - Finish the feasibility census.
- **Data 7:** commit the prompts and run notes of the D-012, D-013 and D-014 runs from `labels/`, or record that they are lost. Confirm the tags are pushed.
- **Data 9:** add a passing competency query for the lending-window convention.
- **Data 10:** call the precision floor a heuristic in README:219 and er_page.py, or get an explicit owner waiver.
- **Data 11:** state the licence-reading risk in DATA_SOURCES §2a or the datasheet.
- **Eng 1:** Zenodo DOIs, the Software Heritage SWHID and the private backup with a tested restore. Deferred to the owner (DECISIONS.md:819-821; resolution Asks 6, 7). Also confirm the release assets on GitHub.
- **Eng 4:**
  - Fix DATA_SOURCES.md:3 and :186, ONTOLOGY.md:240, DECISIONS.md:483-484 (marked) and README:28.
  - Extend tests/test_doc_numbers.py to chunks, documents and named graphs.
- **Eng 9:** add a schedule to ci.yml, or have scheduled.yml call it.
- **Eng 12:** add a data/census/ row to data/README.md.
- **Eng 13b, 13c:** deferred by the resolution with no target phase. Close by logging a phase or the owner's acceptance in DECISIONS or MAINTAINING.
- **Eng 13f, 14a, 14b, 14c:** no ruling exists. Close by fixing each, or by recording an owner waiver (resolution, Ask 1).
- **Eng 14d:** add a Python 3.13 CI leg on both OS, as resolution D10 says, or log why not.
