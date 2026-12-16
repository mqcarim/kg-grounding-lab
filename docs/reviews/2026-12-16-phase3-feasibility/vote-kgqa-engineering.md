# Vote: knowledge-graph QA benchmark engineering (Claude Opus 5.5, `claude-opus-5-5`)

Disclosure: Claude family, like the chair and the raters. Store read at v0.5.0 (HEAD `4719b51`) with about 25
read-only `uv run kglab query` calls, plus Python over `data/er`, `data/enrich`, `data/census`. I opened no
`data/raw`, `data/interim` or `data/documents` file and read no other vote. "Q:" gives what a query counted.

## What I measured (the votes rest on these)
- **M1 Records and blocks.** Q: records by country, all sources, counted by membership: BGD 196, PAK 166, UZB 137, KGZ 128, LKA 110,
  NPL 103, KEN 98, UGA 97, TJK 95, ETH 87, TZA 86, KAZ 82, RWA 65. 25 records span several study countries
  (24 GCF, 1 EBRD). Q: every one of the 1,512 local-use documents belongs to projects in a single country.
- **M2 Exact organisation links do not reach other organisations.** Q: `resolvedTo` by method (4,036):
  iati-ref-crosswalk-1 1,426, source-crosswalk-1 530, er-unmerged-2 1,043, exact-name-2 656, canonical-name-2
  282, portfolio-2 64, splink-2 27, short-form-2 8. Exact links to an organisation other than the reporting
  publisher or its own window: **20 participations** (13 GCF implementing entities, 7 ADB).
- **M3 Cross-source organisations.** Q: resolved organisations in non-lender roles, by how many sources name
  them: 622 in one, 59 in two, 6 in three. From `data/er`: 115 multi-record clusters, 66 of them multi-source.
  54 of those are in a single country (2 to 6 per country; every country has at least 2) and 12 span several.
- **M4 Census skew.** From `labels.jsonl` and `candidates.jsonl`, by union-find: 17 AI-accepted operations.
  **11 are in Uzbekistan**, and 9 are ADB–EBRD only.
- **M5 Taxonomy.** Q: every IATI activity carries DAC5 codes natively (ADB 889, AfDB 158, EBRD 134, GCF 120
  classifications). All 105 DAC5 codes have a DAC3 parent, and 153 of 161 WB themes have a parent, from the
  code lists, with no enrichment. WB sectors: 62 D-014 decisions, 7 of them non-links; 1,511 of 1,730 uses are
  linked (45,150 of 50,184 share points); 497 of 515 WB projects have a linked sector. The non-links LC, LP and
  LZ carry 162 uses. Q: policy markers are on 40 GCF records, **all at significance 2**.
- **M6 Ambiguous names.** Q: ADB's 557 activities share 386 titles (136 titles cover 2 to 5 activities). Six WB
  titles repeat. Two AfDB titles each cover 3 records.
- **M7 Gold isolation leaks.** Q: role shortcuts (`financedBy` 1,318, `implementedBy` 1,435, `hasBorrower`
  344, `coFinancedBy` 289, `accountableOrganisation` 557) are in `graph:inferred`, built from `resolvedTo`
  (`ontology/rules/shortcut-participation.rq`). `graph:er` also holds the 4 `org:subOrganizationOf` triples of
  the D-017 window rule and the 1,956 exact crosswalk links. Census matches go there too (DECISIONS.md:965).
- **M8 Multi-hop without ER.** Q: 132 ADB projects have 2 to 5 activities. Within one source, 326 organisation
  names (as written) appear on 2 or more records (1,595 record links). 136 WB and 61 AfDB records name a
  co-financier.

## F1. What the census is: option (a), specified
- A template holds: family id; category; gold SPARQL with one typed slot; **the same answer computed a second way
  from `data/normalised`** (D12 item 2, built now, not later); answer type; a cardinality cap (one value, or a
  set of at most 10, so exact-match scoring stays fair); and a dependency tag **derived from the graphs the
  query reads**, never typed in by hand. This is execution-checked gold, as in KQA Pro (program plus SPARQL)
  and Spider (execution match).
