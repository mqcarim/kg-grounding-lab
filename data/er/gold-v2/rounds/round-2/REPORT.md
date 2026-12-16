All 443 pairs are labelled and written to <scratch>\v2label\round-2.jsonl. The check script passes: 443 lines in input order, every pair_id, repeat and sample_id matches the input, every line is valid JSON with the required keys and an allowed label and confidence, UTF-8 with no BOM, LF line ends, and 30 repeat lines. The labeller field is "claude-opus-5-5" and guide_version is 2, from the guide's "Guide version 2" line.

**Counts**
- By label: different 306, same 137, unsure 0.
- By confidence: high 401, medium 31, low 11.
- All 11 low-confidence labels are "same" (line indices, 0-based):
  - **Sri Lanka local-government and transport/highways ministries renamed over time** (rule 5): 7, 92, 231, 269.
  - **Sri Lanka Mahaweli/irrigation ministry lineage** (rule 5): 132.
  - **Ethiopian finance ministry, where one side names it twice** (for example "Ministry of Finance and Economy Development, Ministry of Finance"): 110, 174, 205, 317, 411. I read that string as one renamed ministry, not a list of two bodies. Pair p-6dc042b484c7 (205 and its repeat 411) got "same, low" both times.
  - **"Global Environment - Associated Ibrd Fund" vs "… Ida Fund"**: 227. I read both as the one GEF fund, using rule 8.

**Unsure pairs:** none in the final file. Pair 192 (Sri Lanka "Ministry of Economic Development" vs "Ministry of Policy Planning, Economic Affairs, Child, Youth and Cultural Affairs") was unsure at first. Neither the names nor the projects showed whether one directly succeeded the other. A lookup settled it, and it is now "same, medium" under rule 5.

**Lookups:** one web search, nothing blocked.
- Pair 192: Wikipedia says the Ministry of Economic Development was merged and renamed the Ministry of Policy Planning, Economic Affairs, Child, Youth and Cultural Affairs from January 2015, so it is the direct successor. Source: https://en.wikipedia.org/wiki/Ministry_of_Economic_Development_(Sri_Lanka)

**Files opened**
- <repo>\docs\LABELLING_GUIDE.md (read only)
- <scratch>\v2label\candidates-v2.jsonl (read only)
- <scratch>\v2label\round-2.jsonl (written)
- <scratch>\v2label\check-round-2.py (written and run)

I opened nothing else in the project or the scratchpad, including round-1.jsonl. To display pairs and append labels I used inline Python passed through stdin, which created no other files.

**Judgement calls I applied the same way every time**
- **"Carbon Fund" vs "Prototype Carbon Fund"**: different, medium (rule 7). I read "Carbon Fund" as a generic carbon-finance line, not the Prototype Carbon Fund itself. This covers 7 pairs: 210, 262, 273, 344, 388, 395, 409.
- **"Strategic Climate Fund Grant" vs "… Credit"**: same, medium (302). Grant and credit are two ways one fund pays out, not two funds.
- **"International Finance Corporation - Syndicated Loan-Private" vs IFC**: different, medium (25, rule 7). The syndicated (B-loan) line is money from private lenders, not from IFC.
- **"NUR NAVOI SOLAR HOLDING RSC LTD" vs "Nur Navoi Solar Foreign Enterprise LLC"**: different, medium (419, rule 2: holding company vs project company). I did not look this up.

**Guide rules I found ambiguous**
1. Rule 4: "A comma between two named bodies lists them, even when one is part of the other". Rule 1 also says "A gloss or a repeat inside one name changes nothing". Neither says what to do when the two comma-separated names are the old and new names of one renamed body, as in "Ministry of Finance and Economy Development, Ministry of Finance". Rule 4 would make it a list of two; rules 1 and 5 make it one body. I chose one body, at low confidence (pairs 110, 174, 205, 317, 411).
2. Rule 7: "A trust fund or programme is different from the bank or agency that hosts it". It says nothing about financing-line suffixes on one fund ("Grant" vs "Credit", "Associated IBRD Fund" vs "Associated IDA Fund"), or about a generic label ("Carbon Fund") beside a specific fund.
3. Rule 5: "Same, if one name is the direct successor". It does not say whether a merged or combined ministry (one portfolio absorbed into a larger ministry), or a Sri Lankan "State Ministry" under a cabinet ministry, counts as a direct successor.
