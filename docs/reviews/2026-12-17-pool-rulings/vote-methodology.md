# Vote: research methodology (Opus 5.5)

Date: 2026-12-17. Dossier: `docs/reviews/2026-12-17-pool-rulings/dossier.md`, at HEAD `c641a5f` plus the staged
working tree.

## What I checked, and what I did not

I read the dossier; D-022, D-024, D-025 and D-026 with their resolutions; FEASIBILITY.md; EVAL_DESIGN.md; every
(d) and (f) template file and the frames of the (a), (b) and (c) templates; and the modules `templates.py`,
`authoring.py`, `frame_kinds.py`, `split.py`, `allocate.py`, the document fields in `facts.py`, and
`build.Builder._dac_concept`. I counted templates and family names per category from the files. I ran no
`kglab feasibility` command. I computed no split, draw, count by split, country, lane or source, whitelist,
scenario, ladder or status, and I opened no document text. I did start one command that would have read the
document index in `data/documents/`. It was blocked before it ran, so I read nothing from it. Where I state the
dev and test family counts below, I derived them from the published rule (the first max(2, ceil(F/5)) families
of a category are dev) and the family counts. No digest was computed.

## Summary

| Item | Vote |
|---|---|
| A1 (e)'s path | Confirm, amended: all 25 pairs, the stratum checked against `frame_kinds`, the heading results in a committed file, and the path built before the marker |
| A2 (f)'s document check and twins | Confirm the mechanism, amended: patterns may only grow, the check reads what the arms read, an owner-audit protocol with a default, sensitivity strata, and a defined use for the twins |
| A3 CQ05, CQ06, CQ12 | Confirm, with two conditions |
| B1 Non-study country fails check 6 | Ratify |
| B2 Document slots are local-use only | Ratify |
| B3 (d)'s side | Ratify the field; amend the C3 gate so that only d1 families count toward a side |
| B4 Enrichment-only DAC concepts | Amend: option (b), done before the pool-complete commit and never after it; keep (a) |
| B5 (f)'s absence kinds | Amend: mechanical definitions; `f-iati-board-approval` moves to the not-published kind; rename that kind |
| B6 Dropped templates | Ratify, with the same "fair reader" test applied to every (f) template that remains |

The most important finding is not among the questions asked. **As the pool stands, (f) cannot reach the
floor.** (f) has 6 families. Under the dev rule, 2 of them are dev and 4 are test. That is below the floor of 8
test families (D-022 step 6, EVAL_DESIGN section 2), and the cap of 8 instances a family limits (f) to 32 test
instances against 40 planned. The outcome follows from the family count alone, whatever the draw. Templates can
be added only before the marker. See "Before the pool-complete commit", item 1.

## Factual corrections to the dossier

1. **A2's twins.** The dossier says the three proposed (a) templates are "each its own family". The one that
   asks an IATI record's actual start reads a date shortcut. Under D-024 Q1, `class:date` gives it the
   signature of `a-project-date`, which already holds 4 templates (approval, planned start, actual end,
   closing). The loader would refuse it under a new family name. So the proposal adds 2 families to (a), not
   3, and the actual-start twin shares `a-project-date`'s cap of 8 instances with four other templates.
2. **A2, proposal item 2.** "The confirmatory reading of (f)" does not exist. (f) is descriptive (EVAL_DESIGN
   section 4: "Everything else is descriptive ... categories (a) and (f)"), and H-S2 is a secondary hypothesis.
3. **A2's evidence and G6.** The counts in A2 were computed outside the authoring runner. Several are counts by
   source (ADB 56 of 557, AfDB 23 of 158, EBRD 2 of 134, GCF 0 of 40; safeguard mentions for 22 ADB and 2 AfDB
   records) over exactly the anchors of `f-iati-board-approval` and `f-iati-esf-risk`. G6 stage 1 says the
   maintainer uses the authoring runner only and computes no "count by ... source" for the real pool. These
   counts reveal nothing about the split, a ladder or any arm, and source dominance is a flag, not a gate, so I
   see no harm to validity. It is still a departure from G6's letter. It should be disclosed in the decision
   entry as D-025 disclosed its heading census, with the counting script and its output committed.
