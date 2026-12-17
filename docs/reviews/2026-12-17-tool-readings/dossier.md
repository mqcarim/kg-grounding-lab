# Dossier: the feasibility tool's own readings (R1 to R11, and one tie-break)

Date: 2026-12-17. State: HEAD `ceba4e1`. The tool is built end to end (`kglab feasibility --census`), and no
template exists yet: `data/feasibility/v1/families.jsonl` and `instances.jsonl` are empty, so no reading below
was chosen with a count of families or instances in view. D-022, D-024 and D-025 settle the rules; where their
text did not say what the code must do, the maintainer chose a reading, wrote it in
[docs/FEASIBILITY.md](../../FEASIBILITY.md) as "the tool's", and held it for the council. This dossier asks the
council to confirm, amend or overturn each one **before any template is written and before the freeze**.

For each reading: the text it reads, the gap, the tool's reading, the alternatives, and what each choice costs.
The code is named so a member can check that the reading is what the code does. Every reading has a test that
fails when the code departs from it (`scripts/logic_mutation.py` lists the mutants).

## R1. A single answer read through `resolvedTo` that lands on an unmerged organisation
*Code:* `kglab.feasibility.tags`. *Text:* D-024 Q3: "The answer is the name the record prints, read through
`orgMention` and `mentionName`, and tagged `none` ... A query that uses `resolvedTo` or a role shortcut is never
tagged `none`." It does not say what such a query *is* tagged when the organisation is a one-record cluster.
- **Tool's reading:** it needs that organisation's anchor (`anchor:<org>`, pack B). Reading `resolvedTo` claims
  the organisation's identity, and only pack B has a human look at a one-record cluster.
- (b) Tag it `er-verified` with no item: it is always available. Cheaper, but the gold would then assert an
  identity no human checked.
- (c) Refuse such templates: a single organisation answer must be read through `mentionName`.
- Cost of the tool's reading: such instances are available only if the anchor was drawn (30 of 147 in the
  frame), so most are unavailable in every scenario.

## R2. Census lookups, and an answer that is the absence of a match
*Code:* `kglab.feasibility.links` (`Links.matches`). *Text:* F1's lookup table: "A project match:
`census-verified`, the pair." The census pack (D-018, D-022 resolution F6) shows the owner every accepted and
review pair, the 30 near misses and 10 decoys; the scenario item for the census is the accepted pair (34).
- **Tool's reading:** a lookup is logged only for an accepted pair whose records the query touches. An instance
  that reads "record X corresponds to no other record" requires no item, and is `none` if nothing else is read.
- The gap: the owner may accept one of the 24 review pairs or the 30 near misses. A "no match" gold answer about
  a record those pairs touch would then be wrong, and nothing in the tool would mark it.
- (b) An absence-of-match reading about record X requires an item for every pair in the census pack that
  touches X (accepted, review or near miss): the owner's verdict on each. Census items become pairs of the
  whole pack, not only the 34; the census pack's unlock count changes.
- (c) Refuse templates whose answer depends on the absence of a `correspondsTo` link.
- (d) As the tool reads, plus a flag in the table: the instances whose absence answer a review pair or near
  miss could overturn.

## R3. The reserve and the cap of 8
*Code:* `kglab.feasibility.allocate`. *Text:* F5 and section 7: instances are dealt one per family per turn
"until the planned count ... never more than 8; everything after is the reserve, in order."
- **Tool's reading:** dealing goes on past the planned count in the same way to give the reserve, and the cap of
  8 holds over a family's drawn and reserve instances together, because the ladder fills from the reserve.
- (b) The reserve is every remaining candidate in family-digest order, uncapped; the cap binds the drawn set
  only. A fill could then put 12 instances in one family.
- Cost of the tool's reading: a family with more than 8 candidates never offers its ninth; a category short of
  instances may stay short where (b) would fill it.

## R4. The static guard and an empty answer
*Code:* `kglab.feasibility.instances`. *Text:* section 6's guards: a query's tag and items come from what the
Python side reads; the static guard refuses a query that reads a layer its tag does not name.
- **Tool's reading:** the static guard applies to a non-empty answer only. An empty answer reads no lookup (a
  project with no co-financier has no mention to read), so it would always pass trivially or always fail
  wrongly; the inverted check 2 of (f) and the per-instance rerun on S4 still hold an empty answer.
- (b) Apply the guard to every answer, and accept that (f)'s instances fail it.
- This interacts with R2: an empty answer is often an absence.

## R5. One surface universe for projects and ADB activities; a mixed-country record
*Code:* `kglab.feasibility.surfaces`. *Text:* check 1, "each slot's printed surface names exactly one entity of
its type"; F2, "an organisation that spans both sides ... appears only where the answer needs pack A alone",
and "test only, beside a test country".
- **Tool's reading, part 1:** projects and ADB activities are one universe (`kgl:Project`), because a printed
  title cannot say which kind of record it means. On the current data 329 of 1,404 titled records fail by title.
- (b) Separate universes, each by its own type: more titles pass, but a question could print a title that also
  names a record of the other kind.