- An instance counts only if all of these hold:
  - its anchor's surface form (the title or id the question will print) names exactly one record (M6: ADB is
    anchored by activity id or project number);
  - the answer is non-empty and within the cap;
  - a superlative has no tie, and a sum stays in one currency;
  - the answer is not the whole slot population (M5: the GCF marker family is degenerate);
  - the two implementations agree.
- Output, per category × split × tag × scenario: families, instances (capped at 8) and anchors, plus a **seeded,
  ranked reserve list per family**, so a dropped instance is replaced mechanically. Scenarios: nothing
  verified; pack A only; packs A and B; all packs. Pack A without B verifies merges but not that an anchor's
  mention set is complete, so set-valued organisation families need B.
- **Frozen, not draft.** The packs are derived from the templates, so templates, tool, anchors and whitelist go
  in one tagged, pushed commit (`feasibility-v1`). Before `prereg-v1`, a template may be dropped or moved to
  descriptive, with the reason logged. A new test template is a marked amendment and may use only `none`,
  `registry-exact` or already-verified items.
- **Who writes them.** Claude may, because gold is deterministic and the second implementation checks it.
  Condition: close D12 item 5 in the same commit by excluding the Anthropic family from the evaluated tiers
  (EVAL_DESIGN.md:33-38).

## F2. Anchors and the split: country blocks, seeded and constrained
- Dev is **one country per region**, drawn with seed 20261216 from the combinations that meet constraints
  stated before the draw:
  - dev holds 15-25% of records;
  - dev holds at most 25% of the cross-source operations (M4 then keeps Uzbekistan in test);
  - every dev country has at least one multi-source cluster (all qualify, M3).

  Example: KAZ, RWA and LKA hold 257 of 1,404 records (18%); EVAL_DESIGN's own ratio is 70:350 (20%).
- Why blocks. Closing a project-level split over shared organisations makes giant components: one borrower
  government covers 33 records (M3 query). Country blocks make projects, documents (M1) and single-country
  organisations disjoint by construction, and a reviewer can check that in one line. Spider splits by database
  for the same reason. The shift between dev and test is intended (unseen countries) and stated.
- An anchor is a slot value (project, document, organisation, country, concept). The rows of an aggregate are
  not anchors. Region-wide families go in test only, and the tool reports how much their support overlaps with
  dev. Records and organisations that span several countries anchor only in test, scoped to a test country
  ("… that include Kenya").
- **Pack B: 30 anchors, 24 test and 6 dev**, picked greedily to cover the most (b) instances, from the 54
  single-country multi-source clusters. Countries take turns, ties are broken by the seed, and the objective is
  frozen in the tool. International co-financiers are not in pack B; they appear only in country-scoped test
  families.

## F3. Enrichment whitelist
- The whitelist holds every D-014 decision that any instance crosses, **in dev too**: dev gold drives the
  few-shot examples and the floor. It is closed under exclusion: a set answer such as "WB projects under DAC
  231" changes if any non-link, or any link to another family, among the concepts in scope is wrong.
- So cross-taxonomy templates use WB sectors only, and the whitelist is **all 62 sector decisions (7 non-links,
  including LC, LP and LZ)** plus any theme decisions crossed (expected 0 to 20). That makes 62 to 80 items, about
  20-25 minutes. Then a random 40 of the rest and 10 decoys, as D-020 says.

## F4. The D-002 trigger: D-018 as written, which in practice is option (b)
- **At least 40 confirmed:** the trigger does not fire. The owner-confirmed matches go to `gold-links`, and
  cross-source questions form a stratum of (b).
- **Below 40:** run D-018's procedure as frozen: the census offline on the widened scope, from the cache.
  Default: do not widen unless that count reaches 40 confirmed. Cross-source questions are capped at the
  confirmed matches and flagged, and the write-up says the trigger fired. This is pre-registered, so it is not
  a new departure.
- Measured reason. Even at 58 matches, cross-source questions cannot form a confirmatory unit: at most 17 to 25
  operations, 11 of 17 in one country (M4). That gives 2 or 3 families of at most 8 instances, below the floor
  of 8 families. Widening would reopen every hash for a stratum that stays descriptive.
