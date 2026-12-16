# Council resolution: the feasibility census, the anchors and the owner packs (Phase 2, stage 3)

Date: 2026-12-16. Repository state read: HEAD `4719b51` (`v0.5.0`), read-only. The working tree is not clean: 3 modified files and the archive work in progress (`src/kglab/archive.py`, its test, `data/manifests/archive.jsonl`).

**Disclosure.** The chair is a Claude-family model (Fable 5.2). So are all four members, both label raters, both auditors and the author of the design. Agreement among us is not independent evidence. The owner's packs are the only independent check in this stage.

**Authority.** The owner delegated every open decision to this council and its chair. The earlier resolution said one of them (the D-002 trigger) could not be delegated. Section 3 says what still needs the owner's own word and what happens if it never comes.

**Members.** M = methodology, K = KGQA engineering, R = reviewer, D = delivery and longevity.

**Chair's own checks** (counts only; no document text opened; `uv run kglab query` and Python over `data/normalised`, `data/er`, `data/enrich`, `data/census`):
- **K's leak finding is true.** All 4,036 `kgl:resolvedTo` triples are in `graph:er` and nowhere else. The five role shortcuts are all in `graph:inferred`: `implementedBy` 1,435, `financedBy` 1,318, `accountableOrganisation` 557, `hasBorrower` 344, `coFinancedBy` 289. The rule that builds them (`ontology/rules/shortcut-participation.rq`) reads `?mention kgl:resolvedTo ?org`. A gold query that uses a role shortcut therefore reads the resolver's output, and a test that forbids only `graph:er` and `graph:enrich` does not catch it.
- `resolvedTo` by method: 1,426 and 530 exact crosswalk links (1,956), 1,043 unmerged, 656 exact name, 282 canonical name, 64 portfolio, 27 Splink, 8 short form. `graph:er` also holds 4 `org:subOrganizationOf` triples.
- **New, found by the chair.** `graph:enrich` holds 13 `skos:broader` triples (DAC category groupings such as 311 under 310) beside its 113 `closeMatch` and 54 `broadMatch`. A hierarchy query that follows `skos:broader` over the whole store reads them. The published code list supplies 105 `skos:broader` triples of its own.
- The store holds 0 `kgl:ProjectMatch` today (D is right).
- Records by country, by membership: BD 196, PK 166, UZ 137, KG 128, LK 110, NP 103, KE 98, UG 97, TJ 95, ET 87, TZ 86, KZ 82, RW 65 (K's M1 is right). 25 records name more than one study country (24 GCF, 1 EBRD). 1,379 records name exactly one.
- **Country-split shares.** M's Rwanda, Nepal, Kazakhstan: 236 records wholly inside, 249 touching (17.7% of 1,404). K's Rwanda, Sri Lanka, Kazakhstan: 243 wholly inside, 257 touching (18.3%). Both members' figures are right; they count by membership.
- Of the 80 ways to take one country per region, the share of records wholly inside runs from 16.8% to 29.1%.
- **Census concentration.** The 34 AI-accepted pairs form 17 operations. 10 operations lie in Uzbekistan (M said 10, K said 11; the chair counts 10) and they hold 27 of the 34 pairs. The others: Tanzania 2, Kazakhstan 1, Rwanda 1, Tajikistan 1, Pakistan 1, and one whose units together name Ethiopia, Kyrgyzstan and Tajikistan. 8 operations are ADB with EBRD only.
- Resolver clusters: 688; 645 in one country; 43 span countries and hold 239 of 2,080 mentions (M is right). 115 have more than one record; 66 of those have more than one source; 54 of the 66 lie in one country, at least 2 in every country (K is right). 148 single-country clusters have 3 or more mentions. The 30 largest clusters hold 639 mentions (D is right).
- **R's connected-components split cannot work.** Linking projects through resolved organisations gives one component with 1,375 of 1,392 projects. Without the 19 organisations that have 20 or more projects, the largest still holds 480.
- **Nobody addressed D-002's second condition.** It asks for 100 true-match organisation pairs, counted (D-018) as pairs inside merge groups the owner has verified. The 115 groups hold 380 records and 575 pairs. The condition is met only if the owner verifies pack A.
- Enrichment: 223 decisions (62 sector, 161 theme); 56 non-links, 7 of them sectors (LC, LP, LZ, YA, YF, YS, YZ). LC, LP and LZ carry 162 of 434 energy uses. 98 concepts have 20 or more uses.
- Policy markers: 40 records, all GCF, 65 values, every one at significance 2. A family over them is degenerate (K is right).
- ADB: 557 activities share 386 titles; 136 titles repeat. 132 of 388 ADB projects have 2 to 5 activities.
- `ontology/kgl.ttl` has 99 commented terms. `CITATION.cff` has no DOI or SWHID. `src/kglab/cli.py` has no `feasibility` command. The README says CQ01, 05, 06, 08 and 11 return 0 rows on the full graph because they name fixture records.
- **Not re-verified by the chair:** K's 20 exact participations to another organisation; K's 326 repeated names; M's 790 of 889 publisher participations; K's claim that every local document belongs to projects of one country (the tool must assert it); ADB commitments in two currencies. Sector uses: the chair counts 1,719 in `concepts.jsonl`, K counted 1,730 in the graph; not reconciled, not material.

---

## 1. Resolution per decision

### F1. The feasibility census: option (a) (unanimous)
**Decision.** A deterministic tool, `kglab feasibility`, over a frozen pool of family templates. Option (b) cannot name anchors or a whitelist, so it cannot freeze the packs.

**The template.** One file per template in `eval/templates/`. It holds:
1. an id and a category, (a) to (f);
2. the gold SPARQL with typed slots;
3. the name of a second implementation: a Python function that computes the same answer from `data/normalised` and the link files, with no SPARQL (K, R, M);
4. the answer type and a cardinality cap: one value, or a set of at most 10;
5. for each slot, the surface form the question will print (id, title or name);
6. the question frame in English;
7. whether a fact sheet or glossary sheet can support it in the vector arm (K).

**A family** is a set of templates with one signature. The tool computes the signature: the category, the sorted predicates and property paths of the gold query, the aggregate operator, the slot types and the answer type. Two templates with one signature are one family. The tool refuses a pool that lists them as two (M).

**An anchor** is a slot value of an entity type: project, ADB source project, organisation, document, concept (sector, theme, DAC code, policy marker) or country. Rows of an aggregate are not anchors (K). Publisher, year, status, role and currency are glossary slots: they are closed lists, exempt from disjointness, and listed in the tool (D).

**An instance** is a template with its slots filled. It counts only if all of these hold (K's list, adopted whole):
- each printed surface form names exactly one entity (ADB activities are anchored by activity id or project number, never by title);
- the answer is not empty and is within the cap;
- a superlative has no tie; a sum stays in one currency and one measure (D-017);
- the answer is not the whole slot population (this removes the policy-marker family);
- both implementations give the same answer.

**The gold dataset** the tool evaluates on (this is K's fix, and the main ruling of this resolution):
- the source graphs, the code-list graphs and the schema graphs;
- a link layer, described below;
- a gold-only inferred graph, built by the same rules in `ontology/rules/` over those graphs only.

It never contains `graph:er`, `graph:enrich` or `graph:inferred`. A test fails if a gold query can reach any of the three.

**Link layers and dependency tags.** The tag is derived from what the instance reads, never typed by hand.
- `none`: the instance reads no link layer.
- `registry-exact`: it reads the 1,956 exact crosswalk links or the 4 sub-organisation triples, regenerated by the builder's exact rules.
- `er-verified`: it reads a merge group (pack A) or an anchor's mention set (pack B). An organisation as a single-valued answer needs pack A if the organisation is in a merge group. An organisation as a slot with a set or count answer needs pack B (K).
- `enrich-verified`: it reads a D-014 decision. The 13 `skos:broader` triples in `graph:enrich` are not D-014 decisions; gold never reads them.
- `census-verified`: it reads a project match. This fifth tag is new.

An instance can carry several tags. It also lists the exact items it needs: group ids, anchor ids, concept ids, pair ids.

For the census only, the unverified layers are stood in by the AI proposals (resolver clusters, D-014 links, AI-accepted pairs). **The tool writes no answer to disk**, for any instance. It writes counts and ids.

**Scenarios.** S0 nothing verified; S1 pack A only; S2 pack A and the enrichment whitelist; S3 packs A and B; S4 every pack (M, K and D's lists merged).

**Outputs**, in `data/feasibility/v1/`, committed, and recomputed in CI by `kglab feasibility --check`:
- `design.json`: the seed, every rule below, and the hashes of the inputs;
- `families.jsonl`: id, category, signature, split, tags;
- `instances.jsonl`: family, slot values, split, tags, required items, the validity checks, and the reserve rank;
- `anchors.json`: the dev countries, the concept split, the pack B anchors in draw order with their candidate row counts;
- `whitelist.json`;
- `table.json` and `TABLE.md`: per category, split and scenario, the families, instances and anchors; counts by source and by country; the status of F5; and per pack, the families and instances it unlocks per estimated owner minute (D).

**Status of a category** in the table: "reached with margin" at 12 or more test families, "reached, no margin" at 8 to 11, "short" below 8 (D's headroom, M's request to report the number).

**Are the templates frozen?** Yes: a frozen candidate pool, tagged `feasibility-v1` with the tool, the anchors and the whitelist in one pushed commit. M and K said frozen; R said frozen draft; D said bounded draft. **Ruling:** before `prereg-v1` a template may be dropped, or have a defect fixed, or have its English reworded, each change logged. A template may be added only before any model output on dev exists, as a marked amendment, and only if it needs no item outside the frozen anchors, the frozen whitelist and the verdicts already given. Reason: this is the only rule under which the owner never sits a second pack round.

**Who writes them.** The maintainer, a Claude-family model (all four agree it may). Conditions, in the same commit:
- EVAL_DESIGN excludes the Anthropic family from the evaluated API tiers (K, M; this closes item 5 of the earlier resolution);
- EVAL_DESIGN says the authoring family wrote the templates and saw the whole pool, test families included (M, R).

R's extra check by a non-Claude reader is not required; see section 5.

### F2. Anchors and the split: whole countries (2 for countries, 1 for components, 1 for a per-entity hash)
**Decision.** Dev is three whole study countries, one per region. Test is the other ten. Seed 20261216.

- Tally: M and K hold out countries. R splits by connected components. D hashes each entity and makes only the slot entity disjoint.
- **Why countries.** R's rule fails on the data: one component holds 1,375 of 1,392 projects. D's rule works but leaves a dev and a test question about two projects of one ministry in one country. With countries, a reviewer checks disjointness in one line, and the shift from dev to test (unseen countries) is stated, as in Spider's split by database. D's two good points are kept: draws use a stable hash, and the tool reports how many test answers touch a dev entity.

**The draw** (K's constraints, M's "no redraw"). A combination of one country per region qualifies if:
1. the records wholly inside its three countries are 15% to 25% of the 1,404;
2. at most 25% of the AI-accepted census operations (4 of 17) touch its countries;
3. each of its countries has at least one single-country cluster with more than one source.

The chair counts 45 qualifying combinations of 80. Rule 2 removes exactly the 20 with Uzbekistan. Rule 1 removes 15 more. Rule 3 removes none. The tool prints its own list; a count other than 45 is reported, not adjusted.

The dev combination is the qualifying one with the smallest SHA-256 hex digest of the UTF-8 string `20261216|dev-countries|XX-YY-ZZ`, where XX, YY and ZZ are the two-letter codes in the order eastern Africa, south Asia, central Asia. **No redraw, whatever it gives.** The chair has not computed this digest.

Disclosure: rule 2 was written after members saw that Uzbekistan holds 10 of the 17 operations. Its effect is to keep the cross-source stratum in test. The write-up says so.

**All other draws** use the same device: order candidates by the SHA-256 of `20261216|<purpose>|<stable id>` and take the smallest. No language's random generator is used, so the draw survives a change of Python (D).

**Which split an entity is in.**
- A project, ADB source project or record is dev if every study country it names is a dev country. Otherwise it is test. A record that names countries on both sides anchors test questions only, scoped to a test country ("projects that include Kenya", D-017).
- An ADB activity follows its source project. A confirmed census operation is one unit and goes whole to one side.
- A document follows its project. A document that serves several projects is usable only if all are on one side. The tool asserts K's claim that this always holds.
- An organisation is dev if every project that mentions it is in a dev country, test if every one is in a test country. One that spans both sides anchors test questions only, scoped to a test country, and never appears in a few-shot example (M, K).
- The five publishers and the 15 registry organisations are glossary entities. They may fill a slot only beside a country slot, and the country decides the split.
- **Concepts are anchors too** (M's F7 item 3). A concept beside a country slot follows the country. A concept that is the only anchor (a definition, a parent code) is dev if the first 8 hex digits of the SHA-256 of `20261216|concept|<scheme>:<code>`, read as an integer, are divisible by 5; otherwise test. This split is independent of D-014's 65 and 158; the table shows the cross-tabulation.
- If a verdict later shows a dev anchor touching a test country, the anchor is dropped from dev and replaced from the reserve. A test anchor stays.

**Families** go to dev or test by the seed, not by choice (M). Within each category, families are ordered by the digest of `20261216|family|<signature>`. The first max(2, ceil(F/5)) are dev; the rest are test. A test proves no few-shot example has a test signature.

**Instances.** A test family takes instances from test-country anchors; a dev family from dev-country anchors. Within a family, candidates are ordered by the digest of `20261216|instance|<family id>|<slot values>` and taken in passes over the countries in code order, one per country per pass. The rest is the family's reserve, in that order (K). A category's instances are spread over all its test families in turn, so each family holds as few as the pool allows, never more than 8 (M's F7 item 1). No greedy choice anywhere (M, R, D against K).

**Pack B: 30 anchor organisations, 24 test and 6 dev** (all four say 30; M, K and D say 24 and 6).
- Tally on the method: K greedy over the 54 multi-source clusters; M, R and D a seeded draw. **Ruling: seeded.** Reason: a greedy pick selects the organisations the resolver handled best, and the oracle-ER run would inherit that bias.
- Eligible: a resolver cluster whose records all lie in one study country, with 3 or more mentions, not a publisher or registry organisation, that gives at least one valid instance in an organisation-slot template under S4. The chair counts 148 before the last condition: 93 with several records, 55 with one. Clusters only define the frame; the pack hides them (D-020).
- Two strata: several records, one record (M: single-record clusters must be in, or the anchors are only where the resolver merged). Within a country and stratum, order by the digest of `20261216|packB|<representative record id>`.
- Round 1: one several-record cluster per country, the dev countries first. Round 2: one single-record cluster per country. That is 6 dev and 20 test. Round 3: 4 more several-record clusters, one each for the 4 test countries with the most eligible clusters, ties by code. The result is 17 and 13, close to the pool's 93 and 55. A country with no eligible cluster in a stratum passes its turn to the next cluster of its other stratum.
- **Owner-time cap** (D). The tool prints the candidate rows per anchor. If the total passes 600 rows, anchors are cut from the end of the draw order until it fits. The cut and what it costs category (b) are in the table.
- Organisations that span countries are not in pack B. They appear only in test families whose answer needs pack A alone.

### F3. The enrichment whitelist (unanimous on the rule; split on size)
**Decision.** Every D-014 decision that any instance crosses, in dev and in test, reserve instances included, non-links included.
- Reason for dev: dev gold feeds the few-shot examples and the SPARQL floor.
- **Crossing is a closure, computed by the tool** (M, K, D). A set or count answer over a DAC code changes if any non-link, or any link to another code, is wrong for a concept that a project in scope carries. So such an instance crosses every concept decision of the taxonomy it quantifies over, for the projects in its scope.
- **Cross-taxonomy set and count templates quantify over World Bank sectors only** (K). So all 62 sector decisions are on the whitelist, the 7 non-links included, as soon as one such template survives. A theme decision is on it only if a template names that theme in a single-link lookup.
- Size. Expected 62 to 85. **Hard cap 110** (D). With the random 40 of the rest and 10 decoys that is at most 160 items, inside Ask 4's 45 to 60 minutes. If the closure passes 110, theme-crossing templates are dropped, highest family digest first, until it fits. Concepts are never dropped.
- M and R wanted "verify all 223 if over 120". Not adopted as a rule. The pack still lists the whitelist first, so the owner can go on to all 223 if they wish (earlier resolution, D1).
- The 19 fallback links are on the whitelist, as D-020 says.

### F4. The D-002 trigger (unanimous: no widening by default; split on the label and on the owner's word)
**Decision.** D-018 is followed as written. The outcome of each case is fixed now and recorded as D-021, with the owner's delegation quoted word for word.

- Tally: M and K: D-018's default already covers it, no departure. R: do not widen, call it a post-hoc departure, and wait for the owner. D: do not widen in either case, run the widened census as description only, owner ratifies at the closing signature.
- **Ruling on the label: not a departure.** D-002 says widening "is proposed" and the owner decides. D-018 fixed the default before the count was known. Applying it is not a new choice. R's reading of the "at least 40" case (that the trigger fires) is a slip; it does not.

**Both conditions count.** The trigger does not fire only if the owner confirms at least 40 project pairs **and** verifies at least 100 organisation pairs inside pack A's merge groups (575 are proposed).

| Case | Outcome |
|---|---|
| Census pack returned, 40 or more pairs confirmed, and pack A gives 100 or more verified organisation pairs | The trigger does not fire. The scope stays. |
| Census pack returned, fewer than 40 confirmed | The trigger fires. The scope is not widened. The write-up says "trigger fired, not widened". |
| Census pack not returned by its expiry (F6) | The confirmed count is 0 (D-018: AI agreement is never called confirmed). The trigger fires. Not widened. No cross-source stratum is built. |
| Pack A not returned, or fewer than 100 organisation pairs verified | The trigger fires on the organisation condition. Not widened. |

- **In every case, cross-source project questions are a flagged descriptive stratum, outside C1 to C5** (M, K, R). Its anchors are confirmed operations, not pairs. 17 operations cannot make 8 families. The write-up states the concentration in Uzbekistan.
- **No gold reads an unconfirmed match.** M's proposal to build descriptive questions on AI-accepted matches is not adopted; D-020 says such items are dropped, not guessed.
- **The widened census.** When the trigger fires, the frozen census runs offline on the widened scope, in full, AI-rated, as D-018 says. It runs after the packs are pushed and it gates nothing. Its count is reported beside the main one. D's proposal to cut it to a sample would change a frozen protocol; not adopted.
- **Widening itself** happens only on the owner's written yes, and D-018 also asks for 40 confirmed matches on the widened scope, which needs a further owner pack. Neither is asked for. By default the scope is never widened. If the owner orders it, it is a new scope version: ER, enrichment, the document selection, every hash and every returned pack reopen. D-021 states this cost.
- **Questions may be written once D-021 is pushed.** D-002 forbids questions before the decision, not before the count (D). Templates are query shapes and are needed for the census the earlier resolution ordered.

### F5. A category that falls short: a fixed ladder (unanimous: never merge)
**Decision.** The tool applies this ladder, in this order, under the scenario in force. It is applied once on the census and again, with no new council sitting, when the scenario is frozen (F6).

1. **Feasible:** at least 8 test families, at least 2 dev families, the planned base questions reached, anchors disjoint.
2. **Enough families, too few instances:** fill from the category's reserve instances, then from its reserve templates whose tags are `none` or `registry-exact` (K, D).
3. **Still short, but at least two thirds of the planned test questions** (27 of 40; 40 of 60): run at the reachable number. The power and the minimum detectable effect are recomputed and printed in `prereg-v1` (D's threshold; K said 30, R said 24 with a warning below 40).
4. **Fewer than 8 test families, or under two thirds:** the category's own confirmatory test is "not assessed". Its questions stay, as descriptive results. C4 and C5 pool the remaining categories and state the mix. A shortfall is never made up by enlarging another category (M).
5. **Holm** runs over the tests that `prereg-v1` registers (M, K; D wanted it kept at 5). Reason: the shortfall is known before any system runs, so dropping the test selects nothing.

**Never:** merge categories, lower the floor of 8 families, pad with near-duplicate shapes (the signature stops it), or redesign a category after the census (M, R, D; K would allow a redesign before `prereg-v1`). This replaces the earlier resolution's note that a redesign might be forced.

Rules for two categories, fixed now:
- **(d)** is reported in two parts (K): d1, taxonomy within one source and definitions (`none`); d2, cross-taxonomy (`enrich-verified`). C3 pools both. If the enrichment pack is not returned, d2 is not built and d1 must pass the ladder alone. **C3 is assessed only if (d)'s test families include at least 3 on the DAC side and at least 3 on the World Bank side** (R's one-publisher objection). Policy markers supply no family while every value is the same.
- **(b)** must include multi-hop shapes that need no resolved organisation: ADB project to its activities, a co-financier named on the record, a document to its project, a code to its parent (K). The tool reports (b) with and without the `er-verified` families.

**Source balance** (R). The table gives each category's test instances by source. A category with more than 60% from one source is flagged "source-dominated" in the table and the write-up. (e) is World Bank only by construction: local documents exist for World Bank projects only.

### F6. Pack timing and the owner's absence
**Decision.**

**Proceeds now, with no verdict:**
- D-021, the tool, the template pool, both gold implementations, the freeze, the packs;
- question wording for families tagged `none` or `registry-exact`;
- the arm dataset lists, the fact sheets with a glossary sheet, the validator, scoring code, the gold-isolation test;
- prompt and validator work on dev items tagged `none` and on the competency fixtures, labelled as pilot;
- the local model's digest record, the owner-hours table, stages 5 and 6 of the earlier plan.

**Waits for verdicts:** `gold-links`; gold for any tagged instance; the `ProjectMatch` rebuild; the cross-source stratum; the sealed test file; `prereg-v1`.

**The SPARQL floor** (split: K run it now on all 50; M and D wait; R run it on unverified gold). **Ruling: it is measured once, on the final dev set, on the build after stage 4, before `prereg-v1`.** K is right that validity needs no gold. But the dev set is final only when the scenario is, the build hash changes once more, and two measurements are two looks at one decision (M). Pilot figures are never used for the rule.

**No arm is run on any test-country item before `prereg-v1`, smoke tests included** (M).

**Order of the owner's sittings**, by what a minute buys (D): the 14 addendum pairs, shown first in pack A; the rest of pack A; the enrichment whitelist; pack B; the census pack; the random 40. Every pack saves and resumes. A partial file is valid; a skipped item stays unverified (D-020).

**Expiry** (D-020 is amended; K said 30 days, D said 21).
- The packs are tagged `packs-v1` and delivered with a dated note.
- One reminder at day 21. A pack not returned by **day 30** counts as declined. The owner may set another date in writing before then.
- On or after day 30 the maintainer commits a "scenario in force" record: which packs and items were returned. From that commit the ladder of F5 and the table of F4 apply mechanically.
- A verdict that arrives before that commit counts, even after day 30. One that arrives later goes into `gold-links` version 2, in a marked post-hoc release, for descriptive tables only. It never changes the confirmatory set.
- D-020's fallbacks stand as written. Added (R): if no ER or enrichment pack is returned, no table uses the word "verified".

### F7. See section 2.

---

## 2. Consolidated F7 list: what the plan misses

Ranked by cost if left alone. Each was checked against the repository unless marked.

1. **Gold can read the resolver through `graph:inferred` (K).** Verified; counts above. Fix: the gold dataset of F1, a gold-only inferred graph, and a test that forbids `graph:er`, `graph:enrich` and `graph:inferred`. The exact crosswalks and the 4 sub-organisation triples are regenerated into the gold link layer, so `registry-exact` has a source. The 13 `skos:broader` triples in `graph:enrich` are excluded (chair). Phase: now, in `feasibility-v1`; the `gold-links` build in stage 4.
2. **Families, not questions, are the effective sample (M).** 60 questions from 8 shapes are not 60 independent draws. EVAL_DESIGN's power table assumes they are. Fix: spread instances over all families (F2); re-simulate power with an intra-family correlation; pre-register a family-clustered sensitivity analysis. Phase: allocation now; power and analysis in `prereg-v1`. Not verified: M's figure that 8 families give a smallest p of 2/256.
3. **The designer sees every test shape (M).** Fix: mechanical signatures, families assigned by the seed, a test on the few-shot examples, and a plain statement in the write-up. Phase: now.
4. **Packs have no expiry (D).** Verified: D-020 covers "declines", not silence. Fix in F6. Phase: now, in D-021.
5. **The trigger counts pairs; questions need operations; and D-002 has a second condition (M, K, chair).** 27 of 34 accepted pairs and 10 of 17 operations are in Uzbekistan. The organisation condition was in no vote. Fix in F2 (rule 2 of the draw) and F4. Phase: now.
6. **Concepts are anchors, and the rule left them out (M).** Verified: EVAL_DESIGN.md:56 names projects, organisations and documents only. Fix in F2. Phase: now.
7. **The vector arm cannot answer definitions unless they are in its corpus (K).** Verified: the definitions are the 99 commented terms of the ontology and the code lists. Fix: a glossary sheet in the vector corpus, and the per-template flag of F1. Without it C3 holds by construction. Phase: 3, arm dataset specification.
8. **Ambiguous names and degenerate families (K).** Verified for ADB titles and policy markers. Fix: the instance checks of F1. Phase: now.
9. **EVAL_DESIGN says things the build no longer does (R, D, M).** Verified: line 60 "hand-verified"; line 241 "about 250 pairs"; lines 33 to 38 admit a Claude model; PC2 says the KG holds no narrative text while the graph holds 2,305 open-text chunks. Fix: correct each with a change-log row. Phase: now for lines 33 to 38 and 60; the rest in stage 5.
10. **Freezes have no third-party timestamp (D).** Verified: no DOI or SWHID in `CITATION.cff`; the void tag `census-v1.1` shows a tag can go wrong. Fix: a Software Heritage save for each freeze tag on the day it is pushed, under the owner's yes to Ask 6. Phase: now.
11. **The local model is not pinned by a recorded digest (D).** Verified: no digest in `docs/`, `config/` or `pyproject.toml`. Fix: record the tag, digest and Ollama version through its HTTP API, read-only, without touching the owner's containers. Phase: 3, before the floor.
12. **Anchoring in the packs is measured only by decoys (R).** Fix: report the decoy catch rate and the number of items the owner changed; if the owner agrees with the AI on over 95% of items, the write-up says anchoring cannot be excluded. Phase: stage 4.
13. **(e) and (f) have no template yet (M).** (e) is single-source. Fix: the census counts eligible document anchors per split; (f) families are defined by the kind of absence, checked in the tables and the documents. Phase: now for the counts.
14. **The competency questions answer 0 on the full graph (K).** Verified in the README table. Fix: the census emits one full-graph instance per question as a regression test; CQ08 reads confirmed matches. Phase: now, and stage 4 for CQ08.
15. **No single table of owner hours (D).** Fix: one table in EVAL_DESIGN section 9, kept current. Phase: stage 5.
16. **Closed-book contamination has no threshold (R).** Already item 10 of the earlier resolution. Phase: `prereg-v1`.
17. **The widened census has a capacity cost (D).** 112 sessions rated 2,794 pairs. Fix in F4: it runs last and gates nothing.

---

## 3. What still needs the owner's own word

Three things. Everything else in this resolution proceeds on the delegation.

**Word 1. The packs.** Only a human can sit them. In order: pack A (the 14 addendum pairs first), the enrichment whitelist, pack B, the census pack, the random 40. About 3 to 3.75 hours, as the earlier resolution said.
- If never answered: at day 30 each missing pack counts as declined. Gold uses `none` and `registry-exact` items only. The trigger fires and nothing is widened. The ladder decides which confirmatory tests are "not assessed". No table says "verified".

**Word 2. A line on D-021 at the closing signature (Ask 9): "trigger rule ratified", or "widen".** No extra sitting.
- Why the owner: the earlier resolution, which the owner approved in full, said this choice could not be delegated; the later delegation is broader but less specific. And a widening spends owner hours and reopens published hashes.
- If never answered: D-021 stands as a council decision made under the recorded delegation, and the write-up says "not ratified by the owner". The scope is never widened.

**Word 3. Optional: another expiry date,** in writing before day 30. If never answered: day 30.

Unchanged from the earlier resolution and not repeated here: Asks 6 to 10 (Zenodo and Software Heritage, the backup key, the model install, the closing signature, a rater from another family). The owner's approval of EVAL_DESIGN at `prereg-v1` is where a "not assessed" test gets its signature.

---

## 4. Work plan for the maintainer

Rules: every freeze is committed, tagged and pushed before any verdict under it exists. No kglab command in this plan changes `data/er`, `data/enrich` or the build hash.

**Step 1. Record the decisions.**
- D-021 in `docs/DECISIONS.md`: the owner's delegation quoted; the F4 table; the D-020 amendment (expiry, scenario record, sitting order); the fifth tag.
- EVAL_DESIGN change-log rows: the Anthropic family excluded from the evaluated tiers; "owner-verified AI proposals" at line 60; the disjointness rule extended to concepts and countries; families and anchors as defined in F1 and F2.
- Done when: the commit is pushed, and it predates every template file in history.

**Step 2. The gold dataset and its test.**
- A builder for the gold dataset of F1 with the link layers, and the gold-only inferred graph.
- Done when: a test fails if a gold query reaches `graph:er`, `graph:enrich` or `graph:inferred`, and the regenerated exact links equal the 1,956 and the 4 in count.

**Step 3. The tool, before the templates.**
- `kglab feasibility` with the country draw, the concept split, the signature, the instance checks, the scenarios, the pack B draw, the whitelist closure, the ladder and `--check`.
- Done when: unit tests cover each rule on fixtures; the tool prints the qualifying country combinations and the dev countries; that output is committed before the pool is.

**Step 4. The template pool.**
- At least 12 test and 3 dev families per category where the data allows, each with both implementations. (b) includes the shapes that need no resolved organisation. (d) includes both sides. One full-graph instance per competency question.
- Done when: every template passes on at least one instance with both implementations equal, and no two families share a signature.

**Step 5. Run and freeze.**
- Run the tool. Apply the ladder. Commit `data/feasibility/v1/`. Add `--check` to CI on both systems.
- Tag `feasibility-v1` and push. Request the Software Heritage save if Ask 6 has its yes; if not, log that it is pending.
- Done when: CI is green; `TABLE.md` gives every category a status under each scenario, or names it short; the tag is on the remote.

**Step 6. Build the packs.**
- The four packs of D-020 from the frozen anchors and whitelist, in the sitting order of F6, with decoys and blinding as D-020 says. Pack B shows no cluster id or score. No pack shows a rater's confidence or reason.
- A test runs each pack on a fixture: save, resume, partial export, and ingest into a scratch `gold-links`.
- Done when: the pack B row total is at or under 600, or the cut is logged; the enrichment pack is at or under 160 items; each pack opens offline.

**Step 7. Push the packs.**
- Commit the pack definitions and tools. Tag `packs-v1` and push. Write the dated delivery note with the day-21 and day-30 dates.
- Done when: the tag is on the remote and predates any verdict file. **This plan ends here.** The work of F6's "proceeds now" list continues while the owner sits the packs.

---

## 5. Dissent and risks

- **R dissents on F2.** R wanted a split by connected components. The data forbids it. The country split makes test harder in a known way: the systems see no example from a test country. That is stated, not hidden.
- **D dissents in part on F2.** A per-entity hash would give dev a wider mix of countries. Three dev countries is a small base for prompt work.
- **K dissents on the pack B draw.** A seeded draw may cover fewer (b) instances than a greedy one. The table shows the cost. If (b) falls short under S4, the ladder applies; the draw is not redone.
- **K dissents on the SPARQL floor and on redesign.** The floor waits for the final dev set; a short category is not redesigned.
- **M and R on the whitelist.** They preferred verifying all 223 if the list grew past 120. The cap drops theme templates instead.
- **D on Holm.** D wanted it kept at 5 as the conservative choice.
- **R on the owner's word.** R would not treat the delegation as covering the trigger. The ruling proceeds and asks for one line at the signature. If the owner later writes "widen", the returned packs are void and Phase 2 reopens.
- **R on a non-Claude check of the question text.** Not required: the only free non-Claude model on this machine is an evaluated one. It stays with Ask 10. One family wrote the design, the templates, the labels and this ruling.
- **The country draw was constrained after the data was seen.** Rule 2 keeps Uzbekistan out of dev. It is disclosed. A reader may still call it a choice.
- **The census stand-in.** The feasibility counts under S1 to S4 assume the owner confirms the AI proposals. Verdicts will remove some. The reserve lists and the 12-family margin are the only cushion.
- **The cross-source stratum may not exist.** If the census pack is not returned, the benchmark has no cross-source project question, and the write-up must say the scope's main reason for five sources is untested at project level.
- **(b) and (d) are the likely shortfalls.** With no pack B, organisation-slot families vanish. With no enrichment pack, d2 vanishes. C2 and C3 already sit near 0.8 power at full size; an honest re-simulation with family correlation may put them below it. That is a finding for `prereg-v1`, not a reason to change the ladder now.
- **Templates need two implementations each.** About 90 templates is real work. If the pool is thin in a category, the table says "no margin" or "short"; the floor is not lowered.
- **Pack definitions are public before the owner sits them.** The decoys can be derived from the seed. The measure is of attention, and rests on the owner not looking.
- **Not re-verified by the chair:** the items listed at the top, and that 12 families per category can be written at all. The census exists to answer that.