- **Tool's reading, part 2:** a record whose study countries include a dev and a test country is treated like a
  spanning organisation: test only, and only beside a test country.
- (b) Drop such records from every slot. (c) Assign them by their first country in code order.

## R6. What the floor of 8 test families counts; when a reserve family qualifies
*Code:* `kglab.feasibility.ladder`. *Text:* F5's order: "feasible (8 test families, 2 dev, the planned
questions, disjoint); fill from reserves, then reserve templates tagged `none` or `registry-exact`".
- **Tool's reading, part 1:** the floor and the family status count the families that hold an available
  *drawn* instance before any fill. A reserve family adds instances, never a family to the floor, because F5
  orders the fill after the floor ("enough families, too few instances").
- (b) Count every family holding an available instance after the fill. More categories reach 8, and the
  margin status rises.
- **Tool's reading, part 2:** a reserve family qualifies for the fill when the union of its instances' tags is
  within `none` and `registry-exact`; one instance tagged otherwise bars the whole family.
- (b) Qualify per instance: the family's `none` and `registry-exact` instances fill, the rest do not.

## R7. The dev split never decides the test
*Code:* `kglab.feasibility.ladder`. *Text:* F5: "feasible (8 test families, 2 dev, ...)".
- **Tool's reading:** a category's step on the ladder is decided by the test split alone. Dev families under 2,
  or dev instances under the planned count after the same fill, are reported as "dev short" beside the step.
- (b) Dev under 2 families makes the category "not assessed", as F5's list could be read.
- Cost of (b): dev is 10 to 14 questions a category, for prompt and pipeline tuning; a category could lose its
  confirmatory test because the three dev countries are thin.

## R8. Which instances are discarded for an undrawn anchor
*Code:* `kglab.feasibility.run`. *Text:* section 7: "organisation-slot instances whose anchor was not drawn are
discarded".
- **Tool's reading:** every instance that needs an `anchor` item outside the drawn and uncut anchors is
  discarded, whatever its slot (an organisation in the answer of a single lookup, under R1, too): no pack can
  make it available. The table counts what the 600-row cut alone costs.
- (b) Discard only organisation-slot instances, and keep the others in the pool as unavailable in every
  scenario. Same availability; the pool counts differ.

## R9. Two templates of one family that bind the same slot values
*Code:* `kglab.feasibility.run`. *Text:* the instance id is the family and the slot values (section 2). A
family may hold several templates when they share a signature.
- **Tool's reading:** they ask one question; the template first by id keeps it, and the other is listed as
  unplaced, with the reason.
- (b) Refuse the pool: a family's templates must not overlap in their bindings.
- (c) Order by the template digest, as the draws order.

## R10. What "crosses the taxonomies" means; a dropped template's instances
*Code:* `kglab.feasibility.run`, `kglab.feasibility.whitelist`. *Text:* F3: "cross-taxonomy set and count
templates ... above 110, theme-crossing templates are dropped".
- **Tool's reading:** a template crosses when its gold query reads `skos:closeMatch` or `skos:broadMatch`. F3's
  "cross-taxonomy set and count templates" are those that also answer a set or a count. A dropped template
  keeps its instances, which need decisions off the whitelist and are available in no scenario.
- (b) "Crosses" also covers a query that reads `kgl:hasClassification` of the other taxonomy without a
  `skos` link. (c) A dropped template's instances leave the pool.

## R11. An instance's country, source, dev contact and full-graph flag
*Code:* `kglab.feasibility.world`. *Text:* F2 deals instances "in passes over the countries in code order"; F5
flags "source-dominated" above 60%; (d) needs the dev side touched; F7.13 asks one full-graph instance per
competency question.
- **Tool's reading:**
  - *country* (the queue lane): the country slot's value; otherwise the first study country, in code order, of
    the records behind the slot entities (a project's record, an ADB project's activities, a document's
    projects, an organisation's mentioning records); otherwise `none`;
  - *source*: those records' publisher, `mixed` for several, `none` for none;
  - *touches a dev entity*: the answer holds a dev-country entity, a dev country, or an entity on both sides;
  - *full-graph instance*: an instance of a competency-question template whose gold query answers on the full
    build graph (`kg.nq`).
- (b) For country: the *answer's* records rather than the slot's. (c) For source: the first publisher in code
  order rather than `mixed`, which keeps `mixed` from forming a source of its own in the 60% test.

## W. The whitelist tie-break
*Code:* `kglab.feasibility.whitelist`. *Text:* F3: "above 110, theme-crossing templates are dropped by highest
family digest". A family can hold several templates, so two templates can share a digest.
- **Tool's reading:** ties are broken by template id; the closure is taken again after each drop. The 19
  fallback links are always on (D-020).
- (b) Drop the whole family at once.

## Asked of each member
For each of R1 to R11 and W: confirm, amend (say how), or overturn (say what replaces it). Name any reading
that changes a pre-registered rule rather than reading it, so it is logged as an amendment, not a reading. Name
any gap the maintainer has not listed. Members may read the repository, `data/feasibility/v1` and the code.
Text from `data/raw`, `data/interim` and `data/documents` is local-only (DATA_SOURCES section 2a) and must not
be quoted.
