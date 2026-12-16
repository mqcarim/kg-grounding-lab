# Vote: research methodology and pre-registration lens (model: Fable 5.2)

Disclosure: I am a Claude-family model, like the raters, the earlier council and the authoring model. My
agreement with them is not independent evidence. Counts below come from read-only Python over
`data/normalised/`, `data/er/`, `data/enrich/`, `data/census/` and one `uv run kglab query`; no document
text was opened.

## F1. The feasibility census: option (a), with three additions

- **(a).** Option (b) cannot show "at most 8 instances per family" or "disjoint anchors", because both are
  properties of templates, not of the graph (EVAL_DESIGN.md:54-56).
- **A family needs a mechanical identity.** EVAL_DESIGN.md:54 says "one gold-query shape or question frame".
  That lets two near-identical shapes sit on both sides of the split. The tool should compute a signature
  per template (the sorted set of predicates and paths, the aggregate operator, the answer type) and refuse
  two families with one signature.
- **Families go to dev or test by a seeded draw, not by choice.** The census needs every template, so the
  maintainer who later writes the KG arm's prompt will have seen the test shapes. The pool is frozen first,
  then assigned by seed, stratified by category. A test proves no few-shot example has a test signature.
  The write-up says the designer knew the pool.
- **Report the number of families reachable, not only "at least 8".** See F7 item 1.
- **Status.** The templates are a frozen *candidate pool* tagged with the census. The pre-registration may
  drop a template or fix a defect in one, each change logged; a template added after the tag is marked
  post hoc and gets no anchors from the frozen lists.
- **Who writes them.** The maintainer (Claude family) may, since templates are SPARQL with no model call at
  answer time. Then resolution item 5 must be closed in the same commit: EVAL_DESIGN.md:33-38 still picks
  API tiers by price only, so a Claude model could be an evaluated system.
- Evidence: `tests/cq/` holds 12 queries, while 6 categories with at least 8 test and 2 dev families need
  at least 60 distinct shapes.

## F2. Anchors and their split: hold out whole countries

- **Rule.** Dev is three whole countries, one per region; test is the other ten. Every project, national
  organisation and document follows its country. No draw at project level.
- **Why.** 790 of 889 IATI activities name their publisher as a participant or provider (my count), so
  funders tie projects together across countries and a project-level split cannot keep organisations apart. By country it nearly can: 645 of 688 resolver
  clusters lie in one country; the 43 that span countries hold 239 of 2,080 mentions (my count from
  `data/er/records.jsonl` and `clusters.jsonl`).
