Round 1 is done: `round-1.jsonl` has 443 lines in input order, and my check script passes. It confirms 443 lines, no BOM, LF endings, valid JSON, pair_id/repeat/sample_id matching the input in order, and every label one of the three. I labelled every line afresh and did not compare the 30 repeats.

**Files**
- Output: `<scratch>\v2label\round-1.jsonl`
- Check script: `<scratch>\v2label\check-round-1.py`
- Also written in the v2label folder, though you only asked for the output file and check script: `show.py`, `build.py` and `labels.txt`. They are helpers for viewing the input and building the output, and `labels.txt` holds my label drafts.

**Counts**
- Labels: different 301, same 135, unsure 7.
- Confidence: high 398, medium 42, low 3.
- The three low-confidence labels, all "same" under rule 5, are lines 92, 101 and 269 (0-based input line numbers). They are Sri Lanka's local government and provincial councils ministries, Kyrgyzstan's transport and communications ministries, and Sri Lanka's Ministry of Highways against the combined Transport, Highways and Urban Dev. ministry.
- Most of the 42 medium labels are rule 5 "same" calls on renamed or successor ministries, such as the Ethiopian, Uzbek, Tanzanian, Rwandan and Ugandan finance ministries and Kyrgyzstan's Ministry of Energy.

**Unsure pairs (0-based input lines 210, 262, 273, 344, 388, 395, 409)**
- All seven compare a bare "Carbon Fund" (World Bank cofinancier line) with "Prototype Carbon Fund".
- What is missing: which fund the bare "Carbon Fund" means. The World Bank is trustee of several carbon funds (Prototype Carbon Fund, Community Development Carbon Fund, BioCarbon Fund and others), and the project titles do not say which one is meant.
- Counting per fund, the lines are the Pakistan Lahore composting line (210), Bangladesh Efficient Lighting, Kenya KenGen and the Uganda carbon finance line.
- The Prototype Carbon Fund is the second name in all of them, except 210, where it is the first.

**Lookups**
- One web search, on World Bank carbon funds. Its answer is cited in the notes as `https://documents1.worldbank.org/curated/en/119621468315288097/pdf/351560REV020051CFU1Annual1Report.pdf`. It was not blocked.

**Files opened**
- `<repo>\docs\LABELLING_GUIDE.md`
- `candidates-v2.jsonl`

I opened nothing else in the project.

**Guide rules I found ambiguous**
- Rule 5: "**Same**, if one name is the direct successor or a short form of the other and the core portfolio stayed with it". I used my own knowledge of the renames and did not look up the dates. It says nothing about a renamed ministry where the name shifted but the portfolio is only partly shown. Examples are Ethiopia's MoFED/MoFEC/MoF, Uzbekistan's Ministry of Economy and Finance, and Sri Lanka's Transport, Highways and Urban Dev. against Highways.
- Rule 4: "A comma between two named bodies lists them". It is unclear whether a repeated gloss counts as a list. Examples are "Federal Ministry of Finance, Federal Democratic Republic of Ethiopia, Ministry of Finance" and "Ministry of Finance and Economy Development, Ministry of Finance". I read the repeats as one ministry (rule 1) and marked those "same" with medium confidence.
- Rule 3: "Republic of Westland, represented by its Ministry of Finance" designates the state. The Tanzania "United Republic of Tanzania represented by the Ministry of Finance and Planning" lines are a close case, so I labelled them different from the ministry alone, with medium confidence.
- Rule 7 and rule 8 interact. The "Global Environment - Associated IBRD Fund" and "...IDA Fund" lines are funds, so rule 7 applies, but rule 8 merges IBRD and IDA. I labelled them different with medium confidence.
- Rule 2 against instrument qualifiers. "IFC - Syndicated Loan-Private" against IFC, and "Strategic Climate Fund Grant" against "Credit", were labelled same with medium confidence. A qualifier on the financing instrument is not covered by any rule.
