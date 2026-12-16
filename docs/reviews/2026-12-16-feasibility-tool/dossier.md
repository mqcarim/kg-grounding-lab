# Dossier: implementation questions D-022 leaves open (the feasibility tool)

Date: 2026-12-16. State: HEAD `70494bd`. The design is [docs/FEASIBILITY.md](../../FEASIBILITY.md) as first
drafted; its review by Fable 5.2 is [design-review.md](design-review.md). The maintainer verified the review's two
load-bearing factual claims:
- pyoxigraph 0.5.14 refuses `substitutions` for a variable not in the SELECT projection ("The SPARQL query does not
  contains variable ?x in its SELECT projection"); `VALUES` inside the WHERE clause works.
- The pack B frame (single-country resolver clusters with 3 or more mentions) is 148 clusters, of which one has
  country `multi`; by resolver name records, 58 have several records and 90 one. The chair counted 93 and 55.

Further counts (maintainer, `data/er`): 573 single-record clusters carry 1,043 of 2,080 resolver mentions (the
build's `er-unmerged-2` links). 6 clusters hold a registry organisation; their non-registry records carry 3, 4, 2,
8, 1 and 0 mentions.

The review's findings that implement a ruling as written are adopted without a vote (listed at the end). The
council rules on these questions only, each of which the resolution does not settle.

## Q1. What the signature distinguishes
The five role shortcuts (`implementedBy`, `financedBy`, `accountableOrganisation`, `hasBorrower`, `coFinancedBy`)
and the date shortcuts each give a distinct predicate. Under a predicate-set signature, "who implemented P" and
"who financed P" are two families.
- (a) Distinct predicates are distinct families (as F1 reads literally).
- (b) Predicates of one kind (the role shortcuts; the date shortcuts; the classification shortcuts) are one class
  in the signature, so they are one family.
- (c) Distinct families, but the table also reports families per predicate class, and a category whose families
  come mostly from one class is flagged.
Also: should the signature treat `?p kgl:p/kgl:q ?o` and the two-triple form as one, and ORDER BY + LIMIT 1 as the
superlative twin of MAX?

## Q2. Pack B's strata
F2: "Two strata: several records, one record"; the chair's 93 and 55 justified round 3's "17 and 13". By the
resolver's name records the frame is 58 and 90.
- (a) "Record" means the resolver's name record (58/90), as `data/er` defines it; keep the three rounds as written,
  report the different ratio, do not adjust.
- (b) "Record" means the project records that mention the cluster (to be counted), if that gives the chair's split.
- (c) Re-derive round 3 from the actual ratio.
And: the one `multi` cluster is outside the frame ("whose records all lie in one study country"), so 147.

## Q3. Organisations the resolver did not merge
1,043 mentions are linked to a single-record cluster (`er-unmerged-2`). F1: a single-valued organisation answer
"needs pack A if the organisation is in a merge group". These are in none.
- (a) Such an answer is the organisation as the record names it; it needs no verdict and is tagged `none`
  (the answer is the name as printed by the source).
- (b) It is `er-verified` and unavailable in every scenario (no pack covers it).
- (c) It is available but tagged `er-unmerged`, reported separately.
And for slots: a set or count over such an organisation reads its mention set, which only pack B verifies.

## Q4. Registry organisations that the resolver also clustered
6 clusters contain a registry organisation (the publishers and the 15 registry bodies), with up to 8 further
mentions. A count over a publisher reads them.
- (a) A registry organisation as a slot or answer reads the exact layer only (its crosswalk links); its cluster's
  other records are ignored by gold, and the question frame says "as the publisher reports itself".
- (b) It reads the merge group too, so it needs pack A for that group.

## Q5. Aggregates over an organisation slot other than set and count
F1 keys pack B on reading "an anchor's mention set". Sum and superlative over an organisation slot read it too.
- (a) Yes: any aggregate over an organisation slot needs pack B. (b) Only set and count.

## Q6. Categories (e) and (f) in the census
- (e) has no gold SPARQL; the tool cannot read document text in CI. Proposal: family signature = category, document
  type and frame kind; the tool counts eligible document anchors per family, split and country from the index;
  status "anchors eligible, gold pending"; exempt from the 60% source flag (World Bank only by construction).
- (f): an `absence` kind in the signature; check 2 inverted (both implementations give nothing, on the bare gold
  dataset and on the S4 stand-ins, so no pack can make it answerable); a count of answerable twins of the same
  frame; document absence provable in CI only as "the anchor has no local document" (31 World Bank projects and
  every non-World-Bank record); the rest "document check pending", counted separately.
Adopt, amend or reject.

## Adopted without a vote (they implement a ruling as written)
Every gold query projects its slots and binds them with `VALUES` or substitutions, checked at load. Instances are
dealt one per family per turn up to the planned counts of EVAL_DESIGN section 2, the rest is reserve, never more
than 8 per family. A static guard: link predicates in the gold query imply a minimum tag set, which the Python
lookups must contain; per instance, the SPARQL rerun on the gold dataset with only the instance's required items
must give the same answer; `Links` keeps no cache. Spanning organisations are refused in organisation-slot
aggregates. Theme set or count templates are refused (F3: sectors only); the enrichment stand-in is the D-014 links,
never the 13 `skos:broader`. The F5 and F2 reports the draft omitted (the (d) side count for C3, (b) with and
without `er-verified`, d1 alone, no test signature in few-shot, test answers touching a dev entity, the concept
split against D-014's 65/158, records naming both sides scoped to a test country, the 600-row cut's cost, one
full-graph instance per competency question). The scenario is an item set read from a file; S0 to S4 are presets.
New template fields: `family`, `reserve`, `part`, `side`, `absence`, `cq`, `superlative`, sum unit, value datatype,
country scope; validators for placeholders, glossary slots beside a country slot, an entity anchor, and ADB
activities never printed by title.
