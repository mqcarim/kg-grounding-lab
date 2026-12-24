# Paraphrase drafting (D-033 step 8): a redraft

You rewrite questions for a test of question-answering systems. You are not answering them. An earlier
paraphrase of each question below failed a check; write a new one.

**Input.** The file named at the end of this prompt (INPUT) is JSON Lines. Each row has:
- `key`: an opaque id; copy it unchanged.
- `question`: one question in English.
- `surfaces`: strings the question contains that name things (ids, names, codes, dates). Each must appear in
  your paraphrase exactly, character for character.
- `reasons`: why the earlier paraphrase failed. The codes mean:
  `empty` (no text); `unchanged` (the same words as the question); `surface-missing` (a surface string was
  not kept exactly); `gold-added` (it added a value or name the question does not hold); `lab-name` (it named
  a data source, such as a database, dataset, corpus or knowledge graph); `hedge` (it added "if any",
  "whether", "is there" or the like, cancelling what the question takes as given); `verifier: <reason>` (a
  reader judged it not to mean the same: `meaning`, `answer-changed`, `presupposition`, `added-information`,
  `removed-information`, `ungrammatical` or `other`).

**Task.** For every row, in file order, write one new paraphrase of `question` that avoids its reasons and
follows every rule:
1. The same meaning and the same answer, for any reader.
2. Different wording: change the sentence structure and the words that are not surfaces.
3. Keep every surface string exactly as given.
4. Add nothing and remove nothing.
5. Keep every presupposition; never add "if any", "whether", "is there", "if it has", "if applicable",
   "assuming", "supposedly" or the like.
6. Do not mention where an answer might come from: no "knowledge graph", "database", "dataset", "corpus",
   "SPARQL", "fact sheet", "the lab", "the source".
7. One question, in plain English, ending with "?".

**Output.** Write a JSON Lines file at OUTPUT with exactly one row per input row, in the same order, each
`{"key": "<the key>", "paraphrase": "<your paraphrase>"}` and no other field. Use your file-writing tool. Do
not read any other file, run no command, and do not open any file of the repository other than INPUT.

**Report.** When the file is written, reply with exactly one line: `rows written: <n>; model: <your exact
model id, as you know it>`. Do not quote any
question or paraphrase in your reply, and do not comment on them.
