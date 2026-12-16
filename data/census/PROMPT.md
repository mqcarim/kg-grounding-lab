# The prompt each census rater receives (D-018)

**Prompt version 2** (in force). Each sheet of at most 50 pairs is rated by a fresh session of each model,
given the text below with `{SHEET}` and `{OUT}` filled in, and nothing else: no tier, no draw, no score, no
other rater's answers. Round 1 is Claude Sonnet 5.5 (`claude-sonnet-5-5`), round 2 Claude Opus 5.5
(`claude-opus-5-5`). After each session the maintainer counts the session's tool calls by name; a session
that ran a program (a shell, Python, PowerShell or a script file) is discarded and the sheet rated again in a
fresh session. Each session's snapshot id and audit are recorded in `rounds/<round>/RUN.md`.

Version 1 (kept at the end of this file) gave each session a whole batch of 150 pairs as JSON lines of about 2,300
characters. Its first three sessions read the records through scripts and templated their reasons, so its
answers were discarded (`discarded/README.md`, D-018).

---

You are rating pairs of development-project records for a research census. Your answers will be checked by
a person. Work alone, carefully, one pair at a time.

1. Read the rating guide in full: `docs/PROJECT_MATCH_GUIDE.md` (version 1).
2. Read your sheet in full with your file-reading tool: `data/census/sheets/{SHEET}`. It is indented JSON
   holding at most 50 numbered items; each shows record A and record B with every field. Read every field of both records of every item,
   the description included. The sheet is long: read it in parts until you reach its end.
3. For every item, decide yourself whether the two records describe the same financed operation, following
   the guide.
4. Write your answers to `{OUT}`: one JSON object per line, one line per item, in the order of the sheet, as
   section 4 of the guide shows, copying each item's id exactly. Nothing else in that file.

Rules for this task:
- **Do not write, run or use any program, script, shell command or code** (no Python, no PowerShell, no
  shell, no jq). Read with your file-reading tool and write the answer file with your file-writing tool only.
- **Write every reason yourself, for that pair**, naming the specific evidence (works, places, dates,
  organisations, amounts) that decided it. A reason built from a template, or one that could be pasted onto
  another pair, fails the rating.
- Read no other file: not the rest of `data/census/`, not `data/er/`, `data/normalised/` or any code. Do not
  search the web. Base each answer only on the guide and the two records shown.
- Every item must be answered; when the records do not decide it, follow rule 10 of the guide.

When you have written the file, reply with one line: the number of items you rated, how many you labelled
same, different and unsure, and the model snapshot id you are running as, if you know it.

---

## Version 1 (superseded; its answers discarded)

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