- **Owner's word.** The council may apply D-018's default under the delegation. The act of widening needs the
  owner's own written decision, because it reopens published hashes and the scope D-002 set. "Confirmed" stays
  the owner's verdict; two AI raters agreeing is never relabelled as confirmed. Not widening is ratified at the
  closing signature (Ask 9), at no extra owner time.

## F5. The rule when a category falls short, fixed now and applied by the tool in this order
1. At least 8 test families and n reached: as planned.
2. At least 8 families but n short: fill from that category's frozen reserve templates. Otherwise lower n, never
   below 30, and recompute power and MDE for C1-C3 before `prereg-v1`.
3. Fewer than 8 families or fewer than 30 instances: the category is **not assessed** in the confirmatory
   family. Holm runs over the remaining tests, C4 and C5 pool the remaining categories, and the items stay
   descriptive. **Never merge categories**: a merge changes what C3 tests.
4. Report (d) as d1, taxonomy within one source plus definitions (tag `none`, M5), and d2, cross-taxonomy
   (`enrich-verified`). C3 pools both. If enrichment stays unverified, d2 is a flagged descriptive stratum and d1
   must reach n alone.
5. (b) must include the non-ER multi-hop families (M8), so it does not stand or fall with ER. A redesign is an
   amendment before `prereg-v1`, never after any model output on dev that bears on it.

## F6. Packs and the owner's absence
- **Meanwhile, needing no verdict:**
  - freeze, then build the packs;
  - draft the natural-language frame of every family;
  - make dev instances tagged `none` and `registry-exact`;
  - build the arm datasets and the gold-isolation test (F7.1);
  - run the **SPARQL floor on all 50 dev KG items**. Validity is "parses, passes the validator, runs in 10 s"
    (EVAL_DESIGN §5), so it needs no correct gold.
- **Waits for verdicts:** gold for every instance tagged `er-verified` or `enrich-verified`, or that depends on
  the census; the sealed test file; `prereg-v1`.
- **Fallbacks:** confirm D-020 and add a clock. The owner sets the date; the default is 30 days after the packs
  are delivered, with one reminder. After that, the "nothing verified" scenario from the frozen census becomes
  binding and is recorded. A pack returned later feeds only a post-hoc sensitivity table; the sealed file does
  not change. A skipped item drops its instance, which is replaced from the reserve list.

## F7. What the plan misses (ranked by cost if left alone)
1. **The gold can read ER through `graph:inferred` (M7).** A test that forbids only `graph:er` and
   `graph:enrich` (resolution D1 item 4) lets every role-based gold answer read the pipeline's ER. It also
   leaves `registry-exact` with no source outside `graph:er`. Fix: the gold dataset is:
   - the assertion and schema graphs;
   - `gold-links`, which receives deterministic copies of the exact crosswalks and the 4 sub-organisation
     triples, plus the owner-confirmed project matches;
   - a gold-only inferred graph, built by the same rules.

   The test then forbids `graph:er`, `graph:enrich` and `graph:inferred`.
2. **`registry-exact` organisation questions are nearly empty (M2: 20 participations).** If the census holds
   only organisation-based (b) templates, it will report (b) short for the wrong reason. Include the M8 shapes.
3. **The vector arm cannot answer definitional (d) questions.** The definitions are in the ontology (99
   commented terms in `ontology/kgl.ttl`) and the vocabularies. Unless the arm dataset spec (D12 item 3)
   renders them into the vector corpus as a glossary sheet, C3 "KG > vector" is true by construction. The tool
   should flag each template as fact-sheet-supported or not.
4. **Ambiguous names and degenerate families (M6, M5).** ADB titles, the GCF policy markers, and ADB
   commitments in two currencies. The tool must reject these instances, not leave them for review by hand.
5. **The competency questions on the full graph.** CQ01, 05, 06, 08 and 11 answer 0 on the full graph
   (README table). Have the census emit one full-graph instance per CQ as a regression test. Make CQ08 read
   owner-confirmed matches from `gold-links`, not from `graph:er`.
