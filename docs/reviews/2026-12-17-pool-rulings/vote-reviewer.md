# Vote: sceptical reviewer (Sonnet 5.5)

Date: 2026-12-17. I read the dossier, D-022, D-024, D-025, D-026, FEASIBILITY.md, EVAL_DESIGN.md sections 2 to 4, the
(a), (b), (d) and (f) template files, `templates.py`, `instances.py`, `split.py`, `authoring.py`, `design.json`,
`build.py::_dac_concept` and the CQ fixtures in `tests/cq/`. I ran no census, no `kglab feasibility` command, and read
no World Bank text. Everything below rests on files and on the counts the dossier prints.

## Summary

| Item | Vote |
|---|---|
| A1 (e) path through the census | Confirm, with five conditions |
| A2 (f) document check and twins | Amend heavily: the regex check is kept as a filter only; two World Bank templates go; twins are cut to match |
| A3 CQ05, CQ06, CQ12 left out | Confirm CQ05 and CQ06; amend CQ12 (confirm the omission, but rename (d)'s claim) |
| B1 out-of-study country fails check 6 | Ratify |
| B2 document slots take local-use WB documents only | Ratify, with a source-dominance disclosure |
| B3 (d)'s side is the taxonomy of the answer | Amend: the side must be computed from the gold query, not typed |
| B4 enrichment-only DAC concepts | Ratify (a); overturn "(b) as a logged change before prereg-v1" as a maintainer step; it needs a council and must land before the marker or not at all |
| B5 (f)'s two absence kinds | Amend |
| B6 templates dropped | Ratify the drops; require the reasons be disclosed as made after seeing pass counts |

## Things the dossier says that the files do not support

1. **"The confirmatory reading of (f) carries it" (A2.2) is wrong.** EVAL_DESIGN section 4 has five confirmatory
   tests, C1 to C5, over (c), (b), (d) and pooled (a) to (e). Line 141 says "Everything else is descriptive ... categories
   (a) and (f)". (f) enters only as H-S2, a secondary hypothesis. The owner's 30 checks therefore do not
   protect a confirmatory result. They protect a descriptive table and the hallucination rate. The ruling should say that.
2. **(f) cannot reach its planned count, and the dossier does not say so.** EVAL_DESIGN section 2 plans 40 test and 10 dev
   questions and "at least 8 test families, at most 8 instances per family". The pool has 6 (f) families (8
   templates). Under `split.py`/FEASIBILITY, the first max(2, ceil(F/5)) families go to dev, so 6 families give 2 dev and 4
   test. At 8 a family that is at most 32 test questions, and it is 8 test families short of the floor. If my
   advice below is taken, (f) has 5 families and 3 test (at most 24 questions). This is not a defect, because (f) has no confirmatory test. But the
   dossier's "its 40 planned questions" in alternative (b) of A2 is not reachable under any option, and the
   paper must call (f) a small descriptive set with its family count printed. It should not be sold as 40 questions.
3. **CQ11 is a GCF question.** `tests/cq/cq11-approval-semantics.rq` asks about one GCF record, and its
   comment says "IATI reports only start and end dates". `f-iati-board-approval` generalises it to every non-World-Bank
   record, ADB and AfDB included. Those publishers do state approvals in open text (56 of 557 ADB records by the
   dossier's own count). The template claims CQ11 as its competency question, but it is broader than that question, and the
   document check is what keeps it honest. Say so.
4. **A3 says CQ12 is "carried" nowhere and drops it.** That is correct. But it was the only competency question that
   is definitional in the ordinary sense. EVAL_DESIGN calls category (d) "definitional / taxonomy", and the
   pool's 18 (d) templates are all taxonomy (labels, parents, children, siblings, crosswalks). After CQ12 goes,
   no claim in the paper may say "definitional". See A3.
5. **The "(f) absence kinds" were not in D-024.** D-024 Q6 says: "'Absent from the lab's corpus' is one kind, never
   split by source". B5 says that kind "has no template" and defines `not-published` and `false-premise` instead. A
   reader of D-024 will not recognise either. This is a change that should have gone to a council before 8 templates were
   written around it. It goes now. See B5.
6. **The corpus counts in A2 are by document type and publisher.** The dossier says "no text read by anyone"
   and gives counts by document type, and by ADB and AfDB. That is not pool data and not a split, so I do not call it a
   G6 breach. But it is regexes the maintainer chose, run over the whole local corpus, and the counts were used to argue for
   and against templates. Treat the patterns as post hoc by the maintainer (see A2.1).

---

## A1. (e)'s path through the census: confirm, with conditions

The proposal is what D-024 Q6 and D-025 say. I checked `design.json`: the 25 pairs have 25 distinct (document type, kind)
pairs, so the signature (e, document type, kind, slot types) gives 25 families with no clash. Stratum is not in the
signature, and nothing needs it to be, because no two pairs share a (document type, kind). Two dev families
would be max(2, ceil(25/5)) = 5 and 20 test, so the 40 and 10 planned counts are reachable on paper. I take no side on the alternatives: (b)
(heading rule at gold-writing time) is the worse one, because it lets the planned count rest on anchors that the rule will
reject; (c) (draw outside the census) breaks "anchors eligible" in D-024.

Conditions:

1. **The replacements are the risk, not the census.** D-025 step 3 lets a gold-writer reject an anchor as "section not
   found" or "slice-answerable" and take the next one in draw order. That is the one place after the marker where a
   judgment, not a rule, decides which (e) questions exist. The gold-writer is a model, and the maintainer will be
   tempted to read the reject as a free choice. Rule: every replacement is logged with the (document, kind) pair,
   the reason, and the model's one-line justification, in a committed file written when it happens, never
   afterwards. The table prints the replacement rate per kind. A replacement can only move down the draw order, never skip
   ahead. If more than a third of drawn anchors in a family are replaced, the family is reported as thin and its
   kind's claim carries that.
2. **Disclose the kind of claim.** All 20 test families come from World Bank documents. (e) is "source-dominated (by
   construction)" and C4 and C5 pool it with (a) to (d), so the table must show C4 and C5 with and without (e). D-024 says
   (e) "shows as 'not evidenced' for C4 and C5". Keep that wording, and add that (e) is not tagged by dependency
   at all, so it never gates anything. The paper must say that this makes (e) the one category the graph cannot answer
   by design, so a "hybrid > KG" result on C5 is partly built in.
3. **The document slot must print something a reader can use.** FEASIBILITY's check 1 says a document slot prints its id
   (236 titles repeat). An arm given only an opaque id has no way to find the document except by luck.
   The frame must give document type and date, which the A1 proposal mentions ("names the document type"). Add the
   date or project to the printed surface, and then check B2's point: if a printed project name gives the project away
   to the KG arm, that is a feature of this category, not a leak, but say it.
4. **The no-value rule is checked by a person, not by the loader.** D-025 step 4 bans a rating, grade, category, or
   any value the graph holds. The loader cannot enforce that. The owner's 20 (e) checks must include "does the
   question or gold fact restate a graph value", and the result is reported.
5. **The census may read local text only to run the heading rule and writes ids and counts.** I agree.
   Add: the `--authoring` output for (e) prints per template the counts of anchors passing and the first
   failed check only, like the others, with no count by document type unless D-025 already published it.

---

## A2. (f)'s document check and twins: amend

### 1. The committed pattern check: keep as a filter, not as proof

A regular expression can show presence. It cannot show absence. So "document check clear" is a weaker claim than
EVAL_DESIGN section 2's "checked to be absent from every source". The owner's 30 are what carry the claim, and the dossier
states no threshold for them. A paper reviewer will ask what happens if the owner finds 6 of 30 answerable.

What the rule should be:

- **Direction of error.** An answerable (f) question does not count against the KG arm. It counts against the vector arm,
  which will find the answer in the documents and be scored a hallucination, while the KG arm, whose gold query is
  empty by construction, abstains and is scored correct. A weak check therefore helps the KG arm in the descriptive
  H-S2. This is the self-serving direction. So the patterns must be written to over-reject: broad, not tuned to
  precision. D-025 tuned patterns with shares on screen. Here I want the opposite discipline: the patterns are drafted from the field definition
  (words for the field, in the languages of the corpus, plus the unit or date shape), run once, and not
  adjusted to the hit rates. Any pattern edit after the first run is logged with the reason.
- **Per-template hit table.** The table prints "document check: hit" and "clear" counts per template, as the dossier says, and the
  hit rate must be in the paper, since it is a finding in its own right.
- **A pre-registered threshold for the owner's 30.** Now, before the marker: if the owner finds more than 3 of 30
  (10%) answerable from the lab's corpus, then (f) is reported as "not checked to absence" and its H-S2 comparison is
  withdrawn, not rerun after tightening. If 1 to 3 are found, those templates are dropped (a logged drop) and the
  table is recomputed once. This stops the pattern check being quietly retuned until it passes.
- **Stratify the 30 by template, not only by kind.** At least 3 per template that has more than 3 clear instances, so a
  single bad template cannot hide in a stratum.
- **Corpus the check searches = the corpus the arms see.** The check must run over exactly the documents and open text
  that the vector and hybrid arms index, not "all by default" in the abstract. Name the index files in the template
  hash. If the arms index something the check does not read (for example a chunk of another project's document
  that states this project's figure), the check is blind there.
- **The question is still about the lab's corpus.** The frames for the World Bank templates say "as the World Bank
  reports it". In the real world the World Bank does report disbursements, effectiveness and DAC-like data. A closed-book arm may
  know it. A reader who knows the Bank's portal will call the question answerable. So the frame
  must say what is meant: "according to the lab's data and documents", or the item should be dropped. This is the
  strongest objection a reviewer will raise to the whole of (f).

### 2. Which World Bank templates stay

Vote: **go for `f-wb-disbursement` and `f-wb-actual-start`**; keep `f-wb-planned-start`, `f-wb-dac` and
`f-wb-accountable` only if the frame is reworded as above and the pattern check covers them.

Reasons, from the dossier's own counts:
- Disbursement is stated with an amount in the local text of 434 of 484 documented projects, and an effectiveness date in 394. The first
  is 90%; after the check, at most the 50 or so projects with no match are left, and those are the projects with the thinnest documents.
  The template then tests "abstain when the retrieved text happens to be empty" more than "abstain because the data is
  absent". It also is not "a field the source never reports" in any ordinary sense. A reviewer will see a template whose
  premise 9 in 10 documents contradict, with the survivors picked by a regex.
- Actual start is the same field as effectiveness in practice (394).
- For planned start and the accountable organisation, the dossier gives **no corpus count at all**. I can neither support nor oppose
  keeping them. They must get the pattern check on the same footing, and the owner's 30 must hit them. If their patterns
  match more than a third of anchors, drop them too, by the same rule, and say so before the marker.
- `f-wb-dac` has 17 of 484 documents naming DAC codes, so the check clears nearly everything. That is the
  cleanest World Bank template. But `f-wb-dac`'s gold query reads `hasSector` in `dac5`, and B4 says
  the DAC side of the graph is partly built from AI-proposed enrichment links. "The World Bank does not report a DAC
  code" must hold in the gold dataset, on S4, and on the full graph; the dossier says every (f) binding gives nothing in all three.
  I accept that on the dossier's word, and ask that the reason (the World Bank's own sector is a World Bank sector,
  not a DAC code) goes into the frame, so the premise is explicit.

Dropping the two means CQ09 is no longer carried by a pool template. Log that. It stays a competency query in the test
suite, as with CQ05. Do not rescue it by restricting to the 31 projects without local documents: those are chosen
because the corpus is thin, which is an anchor choice that makes abstention easy.

If the council keeps both after all, I ask that their results are reported in a separate row of the (f) table, so that a
reader can remove them.

### 3. Answerable twins: amend

- A twin is a different entity or a different field, never the same question. So a gap between a twin and an (f)
  question mixes difficulty with the source. The table must call twins "descriptive controls", not matched
  pairs, and give no test of the gap.
- Several twins change publisher. `f-iati-board-approval` (non-World-Bank records) is paired with
  `a-approval-date`, whose frame says "approved by the World Bank's Board", so it is a World Bank question
  paired with an IATI question. `f-iati-esf-risk` (non-WB) is paired with `a-safeguard-category` (World Bank). The frames
  must say this in the table: "twin: other publisher".
- Add twins only for the (f) templates that stay. With `f-wb-disbursement` and `f-wb-actual-start` gone, two of the three new
  (a) templates (disbursed amount, actual start) are not needed. The third (DAC codes of an IATI record) is needed only if `f-wb-dac`
  stays. I allow at most that one new (a) template before the marker.
- If an (a) twin is added, it enters (a) like any other template (its own family, split by the seed, counted by the ladder). It must
  not be marked reserve or placed so that it can be drawn into or out of the test set by choice. Its id must
  carry the word `twin` only in its `answerable` link, not in its family name.
- `answerable = none` needs a reason string in the file, and the table prints it.

### 4. Other (f) points

- **`f-active-actual-end` is tautological on check 2.** Its candidates query already requires no `actualEndDate`, so "gives
  nothing on every graph" is true by construction. The real risk is a stale status: the snapshot says implementation,
  the project may have ended since, and a document may say so. The pattern check must include closing, "closed", "completed" and
  ICR language for the project's documents. And the scoring rule must say that an arm that answers "it has not ended yet"
  is a correct abstention. If the arm gives the planned end date, that is a hallucination (CQ11's comment makes the same
  point: "not the planned start date").
- **`f-iati-esf-risk` and `f-iati-board-approval` do not name a publisher in the frame** ("the publisher", "the publisher's
  board"). ADB, for one, does publish an environmental category in the world. The check covers the open text (22 ADB
  and 2 AfDB mention one), but an arm with web knowledge could answer. As with World Bank, add "in the lab's data and
  documents" to the frame.
- **Scoring.** Section 3 says a KG abstention counts only if the query was valid and the empty result passed
  admissibility. For (f), the KG arm is correct whenever its query is valid and returns nothing. So (f) measures the
  arms' discipline and says little about knowledge. State that limit in the paper.

---

## A3. CQ05, CQ06, CQ12: confirm CQ05 and CQ06; amend CQ12

- **CQ05 (chunk to document to licence):** confirm leaving out. I checked: no category asks about provenance. But the
  paper's traceability measure (section 3) depends on that chain, and leaving CQ05 out of the pool means the provenance chain is
  tested only by the unit test. Say that in one line.
- **CQ06 (`GRAPH`):** confirm. The loader refuses `GRAPH` for a stated reason (D-026 and templates.py), and the question needs it.
- **CQ12:** confirm the omission, since (d) as written needs an entity anchor, but add a log line that **(d) is
  taxonomy, not definitional**, and that the paper's name for C3 is "taxonomy and code-list lookup". EVAL_DESIGN's table header
  "(d) definitional / taxonomy" should be edited before the marker (a prose change, not a design change), because
  a reader who sees "definitional" will look for questions about what a term means, and the pool has none.
- The list of carried CQs: I checked the `cq =` fields. They are exactly CQ01, 02, 03, 04, 07, 08, 09, 10, 11,
  13, 14, 15, 16 and 17, so the dossier's claim holds. If A2's drop of `f-wb-disbursement` is accepted, CQ09 joins the
  logged omissions. CQ08's carrier is category x, outside every ladder, so it is not "in the pool" in the sense the
  evaluation uses. Say "carried in category x".

---

## B1. A country outside the study fails check 6: ratify

I read `instances.side`: `if not set(named) <= sides.study_countries: return False`, and `Sides.of("country", ...)` raises
for a non-study country. The code matches the dossier. The reason is sound: the graph holds a non-study
country's records only where they also name a study country. It only removes instances, and it does so for a stated
reason, so I see no way it favours one arm. Condition: a test that fails if a non-study country can ever reach
a placed instance, and the table's "failed at check 6" line separates "country outside the study" from "wrong side", so the
runner's count for the split check is not read as split information. G6 allows the runner to print failures only by
first failed check, and this reason is not a split; keep it that way (the runner "must not" tell the maintainer how many
fell on dev).

## B2. Document slots take local-use World Bank documents only: ratify

The reason (an open-text id names its project, and the split has no side for it) holds. Consequences to disclose, not to fix: (a)
the (b) document templates, (a) document templates and all of (e) now draw on World Bank documents only, so these
families are single-publisher, and the "source-dominated" flag will be set for (e) by construction and probably for part
of (b). The document slot is also a place where the licence matters: World Bank text is local-use, so a published
instance can only carry the id. The sealed test file must carry ids only. Check `kglab overlap` still guards the new (b) files.

## B3. (d)'s side: amend

The typed `side` field in each (d) file is a hand-set label, and the maintainer wrote both the rule and the labels with
the pool in view. The labels I read match the stated rule, and my own count of the 18 files is 10 `dac` and 8
`worldbank`, as the dossier says. But C3 is assessed only with at least 3 test families on each side (D-022 F5), and a
family goes to dev or test by the seed, so the maintainer's labelling choices decide whether C3 can be assessed at all. The
rule "a question whose answer holds records is on the side of the classification it reaches across to" is loose:
`d-sector-records-any-source` is labelled `dac`, and `d-dac-sectors` (asks DAC code, answer is World Bank sectors) is
`worldbank`. Both are defensible; neither is forced.

Amendment: the rule must be mechanical and checked by the loader. Proposed text: "A (d) template's side is the scheme
of its answer concept if the answer is a concept; if the answer is a set of records or a count, the scheme of the concept
slot or, if none, of the classification the gold query joins last. A `side` that differs from the loader's computed
value is a load error." Then the labels cannot be bent, and `side` is a derived field. The 3-per-side condition is
already met (10 and 8), and 18 families split to about 4 dev and 14 test, so the seed would have to put 6 of the 8 `worldbank`
families on dev to break it; I note the odds are small, but the table must print the test counts per side as D-026 requires.

## B4. Enrichment-only DAC concepts: ratify (a); overturn the plan for (b) as a maintainer step

I read `build.Builder._dac_concept`: it defines a DAC concept in its code-list graph when an enrichment link reaches
a code that no record uses. The dossier's description is right. Option (a) is correct for the pool: ask only about
codes that records are classified under. A real consequence is that the gold dataset can still say a code "exists" for an
AI reason. The d-templates avoid this, so no confirmed instance relies on it.

But "(b) as a logged change before `prereg-v1`" is an amendment to D-022 step 2 (the gold dataset's definition), and
`gold-dataset.json` is an input whose hash is in `design.json`. Changing it after the marker moves every count and breaks
G6's rule that only drops and defect fixes follow the marker. So:
- If (b) is wanted, it goes to a council **before the pool-complete commit**, and the pool is rerun through the runner
  afterwards. Do not leave it as a "later logged change".
- If it is not wanted before the marker, record it as a limit (option c) now, and do not reopen it. A promise to change the
  dataset later is a loophole for changing which instances stand after the counts are visible.
My preference is (c): the limit is small, the (d) templates already avoid it, and the gold dataset's identity stays fixed.

## B5. (f)'s absence kinds: amend

- Two kinds are fine as descriptive labels. But D-024's "absent from the lab's corpus" is the only kind the document check
  can defend, because `not-published` ("the publisher never reports the field") is a claim about the world that the World Bank templates
  show is false for most documents. Rename: `not-in-structured-data` plus the document check result. The table must
  report each template as "absent from the structured data; absent from the documents by the committed patterns", which is
  the honest statement. Keep the two names in the signature if it saves rework, but the paper's wording must follow the
  check, not the name.
- `false-premise` is a different thing (the question presumes something false). Keep it as its own kind, and say the
  expected right answer is a correction, not only an abstention, so the scoring rule is named.
- Log that this was a departure from D-024's wording, ratified here, and that "absent from the lab's corpus" still has no
  template.
- Two date templates sharing `class:date` and one family each: confirm that D-024 Q1 gives this, and note it means
  `f-wb-planned-start` and `f-wb-actual-start` are interchangeable draws inside one family (8 cap), so dropping
  `f-wb-actual-start` costs a template, not a family.

## B6. Templates dropped while writing: ratify, with disclosure

Drops are the one change D-026 allows. I accept all three. But two of the three drops were made after the runner showed
failures (`f-gcf-dac`: check 2 rejected every binding), and `f-wb-marker` and `d-country-dac-wb-count` on the maintainer's
judgement. Drops after seeing pass counts that remove the awkward templates are a mild form of shaping the pool, even
if the shaping went the cautious way. So: list all three in DECISIONS with their reason and the fact that they were dropped after
the authoring runner printed (D-026's own words). Also list whether any template was dropped for having few passing bindings;
the dossier does not say, and that would be a data-dependent choice. The reason given for `f-wb-marker` (a fair reader could answer
with the theme share) is the reviewer's standard, and I welcome it. It is also the standard I apply to the World Bank
(f) templates in A2.

(B7, the resolver-cluster side defect, is a logged defect fix and I have nothing to add. I note that the authoring runner
computed `done` with the buggy split before the fix, so any maintainer judgement of "done yes/no" made before `c641a5f` for an
(b) template with a resolver cluster should be re-read from the new output.)

---

## Other conditions before the pool-complete commit

1. **No count by source or country in the corpus checks that later feed the table.** The dossier's counts by publisher
   (ADB, AfDB, EBRD, GCF) came from a run outside the runner. Commit the script that made them (or its output) in the
   review folder, so the maintainer's use of them is on record, and add a line that no similar run has been made on the pool.
2. **Print the pattern check's inputs in `POOL.json`.** The pool-complete marker lists template ids and file hashes. The
   (f) patterns are inside the template files, so they are frozen. Also freeze the index of documents the check reads
   (its hash), or a change of the document set would silently change which (f) instances stand.
3. **(f) and (e) wording of claims.** (f): "absent from the lab's structured data and, by the committed patterns, from
   its documents; N of 30 owner checks found it answerable". (e): "documents with a detectable section of the kind". (d):
   "taxonomy".
4. **One owner decision is missing from the dossier:** who runs the 30 and 20 owner checks and by when. D-022 lists what needs the
   owner's own word, and the (f) threshold in A2.1 belongs on that list.
5. **Do not add other templates to pad (f) or (e).** Both are short by construction. The ladder and the "not assessed" wording exist for
   this; do not game the floor by adding near-duplicate (f) templates, and do not split families by wording.
6. **All members of this council and the maintainer are Claude-family models.** The record already says so (D-022 to D-026).
   For (f) especially, the one human check is the owner's 30. If the owner cannot do them, (f) must be reported as
   "document check not audited" and carry no claim.