- **Which countries.** The country with the fewest in-scope records in each region: Rwanda, Kazakhstan,
  Nepal (about 250 of 1,404 records, 18%, against the design's 20%). The rule reads only committed frame
  counts. Disclosure: I saw before proposing it that 10 of the 17 AI-accepted operations are in Uzbekistan.
  If the chair prefers a seeded draw of one country per region, I accept it, with no redraw whatever it gives.
- **Shared entities.** An organisation or record that touches both sides (the 43 clusters, the 31
  multi-country GCF records) may anchor test items only and never a few-shot example.
- **Pack B: all 30,** 24 test and 6 dev, drawn by seed from the eligible clusters (148 single-country
  clusters have at least 3 mentions), stratified by country and by cluster size. Singleton clusters must be
  included in proportion: choosing only merged groups would select anchors where the resolver worked and
  bias the oracle-ER sensitivity run. No greedy selection for coverage.
- **Documents.** A document follows its project; one of the 39 documents that serve several projects
  (README.md:295) is usable only if all its projects are on one side.

## F3. Enrichment whitelist: every decision any instance crosses, dev and test, non-links included

- Dev gold errors would corrupt the SPARQL floor decision and the few-shot examples, so dev counts.
- For count and set questions the crossed set is wider than the links named in the question: a project is
  kept out of a DAC family by its non-link, so every concept carried by any project in the anchor's scope
  is crossed. The tool must compute this closure, not a hand list.
- Expected size: all 62 World Bank sector concepts (64 codes are used in scope; 7 sector concepts have no
  link, and LZ, LP, LC alone cover 162 sector uses) plus the themes templates cross: about 65 to 95.
  The chair's earlier union of 48 is too low for aggregates. If the closure passes 120, verify all 223.
- Keep the random 40 of the rest and the 10 decoys (resolution D1).
- Evidence: `data/enrich/links.jsonl` (223 decisions; 56 non-links; 25 split), DECISIONS.md:1114-1116.

## F4. The trigger: follow D-018 as written; no new option invented after the count is known

- D-018 was pushed before the count (DECISIONS.md:977-982) and already fixes the procedure. Changing it
  now, with 34 known, is the forking path it was written to prevent.
- **Confirmed at least 40:** no widening; proceed.
- **Below 40:** the frozen census runs offline on the widened scope; widen only if that reaches 40
  owner-confirmed matches; otherwise do not widen, cap the questions at confirmed matches and report
  "trigger fired, not widened". This is D-002's discretion (DECISIONS.md:81-84), not a departure from it.
  So option (b) is the default outcome, without the "post-hoc departure" label, and option (c) is rejected.
- **Cross-source project questions are a flagged descriptive stratum in every case,** outside C1 to C5.
  Reason in F7 item 2: the count is pairs, the anchors are operations.
- **Owner's word.** The rule can be fixed by this council. An actual widening still needs one written yes:
  it reopens every hash and label and spends owner hours only the owner can commit. Not widening needs
  nothing more.

## F5. Shortfall rule, fixed before the census runs

Evaluated under the scenario that matches the packs actually returned, never under results.
1. Feasible means at least 8 test and 2 dev families, with disjoint anchors.
2. Enough families, too few instances: lower that category's n to what is reachable and re-simulate power.
   If power for its confirmatory test falls below 0.80 at the assumed effect, the test becomes descriptive
   and the Holm family shrinks, stated in `prereg-v1`.
3. Too few families: no merging of categories and no padding with near-duplicate shapes (the signature
   check stops it). The category is reported "not assessed", with the census table as the reason.
4. A shortfall is not made up by enlarging another category; the pooled tests report their category mix.
- On (d): the risk is narrower than flagged. All 889 IATI records carry DAC codes natively and the code
  lists hold 63 sectors under 21 categories, so hierarchy and native-classification families depend on
  `none`. Policy markers (40 GCF records, none elsewhere: my count) support one flagged family at most.
- On (b): 93 multi-record clusters have at least 3 mentions, 55 of them across sources; with pack A
  declined only 6 registry organisations remain, and (b) fails rule 1.

## F6. While the owner is away

- **May proceed:** the census tool and template pool, the freeze, the packs, the arm datasets and harness,
  scoring code, the second gold implementation (resolution item 2), dev and test questions whose
  dependency is `none` or `registry-exact`, paraphrase drafting.
- **Must wait:** any gold that crosses an unverified item; the final dev set; and therefore the SPARQL
  floor measurement. EVAL_DESIGN.md:145-146 measures the floor on "the 50 KG-answerable dev questions";
  measuring on a partial dev set and again later is two looks at one decision. A trial on the competency
  fixtures is allowed if labelled a pilot and not used for the rule.
- **No arm is run on any test-country item before `prereg-v1`,** including smoke tests.
- **Never returned:** D-020's fallbacks stand (DECISIONS.md:1142-1144). Add: `prereg-v1` names the scenario
  in force; a pack returned after the tag feeds a post-hoc descriptive stratum only. With no census pack
  the confirmed count is 0 (DECISIONS.md:958-960), the trigger fires, nothing is widened, and AI-accepted
  matches support descriptive questions marked "AI-rated links".

## F7. What the plan misses, ranked by cost

1. **Families, not questions, are the effective sample.** The test permutes base questions
   (EVAL_DESIGN.md:96-97) and the power table (lines 109-117) assumes they are independent, but 60
   questions come from about 8 shapes. Results then generalise to instances of 8 shapes. Fix: prefer at
   least 12 families of at most 5 where the census allows; re-simulate power with an intra-family
   correlation; pre-register a family-clustered sensitivity analysis. (An exact sign-flip over 8 families
   has a smallest two-sided p of 2/256, just under the strictest Holm step.)
2. **The trigger counts pairs; questions need operations.** The 34 accepted pairs form 17 operations; one
   operation of 7 units supplies 10 pairs; 10 of the 17 are in Uzbekistan; 19 pairs are ADB with EBRD
   (`data/census/summary.json`, my components count). Reaching 40 pairs would not give 40 independent
   anchors. The census must count operations per split, and the write-up must state the concentration.
3. **Concepts are anchors too, and the rule omits them.** EVAL_DESIGN.md:56 names projects, organisations
   and documents only; (c) and (d) are anchored on sector codes, themes, countries and years. D-014 already
   split the 223 concepts 65 dev and 158 test and changed the links after scoring dev (`concepts.jsonl`,
   DECISIONS.md:607). Fix: extend the rule to every slot type; a concept anchors one split only; state how
   the D-014 split relates.
4. **Gold and the KG arm still share one implementation and one author.** Resolution items 2 and 5 are
   open; the templates now add a third shared layer. The census output should already carry the second,
   non-SPARQL computation per instance, so "non-empty and unambiguous" is checked twice before the freeze.
5. **(e) and (f) have no template to count.** Local documents exist for 484 World Bank projects only
   (README.md:295), so (e) is a single-source category and the census should count eligible document
   anchors per split. (f) needs families defined by kind of absence, with absence checked in the tables
   and the documents. Also PC2's premise is stale: the graph now holds 2,305 text chunks (build report).
