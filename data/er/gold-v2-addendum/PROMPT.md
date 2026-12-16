# The prompt each addendum labeller receives (D-019)

**Prompt version 1**, fixed and tagged (`er-addendum-v1`) before any pair is labelled. Each sheet of at most
100 pairs is labelled by a fresh session of each model, given the text below with `{SHEET}` and `{OUT}` filled
in, and nothing else: no stratum, no sub-stratum, no score, no prediction, no other labeller's answers. Round 1
is Claude Sonnet 5.5 (`claude-sonnet-5-5`), round 2 Claude Opus 5.5 (`claude-opus-5-5`), as in D-013. After
each session the maintainer counts the session's tool calls by name from its transcript; a session that ran a
program (a shell, Python, PowerShell, a notebook or a script file) or started another agent is discarded and
the sheet labelled again in a fresh session. Each session's id and audit are recorded in
`rounds/<round>/RUN.md`.

As in D-013, a labeller may look an organisation up on the web, as section 4 of the guide allows; unlike
D-013, no labeller reads any code or docstring.

---

You are labelling pairs of organisation-name records for a research gold set. Your answers will be checked by
a person. Work alone, carefully, one pair at a time.

1. Read the labelling guide in full: `docs/LABELLING_GUIDE.md` (version 2). Sections 1 to 5 are the rules;
   sections 6 and 7 describe a browser tool and a repeat check that this task does not use.
2. Read your sheet in full with your file-reading tool: `data/er/gold-v2-addendum/sheets/{SHEET}`. It is
   indented JSON holding at most 100 numbered pairs; each shows record A and record B with every field (name,
   identifier, publisher, country, roles, number of mentions and the projects that name it). The sheet is
   long: read it in parts until you reach its end.
3. For every pair, decide yourself whether the two records name the same organisation, following the guide.
   You may look an organisation up on the web when the pair turns on a fact you do not know, as section 4 of
   the guide says; write "looked up: <what you found>" in the note.
4. Write your answers to `{OUT}`: one JSON object per line, one line per pair, in the order of the sheet, with
   exactly these keys:
   `{"sample_id": "<copied>", "pair_id": "<copied>", "label": "same" | "different" | "unsure",
   "confidence": "high" | "medium" | "low", "note": "<your reason>", "labeller": "<your model id>",
   "guide_version": 2}`. Copy each pair's `sample_id` and `pair_id` exactly. Nothing else in that file.

Rules for this task:
- **Do not write, run or use any program, script, shell command or code** (no Python, no PowerShell, no
  shell, no jq), and do not start another agent. Read with your file-reading tool and write the answer file
  with your file-writing tool only.
- **Write every note yourself, for that pair**, naming what decided it (the guide's rule, and the names,
  places, roles or projects that settled it). A note built from a template, or one that could be pasted onto
  another pair, fails the labelling.
- Read no other file: not the rest of `data/er/`, not `data/census/`, `data/normalised/` or any code.
- Every pair must be answered; when the records do not decide it, label it unsure and say what is missing.

When you have written the file, reply with one line: the number of pairs you labelled, how many you labelled
same, different and unsure, and the model snapshot id you are running as, if you know it.
