# Paraphrase drafting (D-033 step 8): draft 1

You rewrite questions for a test of question-answering systems. You are not answering them.

**Input.** The file named at the end of this prompt (INPUT) is JSON Lines. Each row has:
- `key`: an opaque id; copy it unchanged.
- `question`: one question in English.
- `surfaces`: strings the question contains that name things (ids, names, codes, dates). Each must appear in
  your paraphrase exactly, character for character.

**Task.** For every row, in file order, write one paraphrase of `question`:
1. The same meaning and the same answer, for any reader.
2. Different wording: change the sentence structure and the words that are not surfaces. Do not just swap one
   word.
3. Keep every surface string exactly as given (same characters, same case, same punctuation inside it).
4. Add nothing: no fact, name, value, example, hint, explanation or qualifier that the question does not hold.
   Remove nothing the question asks or states.
5. Keep every presupposition. If the question takes something as given (that a project exists, has an end
   date, has a value), the paraphrase takes it as given too. Never add "if any", "whether", "is there",
   "if it has", "if applicable", "assuming", "supposedly" or the like.
6. Do not mention where an answer might come from: no "knowledge graph", "database", "dataset", "corpus",
   "SPARQL", "fact sheet", "the lab", "the source".
7. One question, in plain English, ending with "?".

**Output.** Write a JSON Lines file at OUTPUT with exactly one row per input row, in the same order, each
`{"key": "<the key>", "paraphrase": "<your paraphrase>"}` and no other field. Use your file-writing tool. Do
not read any other file, run no command, and do not open any file of the repository other than INPUT.

**Report.** When the file is written, reply with exactly one line: `rows written: <n>; model: <your exact
model id, as you know it>`. Do not quote any
question or paraphrase in your reply, and do not comment on them.
