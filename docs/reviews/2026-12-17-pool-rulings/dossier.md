# Dossier: what the pool needs ruled before its pool-complete commit

Date: 2026-12-17. State: HEAD `c641a5f` plus the working tree described here. The pool holds 95 templates:
(a) 19 in 15 families, (b) 24 in 16, (c) 21 in 21, (d) 18 in 18, (f) 8 in 6, x 5, and no (e) template.
`kglab feasibility --authoring` finds every binding's SPARQL and Python answers equal and every template
done. Under D-026 G6 the maintainer has seen only what that runner prints (per template: the bindings that pass
every check but the split, the others by first failed check, the tags, done yes or no). No split, draw, ladder,
status or count by split, country, lane or source has been computed or read. `eval/templates/POOL.json` does
not exist, so the census counts no template.

D-026 left four things unruled: "(e)'s path through the census, (f)'s document check and answerable twins, and
CQ05 and CQ06 ... Each gets its own dossier, or a logged decision to leave it out, before the pool-complete
commit." Part A asks for those rulings. Part B lists what the maintainer set while writing the pool, for the
council to ratify, amend or overturn. After the marker only drops and logged defect fixes are allowed, so
anything ruled here that adds templates must be ruled now.

## Part A. Not ruled by D-026

### A1. (e)'s path through the census

*Text.* D-024 Q6: an (e) template's signature is "its category, document type, frame kind and slot types"; "Its
status is 'anchors eligible, gold pending'. It is never 'reached', never counts as margin, and shows as 'not
evidenced' for C4 and C5"; it is flagged "source-dominated (by construction)". D-025: the 25 (document type,
stratum, kind) pairs in `design.json`; "A (document, kind) anchor is a candidate only if the committed heading
rule finds the kind's section in the local text"; two replacement rules ("section not found",
"slice-answerable") apply in draw order at gold-writing time. FEASIBILITY.md section 3: "an (e) template's
candidates query carries the stratum, so no signature pools strata the list treats differently."

*The gap.* An (e) template has no gold query and no twin, so checks 2 to 5, the static guard and the rerun
cannot run. The tool has no rule for what an (e) instance is, what it requires, or how it is dealt.
`kglab feasibility --authoring` prints "not run (no census path for (e) yet)".

*The maintainer's proposal.*
1. **A template.** One TOML file per pair of `design.json` (25 at most): `category = "e"`, `doc_type`, `kind`
   (from the committed list), one `document` slot printed by its id, a frame that names the document type and
   asks what the kind asks (the no-value rule holds), and a candidates query that carries the stratum
   (document type, the project's instrument group, the date bound). No `gold`, no `python`. The loader checks
   that the pair is in `design.json`, and that the signature is (e, document type, kind, slot types) as D-024
   rules.
2. **An instance.** A candidate document passes check 1 (its id prints one document) and the heading rule
   (`frame_kinds.matching` finds the kind's pattern in a heading of its local text); then check 6 (its side).
   Checks 2 to 5, the guard, the rerun and the full-graph flag do not apply. Outcome "anchor eligible".
3. **Tags and items.** None: the question names a document and reads no link layer. An (e) instance is
   available in every scenario and unlocks nothing.
4. **Draw.** As every category: families by digest, one instance per family per turn up to (e)'s planned counts
   (test 40, dev 10), at most 8 a family; the rest is the reserve, in draw order, which the replacement rules
   consume at gold-writing time. R8 and R9 apply unchanged (no (e) slot is an organisation).
5. **Status.** Fixed as D-024 rules; the table counts anchors eligible per family and the reserve depth.
6. **Text.** The census reads local text only to run the heading rule; it writes document ids and counts, never
   text. `kglab overlap` already guards the committed files.
7. **Authoring.** `--authoring` reports (e) templates like the others: anchors passing every check but the
   split, failures by first failed check (`surface`, `heading`), done yes or no.

*Alternatives.* (b) The census does not read local text; the heading rule runs at gold-writing time and a
failure is a "section not found" replacement. Cheaper now, but the planned count may then rest on anchors the
rule would reject, and the reserve must be deeper. (c) (e) leaves the census and is drawn on its own, as pack B's
anchors are. Its families and status then appear in no ladder at all, which D-024's "anchors eligible" status
presumes.

*Question.* Is the proposal what D-024 and D-025 mean? Must anything else hold before (e) templates are written?

### A2. (f)'s document check and answerable twins

*Text.* EVAL_DESIGN section 2: "(f): the answer is checked to be absent from every source (structured data and
documents); the owner checks 30, stratified." D-024 Q6: "'Absent from the lab's corpus' is one kind, never
split by source"; "'Document check pending' counts toward nothing"; "(f) is reported by absence kind, with
answerable twins." D-026: "(f)'s document check and answerable twins" are not ruled; the table prints "not
computed".

*The pool's (f).* Six families, two absence kinds the maintainer defined (B5):
- `not-published`: the World Bank's disbursed amount (CQ09); its planned and its actual start date (one family,
  `class:date`); the DAC purpose code it reports; the organisation it reports in IATI's accountable role; an
  IATI publisher's environmental and social rating.
