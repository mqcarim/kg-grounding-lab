# Ruling: (e)'s frame kinds (Fable 5.2)

Disclosure: chair, members and maintainer are all Claude-family, so agreement among us is not independent evidence. I saw the census shares before ruling, so nothing below is decided by a share.

Chair's counts (read-only, from `data/documents/worldbank.jsonl` joined to `data/normalised/worldbank.jsonl`; no text quoted):
- **Instrument group by `instrument_code`, over the 1,512 documents.**

  | Document type | Investment | Development policy | P4R | No code |
  |---|---:|---:|---:|---:|
  | PID | 318 | 14 | 6 | 2 |
  | PAD | 292 | 0 | 10 | 0 |
  | Program document | 2 | 60 | 2 | 0 |
  | Project paper | 286 | 2 | 12 | 0 |
  | ICR | 208 | 38 | 6 | 0 |
  | ICR Review | 206 | 44 | 4 | 0 |

- **PID stage.** The committed title gives a stage for 113 of 340 PIDs, and "concept" for 6. The rest need local text.
- **Abstracts.** Of the 69 development-policy projects, 58 have an abstract in the graph. 28 of those match "pillar", "policy area", "prior action" or "component"; 53 match when "reform" is added (a broad pattern).
- **Other graph values.** `implementing_agency` is set for 283 projects and `borrower` for 277, and the graph has `kgl:implementedBy`.

## Q1. Per-document eligibility: yes, amended
**Choice.** A (document, kind) anchor is a candidate only if the committed heading rule finds the kind's section.
- The gold-writer must then find the section body and confirm it bears on the question.
- If not, the anchor is logged "section not found" and replaced by the next in hash order, never by hand. A contents-list hit alone therefore never yields gold.
- Every (e) claim is worded as over "documents with a detectable section of the kind".
- Eligibility rates are reported by stratum, after the commit.

**Reason.** Gold needs a section to read, and a miss costs one anchor. The gate favours clean, recent documents. That helps vector and hybrid alike, so PC2 and H-S1 stand internally; it is a limit on external validity and is stated as one.

**Dissent answered.** The reviewer's "second signal" for bare headings is not adopted. The maintainer's check shows that bare "Implementation" is the older PID template's own section (197 of 202 also have "Financing"). The body confirmation covers the remaining cases.

## Q2. Strata: the a-priori rule, not 80% / n≥10
**Choice.**
- Strata are defined only on committed fields: `doc_type`, `date`, and the project's `instrument_code`.
- A pair is in the list when an external source (section 2 of the evidence) names the section for that type and instrument. It is out when a source excludes it, or when no source covers it.
- No share and no minimum n decides anything.

**What this puts out.**
- Development-policy ICRs and ICR Reviews (82 documents): both guideline texts cover investment operations only.
- P4R everywhere (40 documents), development-policy PIDs and project papers (16), the 2 investment-coded and 2 P4R program documents, and the 2 PIDs with no code.
- Safeguards-design for PIDs before 1 October 2018.
- PID stage as a stratum. It cannot be read from committed fields, and the per-document check already drops a concept PID that has no implementation section.
- Vintage strata for PADs, ICRs and ICR Reviews. The no-value rule in Q4 makes them unnecessary.

**Reason.** A cut-off chosen with the shares on screen, over patterns tuned the same way and strata the text detector mixes (confirmed), cannot be pre-registered as neutral. About 14 pairs turned on it.

**Dissent answered.** The reviewer objects that dropping development-policy completion documents is a reason "about guidelines, not about the corpus". That is the point: a guideline reason exists before the data. The loss is generality, and it is stated: (e) is evidenced on investment-operation documents and on development-policy program documents. Change-rationale stays for restructuring papers. The reviewer called its loss the largest, and the per-document check handles true absences (60 of 64 misses).

## Q3. The census: admissible as a check, recorded as a deviation
**Choice.** The census decides no pair. It is committed with the list, marked "consulted before the list, on the full corpus including test-split documents; patterns tuned with shares visible; the chair saw the shares". It is recorded in the D-024 amendment as a disclosed deviation from the spirit of Q6. No per-split or per-country count is computed before the commit.

**Reason.** No question, slot, gold or arm output was read. Under Q2 nothing was fitted to yield.

**Dissent answered.** The reviewer's three-threshold sensitivity table is no longer needed, because there is no threshold.

## Q4. Definitions and the no-value rule
**Choice.**
- **Context-problem.** Per document type. For PID and PAD: the country and sector context and the problem the operation addresses. For a program document: the country and macroeconomic context and the policy problem. Templates ask what problem or why, never for a statistic.
- **Sustainability-risk.** The stated risks to the outcome and their reasoning, in any vintage. A pre-2006 "Sustainability" section is the same kind.
- **No-value rule, on every (e) question and gold fact.** Neither may be:
  - a rating, grade or category;
  - the environmental and social classification (EA category or ESF risk rating);
  - a value the graph holds for the project: an organisation in a role (implementing agency, borrower, financier), a date, an amount, a sector or theme, or the development objective.
