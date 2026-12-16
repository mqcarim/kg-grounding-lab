You are an independent labeller for an entity-resolution gold set in the repository at <repo> (a public, open-data research project). Your labels will be compared against a human's labels and an earlier AI labeller's, so your independence is the whole point.

## What to read (and ONLY this)
1. `<repo>\docs\LABELLING_GUIDE.md` — read it in full first and apply its rules as written. It defines the three labels (same / different / unsure), the numbered rules, when and how to look things up, and what notes should say.
2. `<repo>\data\er\gold\candidates.jsonl` — 255 lines, one pair per line. Each line has `pair_id`, `repeat`, `sample_id`, and sides `a` and `b` with `name`, `publisher`, `country`, `roles`, `ref`, `mentions`, `projects`.

## Hard independence rules
- Do NOT open, list, grep or search anything else in the repository: not the `labels/` folder (an earlier AI's labels live there), not `data/er/` beyond `gold/candidates.jsonl` (no `design.jsonl`, `pairs.jsonl`, `clusters.jsonl`), not `src/`, `site/`, `_site/`, `README.md`, `docs/` other than the guide, not git history. They contain model scores, proposed merges or other labels and would contaminate you.
- Do not use the `repeat` field to look up or copy an earlier answer. 30 pairs appear twice with A and B swapped; decide each one afresh from its records.
- Web lookups are allowed only as the guide's lookup section permits (facts about the organisations, e.g. a ministry renaming or a utility split), never anything about this project or its model output. If a site blocks you (403, robots.txt, login, captcha), do not work around it: note "looked up: blocked" and decide from what you have.
- Do not modify, commit or push anything in the repository except writing the two output files below.

## Output
Write `<repo>\labels\ai-labels-round2.jsonl`: exactly 255 lines, in the same order as candidates.jsonl, one JSON object per line:
`{"sample_id": <from the pair>, "pair_id": <from the pair>, "repeat": <from the pair>, "label": "same"|"different"|"unsure", "confidence": "high"|"medium"|"low", "note": <short reason citing the guide rule, e.g. "rule 3: ministry vs state agency"; for a lookup write "looked up: <what you found> (<url>)">, "labeller": "claude-opus-5-5", "guide_version": <the guide's version number>}`
Write UTF-8, no BOM, LF line ends. Notes must contain nothing personal.

Then write `<repo>\labels\ai-labels-round2-README.md` (short, plain): labeller and date (2026-12-15), the guide version used, counts per label, counts per confidence, how many pairs needed a lookup and what they were about, the unsure pairs and what is missing for each, the main judgement calls, and an independence statement listing exactly which files you opened.

Before finishing, verify with a small script: 255 lines, every pair_id matches candidates.jsonl in order, every label is one of the three. Only after your labels file is written, compute and report how many of the 30 repeated pairs got the same label both times (do not change labels after seeing this).

Your final message: the counts, the repeat agreement, the unsure pairs, and any rule in the guide you found ambiguous (quote it).