- `false-premise`: an IATI record's board approval date (CQ11) and the actual end of a project still in
  implementation (one family, `class:date`).
Every (f) binding gives nothing on the bare gold dataset, on S4 and on the full graph.

*Evidence that the check decides much of (f).* Counts over the committed corpus (regular expressions, no text
read by anyone; World Bank documents are local-use):
- Of 515 World Bank projects, 484 have local documents (ICR 267, ICR review 261, PAD 303, PID 345, project
  paper 318, program document 66). Their local text states a disbursement with an amount for **434** projects,
  an effectiveness date for **394**, and names DAC codes for **17**.
- Of the IATI records, the open text mentions an approval for 56 of 557 ADB and 23 of 158 AfDB records (a
  board within 60 characters for 8 and 1), 2 of 134 EBRD, none of 40 GCF; a safeguard category or
  environmental category for 22 ADB and 2 AfDB records.
So "the World Bank never reports a disbursed amount" is true of its API and false of most of its documents.

*The maintainer's proposal.*
1. **A committed check per template.** Each (f) template names, in its file, the regular expressions that would
   state its field, and the document types to search (local text and open text, all by default). The census runs
   them over every document of the anchor's records. No match: the instance stands ("document check clear").
   A match: the binding is not an instance; the table counts it per template as "document check: hit". The
   patterns are part of the template file, so the pool-complete marker freezes them.
2. **The owner's 30.** The owner checks 30 clear instances, stratified by absence kind, as EVAL_DESIGN plans;
   the table reports the share they found answerable, and the confirmatory reading of (f) carries it.
