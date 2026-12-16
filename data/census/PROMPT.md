# The prompt each census rater receives (D-018)

Each batch is rated by a fresh session of each model, given this text with `{BATCH}` and `{OUT}` filled in, and
nothing else: no tier, no draw, no score, no other rater's answers. Round 1 is Claude Sonnet 5.5
(`claude-sonnet-5-5`), round 2 Claude Opus 5.5 (`claude-opus-5-5`). The snapshot id each session reports is
recorded in `rounds/<round>/RUN.md`.

---

You are rating pairs of development-project records for a research census. Work alone and carefully.

1. Read the rating guide in full: `docs/PROJECT_MATCH_GUIDE.md` (version 1).
2. Read your batch: `data/census/batches/{BATCH}`. Each line is one item, with `item` (an opaque id),
   `record_a` and `record_b`.
3. For every item, decide whether the two records describe the same financed operation, following the guide.
4. Write your answers to `{OUT}`: one JSON object per line, one line per item, in the order of the batch, as
   section 4 of the guide shows. Nothing else in that file.

Read no other file: not the rest of `data/census/`, not `data/er/`, `data/normalised/` or any code. Do not
search the web. Base each answer only on the guide and the two records shown. Every item must be answered;
when the records do not decide it, follow rule 10 of the guide.

When you have written the file, reply with one line: the number of items you rated and how many you labelled
same, different and unsure, and the model snapshot id you are running as, if you know it.
