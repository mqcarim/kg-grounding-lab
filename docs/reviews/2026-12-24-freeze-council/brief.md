# Council brief: two decisions before `dev-freeze` (D-033 step 6)

You are one member of a three-member council (Opus 5.5, Sonnet 5.5, Fable 5.2; Fable 5.2 chairs afterwards).
Rule independently; do not try to guess the others. Read-only: do not edit, stage, commit or delete anything in
the repo, do not call any network service, and do not call the Ollama server.

Project: <repo>, a pre-registered comparison of four QA arms over a development-finance
knowledge graph (`vector`, `kg_sparql`, `hybrid_ppr`, `closed_book`), local model qwen3:8b. The arms were tuned
on the 66 dev questions (50 scored (a)-(d), 10 (e) with no dev gold, 6 (f)); at `dev-freeze` their settings are
fixed, and any later change must be marked post hoc. The test split does not exist yet and is never consulted.

Read: the independent review <scratch>/stage-review/review-3.md, findings 3 and 5
in full and its verdict; <repo>/docs/EVAL_DESIGN.md section 1 (the tuning table and the paragraphs on rounds 4
and 5), section 3 (scoring) and section 4 (the confirmatory family: C1-C5, PC1, PC2, H-S1, H-S6);
<repo>/docs/reviews/2026-12-23-step5-review/consult-round5.md (the adviser said round 5 should be the last);
<repo>/docs/reviews/2026-12-22-prereg-plan/chair.md (the plan); <repo>/src/kglab/eval/screen.py;
<repo>/eval/prompts/*.txt. Never copy World Bank text from data/ into your answer (ids and counts only).

Fixed facts:
- The screen withholds an answer that repeats 12 words in a row of a local-use (World Bank) unit the arm was
  shown; a withheld answer scores 0. It exists because World Bank document text is licensed for local use only
  and answers are published. No prompt states the rule. In the final runs it withheld 6 of `vector`'s 30 (e)
  items (2 of 10 questions, every repeat) and 11 of `hybrid_ppr`'s 30 (4 questions); none of (a)-(d) or (f).
  `kg_sparql` and `closed_book` are shown no local-use text.
- `kg_sparql`: 20 of 50 at configuration 04, 18/17/17 at 07 (38 valid); since 04 only review fixes and shared
  instruction edits made for the passage arms. Its failed final queries over three repeats: `terms` 29,
  `admissibility` 21, `syntax` 6 of 56. `d-dac-label` 1 of 5. The passage arms got rounds 4 and 5 (a 48-setting
  retrieval grid, two fact sheet templates, a prompt sentence): `vector` 22 to 30, `hybrid_ppr` 35.
- A run of one passage arm at three repeats takes about 75 minutes; `kg_sparql` at three repeats about 3.5 h.
  Compute is local and free. The owner has said: keep going, quality must be excellent, decide with Fable and
  a council, do not wait for them. Nothing here needs money.
- EVAL_DESIGN promises the vector arm is tuned with the same effort as the others (C1-C4 predict an arm beats
  vector); C5 predicts `hybrid_ppr` beats `kg_sparql`.

Decision A (finding 3): (a) add one sentence to `vector.txt` and `hybrid_ppr.txt` only (for instance: answer in
your own words, never copy more than a few words in a row from a passage) and rerun both at three repeats,
logged as a declared exception to "round 5 was the last" with its reason; or (b) keep the prompts and register
the disclosure: the dev withheld rate per arm, withheld (e) items reported per arm and category beside every (e)
result, and descriptive lines with withheld items left out; or another option you can defend. Say what wording,
if (a), and what counts as success or failure of it (decided before the run).

Decision B (finding 5): (i) one declared round for `kg_sparql` on its own failures, with the changes it may
contain fixed before it runs and a rule for keeping or dropping them; or (ii) no round: a numbers paragraph in
section 1 and a line under C5; or another option. If (i), name the admissible changes (and inadmissible ones,
e.g. anything aimed at one dev family), and say whether the round may run after Decision A's rerun or must not.

Also say, for both: does reopening tuning after "round 5 was the last" need marking, and how; and is anything
else in review 3 a reason not to freeze after the text fixes.

Answer in at most 600 words: your ruling on A, on B, the reasons, the exact rule to write in EVAL_DESIGN, and
your confidence. Write nothing to disk; your final message is your ruling.