3. **Answerable twins.** Each (f) template names `answerable`: a template of (a) to (d) that asks the same field
   of an entity whose source publishes it, or `none` with a reason. The table prints, per (f) family: the kind,
   instances clear and hit, the twin and the twin's instance count. Today's pairs: planned start to
   `a-planned-start-date`, board approval to `a-approval-date`, actual end to `a-actual-end-date`, the
   safeguard rating to `a-safeguard-category`, the accountable organisation to `b-adb-project-accountable`.
   The disbursed amount, the actual start and the reported DAC code have no twin in the pool; the proposal
   adds three (a) templates for them (an IATI record's disbursed amount, its actual start, its DAC codes), each
   its own family.

*Alternatives.* (b) Every (f) instance stays "document check pending" until a human reads its documents: (f)
then counts nothing, and its 40 planned questions need some 40 owner reads at least. (c) Restrict (f) to anchors
with no local document (31 World Bank projects) and to open-text patterns: smaller, and still a regular
expression. (d) Drop the `not-published` World Bank templates, whose premise most documents contradict, and keep
the rest under the proposal.

*Questions.* Is a committed pattern check, audited by the owner's 30, an acceptable "check against documents"?
Should the World Bank `not-published` templates stay (with the check removing most anchors), or go (d)? Are
answerable twins as proposed what D-024 meant, and may three (a) templates be added for them before the marker?

### A3. CQ05 and CQ06, and CQ12

- **CQ05** ("Every chunk supporting P000001, with source URL, licence, tier and location") tests the provenance
  chain from chunk to document to licence. A template could ask an open-text document's licence or tier, but no
  evaluation category asks a question of provenance; (e) relies on the chain, it does not ask about it.
  *Proposal:* leave CQ05 out of the pool, logged; it stays a competency query in the test suite.
- **CQ06** ("Which source file, under which licence, asserts that P000001 is in Kenya?") needs `GRAPH`, which the
  loader refuses because an answer must not depend on which graph a triple sits in. *Proposal:* leave it out,
  logged.
- **CQ12** (definitional: what "corresponds to" means, which property comes from an approval milestone) has no
  entity anchor. *Proposal:* leave it out, logged.
- Every other competency question is carried by a template: CQ01 `a-project-status`, CQ02
  `b-cofinancier-also-lender`, CQ03 `c-publisher-country-commitment`, CQ04 `d-country-theme-subtree`, CQ07
  `b-organisation-names`, CQ08 `x-corresponding-records`, CQ09 `f-wb-disbursement`, CQ10
  `c-country-ended-before`, CQ11 `f-iati-board-approval`, CQ13 `c-organisation-publishers`, CQ14
  `c-adb-project-activities`, CQ15 `c-group-country-lending`, CQ16 `c-publisher-single-country-commitment`,
  CQ17 `c-publisher-country-records`. Each is the competency question for one anchor (a country, a project, an
  organisation), not the fixture's query.

*Question.* May CQ05, CQ06 and CQ12 be left out with this log?

## Part B. Set while the pool was written, for ratification

**B1. A country outside the study fails check 6.** Section 5 gives sides to records, documents, organisations
and concepts, and the draw gives the 13 study countries theirs; a country slot could still hold one of the 85
other countries a record names. The tool read it as test. Such a country has no side, and the graph holds its
records only where they also name a study country, so "how many records does ADB report for <it>" would be
answered from part of its records. Check 6 now fails such a slot, and asking for its side raises. Changing the
runner's view: none, by design (the split is not printed).

**B2. Document slots take local-use World Bank documents only.** An open-text document's id names its project
(`wb-P123456-abstract`), so a question about it gives the project away, and the split has no side for it. The
(a) templates already did this; the (b) templates now do.

**B3. (d)'s side is the taxonomy of the answer.** "C3 needs 3 test families on each side" does not say what puts
a family on a side. The maintainer's rule: a DAC code's category is on the DAC side; the World Bank sectors that
map to a DAC code on the World Bank side; a question whose answer holds records is on the side of the
classification it reaches across to. The pool has 10 (d) families on the DAC side and 8 on the World Bank side.

**B4. The gold dataset holds DAC concepts that exist only because of enrichment links.** The builder defines a
DAC concept that no record uses, in its code list's graph, when an enrichment link reaches it
(`build.Builder._dac_concept`). The code-list graphs are in the gold dataset, so 42 DAC purpose codes are in
"bare gold" only because of unverified, AI-proposed links. A question about which DAC codes exist (a category's
codes, a code's siblings) would rest on those links without a tag; the first (d) drafts disagreed with their
twins on exactly these codes. The (d) templates now ask about codes that records are classified under. Options:
(a) keep the template rule; (b) also drop, from the gold dataset, concept definitions whose only reason is an
enrichment link, and let the enrichment stand-in add them (an amendment to D-022 step 2, with
`gold-dataset.json` rebuilt); (c) record the limit only. The maintainer recommends (a) now and (b) as a logged
change before `prereg-v1`, so that no later template can stumble on it.

**B5. (f)'s absence kinds.** `not-published` (the publisher never reports the field) and `false-premise` (the
question presumes a fact the record contradicts, or a field the source's model has no place for). D-024's
"absent from the lab's corpus" kind has no template. Two date templates of one kind share a signature under
`class:date` and form one family each, as D-024 Q1 rules.

**B6. Templates dropped while writing.** `f-gcf-dac`: GCF does report DAC codes; check 2 rejected every binding.
`f-wb-marker`: the World Bank's climate mitigation theme closely matches IATI's mitigation marker in the
vocabulary, so a fair reader could answer with the theme share. `d-country-dac-wb-count`: the same question as
`d-country-dac-wb-projects`, counted instead of listed; kept out as padding.

**B7. A defect fixed (for the record).** The split keyed a resolver cluster by its IRI's last segment, while
answers and slots spell it `er/r-...`; no cluster had a side, and an answer holding one was read as test-only.
Fixed in `c641a5f`; no census had counted a template.

## What is asked

For each of A1 to A3: confirm, amend or overturn the proposal, with any condition. For each of B1 to B6:
ratify, amend or overturn. Name anything else that must hold before the pool-complete commit.
