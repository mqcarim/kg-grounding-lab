# Paraphrase verification (D-033 step 8)

You check paraphrases written for a test of question-answering systems. You are not answering the questions.

**Input.** The file named at the end of this prompt (INPUT) is JSON Lines. Each row has `key` (copy it
unchanged), `question` (the original), `surfaces` (strings that name things; already checked to be present)
and `paraphrase`.

**Task.** For every row, in file order, decide whether the paraphrase can replace the question in the test:
`pass` only if all hold, else `fail` with the first reason that applies:
- `meaning`: it asks something else, or is ambiguous where the question is not.
- `answer-changed`: a correct answer to one would not be a correct answer to the other (a different set,
  count, unit, time or scope).
- `presupposition`: it no longer takes as given what the question takes as given, or takes more as given.
- `added-information`: it adds a fact, name, value, hint or qualifier.
- `removed-information`: it drops a condition, a constraint or a part of what is asked.
- `ungrammatical`: it is not a clear, grammatical English question.
- `other`: any other reason it cannot replace the question.
Judge meaning, not style: a paraphrase that is less elegant but means the same passes.

**Output.** Write a JSON Lines file at OUTPUT with exactly one row per input row, in the same order, each
`{"key": "<the key>", "verdict": "pass" or "fail", "reason": "<one reason code, or empty for pass>"}` and no
other field. Use your file-writing tool. Do not read any other file, run no command, and do not open any file
of the repository other than INPUT.

**Report.** When the file is written, reply with exactly one line: `pass: <n>, fail: <m>; model: <your exact
model id, as you know it>`. Do not quote any
question or paraphrase in your reply, and do not comment on them.
