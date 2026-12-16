You are an independent labeller for an entity-resolution gold set in a public, open-data research project at <repo>. Your labels will be compared with another labeller's, so your independence is the whole point.

## What to read (and ONLY this)
1. `<repo>\docs\LABELLING_GUIDE.md`: read it in full first and apply its rules exactly as written. It defines the three labels (same, different, unsure), the numbered rules, when and how to look things up, and what a note should say. Its pair counts and file paths describe an earlier sample: ignore those parts, and use the file below.
2. `<scratch>\v2label\candidates-v2.jsonl`: 443 lines, one pair per line. Each line has `pair_id`, `repeat`, `sample_id`, and sides `a` and `b` with `name`, `publisher`, `country`, `roles`, `ref`, `mentions`, `projects`. 30 of the lines show a pair again later with its sides swapped; label every line afresh, without going back to compare.

## Hard independence rules
- Do NOT open, list, grep or search anything else in <repo>. That includes the `labels/` folder, everything in `data/` (labels, design, pairs, clusters, evaluation), `src/`, `site/`, `_site/`, the README, every document except the guide, and the git history. They hold model scores, proposed merges or other labellers' answers.
- Do not open anything else in the scratchpad folder except your input file, your output file and your own check script. In particular, never open `round-1.jsonl`: another labeller is writing it.
- Look things up on the web only as the guide's lookup section allows: facts about the organisations, never anything about this project. If a site blocks you (a 403, robots.txt, a login or a captcha), do not work around it. Write "looked up: blocked" and decide from what you have.
- Write nothing except the output file below and your check script.

## Output
Write `<scratch>\v2label\round-2.jsonl`. It has exactly 443 lines, in input order, one JSON object per line:
`{"sample_id": ..., "pair_id": ..., "repeat": ..., "label": "same"|"different"|"unsure", "confidence": "high"|"medium"|"low", "note": <a short reason naming the guide rule; for a lookup "looked up: <finding> (<url>)">, "labeller": "claude-opus-5-5", "guide_version": <the guide's version number>}`
Copy `sample_id`, `pair_id` and `repeat` from the input line. Encoding is UTF-8, no BOM, LF line ends. Put nothing personal in a note. Work through the file in batches and append as you go, so that nothing is lost.

Before you finish, check the file with a small script kept at `<scratch>\v2label\check-round-2.py`: 443 lines, every pair_id and repeat flag matching the input in order, every label one of the three, every line valid JSON.

Final message: counts per label and per confidence, the unsure pairs with what is missing for each, the lookups you made, the files you opened, and any guide rule you found ambiguous (quote it).
