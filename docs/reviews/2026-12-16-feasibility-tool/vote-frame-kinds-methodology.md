# Vote: research methodology (Opus 5.5)

**What I checked.** I read the evidence paper, the resolution, FEASIBILITY sections 3 and 8, EVAL_DESIGN sections 2 and 4 (PC2), and the census script. I ran two read-only checks from my temp directory. I quote no document text.

1. **The instrument detector, compared with the project's own `instrument_code` in `data/normalised/worldbank.jsonl`.**
   - Of the 51 "icr/dpf" documents, 15 belong to IPF or TAL projects.
   - Of the 64 "icr-review/dpf" documents, 22 belong to IPF, SIL, ERL, APL or TAL projects.
   - Two ICRs of DPL projects are filed as "ipf".
   - "program-document/other" (n = 8) holds 5 DPL or SAL documents.
   - So the regex mixes the strata whose shares Q2 then cuts.
2. **The heading rule's misses.** For a missed (document, kind), I checked whether the kind's key phrase appears anywhere in the text.
   - In icr-review/dpf/pre-2017, all 11 bank-performance misses have the phrase. That stratum's 79%, which the 80% line excludes by 0.8 points, measures the detector, not the template.
   - Restructuring papers' change-rationale misses are mostly true absences (60 of 64 have no "rationale" anywhere).

**Threshold sensitivity.** The 80% line sits between 79% and 84%.
- At 70%, about 5 more pairs come in.
- At 90%, about 9 pairs drop out.
- So about 14 pairs depend on a cut-off that was chosen with the shares on screen, using patterns that were tuned the same way.

## Q1. Per-document eligibility: **yes, amended**

A (document, kind) anchor is only valid if the section exists. The gold-writer has to read something, and a document-level miss costs one anchor, not a family. The risk is selection. Eligibility favours documents with clean headings: recent, investment-type, ESF-era. That shifts (e) towards documents where retrieval is easiest. It inflates vector and hybrid about equally, so it does not threaten PC2 or H-S1 internally. It is an external-validity limit, and it will enter C4 and C5 once (e) has gold.

Amendments:
1. Freeze the patterns, the heading rule and the stratum function by hash in `design.json`. Any later edit is a logged deviation.
2. A table-of-contents match alone does not make an anchor eligible. If the gold-writer cannot find the section body, the anchor is logged "section not found" and replaced by the next one in hash order, never by hand.
3. Before any anchor is counted, run a stratified precision audit of at least 5 matches per kind. Weight the loose patterns ("other issues", "sustainability", "rationale", "implementation", "risks", "lessons", "description"). Also run a recall audit on a random sample of misses. Report both.
4. Report eligibility rates by stratum, vintage, instrument, country and split. Word every (e) claim as being over "documents with a detectable section of the kind".

## Q2. The list by stratum: **against the 80% / n≥10 rule; a priori strata instead**

A share cut-off set after seeing the shares cannot be pre-registered as neutral. The shares also partly measure detector recall and a misclassified instrument. Per-document eligibility already secures validity, so a low share is no reason to drop documents that do have the section. Low coverage is not low precision. My rule:

1. **Strata come from structured data, not text.** Instrument is the project's `instrument_code`: DPL, PRC and SAL are development policy; P4R is its own stratum; the rest are investment. Dates are the dates already used. PID stage stays text-detected, because there is no structured field for it. Audit it in the Q1 audit.
2. **A pair is in when an external source names the section for that document type, and out when one excludes it:**
   - DPF ICRs and ICR Reviews are out entirely: alternative (c). The guidelines that define these kinds cover investment operations only.
   - Program Documents count only for the development policy instruments. P4R is out.
   - Implementation-arrangements is out for concept-stage PIDs.
   - Safeguards-design is limited to ESF-era PIDs, as the agent recommended.
   - Everything else stays at document-type level, with the Q1 check.
3. **The census is reported as a check, not used to decide.** Rerun it on the new strata and publish the shares beside the list.
4. **The stratum condition is written into the candidate query**, because the signature names only the document type. One signature must not pool strata the list treats differently.

## Q3. Using the census: **admissible, as a disclosed deviation**

The census does not breach the letter of D-024: it is not the tool, and it counts no anchors, slots or splits. It does breach the spirit in part. Under Q1, "a document with the section" is the eligible-anchor count before the split and slot checks. The purpose of D-024's ordering is to stop the list being fitted to anchor yield or to an arm's advantage. No gold, question or arm output was seen, and the proposed use only removes anchors, so arm bias is unlikely.

Amendments:
1. Record the census in the D-024 amendment as a disclosed deviation.
2. Compute no per-split or per-country counts before the list is committed.
3. Under my Q2 rule the census consulted the list but did not decide it, which removes the tension. If the council keeps a share threshold, label it post hoc in TABLE.md and report the list at 70%, 80% and 90%.

## Q4. Kind definitions: **yes to both, amended**

1. **Context-problem.** Adopt the broadened definition, written per document type: for a Program Document, "the country and macroeconomic context and the policy problem the operation addresses". Templates must ask what problem the operation addresses or why, never for a macro statistic. A macro statistic is answerable closed-book and drifts towards fact recall. Because the signature includes the document type, families stay apart either way.
2. **Sustainability-risk.** Generalise the note: no (e) question asks for any rating in any vintage, and gold facts leave out rating labels. The pre-2006 "Sustainability" section counts as the same kind.

## What the questions miss

- **Gold scope against the question cue.** If gold comes from one section, the question must point to that section's frame ("what the PAD gives as lessons"). Otherwise a true answer drawn from another section is judged wrong. The judge rubric should say whether facts from outside the section count.
- **Detector accuracy before the commit.** The instrument and stage detectors decide strata, so their accuracy belongs in the committed evidence, not after it.
- **The 40-pair check.** It measured precision only, pooled across kinds. It cannot support kind-level decisions.