4. **D-024's kind.** The dossier quotes D-024's "absent from the lab's corpus" kind without its definition. The
   resolution defines it: "'No local document' is one absence kind, worded 'absent from the lab's corpus' and
   never split by source". It is the one absence the council expected to be provable without reading text.
5. **A1 item 6 and A2 item 1 ("the census reads local text").** CI cannot do this. Local text lives in
   `data/interim/` (`documents.CHUNKS_DIR`), which is gitignored, and CI's graph job runs `kglab feasibility
   --check --census` and `--authoring`. A census that reads text would fail or differ in CI. See A1.4.

Every other claim I could check held. The counts are 95 templates, (a) 19 in 15 families, (b) 24 in 16, (c) 21
in 21, (d) 18 in 18, (f) 8 in 6, x 5. The (d) sides are 10 DAC and 8 World Bank. B1 is in `instances.py`, and
B2's document ids are confirmed by `facts.Document` (`wds-...` for local documents, `wb-P181434-pdo` for open
text). B4's mechanism is confirmed: `_dac_concept` writes into the code-list graph. The CQ map in A3 matches the
`cq` fields. I could not check the figure of 42 codes in B4 without running the build.

## A1. (e)'s path through the census: confirm, amended

The proposal is what D-024 and D-025 mean. Each (document type, kind) pair is unique across the 25 pairs of
`frame_kinds.LIST`, so one template per pair gives one family per pair with the signature D-024 rules. I reject
alternative (b) because R3 caps a family's drawn and reserve instances together at 8. With 40 planned test
questions over about 20 test families, a family has about 2 drawn instances and at most 6 in reserve. Heading
failures found only at gold-writing time would use up that capped reserve. I reject (c) because D-024 gives (e)
a status in the table.

Amended rules:
1. **All 25 pairs, chosen by no count.** Exactly one template per pair in `design.json`, all of them, written
   before the marker. The maintainer has seen D-025's per-pair shares, so writing a subset would be a choice
   made with counts on screen. The loader refuses an (e) template if its pair is not in `design.json`, if two
   templates share a pair, if it has a `gold` or `python` field, or if it has any slot other than one
   `document` slot printed by its id.
2. **The stratum is checked, not trusted.** A test, repeated at census time, holds each (e) template's
   candidate documents equal to the documents that `frame_kinds.kinds_for` gives the kind from the committed
   fields. A document that serves several projects is a candidate only if every one of its projects' strata
   lists the kind. Today a multi-project document could fall into two strata through two index rows.
3. **Check order:** `surface`, `heading`, `split`. The outcome is "anchor eligible". Tags: none. The (e)
   instance is available in every scenario. R3, R8, R9 and R11 apply as proposed.
4. **Text through a committed file.** One local command runs the heading rule and writes
   `data/feasibility/v1/headings.json`. It holds, per local document id, the kinds whose section the rule finds
   and the SHA-256 of the text it read, and no text. The census and the authoring runner read this file. CI
   checks its hash; a local `--check` recomputes it from the text. The council should say, for the record,
   that a per-document flag of this kind is consistent with D-001, since it carries ids and booleans only.
5. **Replacement stays within R3.** "Section not found" and "slice-answerable" replacements draw from the
   family's reserve in draw order, never from instances beyond the cap. A family whose reserve runs out is
   short. Replacements are counted per kind and per stratum.
6. **Built before the marker.** The (e) census path is implemented and tested on the fixtures before the
   pool-complete commit, so the first counted run reports (e) in full. It should not be designed after the
   other categories' tables have been seen.

## A2. (f)'s document check and answerable twins: confirm the mechanism, amended

A committed pattern check, audited by the owner's 30, is an acceptable operational form of EVAL_DESIGN's
"checked to be absent from every source". It is mechanical and frozen, and alternative (b) would need some 40
owner reads at a minimum, which this owner's record makes unlikely. The check has one direction of error that
matters: a missed statement leaves an answerable item in (f). The vector and hybrid arms can read such an item's
documents and the KG arm cannot. The vector arm then answers correctly from a document and is scored as
hallucinating, so pattern misses bias H-S2 toward the KG arm. The amendments below are there to bound and show
that bias.

1. **Patterns may only grow.** Each (f) template lists `document_patterns` in its file. The first committed
   list is the one behind the dossier's counts. Any later version must contain every earlier pattern, and a
   test compares each list with its first committed version. Reason: `--authoring` will print each template's
   bindings that fail on `document`, so narrowing a pattern to keep anchors would be a forking path. A pattern
   that hits too often costs only anchors. After the marker the list cannot change at all (G6 stage 2: a
   change to which bindings are candidates is not a defect fix).
2. **The check reads what the arms read.** It covers three sources:
   - the text of every indexed local document of the anchor's records, as the vector arm indexes it (the
     source text of chunk-1);
   - the open text slice of those records;
   - every chunk of any document that contains the anchor's id.

   The check covers every document type, with no narrowing. A match anywhere in that text is a hit. A document
   with no extracted text is in no arm's corpus, so it is not a gap. For `f-active-actual-end`, an indexed ICR
   or ICR Review of the project is a hit by itself: a completion report means the project ended. This can be
   read from the index, without text.
3. **Check order:** `surface`, `answer` (inverted), `agree`, `guard`, `document`, `split`, `full-graph`, so
   the authoring runner's `passing` excludes document hits whatever the family's side.
4. **Text through a committed file**, as in A1.4: per (template, anchor), hit or clear, with the SHA-256 of
   every text read.
5. **The owner's 30.**
   - *Draw.* The 30 come from the placed (f) test instances that are clear, ordered by
     `20261216|f-audit|<template>|<slot values>`. They are stratified by absence kind in proportion, with at
     least 2 for each family that has a clear test instance.
   - *Method.* For each item the owner searches the anchor's documents and open text with terms of their own,
     not the patterns, for at most 8 minutes. The verdict is found, not found or unsure; unsure counts as found.
   - *Use.* A found item is a gold error and leaves (f) for every arm. The share found, with its Wilson 95%
     interval, is printed beside every (f) result.
   - *Burden.* About 4 hours, to be written into EVAL_DESIGN section 9.
   - *Default.* If the 30 are not returned by the pack expiry, (f) is reported as "pattern-checked, not
     audited". Nothing waits.
6. **Sensitivity strata, pre-registered.** (f) is reported on all clear instances, on the owner-audited
   subset, and on anchors with no local document. The last stratum is D-024's "absent from the lab's corpus".
   It is free of the pattern-miss bias, because no arm can read a document that does not exist. This puts
   D-024's kind to use without making it a template kind.
7. **Keep the World Bank not-published templates (reject alternative (d)).** Their questions invite the error
   (f) exists to measure: substituting a neighbouring value, such as the commitment for the disbursement or
   the approval date for the start. The check reduces them to instances that really are absent. With at most 8
   instances a family, a remainder of a few dozen anchors is enough.
8. **Twins: the reading is right, and it needs a defined use.** D-024's papers spoke of "answerable twins of
   the same frame". For a not-published field no binding of the same frame can be answerable, so "the same
   field, from a source that publishes it" is the only workable reading. Adding the twin templates before the
   marker is allowed (D-026 G2 requires the twins to be computed before it).
   - *The field.* `answerable = "<template id>"`. The loader checks that the twin is in (a) to (d), that it
     takes the same slot type, and that its gold query reads the (f) template's field predicate after the
     class map.
   - *The analysis*, descriptive and pre-registered in EVAL_DESIGN section 3. Per arm and per absence kind,
     the (f) correct-abstention rate is reported beside the same arm's abstention rate on the twins' test
     items, with the difference and a cluster-bootstrap interval. An arm that also abstains on the twins
     shows no discrimination, and the table says so.
   - *Why pooled by kind.* Most date twins share `a-project-date`'s 8 instances, so per-family figures will
     be too thin; per-family counts are still printed.

## A3. CQ05, CQ06 and CQ12: confirm, with two conditions

CQ05 and CQ06 are provenance questions that no evaluation category asks. CQ06 also needs `GRAPH`, which the
loader rightly refuses. I add a reason for CQ12. The KG arm's prompt contains the schema (EVAL_DESIGN section
1), so a question about what an ontology term means tests reading the prompt, not grounding. Inside (d) it
would inflate C3 for the KG arm by construction.

Conditions:
1. FEASIBILITY section 8 and D-022's "one full-graph instance per competency question" become "per competency
   question a template carries (14 of 17)". CQ05, CQ06 and CQ12 stay as fixture tests in `tests/cq/`, run by
   CI. EVAL_DESIGN section 3's traceability rule for (e) is where provenance is evaluated.
2. If B5 is amended as I propose, ONTOLOGY.md's CQ11 row ("(f) false premise") changes, with a log entry.

## B1. A country outside the study fails check 6: ratify

This is right. A non-study country's records are in the graph only where they also name a study country, so
gold for it would be a partial count presented as complete. Implemented at `instances.py` lines 87 to 90 and
126 to 128. Replace FEASIBILITY section 5's "for the council's ratification" with a reference to this ruling.

## B2. Document slots take local-use World Bank documents only: ratify

Confirmed. Open-text ids name their project (`wb-P181434-pdo`), and `split.document_projects` gives sides only
to indexed local documents. Local ids (`wds-...`) give nothing away.

## B3. (d)'s side: ratify the field, amend the C3 gate

The field as written is mechanical, and I verified the counts: 10 DAC and 8 World Bank. But the C3 condition
exists for the reviewer's one-source objection in D-022: a (d) result must not rest on one taxonomy's data.
Under the answer rule, all four d2 families on the DAC side are anchored on World Bank entities:

- `d-sector-dac` and `d-theme-dac` (a World Bank sector or theme);
- `d-project-sector-dac` (a World Bank project);
- `d-sector-records-any-source` (a World Bank sector).

So the DAC side could be met with World Bank data and the lab's crosswalk alone. Every d2 question reads both
taxonomies, so a d2 family is evidence for neither side on its own.

**Amended rule:** C3 is assessed only if (d)'s test families include at least 3 **d1** families on the DAC side
and at least 3 **d1** families on the World Bank side. d2 families keep their `side` field for reporting, and
the table prints both counts. The pool holds 6 d1 families on each side, and 4 of (d)'s 18 families go to dev,
so the gate is unlikely to bind. The gate also becomes the same whether or not the enrichment pack comes back,
because without it d2 is not built and d1 counts alone anyway.

## B4. Enrichment-only DAC concepts in the gold dataset: amend, option (b) now

D-022 step 2 keeps every unverified layer out of gold. Enrichment output written into a code-list graph gets
around the very test that enforces this. So (b) is a defect fix that carries out D-022 step 2, not a change to
it. Doing it after the marker would change the counted census after its table was seen, which is the forking
path G6 exists to stop.

**Rule:**
- Before the pool-complete commit, the gold dataset drops every concept definition (and its parent category's,
  where that exists only for it) whose only reason is an enrichment link. The enrichment stand-in adds them
  with the decision as their item.
- `gold-dataset.json` is rebuilt, and `--authoring` is rerun with any change in a template's pass or fail line
  printed in the commit message.
- A test asserts that every DAC concept in the gold dataset is used by some record.
- After this, the per-instance guard catches any `none`-tagged reliance on such a code without a special check.
- Keep (a) as well: the frames already say "codes that records are classified under".
- If the council declines (b), it must be (c) for good, never (b) between the marker and `prereg-v1`.

## B5. (f)'s absence kinds: amend

The kind is part of the signature and the unit (f) is reported by, so its definition must be mechanical. Today
`false-premise` has two limbs, a fact the record contradicts or "a field the source's model has no place for".
The second limb overlaps `not-published`, so the maintainer decides which kind a template is in.

**Amended definitions:**
- `false-premise`: the frame states or presupposes a fact about the anchor that the gold dataset contradicts.
  The template's candidates query must contain the condition that shows the contradiction (for
  `f-active-actual-end`: status 2 and no actual end date).
- The other kind covers every other (f) template: the frame presupposes nothing the record contradicts, and no
  source in the lab's corpus states the field for the anchor (empty on bare gold, S4 and the full graph, and
  the document check clear). Rename it `not-in-sources`. "Not published" makes a claim about the world that
  the dossier's own evidence contradicts for disbursements: the World Bank states them in most ICRs. Renaming
  changes only digests, and no split has been computed, so it costs nothing now and cannot be done later.
- **Reclassify `f-iati-board-approval`.** Its frame presupposes a board approval, which did happen (GCF, ADB,
  AfDB and EBRD boards approve their operations). The record contradicts nothing; IATI simply has no approval
  date type. Under the definitions it is `not-in-sources`. By signature it then joins the two World Bank date
  templates in one family. The family count stays at 6, and ONTOLOGY.md's CQ11 row changes with a log entry
  (A3).
- D-024's "absent from the lab's corpus" is not a template kind. It is the reported stratum of A2.6.

## B6. Templates dropped while writing: ratify, with conditions

- `f-gcf-dac` failed check 2 on every binding. The drop is mechanical.
- `d-country-dac-wb-count` I ratify under a stated rule: **a template that counts the set another template of
  the same category lists is padding** (D-022 step 6). The rule allows set and count pairs across categories,
  such as `b-organisation-implementing-projects` and `c-organisation-country-implementing`, which the pool
  already has.
- `f-wb-marker` was dropped on a judgement: a fair reader could answer with a neighbouring graph value. That
  test must be applied to every (f) template that remains, and recorded in each file as the nearest graph
  value and why it is not the answer. Otherwise the drop is a one-off choice. `f-wb-accountable` is the
  closest case. For a sovereign operation the borrower is a natural reading of IATI's accountable role, and
  the graph holds the borrower (`a-printed-borrower`). On the test applied to the marker, I would drop it, or
  reword its frame so that the borrower plainly does not answer it. Dropping it makes the (f) shortfall worse
  (item 1 below).

## Before the pool-complete commit

1. **(f) reaches the floor, or is logged short by design.** (f) needs at least 10 families for 8 to be test
   (F of 10 or fewer gives 2 dev). Families the document check empties do not count (R6). So I recommend at
   least 13 families, which leaves 10 test families and a margin of 2. New families must be real absences
   under B5's definitions, with patterns and twins; D-022's "never pad" holds. Make the floor mechanical:
   `--complete-pool` refuses a pool in which any category (a) to (f) has fewer than 10 families. That figure
   is already printed by the authoring runner and reads no split. If the council prefers to accept (f) as
   short, that must be a logged decision now, with H-S2 marked "not assessed" in EVAL_DESIGN before the tag.
2. All 25 (e) templates written, and (e)'s census path built and tested (A1).
3. The document check, its committed flag file, the twin fields with their loader check, and
   `answerable_twins` computed (A2; D-026 G2).
4. `headings.json` and the document-check file committed, and CI's `--check --census` and `--authoring`
   reading them (A1.4, A2.4).
5. B4 (b) done, `gold-dataset.json` rebuilt, and `--authoring` rerun.
6. `POOL.json` also records the SHA-256 of the code that decides an instance: `goldpy.py`, `facts.py`,
   `instances.py`, `templates.py`, `signature.py`, `split.py`, `frame_kinds.py` and the document-check module.
   `--check` names any file that differs, and each difference needs a logged entry (G6 stage 2). Template
   hashes alone do not freeze the Python twins the templates name.
7. The script behind the dossier's counts committed with its output, and the departure from G6's letter
   disclosed (correction 3).
8. The documents updated in one logged change:
   - FEASIBILITY sections 2 to 5, 7 and 8;
   - EVAL_DESIGN section 2 ((f)'s check), section 3 (the twin analysis and the sensitivity strata), section 9
     (the owner's hours) and its change log;
   - ONTOLOGY.md's CQ11 row;
   - a DECISIONS entry with these rulings.
9. A final `--authoring` run with every template done, no `agree` or `guard` failure, and its output (the
   permitted fields only) in the marker commit's message.
