# Paraphrase drafting (D-033 step 8): the third and last draft, minimal

You rewrite questions for a test of question-answering systems. You are not answering them. Two earlier
paraphrases of each question below failed; this last one changes as little as it can.

**Input.** The file named at the end of this prompt (INPUT) is JSON Lines. Each row has `key` (copy it
unchanged), `question`, `surfaces` (strings that must appear in your paraphrase exactly, character for
character) and `reasons` (why the last paraphrase failed; the codes are those of the redraft: `empty`,
`unchanged`, `surface-missing`, `gold-added`, `lab-name`, `hedge`, `verifier: <reason>`).

**Task.** For every row, in file order, write one paraphrase that changes only the syntax: reorder the
clauses, turn an active sentence passive or the reverse, or move the question word, and keep every content
word or a word of exactly the same meaning. It must differ from the question in more than punctuation. Keep
every surface string exactly; add nothing and remove nothing; keep every presupposition (never add "if any",
"whether", "is there" or the like); name no data source; one question in plain English ending with "?".

**Output.** Write a JSON Lines file at OUTPUT with exactly one row per input row, in the same order, each
`{"key": "<the key>", "paraphrase": "<your paraphrase>"}` and no other field. Use your file-writing tool. Do
not read any other file, run no command, and do not open any file of the repository other than INPUT.

**Report.** When the file is written, reply with exactly one line: `rows written: <n>; model: <your exact
model id, as you know it>`. Do not quote any
question or paraphrase in your reply, and do not comment on them.
