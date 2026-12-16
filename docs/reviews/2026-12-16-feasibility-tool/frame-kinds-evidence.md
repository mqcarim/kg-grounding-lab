# (e)'s frame kinds: the evidence, and the questions

*Prepared by the maintainer (Claude Opus 5.5) for the council and the chair, 2026-12-17. It brings three things:
the list the chair proposed, a check of that list against the World Bank's public guidelines and published
documents, and a census of section headings in the lab's own corpus. The ruling decides the list that is
committed in `data/feasibility/v1/design.json` before the tool counts any (e) anchor (D-024, Q6).*

## 1. The proposed list

Fable 5.2 proposed 16 frame kinds, defined by what is asked, with 28 pairs of document type and kind:

| Kind | Document types |
|---|---|
| context-problem | pid, pad, program-document |
| components | pid, pad |
| policy-actions | program-document |
| implementation-arrangements | pid, pad |
| appraisal-risks | pad, program-document |
| safeguards-design | pid, pad |
| design-lessons | pad |
| change-description | project-paper |
| change-rationale | project-paper |
| achievement | icr, icr-review |
| implementation-factors | icr |
| bank-performance | icr, icr-review |
| me-quality | icr, icr-review |
| compliance | icr, icr-review |
| sustainability-risk | icr, icr-review |
| completion-lessons | icr, icr-review |

Left out: the objective (the PDO is in the graph, so the KG can answer it), efficiency, relevance and every
rating. Six rules keep wording variants from becoming kinds. The chair asked that the list be checked against
the published templates.

## 2. The check against the guidelines (a research agent, Opus 5.5)

Only two guideline texts are public and readable:
- the OPCS ICR Guidelines (2006, updated 2011), documents1.worldbank.org/curated/en/375311468326426795;
- IEG's Guidance Manual for ICR Reviews of investment projects (May 2024), documents1.worldbank.org/curated/en/099345406062427212.

No public copy of the PID, PAD, Program Document or Project Paper template was found; they are Operations Portal
templates. For those types the agent read published documents of two vintages instead, so "confirmed" there means
"the heading appears in real documents", not "the template requires it". IEG's own pages and the Open Knowledge
Repository returned 403 to the agent and were not read (no workaround was tried).

What it found, by pair:
- **ICR and ICR Review:** all 13 pairs confirmed for investment operations. Since 1 July 2017 risk to development
  outcome is a section but unrated, and M&E is rated. Before about 2006 an ICR has a "Sustainability" section
  instead. Both guideline texts cover investment operations only.