- **Consequences.** Safeguards-design asks for the issues and measures. Implementation-arrangements asks how implementation is organised, not who implements. Appraisal-risks asks for the named risks and mitigations.
- **Section cue.** The question names the document type and the frame. The judge rubric says that correct facts from outside the section are not errors.

**Reason.** The reviewer's fairness point: a KG that holds the value would answer from structure. No dissent.

## Q5. Kinds the slice covers: components and policy-actions are out
**Choice.**
- **Components** is removed for PID and PAD. 291 of 362 abstracts carry components.
- **Policy-actions** is removed for program documents. Between 28 and 53 of the 58 development-policy abstracts describe the pillars or reforms.
- For the 14 remaining kinds there is a per-instance slice check. At gold time the gold-writer is shown the project's slice text (abstract, development objective, IATI descriptions). If every gold fact is stated there, the instance is logged "slice-answerable" and replaced by the next in hash order. The count is reported.
- After the run, the KG arm's (e) score is reported separately for projects with and without an abstract.

**Reason.** PC2 says the frame kinds leave out what the slice holds. Keeping either kind would make that sentence false for most projects. Restricting them to projects without abstracts would select 153 atypical projects.

**Dissent anticipated.** These are the most natural narrative questions. They can return only through a logged amendment, with a rule that makes them slice-proof.

## Q6. Before the commit
All steps are the maintainer's own work, with local text only and counts committed. The numbered list below gives them in order.

## The list
"Investment" means `instrument_code` in {IPF, SIL, TAL, APL, LIL, FIL, ERL}. "Development policy" means {DPL, PRC, SAL}. P4R and a missing code are in no stratum. The code is the project's, joined through the document's `project` field. `doc_type` and `date` come from `data/documents/worldbank.jsonl`. The list has 25 pairs and 14 kinds.

| Document type | Stratum (committed fields) | n | Kinds |
|---|---|---:|---|
| pid | `doc_type` = pid, investment | 318 | context-problem; implementation-arrangements |
| pid | as above, and `date` ≥ 2018-10-01 | 46 | safeguards-design |
| pad | `doc_type` = pad, investment | 292 | context-problem; implementation-arrangements; appraisal-risks; safeguards-design; design-lessons |
| program-document | `doc_type` = program-document, development policy | 60 | context-problem; appraisal-risks |
| project-paper | `doc_type` = project-paper, investment | 286 | change-description; change-rationale |
| icr | `doc_type` = icr, investment | 208 | achievement; implementation-factors; bank-performance; me-quality; compliance; sustainability-risk; completion-lessons |
| icr-review | `doc_type` = icr-review, investment | 206 | achievement; bank-performance; me-quality; compliance; sustainability-risk; completion-lessons |

## What the maintainer implements
1. Replace the text detectors with the stratum function above. Write it, the instrument map, the 14 kind definitions, the no-value rule and the 25 pairs into `design.json`. The stratum is part of the candidate query, so no signature pools strata.
2. Edit the patterns by removal and scoping only, with no tuning:
   - delete the components and policy-actions patterns;
   - scope bare `implementation$` to PIDs;
   - scope bare `sustainability` to ICRs and ICR Reviews.
3. Run one precision audit. Draw 5 matched documents per pair by hash (125), plus 10 each for bare "Implementation" (PID), bare "Sustainability" (ICR) and bare "rationale" (project paper). Check whether the body under the heading is the kind's section.
   - If a loose pattern fails more than 1 in 5, that pattern is removed once, not rewritten.
   - Also check 30 misses drawn by hash, for recall.
   - Commit the counts.
4. Rerun the census on the final strata, over the whole corpus only. Commit it beside the list, labelled "check, not decision", with the original census file and its disclosure.
5. Commit `design.json` with SHA-256 hashes of the pattern set, the heading rule, the stratum function and both input files. Any later edit is a logged deviation. Only after this commit may the tool count (e) anchors.
6. Record this ruling as a marked amendment to D-024.
   - In EVAL_DESIGN, PC2 names the two removed kinds, the no-value rule and the slice check. Section 2 states the scope: investment operations plus development-policy program documents, over documents with a detectable section.
   - Update FEASIBILITY.md sections 3 and 8 to match.
7. Implement the two replacement rules ("section not found", "slice-answerable") in hash order, with counts in `TABLE.md`. After the run, report eligibility rates by stratum and the KG arm's (e) score by abstract presence.
