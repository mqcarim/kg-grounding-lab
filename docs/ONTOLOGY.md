# Ontology (KGL) v0.5.1

The kg-grounding-lab ontology models open development-finance project records so that an LLM can be grounded
in them and evaluated against them. Every fact in the graph can be traced to the source file it came from,
and every derived fact to the rule that derived it.

| File | What it is |
|---|---|
| [`ontology/kgl.ttl`](../ontology/kgl.ttl) | OWL 2 DL ontology: 34 classes; 35 object, 26 datatype and 1 annotation property |
| [`ontology/vocab/schemes.ttl`](../ontology/vocab/schemes.ttl) | The lab's controlled vocabularies (SKOS): roles, statuses, milestone types, safeguard categories, access tiers and more |
| [`ontology/vocab/geography.ttl`](../ontology/vocab/geography.ttl) | The three study regions and 13 countries, matched to the EU country authority |
| [`ontology/vocab/mappings.ttl`](../ontology/vocab/mappings.ttl) | Mappings between source taxonomies (`skos:closeMatch`) |
| [`ontology/shapes.ttl`](../ontology/shapes.ttl) | SHACL: 37 node shapes, 99 property shapes and 8 SHACL-SPARQL constraints |
| [`ontology/rules/`](../ontology/rules/) | 7 SPARQL CONSTRUCT rules that materialise shortcuts, superclass types and labels |
| [`tests/cq/`](../tests/cq/) | 17 competency questions, each with its exact expected answer on the fixture |

The vocabulary files hold 64 concepts in 14 concept schemes. Concepts from source code lists (World Bank sectors
and themes, DAC purpose codes, IATI policy markers, currencies) are not written by hand: ingestion (Phase 2)
will load them from the published code lists into their own graph. The fixture carries a small sample of them.