- **PAD:** all six confirmed in 2006 and 2026, with renamed headings ("Critical risks and possible controversial
  aspects" became "Key Risks"; "Safeguard policies" became "Environmental, Social and Legal Operational
  Policies").
- **PID:** varies by stage and vintage. A concept-stage PID has a "Concept Description" with components only
  sometimes, and no implementation section. Before the Environmental and Social Framework (ESF) the PID's
  safeguards content is a yes/no table of policies. A 2026 Technical Design-stage PID had no context section
  (one example).
- **Program Document:** the context is the country's and the macroeconomy's, not a sector problem. The World Bank
  search labels Program-for-Results and Multiphase Programmatic Approach documents "Program Document" too, with
  another structure.
- **Project Paper:** a restructuring paper gives status, rationale and the changes; an additional-financing
  paper adds risks, an appraisal summary and sometimes lessons. Document labels are not reliable (a 2026
  additional-financing paper is labelled "Project Appraisal Document").

Its recommendations: split the PID by stage and limit safeguards-design to ESF-era PIDs; keep the PAD's six;
redefine the Program Document's context as country and macro context and filter by instrument; split restructuring
from additional financing; keep sustainability-risk with its 2017 note.

## 3. A census of the lab's corpus (the maintainer)

`scripts/frame_kind_census.py` reads the 1,512 local World Bank documents (D-015) and counts, for each document
type and stratum, the documents with a heading for each kind. It writes counts only:
`data/feasibility/v1/frame-kinds-census.json` holds the counts, the heading patterns and the rule. No document
text leaves the machine.

**The heading rule.** A line is a heading if, after an optional number ("IV.", "B.", "3.2", "Section 4:") and
without dot leaders or a page number, it has at most 12 words, does not end like a sentence and is not a label
with its value ("Rating : Moderate"); and it is either at most three words, or numbered and at most 70
characters, or mostly capitalised. A kind is found if a heading starts with one of its patterns (spaces may be
missing, as in older PDFs). A table of contents counts: it names the document's sections. The patterns were
tuned by reading the heading names that matched and the headings of documents that missed, never their text.
In a random sample of 40 matched pairs, 39 were the section and one was the header of a safeguards table. The
patterns were tuned while the per-stratum shares were on screen, so a share near a threshold is not a
neutral measurement.

**Strata.** PID stage is read from the title or the first 80 lines ("concept stage", "appraisal stage",
"additional financing"; else "unstated"); its vintage is before or after 1 October 2018 (ESF). Project papers
split by title. ICRs and ICR Reviews split by instrument (development policy, read from the title or first 80
lines, or investment) and by 1 July 2017. PADs split by 1 July 2017. Program documents split by instrument.

**A disclosure.** D-024 says the list is committed before the tool counts any (e) anchor. This census is not
the tool and counts no anchor: it counts documents with a section, over both splits, and never reads a question,
a slot or an answer. But a document with a section is close to an eligible anchor, so it is reported here for
the chair to rule on.

| Stratum | n | context-problem | components | implementation-arrangements | safeguards-design |
|---|---:|---:|---:|---:|---:|
| pid/additional-financing/esf | 2 | 2 (100%) | 2 (100%) | 2 (100%) | 2 (100%) |
| pid/additional-financing/pre-esf | 36 | 25 (69%) | 32 (89%) | 23 (64%) | 31 (86%) |
| pid/appraisal/esf | 44 | 39 (89%) | 43 (98%) | 42 (95%) | 40 (91%) |
| pid/appraisal/pre-esf | 200 | 180 (90%) | 189 (94%) | 175 (88%) | 180 (90%) |
| pid/concept/esf | 5 | 5 (100%) | 2 (40%) | 0 (0%) | 5 (100%) |
| pid/concept/pre-esf | 29 | 13 (45%) | 26 (90%) | 6 (21%) | 18 (62%) |
| pid/unstated/pre-esf | 24 | 22 (92%) | 22 (92%) | 22 (92%) | 22 (92%) |

| Stratum | n | context-problem | components | implementation-arrangements | appraisal-risks | safeguards-design | design-lessons |
|---|---:|---:|---:|---:|---:|---:|---:|
| pad/2017+ | 91 | 90 (99%) | 85 (93%) | 90 (99%) | 86 (95%) | 85 (93%) | 83 (91%) |
| pad/pre-2017 | 211 | 205 (97%) | 207 (98%) | 207 (98%) | 200 (95%) | 199 (94%) | 191 (91%) |

| Stratum | n | context-problem | policy-actions | appraisal-risks |
|---|---:|---:|---:|---:|
| program-document/dpf | 56 | 47 (84%) | 47 (84%) | 52 (93%) |
| program-document/other | 8 | 4 (50%) | 2 (25%) | 6 (75%) |

| Stratum | n | change-description | change-rationale |
|---|---:|---:|---:|
| project-paper/additional-financing | 77 | 73 (95%) | 74 (96%) |
| project-paper/both | 16 | 12 (75%) | 11 (69%) |
| project-paper/restructuring | 192 | 165 (86%) | 128 (67%) |
| project-paper/unstated | 15 | 9 (60%) | 10 (67%) |

| Stratum | n | achievement | implementation-factors | bank-performance | me-quality | compliance | sustainability-risk | completion-lessons |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| icr/dpf/2017+ | 18 | 18 (100%) | 7 (39%) | 18 (100%) | 10 (56%) | 5 (28%) | 12 (67%) | 18 (100%) |
| icr/dpf/pre-2017 | 33 | 24 (73%) | 21 (64%) | 33 (100%) | 22 (67%) | 10 (30%) | 30 (91%) | 30 (91%) |
| icr/ipf/2017+ | 106 | 105 (99%) | 106 (100%) | 106 (100%) | 106 (100%) | 103 (97%) | 106 (100%) | 106 (100%) |
| icr/ipf/pre-2017 | 95 | 91 (96%) | 91 (96%) | 95 (100%) | 92 (97%) | 87 (92%) | 94 (99%) | 93 (98%) |

| Stratum | n | achievement | bank-performance | me-quality | compliance | sustainability-risk | completion-lessons |
|---|---:|---:|---:|---:|---:|---:|---:|
| icr-review/dpf/2017+ | 11 | 11 (100%) | 11 (100%) | 2 (18%) | 2 (18%) | 11 (100%) | 11 (100%) |
| icr-review/dpf/pre-2017 | 53 | 45 (85%) | 42 (79%) | 45 (85%) | 42 (79%) | 42 (79%) | 53 (100%) |
| icr-review/ipf/2017+ | 110 | 110 (100%) | 110 (100%) | 110 (100%) | 110 (100%) | 110 (100%) | 110 (100%) |
| icr-review/ipf/pre-2017 | 80 | 78 (98%) | 74 (92%) | 78 (98%) | 74 (92%) | 74 (92%) | 80 (100%) |

Some of what the census shows, as read by the maintainer:
- The census bears out the agent on concept PIDs (implementation arrangements in 6 of 34) and on development
  policy ICRs and reviews (implementation factors, M&E and compliance often absent).
- Restructuring papers have a rationale heading in two of three; the older ones (2010 to 2013) often give
  status and changes in one "Summary of project status and proposed changes" section.
- The ESF-era appraisal PIDs keep a context section in 39 of 44, so the agent's single 2026 example without one
  is not the rule in this corpus.
- Program documents other than development policy are 8; the stratum is too small to carry a kind.

## 4. The questions

**Q1. Per-document eligibility.** Should a (document, kind) anchor be eligible only when the heading rule finds
the kind's section in that document, in addition to the list? Proposal: yes. The rule and patterns are committed
with the list, and the (e) gold-writer reads that section. A miss makes the document ineligible for that kind
only.

**Q2. The list by stratum.** Should the list name strata rather than document types, and by what rule? Proposal:
a (stratum, kind) pair is in the list when the stratum has at least 10 documents and at least 80% of them have
the section in this census; otherwise it is out, whatever the per-document check says. Under that rule, out:
- concept PIDs before ESF: context-problem, implementation-arrangements and safeguards-design (components stays);
- additional-financing PIDs before ESF: context-problem and implementation-arrangements;
- program documents other than development policy (n = 8): every kind;
- project papers: change-rationale for restructuring, "both" and "unstated"; change-description for "both" and
  "unstated";
- development policy ICRs after 2017: implementation-factors, me-quality, compliance and sustainability-risk;
  before 2017: achievement, implementation-factors, me-quality and compliance;
- development policy ICR Reviews after 2017: me-quality and compliance; before 2017: bank-performance,
  compliance and sustainability-risk;
- every stratum below 10 documents (ESF additional-financing PIDs, ESF concept PIDs, other program documents).

Alternatives: (b) keep document types and rely on the per-document check alone; (c) drop development policy
ICRs and reviews from (e) entirely, because the guidelines that define these kinds cover investment operations
only.

**Q3. Using this census.** Is it admissible evidence for the list, given the disclosure in section 3? If it is
not, the list is decided from section 2 alone, and the census is still committed with the list, marked as
consulted.

**Q4. Kind definitions.** Should context-problem be defined as "the country, sector or macroeconomic context and
the problem the operation addresses", so that a program document's macro context counts? Should
sustainability-risk say that the section is unrated after July 2017, so that no question asks for its rating?
