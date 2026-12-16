# Review of the first feasibility-tool design (Fable 5.2, 2026-12-16)

Reviewer: Fable 5.2, read-only, against resolution F1 to F6. The text below is the reviewer's report, kept as
delivered (layout only).

Review of docs/FEASIBILITY.md against resolution F1-F6. Nothing was edited or written. Counts are from data/er,
data/documents/worldbank.jsonl (metadata only) and data/normalised; the pyoxigraph and rdflib behaviour was run in
memory on pyoxigraph 0.5.14 / rdflib 7.6.0.

## Findings

**1. Blocker: slot binding as specified does not run (section 2).**
- pyoxigraph 0.5.14 rejects `substitutions` for a variable that is not in the SELECT projection: "The SPARQL query
  does not contains variable ?project in its SELECT projection".
- The design's own example, `SELECT (COUNT(?a) AS ?answer) WHERE { ... ?project ... }`, fails. So do a slot used
  only in a FILTER, in NOT EXISTS, or inside a subquery.
- Fix: require every gold query to project every slot (GROUP BY them in aggregates, carry them through
  subqueries), validate this at load, and have the signature ignore the slot-only Group. Decide before any template
  exists, because it changes the algebra the signature reads.

**2. Blocker: instance allocation misreads F2 (section 7).**
- Ruling: "A category's instances are spread over all its test families in turn, so each family holds as few as
  the pool allows, never more than 8."
- Design: "at most 8 per family; the rest is the reserve". That fills families to 8 (12 families give 96 for a
  40-question category). It has no round-robin to the planned count, and the planned counts (40/60/40/60/40/40
  test, 10/14/12/14/10/10 dev) appear nowhere.
- Fix: put planned counts in `design.json`; fill one instance per family per turn until the planned count; reserve
  rank is everything after.

**3. Blocker: (e) and (f) cannot pass sections 3 and 4 as written.**
- (e) has no gold SPARQL, so no signature. (f) has `answer = "absent"`, which check 2 ("not empty") rejects. Two
  kinds of absence over the same predicate also collide in one family. F7.13: "(f) families are defined by the
  kind of absence".
- (e) needs, from the index only:
  - a `candidates` query over document metadata, with signature = category + doc type + frame id + slot types;
  - eligible anchors per family, split and country. I count 1,512 documents, 1,225 test and 287 dev, with all 39
    multi-project documents on one side;
  - a status of "anchors eligible, gold pending", not "reached";
  - an exemption from the 60% source flag.
- There are only 6 doc types, so doc type alone cannot give 8 test + 2 dev families; frame kind must be in the
  signature.
- Check 1 matters for (e): 236 titles repeat, covering 593 of 1,560 index rows. Document slots need
  `surface = "id"` or project plus type plus date.
- (f) needs:
  - an `absence` field in the signature;
  - check 2 inverted (both implementations empty on bare gold and on S4 stand-ins, so no pack can make it
    answerable);
  - a count of answerable twins of the same frame;
  - a document-absence flag from the index. `--check` runs in CI without text, so only "anchor has no local
    document" is provable: 31 World Bank projects and every non-World-Bank record. Everything else is "document
    check pending", counted separately.

**4. Major: tags from Python lookups alone are not a faithful reading of "derived from what the instance reads".**
- The gold answer is the SPARQL. The Python side is right for non-links, which SPARQL cannot see, but it can
  under-read:
  - a memoised helper records the lookup for the first instance only;
  - a function can read a table column or `data/er` directly, bypassing `Links`;
  - `any()` and early returns skip lookups.
  Agreement on the answer catches none of these.
- Cheapest guard, two parts:
  - Static: link predicates in the algebra (`resolvedTo`, the five role shortcuts, `closeMatch`/`broadMatch`,
    `correspondsTo`) imply a minimum tag set; assert the Python tags contain it.
  - Per instance: rerun the SPARQL with stand-in layers cut down to the instance's required items (bare gold for
    `none`/`registry-exact`) and require the same answer.
- Also ban caching inside `Links` and reset its log per instance.

**5. Major: section 6's table has holes against F1.**
- Unmerged mentions have no row. 573 single-record clusters carry 1,043 of 2,080 resolver mentions. They are not
  in the exact layer and not in a pack A group. F1 asks for pack A only "if the organisation is in a merge group",
  so the design must state their tag and which layer supplies them under S0.
- Row 3 keys on "set or count". F1 keys on reading "an anchor's mention set", so a sum or superlative over an
  organisation slot also needs pack B.
