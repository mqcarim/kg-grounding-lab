# Vote: open science, data stewardship and longevity

**Summary:** D1 hybrid (owner verifies every link gold touches, about 3 h) · D2 (a) · D3 run as written, do not amend the threshold · D4 (c) plus clustered interval · D5 no conversion / ADB project number / count-not-sum / group-level organisations · D6 (a) w3id now · D7 Zenodo + release + Software Heritage, private backup yes, chunk lists in the deposit not in git · D8 slim (a) · D9 pins and sdist now, er.py split under a gate, the rest later · D10 widen only if CI proves the same hash · D11 checklist, re-audit then owner · D12 three gaps, one of which changes D7.

Read at HEAD `9ff623c`, read-only, offline. I ran nothing that writes to the repository. I did not rebuild or run tests; I rely on the two audits for those.

---

## D1. Gold links: (d) hybrid, close to (a)

- **ER:** owner verifies all 115 merge groups and the complete mention set of every anchor organisation (1 to 2 h). Keep the "hand-verified" rule.
- **Enrichment:** owner verifies every link a gold query can cross: all links in the three scope sectors plus the 19 fallback links (my estimate 60 to 90 decisions, about 45 min). The rest stay AI-consensus with the measured error printed. Prefer exact identifiers for anchors wherever a question allows it.
- **Why:** the answer key is the one artefact others will reuse for years. About 3 owner-hours once is cheap against a key that cannot be repaired after `prereg-v1`.
- **Stewardship condition:** store the owner's verdicts as a versioned file (rater, date, guide version, licence) and load them as a separate gold-links graph that the arms never see.
- **Evidence:** docs/EVAL_DESIGN.md §2 ("hand-verified ... never over the pipeline's own output"); data audit findings 2 and 4 (3 owner-judged pairs in total; 19 fallback links).

## D2. ER merges in the graph: (a)

- Apply resolver v2 clusters in the `er` named graph, each link with method, resolver version and probability, described in the provenance graph. Gold uses the separate owner-verified set from D1.
- A named graph is reversible and leaves the source graphs byte-stable. It also fits the ontology's own rule R4 (no `owl:sameAs`; mentions resolve to canonical organisations).
- Option (c) leaves CQ02 at 0 rows and the KG arm with 6 organisations, which makes the multi-hop category meaningless.
- **Evidence:** ontology/kgl.ttl header R4 and R5; data audit finding 2 (4,036 mentions, 1,956 resolved, all by crosswalk).

## D3. Census and trigger: run it as written; do not amend the threshold

- **Find:** exact references first (shared identifiers, GCF accredited-entity records, co-financier links), then candidate pairs by country, sector, date window and title.
- **Confirm:** two AI raters on all candidates, then the owner confirms every accepted match. I expect fewer than 100, about 30 to 45 min. "Confirmed" in a pre-registered rule should mean a human.
- **Trigger:** D-002 already says widening is "proposed" and the owner decides. So honouring it needs no amendment: count, record the result as a new decision, owner decides in writing. Changing the threshold now, with the data in hand, is the forking path the rule was written to prevent.
- **The dossier's premise needs a check:** the World Bank cache already holds all 2,909 projects of the 13 countries, and IATI files are fetched per country. Widening the structured data may be a config change. The real cost is new documents, ER and enrichment labels.
- **Evidence:** docs/DECISIONS.md:78-84; DATA_SOURCES.md:153 (World Bank basis "all 2,909 projects"), :179-183.

## D4. Recall claim: (c) both, and yes to the entity-clustered interval

- Narrow the headline now to what the data supports, with the floor beside it. Add the AI-labelled pairs as a marked post-hoc addendum.
- **Stewardship condition:** the addendum is a new versioned folder (for example `gold-v2-addendum`), never an edit to `gold-v2`. Commit the prompts, the sampling seed and the model snapshot ids with it. The labelling models will be retired; the files and prompts are all that remains.
- **Evidence:** data audit finding 3 (30 labels standing for 67,534 pairs; about 40 effective entities); eng audit risk 8 (prompts sit in untracked `labels/`, 1.1 MB).

## D5. Conventions

