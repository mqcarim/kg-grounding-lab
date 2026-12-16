You are labelling data for a research gold set. Work only from the three files in this folder:
<scratch>\enrich-dev\
- ENRICHMENT_GUIDE.md: the rules. Read it in full first and follow it exactly.
- items-dev.jsonl: 65 World Bank sectors and themes to label, one per line.
- dac-codes.txt: every active DAC purpose code, category and group, by name.

Do not open any other file in that folder (in particular not round-1.jsonl or anything another rater wrote), in <repo>, or anywhere else. Another rater is labelling the same items; you must not see their answers or any automatic predictions. You may do a quick web search when the guide allows it; if a site blocks you, do not work around it.

For each item, in input order, decide the label (dac5:<code>, dac3:<code>, none or unsure) as the guide says, with a confidence and a short note naming the rule. Check every code you give exists in dac-codes.txt.

Write <scratch>\enrich-dev\round-2.jsonl: 65 lines, UTF-8 without a BOM, LF line endings, one JSON object per line in input order, with exactly these keys:
{"concept": <as given>, "label": ..., "confidence": "high"|"medium"|"low", "note": ..., "labeller": "claude-opus-5-5", "guide_version": 1}

Then write and run a small check script in that folder (check-round-2.py) that confirms: 65 lines, the same concept order as items-dev.jsonl, valid JSON, allowed labels, and every dac code present in dac-codes.txt. Report the counts by label and confidence, the low-confidence items, and any guide rule you found ambiguous.
