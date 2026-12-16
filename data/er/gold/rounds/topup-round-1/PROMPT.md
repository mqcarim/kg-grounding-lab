You are an independent labeller for an entity-resolution gold set in a public, open-data research project at <repo>. Your labels will be compared with another labeller's, so your independence is the whole point.

## What to read (and ONLY this)
1. `<repo>\docs\LABELLING_GUIDE.md`: read it in full first and apply its rules exactly as written. It defines the three labels (same, different, unsure), the numbered rules, when and how to look things up, and what a note should say.
2. `<scratch>\candidates-topup.jsonl`: 135 lines, one pair per line. Each line has `pair_id`, `repeat`, `sample_id`, and sides `a` and `b` with `name`, `publisher`, `country`, `roles`, `ref`, `mentions`, `projects`.

## Hard independence rules
- Do NOT open, list, grep or search anything else in <repo>. That includes the `labels/` folder, everything in `data/` (labels, design, pairs, clusters, evaluation), `src/`, `site/`, `_site/`, the README, every document except the guide, and the git history. They hold model scores, proposed merges or other labellers' answers.
- Look things up on the web only as the guide's lookup section allows: facts about the organisations, never anything about this project. If a site blocks you (a 403, robots.txt, a login or a captcha), do not work around it. Write "looked up: blocked" and decide from what you have.
- Write nothing except the output file below.

## Output
Write `<scratch>\topup-round-1.jsonl`. It has exactly 135 lines, in input order, one JSON object per line:
`{"sample_id": ..., "pair_id": ..., "repeat": ..., "label": "same"|"different"|"unsure", "confidence": "high"|"medium"|"low", "note": <a short reason naming the guide rule; for a lookup "looked up: <finding> (<url>)">, "labeller": "claude-sonnet-5-5", "guide_version": <the guide's version number>}`
Encoding is UTF-8, no BOM, LF line ends. Put nothing personal in a note.

Before you finish, check the file with a small script kept in the same scratchpad folder: 135 lines, every pair_id matching the input in order, and every label one of the three.

Final message: counts per label and per confidence, the unsure pairs with what is missing for each, the lookups you made, the files you opened, and any guide rule you found ambiguous (quote it).