- **(i) Currency: sum per currency only, never convert.** The ontology already says so (R7), and FX conversion is listed as open because of source and licence. A rate table is one more dependency that rots. Aggregation questions name one currency or return one row per currency.
- **(ii) ADB: add the ADB project number to the graph and count projects.** Keep activities as records. Ship it in the same breaking ontology release as D6, so the build hash changes once.
- **(iii) Multi-country: count fully in each country; exclude multi-country records from country-level sums of amounts.** No apportioning: the default in docs/ONTOLOGY.md §8.3 is not to. Question wording carries the rule ("projects that include Kenya").
- **(iv) Organisations: one rule, the group is the canonical organisation; lending windows are sub-organisations.** IBRD and IDA under the World Bank, the African Development Fund under the AfDB Group, linked with `org:subOrganizationOf`. Gold rolls up to the group. This needs a successor to D-009.
- **Evidence:** ontology/kgl.ttl header R7; docs/ONTOLOGY.md §8 items 1 and 3; docs/DECISIONS.md:206, :225; DATA_SOURCES.md:149 (557 activities, 388 projects).

## D6. Namespace: (a) move to w3id.org now

- 265 occurrences in 56 tracked files today. After Phase 3 the namespace is also in every gold answer and cached response, and a move then invalidates them. This is the last cheap moment.
- A GitHub user name is not a persistent identifier. A rename or a transfer of the repository breaks every IRI and the ontology's `versionIRI`.
- File the w3id pull request first: review is by volunteers and can take days. The switch in the repository does not have to wait for the merge, but `prereg-v1` does.
- Publish the scheme in docs/ONTOLOGY.md: `.../ont#`, `.../ont/<version>`, resource paths, and where each redirects. One breaking release (0.5.0), old namespace named in the CHANGELOG.
- **Evidence:** `git grep -c "mqcarim.github.io"` (56 files, 265 hits; ontology/kgl.ttl has 102); docs/ONTOLOGY.md:291-292 ("future work"). Not checked (no network): that the w3id name is free.

## D7. Archiving: (a) and (c) together, with one change to what is deposited

- **Zenodo, two records:** software through the GitHub release integration, and a dataset record for the open raw inputs with `data/manifests/raw.jsonl`. Each gets a concept DOI. Add `kglab fetch --from-archive`. A GitHub release alone has no DOI and no preservation commitment; attach the same files there as a mirror.
- **Software Heritage:** request a save of the repository at each release tag and cite the SWHID. It costs nothing and needs no login.
- **Do not deposit the raw IATI XML unreviewed.** See D12 item 1: the 18 files hold 2,792 `person-name` and 4,718 `email` elements. A Zenodo record is in practice permanent. Exclude the WDS metadata JSON too (site terms, no open licence).
- **Private backup of local-use documents: yes.** A private encrypted copy is not redistribution. Use storage the owner already has (no spend), encrypt before upload, record in DATA_SOURCES §2a that it exists and its archive SHA-256. Do this first, today: it is the only unrecoverable loss.
- **Chunk lists: publish, but in the Zenodo dataset record, not in git.** Two conditions: drop or hash the `section` field (it is heading text from local-use documents), and amend DATA_SOURCES §2a, which now says the list stays local.
- **Evidence:** raw manifest by source: World Bank 246.2 MB, ADB 90.7, AfDB 56.3, EBRD 14.1, GCF 3.8, IATI index 15.5 (script over `data/manifests/raw.jsonl`); `du -sh data/interim/chunks` 60 MB; chunk list keys `doc, end, id, page, section, start, text_sha256`; DATA_SOURCES.md §2a table row "Document index".

## D8. `verify/`: (a), slimmed

- Keep `ledger.tsv` as a property register. Its commands are plain `uv run pytest ...` calls, so an in-repository checker is small.
- Replace the outside tool's hash with one the repository defines (SHA-256 of the covered files, documented), run the checker in CI, add `verify/README.md`.
- Untrack `history.tsv`, `red/`, `mutation/` and `edits/`. They are process exhaust that only the author's tool can refresh.
- If the checker is not written before the gate, choose (b). Evidence nobody can re-run should not sit in a public repository.
- **Evidence:** `cut -f6 verify/ledger.tsv`; `git ls-files verify` (61 of 262 tracked files); eng audit finding 5.

## D9. Refactoring: split by what the freeze makes expensive

- **Now, required:** pin the embedding model revision and file hash; fix the sdist; move `labels/` and `.100x/` into `.gitignore`.
- **Now, under a gate:** split er.py only after CI diffs `data/er` and `data/enrich` (eng finding 6). After `prereg-v1`, any change to the resolver invites the question "did the results change?".
- **Later, logged as deferred:** typed pipeline state and centralised paths. They change no result and no archived artefact.
- **Evidence:** eng audit findings 6 and 13; src/kglab/enrich.py:41 (model pinned by name only).

