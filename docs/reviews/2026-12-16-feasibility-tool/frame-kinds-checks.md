# (e)'s frame kinds: the maintainer's checks after the votes

*Given to the chair with the two votes, 2026-12-17. Counts are from the local data; no document text is quoted.*

- **Ratings in the graph.** The graph holds no outcome, Bank-performance, M&E or risk ratings, and no project
  components as structured data. It does hold each World Bank project's environmental and social classification
  (EA category A, B, C or FI, or the ESF risk rating; `kgl:EnvironmentalSocialClassification`). A
  safeguards-design question that asks for the category is therefore answerable from the graph.
- **Abstracts in the graph.** The open text slice (D-015) puts each World Bank project's abstract in the graph.
  362 of the 515 World Bank projects have one; 291 abstracts mention components (a count of "component"), 46
  "risk", 10 an implementing agency or arrangement and 8 "lesson". PC2 says (e)'s frame kinds leave out what the
  slice holds, so "components" overlaps text the KG arm can read for most projects.
- **Bare headings in PIDs.** Of the 202 PIDs whose implementation-arrangements match rests only on a heading
  that is exactly "Implementation", 197 also have a "Financing" heading, 127 "Objectives" and 132
  "Sustainability", dated 1999 to 2017: the older PID template's own section list. Of the 139 resting only on a
  bare "Description", 126 have "Financing", 125 "Objectives" and 121 "Sustainability", dated 1999 to 2014.
- **Instrument codes** (`project.instrument_code` in `data/normalised/worldbank.jsonl`: IPF 325, SIL 64, DPL 54,
  TAL 17, P4R 15, SAL 8, ERL 8, PRC 7, APL 7, LIL 4, FIL 3, none 3). Against the census's text-detected strata:
  icr/dpf (51) holds DPL 23, PRC 7, SAL 6, IPF 14 and TAL 1; icr/ipf holds DPL 2 and P4R 6; icr-review/dpf (64)
  holds DPL 29, PRC 7, SAL 6 and 22 investment-type; icr-review/ipf holds P4R 4 and SAL 2; program-document/dpf
  (56) holds DPL 47, PRC 6, SAL 2 and IPF 1; program-document/other (8) holds DPL 3, SAL 2, P4R 2 and SIL 1. P4R
  also appears in PADs (10), PIDs (6) and project papers (12). The methodology member's finding that the text
  detector mixes strata is confirmed.
