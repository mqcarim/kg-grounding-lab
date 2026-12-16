You are labelling data for a research gold set. Work only from the three files in this folder:
<scratch>\enrich-test\
- ENRICHMENT_GUIDE.md (version 2): the rules. Read it in full first and follow it exactly.
- items-test.jsonl: 158 World Bank sectors and themes to label, one per line.
- dac-codes.txt: every active DAC purpose code, category and group, by name.

Do not open any other file or folder: not <repo>, not any other scratchpad folder, and not round-1.jsonl or anything another rater wrote. Another rater labels the same items; you must not see their answers or any automatic predictions. You may do a quick web search as the guide allows; if a site blocks you, do not work around it. Put any helper script you write in the folder ...\scratchpad\enrich-test-work-2\, not in the labelling folder.

For each item, in input order, decide the label (dac5:<code>, dac3:<code>, none or unsure) as the guide says, with a confidence and a short note naming the rule. Every code you give must appear in dac-codes.txt, and never a grab-bag category as dac3. Label every item on its own merits; take care over all 158, not just the first ones.

Write <scratch>\enrich-test\round-2.jsonl: 158 lines, UTF-8 without a BOM, LF line endings, one JSON object per line in input order, with exactly these keys:
{"concept": <as given>, "label": ..., "confidence": "high"|"medium"|"low", "note": ..., "labeller": "claude-opus-5-5", "guide_version": 2}

Then write and run check-round-2.py (in the work folder) confirming: 158 lines, the input's concept order, valid JSON, exactly those keys, allowed labels, every code in dac-codes.txt, no grab-bag dac3. Report counts by label and confidence, the low-confidence items, and any rule you found ambiguous.