- A set of organisations as the answer (implementers of project P) has no row. It needs every merge group its
  mentions touch.
- Registry organisations are not purely `registry-exact`. 6 resolver clusters hold a registry organisation, 5 of
  them with non-registry records (18 mentions, 8 for AfDB). A count over a publisher reads those. They are barred
  from pack B, so the item must be the pack A group, or the instance is unavailable in every scenario.
- A spanning organisation in an organisation-slot aggregate must be rejected by a named check. F2: "appear only in
  test families whose answer needs pack A alone". 43 clusters span countries; 14 span both sides.
- Enrichment: the closure "for the projects in its scope" does not cover a reverse lookup (which sectors map to
  DAC code X), which depends on all 62. Refuse set or count templates that quantify over themes (F3: "World Bank
  sectors only"). State that the enrichment stand-in is the D-014 links only, never the 13 `skos:broader`.

**6. Major: signature (section 3).**
- Different templates collide: `?p :p ?b . ?b :q ?c` and `?p :p ?b FILTER NOT EXISTS { ?b :q ?c }` give the same
  predicate set.
- Near-duplicates escape: `:p/:q` is one SequencePath while the two-triple form is two predicates. `ORDER BY DESC
  LIMIT 1` has no aggregate node while `MAX` does. A role shortcut and `hasParticipation` + role constant differ.
  The five role shortcuts and six date shortcuts each become a family.
- Normalisation to specify and unit-test now:
  - expand sequence paths, keep inverse marks, sort alternatives;
  - add a negation marker for NOT EXISTS/MINUS, and OPTIONAL;
  - treat ORDER+LIMIT as a superlative operator with direction;
  - list aggregates as a sorted tuple with DISTINCT and nesting;
  - include constant IRIs in object position; use full IRIs;
  - build the string from your own extraction, not rdflib's repr.
- The family digest depends on this string, so any later change reshuffles dev and test.
- Record as a ruling whether role and date shortcuts are separate families.
- The TOML has no `family` field, yet section 3 refuses "two family names".

**7. Major: omitted F5 and F2 rulings.**
- "C3 is assessed only if (d)'s test families include at least 3 on the DAC side and at least 3 on the World Bank
  side": no `side` field, no check.
- "The tool reports (b) with and without the `er-verified` families": absent.
- "d1 must pass the ladder alone": absent.
- "A test proves no few-shot example has a test signature": absent.
- "the tool reports how many test answers touch a dev entity": absent.
- The concept split cross-tabulated with D-014's 65/158: absent.
- "A record that names countries on both sides anchors test questions only, scoped to a test country": section 5
  says only "else test". 14 records are affected (13 GCF, 1 EBRD).
- "never appears in a few-shot example": absent.
- The 600-row cut's cost to (b) is not in the table.
- F7.14, one full-graph instance per competency question: absent.

**8. Major: pack B order is sound only if stated as one pass.**
- Order: validity on S4 stand-ins, treating every cluster as verified; eligibility; draw; 600-row cut; discard
  organisation-slot instances whose anchor was not drawn; instance draw and reserve; whitelist closure; 110 cap.
- Circular spots: the cap drops theme templates after anchors were made eligible by them, and the closure
  "reserves included" counts instances no scenario can reach. Assert that every drawn anchor still has an instance
  after the cap; report, never redraw.
- My frame count differs from the chair's. I get 148 clusters, but 58 several-record and 90 single-record (chair:
  93 and 55), and one of the 148 has country `multi`. Define "record" and report the difference as D-023 did. The
  17/13 result was justified by the 93/55 ratio.

**9. Major: scenarios are pack sets, but F6 freezes "which packs and items were returned".** Take the scenario as
an item set from a file; S0 to S4 become presets.

**10. Minor: format fields to add before 90 files exist.**
- `family`, `reserve`, `part` (d1/d2), `side`, `absence`, `cq`, `superlative`, sum unit, value datatype,
  country-scope slot.
- Validators: frame placeholders equal slots; a publisher or registry slot requires a country slot; a template
  with no entity anchor is refused; ADB activity surface is never a title (F1), even when unique.
- Never write a set size or count in `checks`.
- "IRIs to their local ids" should be scheme:code.

## Keep

- Counts and ids only, with `--check`.
- The gold dataset with the regenerated exact layer and query guard.
- The single draw device.
- Recording the failing check per rejected binding.
- Python-side recording of non-links and the closure (keep it, add the guard in finding 4).
- Entity split rules for documents, activities and census operations.
- Ladder thresholds and status labels.
- `countries.json` written before any template.
