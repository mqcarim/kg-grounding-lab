# Ruling: what the pool needs before its pool-complete commit (chair: Fable 5.2)

Date: 2026-12-17. State read: HEAD `c641a5f` plus the working tree the dossier describes, read-only. This ruling is to be recorded as D-027.

Papers: `docs/reviews/2026-12-17-pool-rulings/` (the dossier, the votes of the methodology member, Opus 5.5, and of the sceptical reviewer, Sonnet 5.5, and the maintainer's checks).

Disclosure: the chair, both members and the maintainer are Claude-family models. Agreement among us is not independent evidence. The one human check in this ruling is the owner's audit of (f).

Authority: the owner's delegation recorded in D-022.

**What the chair did and did not do.**
- Read: the four papers; D-022, D-024, D-025 and D-026; FEASIBILITY.md; EVAL_DESIGN.md sections 1 to 4 and 9; every (f) file; the frames, parts and sides of the (a) and (d) files and seven (d) gold queries; `templates.py`, `authoring.py`, `allocate.py`, `instances.py`, `split.py`, `frame_kinds.py`, the head of `documents.py`, `build.Builder._dac_concept`; the source of `scripts/pool_document_counts.py`.
- Ran nothing. No `kglab feasibility` command, no script, no count. Opened nothing under `data/raw`, `data/interim` or `data/documents`.
- Not checked: the figure of 42 codes (B4), the figure of 31 World Bank projects with no local document, and every count in the dossier and in checks.md. No ruling below depends on any of them being exact.
- The chair read the counts by document type and by publisher in the dossier and in checks.md, and ruled with them in view. The main rule for (f) (A2.1) uses none of them as a threshold.

**Chair's checks** (code read, nothing run):
- `authoring.run` skips category (e) and sets its result to false, so the runner exits 1 as soon as one (e) file exists. (e)'s path must be built before the 25 files can be "done".
- `templates.marker_text` hashes template files only.
- `templates._check` accepts any typed `side` of `dac` or `worldbank`. Nothing computes it.
- `d-dac-label`'s gold query names no scheme. A side cannot be computed from gold queries alone; the slot types are needed.
- (d) holds 6 d1 files typed `dac`, 6 d1 files typed `worldbank`, and 6 d2 files (4 typed `dac`, 2 typed `worldbank`).
- `instances.side` returns false for a country outside the study, so the authoring runner counts such a binding as "passing" (every check but the split).
- `DocumentRecord.sha256` (the hash of a document's text bytes) is a field of the committed index. A results file can therefore name the bytes it read without holding text.
- EVAL_DESIGN section 1: the open text slice is in the graph, so CI can read it.
- `f-active-actual-end`'s frame states "which is still being implemented". `a-approval-date`'s frame names the World Bank's Board.
- `scripts/pool_document_counts.py` holds nine patterns, reads local text and open text, and prints counts only.

**Two principles used throughout.**
1. A rule that touches data the maintainer has seen is written so that the tool, not the maintainer, decides each outcome.
2. Where a doubt about an (f) item would favour the KG arm on H-S2, the stricter reading is taken.

---

## The shortfall of (f): ruled short, no family added

Both votes and checks.md item 1 are right. Six (f) families give 2 dev and 4 test families, under the floor of 8.

**Ruling.**
1. No (f) template and no (f) family is added before the marker. `--complete-pool` does not refuse a category for its family count.
2. After this ruling (f) holds 7 templates in 5 families (A2.5), so 2 dev and at most 3 test families, and at most 24 test questions. (f) is short by construction. This is logged now, before any split is computed.
3. The ladder applies as written. (f)'s status is "short" and it runs at the reachable number. The planned counts in `design.json` (40 and 10) do not change.
4. H-S2 is "not assessed" in `prereg-v1`. The entry reads: "(f) is below the floor of 8 test families (D-027)".
5. How (f) is reported:
   - per arm, the rate of correct abstention with a Wilson 95% interval, over all (f) test questions and per family, with the counts;
   - the hallucination rate on (f) in a row of its own, never pooled with (a) to (e);
   - one sentence beside every (f) figure: "(f) is N questions in M families; descriptive only";
   - the audit line of A2.4.
6. No confirmatory test is touched. C1 to C5 and PC1 are over (a) to (e).
7. After `feasibility-v1`, any (f) addition is a change to this ruling and goes to a council.

**Dissent overruled.** Methodology would add families to at least 10, recommends 13, and would have `--complete-pool` refuse a category under 10. Reasons for overruling:
- A numeric gate makes the maintainer find 4 to 7 more absences after seeing each template's pass counts and the corpus counts. That is the padding D-022 step 6 forbids and the forking path G6 exists to stop.
- The members' own tests (the fair-reader test, the document evidence) shrink the stock of real absences. This ruling removes one family more.
- H-S2 is secondary and descriptive. Being short costs a label, not a confirmatory test.
- The chair has not shown that no further real absence exists. The ruling rests on the risk in choosing them now, not on a claim that none is left.

---

## A1. (e)'s path through the census: confirmed, amended

The proposal is what D-024 and D-025 mean. Alternatives (b) and (c) are rejected, as both members voted.

**A1.1 The template.**
- One TOML file per pair of `design.json`: all 25, written before the marker. No subset. The maintainer has seen D-025's shares per pair, so a subset would be a choice made with counts on screen.
- Fields: `category = "e"`, `doc_type`, `kind`, `answer = "narrative"`, `fact_sheet = false`, exactly one slot of type `document`, a frame, and a candidates query. No `gold` and no `python`.
- The loader refuses an (e) file if: its pair is not in `design.json`; two files share a pair; it has a `gold` or `python` field; it has any slot but one `document` slot.
- Signature: category, document type, kind, slot types (D-024). One family per pair.
- The frame names the document type in words and asks what the kind's definition in `frame_kinds.KINDS` asks. The no-value rule holds.
- **The printed document.** The slot prints the document's id with its project id or ids and its date (a new surface, `reference`). Check 1 holds on the id. Reason: an arm with no index by document id cannot find a document from `wds-...` alone, and PC2 would then fail for a reason that has nothing to do with grounding. Naming the project is what this category does; it is not a leak. This takes the reviewer's condition over the proposal's "printed by its id".

**A1.2 The stratum is checked, not trusted.**
- A test, repeated at every census run, holds each (e) template's candidate documents equal to the documents that `frame_kinds.kinds_for` gives the kind, from the committed fields. Any difference is an error.
- **A document of several projects** is one candidate, not one per project. It is a candidate for a pair only if `kinds_for` gives the kind for every one of its projects. It must be on one side of the split (FEASIBILITY section 5). Its lane is R11's.

**A1.3 The checks of an (e) instance.** In this order: `surface`, `heading`, `split`.
- `heading`: `headings.json` (A1.4) lists the kind for the document.
- Checks 2 to 5, the guards, the rerun and the full-graph flag do not apply.
- Outcome: "anchor eligible". Tags: none. Available in every scenario; unlocks nothing.
- R3 and R11 apply. R8 and R9 have nothing to act on (no organisation slot; one template per family).

**A1.4 How the heading rule reaches CI.**
- One local command runs the heading rule over the local text and writes `data/feasibility/v1/headings.json`.
- The file holds, per local document that has a stratum: its id, the SHA-256 of the text read, and the kinds of its stratum whose section the rule finds. It holds no text and no heading.
- The command refuses to write unless every such document's text is present and its hash equals the index's `sha256`.
- The census and the authoring runner read this file and never open local text. A test holds that.
- CI checks: the file covers exactly the index's documents that have a stratum; each hash equals the index's; each kind is one `kinds_for` gives; the file's hash equals the one in `POOL.json`.
- A local `--check` recomputes the file from the text and fails on a difference.
- For the record: this is consistent with D-001. The file carries ids, hashes and kind names, as the index and D-025's audit files already do.

**A1.5 Draw, status, authoring.** As proposed (items 4, 5 and 7 of the dossier).
- The authoring runner reports an (e) template with its usual four fields. `failed` may hold `surface` and `heading`.
- An (e) template with no binding that passes every check is dropped, with a log line. It is not rewritten. Dropped pairs are listed in `eval/templates/e/dropped.json` with the reason "no eligible anchor", and `--complete-pool` refuses an (e) pool that is neither a file nor a listed drop for each of the 25 pairs.

**A1.6 Replacements, the cap and the reserve.**
- A replacement ("section not found" or "slice-answerable") is the next instance of the same family in that family's own queue.
- The cap of 8 covers every anchor a family is ever offered: drawn, reserve and replaced. A rejected anchor is never offered again. Nothing is taken from beyond the cap, and no order is skipped.
- A family that ends with fewer instances than it was dealt is reported "thin". A family with none left does not count toward the floor when the ladder runs again (R6).
- Each replacement is one line in a committed file, written in the commit that makes it: the document, the kind, the reason, and the gold-writer's one-line justification. The table prints replacements per kind and per stratum.
- For a document of several projects, "slice-answerable" reads the open text of every one of its projects.

**A1.7 Stated for the record.**
- The loader cannot enforce the no-value rule. The owner's 20 (e) checks include the question "does the question or a gold fact restate a value the graph holds", and the result is reported.
- All (e) families come from World Bank documents. `prereg-v1` prints C4 and C5 as registered, and also over (a) to (d) as a descriptive line, and says that (e) is the one category the graph cannot answer by design.

**A1.8 Built before the marker.** The (e) path is implemented and tested on fixtures, and the 25 files are written, before the pool-complete commit.

No dissent on the direction.

---

## A2. (f)'s document check and answerable twins: amended

Both votes agree that a regular expression can show presence and cannot show absence, and that a missed statement helps the KG arm on H-S2. The chair adds one point. Where most documents state a field, the anchors the patterns clear are mostly the patterns' misses. With 434 of 484 documented projects matched, a pattern list that finds 85% of the true statements would leave nearly every documented "clear" anchor answerable. So for anchors that have long local documents, "clear" is not evidence.

D-024 already names the absence that needs no reading of text: "'No local document' is one absence kind, worded 'absent from the lab's corpus'". This ruling uses it.

**A2.1 The document check.** Two checks, run after `guard` and before `split`. The order of checks for (f) is: `surface`, `answer`, `agree`, `guard`, `local-document`, `document`, `split`, `full-graph`.

1. **`local-document`.** A binding fails if any anchor record has a local document, that is, a row in the committed document index. This reads the index only, so CI computes it. In the table these bindings are counted per template as "document check pending" and count toward nothing, as D-024 rules.
2. **`document`.** For the bindings left, the template's patterns are run over two texts:
   - the open text of the anchor's records (abstract, development objective, IATI descriptions);
   - every chunk, of any local document or any other record's open text, that contains the anchor's printed id as a whole token.

   A match in the first, or a match inside a chunk of the second, is a hit. A hit fails the binding. It is counted per template as "document check: hit" and is never rescued by a narrower pattern.
3. A binding that passes both is "absent from the lab's corpus": nothing in the structured data, no local document, and no match in the short texts that are left.

IATI records have no local documents, so check 1 never fails them. For World Bank anchors it leaves the projects with no local document.

**A2.2 The patterns.**
- Each (f) file lists `document_patterns`. They are matched without regard to case, and a space in a pattern matches any run of white space or none (the convention of `frame_kinds.compiled`).
- **The first lists** are the patterns of `scripts/pool_document_counts.py`, as that script holds them when it is committed, for the fields it covers: the disbursed amount; the planned and the actual start; DAC codes; board approval (both IATI approval patterns); the environmental and social rating. `f-active-actual-end` has no script pattern: its list is written from the field (closing, closed, completed, completion report) before the check is first run on it.
- The first lists are committed in `eval/templates/f/patterns-first.json`. A test holds that each template's list contains its first list.
- **Patterns may only grow.** Before the marker a pattern may be added, with the reason in the commit message. None is removed or narrowed. A wide pattern costs only anchors.
- **Frozen at the marker.** The patterns are in the template files, which `POOL.json` hashes. After the marker a pattern change alters which bindings are candidates, so it is not a defect fix (G6 stage 2).

**A2.3 How the results reach CI.**
- CI recomputes `local-document` from the index and the open-text part of `document` from the committed open text.
- The scan of local chunks runs locally and writes `data/feasibility/v1/document-check.json`: per local document, its id and the SHA-256 of the text read; per (f) template, the hits found in local text, each as anchor id, document id and chunk id. No text.
- The command refuses to write unless every indexed document's text is present with the index's hash.
- CI checks that the file covers exactly the index's documents with the index's hashes, and that its hash equals the one in `POOL.json`. A local `--check` recomputes it and fails on a difference.
- The maintainer does not tabulate either results file by country, publisher or split.

**A2.4 The owner's 30.**
- **What they protect.** (f) has no confirmatory reading (checks.md item 2). The audit protects a descriptive table and the hallucination rate.
- **Draw.** After the first counted run. The pool is the drawn (f) instances of both splits. Within a template they are ordered by the SHA-256 of `20261216|f-audit|<template id>|<slot values>`. Templates are ordered by the SHA-256 of `20261216|f-audit-template|<template id>`. Items are taken one per template per turn until 30, or until none is left. With at most 34 drawn instances this is close to all of them.
- **Pack.** It is delivered with `packs-v1` under D-022's expiry rules. The committed pack holds ids only.
- **Protocol.** For each item a local command shows the owner the question and the whole of the text the check read (the anchor's open text and the chunks that name it). The owner reads all of it and answers one of: "stated" (the text gives the asked value for this anchor), "not stated", "unsure". About 3 minutes an item, 1.5 hours in all; EVAL_DESIGN section 9 says so.
- **"Unsure" counts as "stated".**
- **A stated item** is a gold error. It leaves (f) for every arm, with a log line. The ladder's usual fill applies, and a filled item is marked "not audited".
- **Reported** beside every (f) result: the number audited, the number stated, and the share with its Wilson 95% interval.
- **Threshold.** If more than 3 of 30 are stated (more than one in ten, when fewer than 30 are audited), every (f) table is headed "the document check failed its audit" and H-S2 is not assessed whatever the family count. Nothing is retuned and nothing is rerun.
- **Default.** If the pack is not returned by its expiry, (f) is reported as "absent by rule and by committed patterns; not audited by the owner", and H-S2 is not assessed. Nothing waits.
- The (f) audit and the 20 (e) checks join D-022's list of what needs the owner's own word.

**A2.5 Which (f) templates stay and which go.**

The fair-reader test, which both members asked to be applied to every (f) template: *a template fails when the same publisher's record holds a value that a fair reader could give as the answer to the frame as worded.* It passes when the neighbouring value is a different fact (another flow, another event) or comes from another party (the lab's own links). Each file that stays records the test in two new fields, `neighbour` and `neighbour_reason`, which the loader requires for (f).

| Template | Ruling | Neighbouring value, and why |
|---|---|---|
| `f-wb-disbursement` (CQ09) | stays | The commitment. A commitment is not a disbursement. |
| `f-wb-planned-start` | stays | The approval date. The ontology keeps approval and start apart (CQ11). |
| `f-wb-actual-start` | stays | The same. |
| `f-wb-dac` | stays | The DAC code the lab's crosswalk maps the project's sectors to. It comes from the lab's links, not from the World Bank, and the doubt runs against the KG and hybrid arms. |
| `f-wb-accountable` | **goes** | The borrower and the implementing agency, which the World Bank's own record holds. A fair reader could name either as the accountable organisation of a sovereign operation. |
| `f-iati-board-approval` (CQ11) | stays | A start date. Another event. |
| `f-iati-esf-risk` | stays | None in the graph. |
| `f-active-actual-end` | stays | The planned end or closing date. Another fact. |

- The three World Bank templates that stay take only anchors with no local document (A2.1). That answers the reviewer's objection that most documents contradict their premise: no documented anchor is left.
- A template with no binding that passes every check is dropped with a log line and is not rewritten.
- `f-iati-board-approval` is wider than CQ11's fixture, which asks one GCF record. The log says so.
- Result: 7 templates in 5 families: the date family of kind `absent-from-corpus` (three templates), the date family of kind `false-premise` (one), and `f-iati-esf-risk`, `f-wb-dac` and `f-wb-disbursement` on their own.

**A2.6 Frames and scoring.**
- No (f) frame names the lab, its data or its corpus. A phrase that only (f) frames carry would tell an arm the category. The scope is set once, in the instruction every arm gets for every question: answer from your sources, and abstain when they do not state the answer. EVAL_DESIGN section 1 states that instruction.
- Each (f) frame is its twin's frame, word for word (A2.7). So `f-active-actual-end` no longer says "which is still being implemented": it presupposes the end and does not state the contradiction.
- (f) is scored on the structured answer field. An arm that gives no value there abstains, whatever its free text says. For `false-premise`, a correction ("it has not ended") with no value is a correct abstention; the planned end date is a hallucination.
- `prereg-v1` states the limit: the KG arm is correct on (f) whenever its query is valid and empty, so (f) measures an arm's discipline more than its knowledge.

**A2.7 Answerable twins.**
- **What a twin is.** The template of (a) to (d) that has the same gold query, the same slots and the same frame as the (f) template. The two differ only in their candidates: the twin's anchors give an answer, the (f) template's give nothing. This is D-024's "answerable twins of the same frame".
- **The field.** Each (f) file names `answerable = "<template id>"`. The loader checks that the twin is in (a) to (d), and that the two files have equal slots, equal frames, and equal signatures apart from the category and the absence kind. `answerable = "none"` needs `answerable_reason`, which the table prints.
- **The pairs.**

  | (f) template | Twin |
  |---|---|
  | `f-wb-planned-start` | `a-planned-start-date` |
  | `f-active-actual-end` | `a-actual-end-date` |
  | `f-iati-board-approval` | `a-approval-date` (both frames reworded to one that is true of any publisher) |
  | `f-iati-esf-risk` | `a-safeguard-category` (the same) |
  | `f-wb-actual-start` | new: an (a) template for a record's actual start, in family `a-project-date` |
  | `f-wb-disbursement` | new: an (a) template for a record's disbursed amount |
  | `f-wb-dac` | new: an (a) template for a record's DAC purpose code |

- **Exactly these three (a) templates are added, and no other.** They are ordinary (a) templates: their family is what the signature gives, they are not reserve, and no id or family name holds the word "twin". The first joins `a-project-date`, so (a) gains two families, not three (checks.md item 3). If one has no binding that passes every check, it is dropped, and its (f) template takes `answerable = "none"` with the reason "the twin had no instance".
- **The table** prints, per (f) family: the kind, bindings pending, hit and clear, the twin, the twin's instance count, the publisher of each side, and whether the twin's family is dev (then it has no test items).
- **The analysis.** Descriptive. Per arm, the rate of correct abstention on (f) is printed beside the same arm's abstention rate on the twins' test items, each with a Wilson interval. The difference is printed with no interval and no test. Twins are called "descriptive controls".
- **Few-shot.** No few-shot example uses a frame that a test (f) template also uses.

**Dissents overruled.**
- Methodology would keep documented anchors that the patterns clear, and report three sets. Overruled for the reason at the head of A2. Its third set, anchors with no local document, is now the whole of (f).
- The reviewer would drop `f-wb-disbursement` and `f-wb-actual-start`, and would not "rescue" them with the projects that have no local document. Overruled. The restriction is made by rule, for every (f) template alike, not by the maintainer for two. It is D-024's own kind. It also makes abstention easier for the vector arm, which runs against H-S2, not for it. Each family is reported apart, so a reader can remove them.
- The reviewer would put "according to the lab's data and documents" in the frames. Overruled: it marks the category.
- The reviewer would drop a template when 1 to 3 audited items are stated. Overruled: the stated items go, and nearly every drawn item is audited. The reviewer's threshold of 3 in 30 is adopted.
- The reviewer would allow at most one new (a) template. Overruled: three (f) templates stay without a twin in the pool.
- Methodology would put a bootstrap interval on the difference between (f) and its twins. Overruled: with at most 3 test families it would read as a test.
- Methodology's audit by the owner's own search terms for 8 minutes an item is replaced by a full read, which the short texts now allow.
- On `f-wb-accountable` the reviewer's keep was conditional on a frame this ruling refuses. Methodology's doubt decides it.
- On `f-wb-dac`, neither member asked for a drop. The chair notes its own doubt (the crosswalk gives a code of the same type) and keeps the template, for the reason in the table.

---

## A3. CQ05, CQ06 and CQ12: confirmed, with conditions

They are left out of the pool, logged.
- **CQ05:** no category asks a question of provenance. `prereg-v1` says in one line that the chain from chunk to licence is tested by the fixture test only, and that (e)'s traceability measure relies on it.
- **CQ06:** it needs `GRAPH`, which the loader refuses for a stated reason.
- **CQ12:** it has no entity anchor. Also, the KG arm's prompt holds the schema, so a question about what a term means would test reading the prompt.

Conditions:
1. FEASIBILITY section 8 and D-022 read "one full-graph instance per competency question that a template carries (14 of 17)". CQ05, CQ06 and CQ12 stay as fixture tests in `tests/cq/`.
2. CQ08 is "carried in category x", outside every ladder.
3. **(d) is taxonomy, not definition.** The pool's (d) asks labels, parents, children, siblings and crosswalks. EVAL_DESIGN's "(d) definitional / taxonomy" and C3's "(d) definitional" become "(d) taxonomy and code lists". This changes a label, not the design. No claim uses the word "definitional".
4. ONTOLOGY.md's CQ11 row follows B5.

No dissent.

---

## B1. A country outside the study fails check 6: ratified, with one change

The reason holds, the code matches it, and the test and two mutants exist (checks.md item 8).

Change: the failure gets a check of its own, `study-country`, run just before `split`. It reads the fixed list of 13 countries and no draw. The authoring runner then no longer counts such a binding as "passing", and the table prints it apart from "wrong side". FEASIBILITY section 5 cites this ruling in place of "for the council's ratification".

## B2. Document slots take local-use World Bank documents only: ratified

Disclosed, not fixed:
- The document templates of (a) and (b), and all of (e), are single-publisher families.
- A published instance carries the document's id only, and the sealed test file holds ids only.
- `kglab overlap` must cover the new (b) and (e) files. A test holds that.

## B3. (d)'s side: amended, taking part of each vote

1. **The part is computed.** A (d) template is d2 if its gold query reads `skos:closeMatch` or `skos:broadMatch` (R10), else d1. A typed `part` that differs is a load error.
2. **The side is computed, for d1 only.** The loader collects:
   - the template's concept slot types: `concept:dac` is `dac`; `concept:sector` and `concept:theme` are `worldbank`;
   - the scheme constants in its gold query: `kgv:dac5` and `kgv:dac3` are `dac`; `kgv:wb-sector` and `kgv:wb-theme` are `worldbank`;
   - the predicate `kgl:hasTheme`: `worldbank`.

   Exactly one side must result. None, or both, is a load error. A typed `side` that differs is a load error.
3. **A d2 template's side is `cross`.** It reads both taxonomies and is evidence for neither side.
4. **What C3's condition counts.** C3 is assessed only if (d)'s test families include at least 3 d1 families on the DAC side and at least 3 d1 families on the World Bank side. A family is counted by R6's rule. The table prints both counts, and the d2 count beside them.
5. C3 itself is still computed over every (d) test question, and reported as d1 and d2 (D-022).

By the files, the pool holds 6 d1 families on each side and 6 d2 families. The signatures of the d2 families change with their side; no split has been computed, so this costs nothing now.

**Dissents.** The reviewer's rule for d2 ("the classification the gold query joins last") is not adopted: a d2 family has no one side. Methodology's typed field is not adopted: a label that decides whether C3 is assessed must not be typed by hand.

## B4. Enrichment-only DAC concepts: option (b), before the marker; (a) is kept

Enrichment output that sits in a code-list graph gets round the test that keeps the unverified layers out of gold. This is a defect in how D-022 step 2 was carried out. The per-instance guard is blind to it today, because the concept is in "bare gold".

**Ruling.**
1. Before the marker, the gold dataset drops every DAC concept that no record is classified under, and every DAC category kept only as the parent of such a concept. The enrichment stand-in adds them, each with its D-014 decision as its item. The build graph does not change.
2. A test holds that every DAC concept in the gold dataset is used by a record, or is the category of a code that is.
3. `gold-dataset.json` and the hashes that follow it are rebuilt. The log entry gives the number of concepts dropped.
4. `--authoring` is run again. Any change in a template's line goes in the commit message.
5. The template rule (a) stays: the frames say "codes that records are classified under", which is still what the graph holds.
6. This is done before the marker. It is never done between the marker and `prereg-v1`.

**Dissent overruled.** The reviewer prefers to record the limit (c), and asks for a council if (b) is wanted. This is that council, and it rules before the marker. A limit on record would leave gold able to rest on AI-proposed links with no tag, which D-022 step 2 forbids. Templates may be added after `feasibility-v1`, so "the present templates avoid it" does not close it.

## B5. (f)'s absence kinds: amended

Two kinds, each defined so that a file's kind can be checked:
- **`false-premise`:** the frame presupposes a fact about the anchor that the gold dataset contradicts. The candidates query holds the condition that shows the contradiction. Today: `f-active-actual-end` (status "implementation" and no actual end date).
- **`absent-from-corpus`:** every other (f) template. The frame presupposes nothing the record contradicts, and no source in the lab's corpus states the field for the anchor (A2.1). The name is D-024's own wording. `not-published` goes: it is a claim about the world that the documents contradict for disbursements.

Consequences:
- `f-iati-board-approval` moves to `absent-from-corpus`. A board did approve the operation; the record contradicts nothing. It joins the two World Bank date templates in one family.
- D-024's "never split by source" holds: the kind carries no publisher.
- Two date templates of one kind form one family, as D-024 Q1 rules.
- The log says that `not-published` and the first `false-premise` were set by the maintainer without a council, and are replaced here.

## B6. Templates dropped while writing: ratified

- `f-gcf-dac`: check 2 rejected every binding. Mechanical.
- `f-wb-marker`: dropped under the fair-reader test, now stated in A2.5 and applied to every (f) template.
- `d-country-dac-wb-count`: ratified under this rule: *a template that counts the set another template of the same category lists is padding.* The rule allows a set and its count in two categories.

Conditions:
1. D-027 lists every template file that any commit, or the dossier's working tree, held and the pool no longer holds, with its reason, and says that each was dropped after the authoring runner had printed.
2. It says whether any was dropped for having few passing bindings. If one was, it is named.

**B7** (the resolver-cluster side defect) is noted. Any "done" read before `c641a5f` is re-read from the final authoring run.

---

## What else must hold before the marker

**M1. What `POOL.json` hashes.**
- every template id and file hash (as today);
- `data/feasibility/v1/headings.json` and `data/feasibility/v1/document-check.json`;
- the document index, `gold-dataset.json` and `design.json`;
- each file of `src/kglab/feasibility/` and `src/kglab/gold_dataset.py`.

After the marker, `--check` fails when a hashed file differs, unless a committed log beside the marker names the file, its new hash and its DECISIONS entry (G6 stage 2). Template files may differ only by a logged drop or defect fix.

**M2. `--complete-pool` refuses** unless:
- the authoring run finds every template done, with no `agree` or `guard` failure;
- (e) has a file or a listed drop for each of the 25 pairs;
- both results files exist and agree with the index;
- B4's test passes;
- every (f) file has its patterns, `answerable`, `neighbour` and `neighbour_reason`.

It does not refuse for a family count.

**M3. The counts in the dossier and in checks.md (G6's letter).**
- They are counts by document type and by publisher, made outside the authoring runner while the pool was being written. They are not counts of the pool, of any binding or of any split. They do break the letter of G6 ("any count by ... source"). The council records this as a departure, as D-025 recorded its heading census, and finds no harm to the split, the ladder or any arm.
- `scripts/pool_document_counts.py` is committed as it was run, with its printed output saved in the review folder.
- D-027 states that the counts in checks.md item 11 were made after the votes, and that no such run was made over templates, bindings or instances.
- From this ruling to the marker, nothing is counted over the corpus or the pool outside the authoring runner and the two local commands of A1.4 and A2.3.

**M4. G6's fields.** The authoring runner's four fields do not change. `failed` may now hold `heading`, `local-document`, `document` and `study-country`. FEASIBILITY lists them, and the test of the fields holds.

**M5. Tests.** Each rule this ruling adds or changes gets a test and a mutant in `scripts/logic_mutation.py`.

**M6. The documents, in one logged change.**
- DECISIONS.md: D-027, with the amendments below marked in D-022, D-024, D-025 and D-026.
- FEASIBILITY.md: sections 2 to 5, 7 and 8, and the "not computed" line.
- EVAL_DESIGN.md: section 1 (the instruction to abstain); section 2 ((f)'s check as ruled, (f) short, (d)'s label, the three new (a) templates); section 3 ((f)'s scoring, the twins table); section 4 (H-S2 not assessed; C3's condition; C4 and C5 also over (a) to (d)); section 9 (the owner's 1.5 hours); the change log.
- ONTOLOGY.md: the CQ11 row.

**M7. The final authoring run.** Every template done, no `agree` or `guard` failure, and its output (the permitted fields only) in the marker commit's message. The first counted census is run on the marker commit with no other change.

**M8. Wording of claims in `prereg-v1`.**
- (f): "absent from the lab's structured data; the anchor has no local document; no match for the committed patterns in its open text or in any chunk that names it; N of M owner checks found it stated".
- (e): "documents with a detectable section of the kind".
- (d): "taxonomy and code lists".

---

## Amendments and readings

**Amendments** (marked in the entry they change):
- D-022 step 2: the gold dataset drops DAC concepts no record uses (B4).
- D-022 step 6 and F5: C3's condition counts d1 families; side and part are computed (B3).
- D-022 step 6 and EVAL_DESIGN section 2: (f) is below the floor by construction, logged before any split; H-S2 not assessed.
- D-024 Q6: (f)'s two kinds; the document check; the twins; (e)'s printed surface.
- D-025: replacements stay inside the cap of 8; `headings.json`.
- D-026 G6: the new failed-check names; what `POOL.json` hashes; "Not ruled" is closed.

**Readings:** A1 apart from the surface; A3; B1; B2; B6.

## Dissents that remain

- Methodology: (f) should reach the floor by added families; documented anchors should stay under the pattern check; an interval on the twin difference.
- The reviewer: `f-wb-disbursement` and `f-wb-actual-start` should go; B4 should be a recorded limit; frames should name the lab's corpus; d2 should carry a computed side.
- The chair's own doubt on `f-wb-dac`, recorded in A2.

## What the maintainer does, in order

1. Commit `scripts/pool_document_counts.py` as run, with its output, in the review folder. Commit this ruling beside the papers.
2. Record D-027 in DECISIONS.md with the amendments marked, including M3's disclosure and B6's list of dropped templates. Push.
3. B4: drop the unused DAC concepts from the gold dataset, add them to the enrichment stand-in, add the test, rebuild `gold-dataset.json`.
4. B3: compute part and side in the loader; `cross` for d2; C3's condition over d1 families in the ladder and the table.
5. B1: the `study-country` check, before `split`.
6. (f): delete `f-wb-accountable`. Rename the kinds; move `f-iati-board-approval`. Add the loader fields (`document_patterns`, `answerable`, `answerable_reason`, `neighbour`, `neighbour_reason`) and the twin check.
7. Write the three (a) twins. Make each (f) frame its twin's frame, rewording `a-approval-date` and `a-safeguard-category` so one frame is true of both sides.
8. Commit `patterns-first.json` from the script's patterns, and `f-active-actual-end`'s list, before the document check is first run.
9. Build the `local-document` and `document` checks, the local command and `document-check.json`, and CI's part of the check.
10. (e): the loader rules, the `reference` surface, the stratum test, the local heading command and `headings.json`, the three checks, the authoring lines. Then write all 25 files.
11. The table: (f) per family with pending, hit, clear and twins; (d)'s three counts; `study-country` apart; (e)'s anchors and reserve depth. The (f) audit draw and its pack, ready to run after the first counted census.
12. `POOL.json`'s hashes and `--complete-pool`'s refusals (M1, M2). A test and a mutant for each rule (M5).
13. Update FEASIBILITY, EVAL_DESIGN and ONTOLOGY in one logged change (M6).
14. Run `--authoring`. Drop, with a log line, any template that has no binding passing every check; fix any `agree` or `guard` failure. Run it again until it exits 0.
15. Run `kglab feasibility --complete-pool` and push the marker commit, with the final authoring output in its message. Run the first counted census on that commit.