**Namespaces.** Terms, concepts, shapes and instances live under `https://w3id.org/kg-grounding-lab/` (since
0.5.0; before, under `https://mqcarim.github.io/kg-grounding-lab/`; D-017). w3id redirects `…/ont` to the
Turtle file or [the ontology page](https://mqcarim.github.io/kg-grounding-lab/ont/), `…/ont/<version>` to that
release's `ontology/kgl.ttl`, `…/shapes` to the SHACL shapes, and `…/id/…` and `…/vocab/…` to the
explorer's description of the resource. The base is one constant, `kglab.namespaces.BASE`:

| Prefix | Namespace | Holds |
|---|---|---|
| `kgl:` | `…/ont#` | classes and properties |
| `kgv:` | `…/vocab/` | concepts and concept schemes |
| `kgs:` | `…/shapes#` | SHACL: node shapes `kgs:<Class>Shape`, constraints `kgs:<Class>-<constraint>`, and `kgs:Domain-*` shapes for untyped subjects |
| `project:`, `organisation:`, `mention:`, `node:`, `document:`, `chunk:`, `match:`, `srcfile:` | `…/id/<kind>/` | instances |
| `graph:`, `activity:` | `…/id/graph/`, `…/id/activity/` | named graphs and the activities that produced them |

Every query and fixture uses these prefixes; a test rejects any other spelling, so generated SPARQL can be
checked against one prologue ([`src/kglab/namespaces.py`](../src/kglab/namespaces.py)).

## 1. Competency questions

The ontology is designed backwards from the questions it must answer. Each question category of the evaluation
has at least one competency question (CQ): a SPARQL query with its exact expected answer on a synthetic fixture
([`tests/fixtures/mini.trig`](../tests/fixtures/mini.trig)). The test suite runs every one against the
materialised store.

| CQ | Category | Question | What it tests |
|---|---|---|---|
| [01](../tests/cq/cq01-single-fact-status.rq) | (a) single fact | What is the current status of P000001? | Harmonised status |
| [02](../tests/cq/cq02-multi-hop-cofinancier.rq) | (b) multi-hop | Which organisations co-finance a project in Eastern Africa while being the lender on another project in that region? | Role shortcuts after entity resolution; country → region |
| [03](../tests/cq/cq03-aggregation-commitments.rq) | (c) aggregation | Total commitments for projects in Kenya, by currency | Sums only within one currency |
| [04](../tests/cq/cq04-taxonomy-climate.rq) | (d) taxonomy | Which projects, in any source, target a theme under "Climate change"? | Theme hierarchy plus a cross-taxonomy mapping; a marker reported as "not targeted" is excluded |
| [05](../tests/cq/cq05-traceability-chunks.rq) | (e) traceability (fixture only) | Every chunk supporting P000001, with source URL, licence, tier and location | Chunk → document → licence. No template carries it: it is a check of the build, kept as a fixture test (D-027, A3) |
| [06](../tests/cq/cq06-provenance.rq) | provenance (fixture only) | Which source file, under which licence, asserts that P000001 is in Kenya? | Named graph → source file. No template carries it: it is a check of the build, kept as a fixture test (D-027, A3) |
| [07](../tests/cq/cq07-entity-resolution.rq) | entity resolution | Under which names does the World Bank appear, with what probability and method? | Mentions kept beside the resolved organisation |
| [08](../tests/cq/cq08-cross-source.rq) | cross-source | Which records in other sources correspond to AfDB record 46002-XX-0001? | Only accepted matches; a rejected match must not appear |
| [09](../tests/cq/cq09-unanswerable.rq) | (f) unanswerable | What is P000001's disbursed amount? | An empty result, not an error |
| [10](../tests/cq/cq10-temporal.rq) | (c) temporal | Which projects in Eastern Africa actually ended before 2019, and how late? | Planned and actual dates kept apart |
| [11](../tests/cq/cq11-approval-semantics.rq) | (f) absent from the corpus | When was the GCF record approved by its board? | No approval date exists; a start date must not stand in for one. A board did approve the operation, so the record contradicts nothing: the kind is `absent-from-corpus`, not `false-premise` (D-027, B5). The pool's `f-iati-board-approval` asks it of more records than this fixture's one |
| [12](../tests/cq/cq12-definitional.rq) | schema (fixture only) | What does "corresponds to" mean, and which property comes from an approval milestone? | Answered from the ontology and vocabularies alone. No template carries it: it has no entity anchor, and the KG arm's prompt holds the schema (D-027, A3) |
| [13](../tests/cq/cq13-resolved-organisations.rq) | D-017 resolved organisations | Which organisations are named by more than one publisher, by how many and under how many names? | Mentions read through `kgl:resolvedTo` in `graph:er`, including an organisation the resolver built; grouping by the written name finds none |
| [14](../tests/cq/cq14-adb-source-projects.rq) | D-017 ADB projects | How many ADB projects, and how many ADB records report them? | ADB projects are `kgl:SourceProject`s (by project number), not records |
| [15](../tests/cq/cq15-lending-windows.rq) | D-017 lending windows | How many records does each group, the World Bank and the AfDB Group, lend to? | `kgl:financedBy/org:subOrganizationOf*`: lines naming IBRD, IDA or the AfDB count for their group |
| [16](../tests/cq/cq16-amounts-one-currency.rq) | D-017 amounts | The World Bank's total commitment in US dollars to projects in Uganda alone | One currency and one measure; another source's US dollars and a two-country record are left out |
| [17](../tests/cq/cq17-multi-country-records.rq) | D-017 multi-country records | How many records include each country of Eastern Africa? | A two-country record counts in both; the counts add up to more than the region's records |

Categories are those of [EVAL_DESIGN.md](EVAL_DESIGN.md) §2: temporal questions fall under (c), false-premise
questions under (f), and CQ05 checks the provenance chain that (e) relies on. CQ13 to CQ17 each test one graph
convention of [D-017](DECISIONS.md) and state it in the question text, as D-017 requires; the fixture holds the
data that tells each right answer from the one a query that ignores the convention gives.

## 2. Overview

```mermaid
flowchart LR
    P["Project"] -->|locatedIn| C["Country"]
    C -->|inRegion| R["Region"]
    P -->|hasStatus| S["Status"]
    P -->|hasSafeguardCategory| SG["SafeguardOrRiskCategory"]
    P -->|hasClassification| CL["Classification<br/>sharePercent, significance"]
    CL -->|classifiedAs| SE["Sector / Theme"]
    P -.->|hasSector / hasTheme| SE
    P -->|hasParticipation| PA["Participation"]
    PA -->|participationRole| RO["OrganisationRole"]
    PA -->|orgMention| M["OrgMention<br/>mentionName, mentionRef"]
    M -->|resolvedTo| O["Organisation"]
    P -.->|financedBy, coFinancedBy,<br/>hasBorrower, implementedBy,<br/>accountableOrganisation| O
    P -->|reportedBy| O
    P -->|hasFinancing| F["Financing<br/>amount, currency,<br/>instrument, flowType"]
    F -->|provider| O
    P -->|hasMilestone| MS["Milestone<br/>milestoneType, milestoneDate"]
    P -.->|approvalDate, closingDate, …| MS
    PM["ProjectMatch<br/>probability, method, decision"] -->|matchedProject| P
    P -.->|correspondsTo| P
    P -->|hasDocument| D["Document<br/>source, licence,<br/>accessTier, sha256"]
    CH["Chunk<br/>offsets, textSha256"] -->|chunkOf| D
```

Solid arrows are asserted from the sources. Dotted arrows are **shortcuts**, derived by rule from the node they
pass (§4, R2); a dotted date arrow ends at a literal, not at the milestone. Provenance is not drawn: it is held
per named graph (§4, R5).

## 3. Classes

| Class | Specialises | Definition (abridged) |
|---|---|---|
| `Project` | `prov:Entity` | One source's record of a development-finance operation (a World Bank project or an IATI activity) |
| `Organisation` | `org:Organization` | A canonical organisation, after entity resolution |
| `OrgMention` | `prov:Entity` | An organisation exactly as one source record names or references it |
| `Participation` | — | One organisation mention in one role on one project (cf. `org:Membership`) |
| `Financing` | — | An amount in a currency, with a flow type, an optional instrument and an optional provider |
| `Classification` | — | A project-to-concept assignment, with a share percentage or a policy significance |
| `Milestone` | — | A dated lifecycle event of a given type |
| `ProjectMatch` | `prov:Entity` | A decision, with probability and method, that two records describe the same operation |
| `Country`, `Region` | `skos:Concept`, `dcterms:Location` | The study countries (matched to the EU country authority) and regions |
| `Sector`, `Theme` | `skos:Concept` | DAC purpose codes, World Bank sectors and themes, IATI policy markers |
| `Status` | `skos:Concept` | Harmonised lifecycle status (IATI ActivityStatus); source statuses are mapped to it |
| `SafeguardOrRiskCategory` | `skos:Concept` | World Bank environmental assessment category, or ESF risk rating |
| `Document` | `foaf:Document`, `prov:Entity` | A project document, with source URL, licence, access tier and checksum |
| `Chunk` | `prov:Entity` | A span of a document's canonical text: offsets and a hash; the text itself only if the document is open-tier |
| `SourceFile` | `dcat:Distribution`, `prov:Entity` | One retrieved upstream file, with URL, licence, SHA-256, size and retrieval time |
| `NamedGraph` | `prov:Entity` | A named graph; specialised as `AssertionGraph` (from one source file), `DerivedGraph` (from rules, entity resolution or enrichment) and `SchemaGraph` (from one ontology file) |
| `IngestActivity`, `RuleActivity`, `EntityResolutionActivity`, `EnrichmentActivity` | `prov:Activity` | The runs that produce named graphs; a rule run is identified by the SHA-256 of the rule set, an enrichment run by the SHA-256 of its links |

Concept classes for the controlled vocabularies: `OrganisationRole` (also an `org:Role`), `PolicySignificance`,
`Currency`, `FinancingInstrument`, `FlowType`, `MilestoneType`, `DocumentType`, `AccessTier`, `Visibility` and
`MatchDecision`. Every concept is typed `skos:Concept` explicitly as well, so a query need not know the class
hierarchy.

## 4. Design decisions and rejected alternatives

**R1. Reuse before inventing.**
- **Chosen:** SKOS for every code list (IATI code lists convert to SKOS directly, and prompts can show
  `skos:prefLabel`); W3C ORG for organisations and roles; PROV-O for lineage; DCTERMS and DCAT for documents
  and files. Reused terms are declared in the ontology, which keeps it in the OWL 2 DL profile (checked with
  ROBOT in CI).
- **Rejected: importing FIBO.** It is large and has no concept for sovereign lending, which would bloat the
  schema shown to the model. Alignment, if any, is by `skos:closeMatch` (RESEARCH_NOTES §7).
- **Rejected: modelling ISO 3166 directly.** ISO restricts redistribution of the standard. Countries link to the
  EU Publications Office country authority (`skos:exactMatch`, by alpha-3), and ISO codes are kept only as
  literals.

**R2. Two layers: qualified nodes and materialised shortcuts.**
- **Chosen:** full source fidelity lives on n-ary nodes (`Participation`, `Classification`, `Financing`,
  `Milestone`, `ProjectMatch`). The flat properties that LLM-written SPARQL uses (`financedBy`, `hasSector`,
  `approvalDate`, `correspondsTo` and others) are derived from them by tested rules. This is the pattern of
  PROV-O's qualified relations.
- **The mapping is data, not code.** Each role and each milestone type names its shortcut with
  `kgl:shortcutProperty`, so one rule serves all roles and one all milestone types. Adding a role is a
  vocabulary change, with no new rule.
- The store (pyoxigraph) has no reasoner, so rules run to a fixpoint into a separate `inferred` graph, which is
  rebuilt on every run (one rule uses negation). Each run is recorded as a `RuleActivity`.
- **Rejected: shortcuts only.** That loses share percentages, policy significance and the source name behind each
  role.
- **Rejected: qualified nodes only.** Every query becomes a multi-hop pattern, and text-to-SPARQL accuracy falls
  as joins increase. This is a judgement; the evaluation measures it through the SPARQL validity rate.

**R3. Roles are relationships, not types.**
- **Chosen:** roles live on `Participation`. In the fixture, as in real data, the World Bank is the lender on its
  own project and a co-financier on an AfDB project.
- **Rejected: `Lender ⊑ Organisation`.** As a global type, every lender would also become a co-financier
  everywhere.
- The reporting organisation is not a role: it is a fact about the record (`kgl:reportedBy`).

**R4. Entity resolution is evidence, never identity.**
- **Organisations.** Each `OrgMention` keeps the source's name and reference. Entity resolution adds
  `resolvedTo`, with a probability and a method, in its own `er` graph. An unresolved mention yields no role
  shortcut, so a query never guesses.
- **What `graph:er` holds (D-017).** Exact crosswalks first (`iati-ref-crosswalk-1`, `source-crosswalk-1`,
  probability 1). Every other mention resolves through resolver version 2's committed clusters: to the
  registry organisation its cluster reaches, or else to a new `Organisation`, `id/organisation/er/<record>`,
  named after the cluster's representative record (most mentions, then lowest record id), so the IRI holds
  while that record stays in the cluster. Its `skos:prefLabel` is that record's name and the other members'
  names are `skos:altLabel`s, tagged `und` (BCP 47: undetermined), because a source does not say in which
  language it wrote a name. The method and probability are those of the strongest pair joining the record to
  another member (highest probability; on a tie a rule before the model, the strictest rule first, then the
  higher match weight); a record alone in its cluster gets `er-unmerged-2` and probability 1. The resolver
  reads only mentions no exact crosswalk resolved, so these links never change its input.
- **Projects.** Two records of the same operation are linked by a `ProjectMatch` with a decision (accepted,
  rejected or review). Only accepted matches yield the symmetric `correspondsTo`, and each record keeps its own,
  possibly conflicting, facts. Rejected matches stay as evidence (CQ08).
- **Rejected: `owl:sameAs`.** It would merge every fact of both nodes and spread one resolution error
  everywhere. SHACL keeps `correspondsTo` and `owl:sameAs` disjoint and requires an accepted match behind every
  `correspondsTo`.

**R5. Provenance by named graph.**
- **Chosen:**
  - one `AssertionGraph` per source file and ingest run; `DerivedGraph`s for `inferred`, `er` and `enrich`; one
    `SchemaGraph` per ontology or vocabulary file;
  - the `prov` graph describes every other graph: what it was derived from (a `SourceFile` with URL, licence
    and SHA-256, or an ontology file and its hash) and which activity generated it;
  - no triple sits in the default graph, and every named graph is described in `prov`. Both are checked on every
    validation, outside SHACL, which cannot see across graphs.
- **Rejected: RDF 1.2 triple terms.** pyoxigraph 0.5.14 accepts them only in object position, and rdflib 7.6
  cannot parse them, so pySHACL could not validate the graph.
- **Rejected: classic reification.** About six times the size, and awkward for LLM-written SPARQL. Measured
  sizes are in [DECISIONS.md](DECISIONS.md) D-006.

**R6. Licence tier is not access control.**
- `accessTier` (open, local-use, link-only) records what a licence allows the lab to store.
- `visibility` (public, embargoed) is a simulated access-control label, used only in the leakage experiments.
- Keeping them apart stops a licence rule being mistaken for a security rule, and the reverse. SHACL enforces
  the non-redistribution policy: a chunk may carry `kgl:chunkText` only if its document is open-tier, and a
  chunk of a non-open document must span at least 200 characters. The graph publishes each chunk's SHA-256,
  and the hash of a very short span could be matched against guessed text; a minimum span keeps those hashes
  uninformative (DATA_SOURCES.md §2a).
- **What the build writes (decision D-015, ontology 0.4.0).**
  - A World Bank project document is a local-use `Document` with its type (`kgv:doctype`, a scheme added in
    0.4.0), title, date, WDS page, terms and the SHA-256 of its text, in the graph of the project's document
    list (`graph:src-worldbank--documents--meta--P….json`). Its chunks are *not* in the graph: their offsets
    and hashes stay in the local index, and a digest of each document's chunk list is committed in
    `data/documents/worldbank.jsonl`, so a rebuilt corpus can be checked without any text being published.
  - An open text field is an open-tier `Document` of its own (`document:wb-P…-abstract`, `…-pdo`,
    `iati-…-description-<n>`), in the graph of the record it came from, with its chunks and their text. A
    chunk's IRI holds its document's id as well as its own (`chunk:wb-P…-pdo-<chunk id>`), because two
    documents can hold the same text and a chunk belongs to exactly one document.

**R7. Amounts are never converted in the graph.**
- Each `Financing` keeps its reported amount and currency, including XDR (the currency of AfDB's unit of
  account, the UA). Aggregation questions sum within one currency (CQ03).
- Any conversion is a derived value with its own provenance (rate source, date, licence).
- **Rejected:** a single `amountUSD` property at ingestion. It hides an assumption in the data, and the
  exchange-rate source would need its own licence check.

**R8. Dates are typed and never substituted.**
- Each date is a `Milestone` of one type (approval, planned or actual start and end, closing), and each type has
  its own shortcut. There is no fallback: an IATI start date is not an approval date. CQ11 asks for the approval
  date of a record that has none, and the correct answer is empty.
- Date properties have no `rdfs:range`, because sources report `xsd:date`, `xsd:dateTime` or a bare year; SHACL
  allows exactly those forms.

**R9. "Not targeted" is a statement, not an absence.**
- An IATI policy marker reported with significance 0 means the project does *not* have the theme. The
  classification is kept (it is what the source says), but no `hasTheme` shortcut is derived from it. CQ04
  checks this.

## 5. Decision record: RDF (OWL, SHACL, SPARQL) or a labelled property graph

| | RDF in Oxigraph (pyoxigraph) | LPG (for example Neo4j with Cypher) |
|---|---|---|
| Standards reuse | SKOS, PROV, DCAT and ORG are RDF-native; IATI code lists map to SKOS directly | Would have to be re-modelled by hand |
| Validation | SHACL is a W3C standard; shapes are data, versioned and mutation-tested here | Constraints exist, but there is no standard shape language of comparable expressiveness |
| Provenance | Named graphs carry provenance per source without touching the data model | Usually properties on every edge, or a reified pattern |
| Literature on text-to-query | The enterprise KG-QA results this lab builds on use SPARQL over an OWL ontology (RESEARCH_NOTES §2, S5) | There is text-to-Cypher work, but it is not what the cited baselines use |
| Operations | Embedded in Python, no server, runs in CI on Ubuntu and Windows | Needs a server or container in CI |
| LLM fluency | Judgement: models are probably less fluent in SPARQL than in Cypher | Probably more fluent |

**Decision: RDF.** Validation, provenance and standards reuse are core to what this lab demonstrates, and an
embedded store lets the whole pipeline run offline from a single command (`kglab all --offline`).

The main cost is query fluency. It is mitigated three ways: the shortcut layer (R2), the schema and few-shot
examples in the prompt, and a validator with one retry. The SPARQL validity rate is measured, not assumed. If it
falls below the floor in proposal P-4 ([DECISIONS.md](DECISIONS.md)), the response is to change the generator
model, not the data model.

## 6. Validation (SHACL)

**Severity convention:**
- `sh:Violation` means the pipeline built a malformed graph: our bug. Violations count against the run
  threshold.
- `sh:Warning` means the source data is internally inconsistent: sector shares summing to more than 100.5, or
  dates out of order (approval after closing, a start after its end). Warnings are reported as data-quality
  findings and do not fail a run. They sit on their own node shapes, so a warning can never mask a violation.

**What the shapes guarantee:**

| Requirement | Shapes |
|---|---|
| A project has exactly one status and at least one country | `kgs:Project-status` (one of the six harmonised statuses), `kgs:Project-country` |
| Amounts are non-negative decimals with a currency | `kgs:Financing-amount` (exactly one `xsd:decimal`, ≥ 0), `kgs:Financing-currency` |
| A document has a project, source URL, licence, tier and checksum | `kgs:Document-project`, `-source`, `-license`, `-tier`, `-fetchedHasChecksum` |
| A chunk keeps its document, offsets, page or section, and versions | `kgs:Chunk-*`, `kgs:ChunkLocatorShape` (section or page) |
| Non-redistribution policy | `kgs:Chunk-noTextUnlessOpen`, `kgs:Chunk-minimumSpan` |
| Role and date shortcuts are well-formed | `kgs:Project-financedBy` … `kgs:Project-closingDate`; `kgs:Project-milestoneTypeUnique` |
| Entity resolution is evidenced | `kgs:OrgMention-resolutionEvidence`, `kgs:Project-correspondsToBacked`, `kgs:Project-correspondsToSelf` |
| No untyped subject escapes validation | `kgs:Domain-*` shapes target the subjects of each property (`sh:targetSubjectsOf`) |
| Provenance on every triple | `kgs:AssertionGraph-*`, `kgs:DerivedGraph-*`, `kgs:SchemaGraph-*`, `kgs:SourceFile-*`; plus the default-graph and provenance-closure checks (R5) |

Every property shape has an `sh:message`, and a test requires each class property to be constrained on its
class's shape.

**Regression suite:**
- [`tests/shacl_cases.py`](../tests/shacl_cases.py): 361 cases. Each applies one change to the valid fixture and
  lists **exactly** the constraints that must fire, no more and no fewer. Cases include boundaries on both sides
  (sector shares summing to 100.5 and 100.6, chunk spans of 199 and 200 characters, amounts of −0.01 and 0.00)
  and positive cases that must stay valid. One case per property is generated from the ontology's `rdfs:domain`:
  an untyped subject using only that property must break its domain shape.
- Property-based tests (Hypothesis) check, for example, that an amount is flagged if and only if it is negative,
  and that the date shortcuts equal an independent oracle on random milestones.
- The materialised store is validated too, not only the input: a round trip through the store can change a
  literal's datatype (RESEARCH_NOTES F1).

**Mutation checks.**
- [`scripts/shape_mutation.py`](../scripts/shape_mutation.py) deletes, weakens or inverts each constraint in turn
  (each constraint deleted; each numeric bound loosened by one; each comparison or `NOT EXISTS` in a SPARQL
  constraint flipped) and requires a case to notice.
  Of 527 mutants (376 deletions, 142 weakened bounds, 9 flipped operators), all 527 are killed. Mutants
  include constraints nested in `sh:or` lists and qualified value shapes; a mutant that does not apply, or that
  pySHACL cannot load, is reported as an error, never as a kill.
- [`scripts/logic_mutation.py`](../scripts/logic_mutation.py) applies 147 hand-written mutants to the validator,
  materialiser, store, command line, path resolution, fetcher, raw cache, World Bank and IATI normalisers,
  privacy filter, normalised tables, organisation registry, graph builder, pipeline, SPARQL endpoint, entity
  resolution, its evaluator and the distribution check. All 147 are killed.

## 7. Versioning

- The ontology follows semantic versioning, with `owl:versionInfo` and `owl:versionIRI`:
  - **major:** a removed or renamed term, or a tightened constraint;
  - **minor:** an addition;
  - **patch:** documentation only.
  - Before 1.0.0, breaking changes are released as minor versions and listed as **Breaking** in the
    [CHANGELOG](../CHANGELOG.md).
- A test keeps the ontology, shapes, vocabulary and package versions equal and requires a CHANGELOG entry.
- The namespace IRIs are w3id.org IRIs (D-017), independent of where the website is hosted. Their redirect
  rules are in [perma-id/w3id.org#7558](https://github.com/perma-id/w3id.org/pull/7558), merged on 2026-12-17;
  the IRIs resolve.

## 8. Open questions for later phases

1. **FX conversion source and licence**, if any aggregation question needs cross-currency totals (R7).
2. **World Bank sector and theme → DAC mapping.** Done in Phase 2 (decision D-014): every World Bank sector and
   theme in scope gets at most one `skos:closeMatch` to a DAC purpose code or `skos:broadMatch` to a DAC
   category or group, in the `enrich` graph. The two hand-written mappings in `ontology/vocab/mappings.ttl`
   stay as the fixture's examples. A mapping to the Rio markers is still open: a marker is a policy objective
   scored per activity, not a class, so it is not a SKOS match.
3. **Multi-country projects.** `locatedIn` allows several countries. Aggregation by country must decide whether
   to apportion amounts; the default is not to, and to say so.
4. **Country authority licence.** The Publications Office dataset page states "European Commission reuse
   notice"; the decision text itself could not be fetched (RESEARCH_NOTES O5). Only identifiers and names are
   used.