## D10. Python: widen to 3.12 and 3.13 only if CI proves the same hashes

- Try it now. Accept it only if both versions give the same `kg_nquads_sha256` and unchanged `data/er` and `data/enrich` on both operating systems.
- If any hash differs, keep the 3.12 pin and write down why. A reproducible pin beats a wide range that gives two answers.
- Either way, name 3.12 as the reference interpreter for `prereg-v1`, and add a yearly "bump and prove the same hash" task to the maintainer document.
- **Evidence:** pyproject.toml:9; `.python-version`; uv.lock holds no `cp313` entries, so 3.13 support is untested here, not known.

## D11. Order and gate

**Order.**
1. Today: encrypted backup of `data/raw` and `data/interim/chunks`; install the hooks; fix the fetcher.
2. File the w3id pull request (lead time).
3. Plain defects and stale documents.
4. Census and D-002 decision; conventions; ADB project number; ER links in the graph; namespace. One breaking release.
5. Label addenda and the owner's verification (D1, D3).
6. CI gates on ER and enrichment; then the refactor.
7. Re-audit; tag; release; Zenodo; Software Heritage; owner declares.

**Gate, each line checkable.**
- A fresh clone on Linux and Windows CI reproduces `kg_nquads_sha256`, `data/er` and `data/enrich` with `git diff --exit-code`.
- CQ02 and CQ08 return rows on the full store.
- D-002 result and the owner's decision are recorded as a decision entry.
- Every number in the README is tested against the build report; CITATION.cff version equals pyproject.
- `kglab overlap` reports 0 and a guard fails when the corpus exists without the hook.
- No `mqcarim.github.io` IRI remains in the ontology, queries or data; the w3id redirect resolves.
- Tag `v0.5.0` pushed; GitHub release; software DOI and dataset DOI in CITATION.cff and README; SWHID recorded.
- The backup exists and one restore has been tested against the manifest SHA-256s.
- `data/README.md` names a licence for every folder, labels included.
- Both audits' findings are each closed or listed as deferred with a reason.

**Who declares:** both. A fresh re-audit by a different model against this list, with no access to the earlier audits' conclusions; then the owner signs a decision entry. The audit advises; the owner decides.

## D12. What the audits missed

1. **The raw IATI files contain personal data, and the proposed Zenodo deposit would republish it permanently.** Counts over the 18 cached XML files: 5,860 `contact-info`, 2,792 `person-name`, 4,718 `email` elements (`grep -o` counts only; nothing read or quoted). The lab already treats this as personal data it never reads (DATA_SOURCES.md, "Excluded fields"; src/kglab/normalise/iati.py:24). Options: deposit a copy with `contact-info` removed, with a second manifest that maps original to redacted SHA-256 (the normaliser never reads that element, so the tables stay byte-identical, and CI can prove it); or deposit World Bank JSON and code lists only and leave IATI to its manifest. This is the owner's decision.
2. **No machine-readable dataset metadata.** No Croissant file, datasheet, `.zenodo.json`, `codemeta.json`, DCAT or VoID description, and no ORCID (`git grep -l -i "croissant\|datasheet\|codemeta\|dcat:Dataset\|orcid"` returns nothing; `ls .zenodo.json codemeta.json` fails). The NeurIPS Datasets and Benchmarks track asks for Croissant metadata, as I recall its rules; confirm against the current call. CITATION.cff says `type: software` only, so the dataset and the benchmark cannot be cited separately.
3. **The pre-registration will have no independent timestamp.** EVAL_DESIGN freezes the design and the sealed test file's hash "at the tag". A tag on a repository the author controls can be moved, and commit dates are set by the author. The data audit (finding 7) asks for pushed tags; that is still self-attested. Fix at no cost: archive the `prereg-v1` release on Zenodo (the DOI carries a deposit date) and request a Software Heritage save the same day; an OSF registration is the conventional alternative.

Smaller, same theme: the ontology declares `dcterms:license` Apache-2.0 (ontology/kgl.ttl:39). That is valid but unusual for a vocabulary; decide it together with the data and label licences (CC BY 4.0 is the norm) before the first DOI, because a licence on a deposited version cannot be withdrawn.
