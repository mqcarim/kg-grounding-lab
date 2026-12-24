# Council ruling before `dev-freeze` (D-034): the screen sentence and the `kg_sparql` round

Chair: Fable 5.2. Members: Opus 5.5, Sonnet 5.5, Fable 5.2. 2026-12-24.

## 1. Vote and differences

Unanimous: A = (a) with (b); B = (i).

- **A's wording.** `screen.py` applies the 12-word rule to `answer` and `citations` only; `quotes` are exempt
  and capped (20 words in the instruction, 125 characters in the schema). A 12-word quote is never withheld,
  so the sentence must name the field. Sonnet's and Opus's forbid copying "from a passage" outright, which
  contradicts the quotes line; "own words" also risks (a)-(d), scored by exact match. Fable's is kept, with
  "citation" dropped (all 17 items withheld in 07 were `answer` strings, class `overlap`) and quotes named.
- **A's thresholds.** Per arm, not pooled: H-S1 and C4 compare the two arms. Halving, not Sonnet's 2 of 30.
- **B's few-shot count.** Inadmissible (Fable; against Opus and Sonnet). First failed checks in 07:
  `admissibility` 40, `terms` 32, `limit` 12, `syntax` 3, `format` 1; the retry repairs 29 of 85. That points
  at the retry message and the vocabulary, not the example count.
- **B's verbaliser lines.** Inadmissible: no error class in the record lets a reader check one.
- **B's keep rule.** Per repeat, not a mean.

## 2. Decision A

The sentence, byte-identical in both files, ends the first paragraph (after "Cite the ids you used." in
`vector.txt`; after "…each id alone, without its label." in `hybrid_ppr.txt`); never in `instruction.txt`:

> Never copy 12 or more words in a row from a passage into an "answer" string: write a long answer as short phrases; "quotes" stay verbatim.

Runs `dev-tune-vector-qwen3-8b-08` and `dev-tune-hybrid-ppr-qwen3-8b-08`, three repeats, nothing else changed.

Keep in both only if both arms pass all of:
1. (e) items withheld (any screen rule): `vector` at most 3 of 30 (07: 6); `hybrid_ppr` at most 5 of 30 (07: 11).
2. Median correct on (a)-(d): `vector` at least 27 (07: 30/29/29); `hybrid_ppr` at least 33 (07: 35/35/35).
3. (e) abstentions at most 3 of 30 per arm (07: 0); nothing withheld on (a)-(d) or (f); malformed 0; `over` 0.

Otherwise drop in both: the files return to 07's bytes (hashes as in 07's manifests); the 07 runs are frozen.
No second wording. A gain on (a)-(d) is no reason to keep.

Reported either way: configuration 08 in the table; withheld counts per arm, category and rule; (e)
abstentions and answer-string lengths (07: 1 to 12 words); that (e) correctness is unmeasured on dev; that
the sentence helps `hybrid_ppr` more, C4's and C5's predicted winner; the section 3 and 4 text below.

## 3. Decision B

One configuration, `dev-tune-kg-sparql-qwen3-8b-08`, three repeats. Admissible only:

1. **Retry message.** For `terms`: after each unknown class or property, at most 3 nearest terms of its kind
   from the schema text, by one fixed string distance, ties sorted. For `admissibility` and domain/range: the
   failing triple pattern and the property's domain and range from the schema. No literal value or instance
   IRI from the graph is ever suggested. `_MESSAGE_CHARS` at most 600.
2. **`kg_sparql_generate.txt`.** At most three added lines, each tied to one first-failed class
   (`admissibility`, `terms`, `limit`, `syntax`), holding no term, id or value the 07 file lacks.
3. **Schema text.** A change to `schema_text` applying one rule to every class, property or scheme of a kind,
   reading only the ontology and vocabulary files; no per-term text.
4. `kg_sparql_retry.txt` wording, to carry item 1.

Inadmissible: `K`, the pool or its exclusion rules; `RETRIES`; any check's verdict; `MAX_LIMIT`, `ROWS_SHOWN`,
`CELL_CHARS`, the budget, the timeout; `instruction.txt`, `kg_sparql_verbalise.txt`; the answer schema,
options, model, graph, gold, scorer, post-processing; anything keyed to a family, template, question id or a
dev question's wording; a second round; a partial keep.

Verdict test: every first and final query of 07, replayed through the new checker, gets the same pass or
fail and check names.

Keep the bundle only if, on every repeat: correct at least 20 of 50 (07: 18/17/17; review 3's yardstick of 2
to 3, and configuration 04's level); valid at least 36 of 50 (07: 38/38/38; a neutral edit moves it by 2);
(f) abstained at least 4 of 6 (07: 4/4/4); malformed 0; `over` 0. Otherwise drop it all: 07 is frozen, 08
tabled as tried.

**Independent reader.** Before the run, a reader who did not build the bundle gets this list and the diff
from the declaring commit, maps every hunk to an item (1 to 4) and confirms the verdict test. Unmapped hunks
are removed. The note is committed with the bundle.

## 4. Order and marking

1. **Declaring commit, before any round 6 run:** the section 1 paragraph, D-034, the Changes row, the two
   prompt files with the sentence, this paper. Tree clean.
2. A's two runs. Meanwhile or after (A touches no file `kg_sparql` reads): the bundle commit with the
   reader's note, then B's run.
3. Results commit: table rows, keep or drop by rule, files reverted where dropped.

**Section 1, after the round 5 paragraphs:** "Round 6 (D-034) is a declared exception to 'round 5 was the
last', made after an independent review had seen round 5's numbers and against the round 5 adviser's advice.
Its changes and keep rules were committed in `<hash>` before any run of it: one sentence in the `vector` and
`hybrid_ppr` prompts stating the screen's 12-word rule, which no prompt had stated; and one round for
`kg_sparql` from a fixed list, its own changes having ended at configuration 04." Then the numbers and what
was kept. An exception before `dev-freeze`, not post hoc.

**Round 5 paragraphs:** after "Round 5, the last for the two passage arms" and after "round 5 was the last"
add "(as then decided; round 6, below, is a declared exception)". Give the withheld counts as 6 and 11 of 30.

**Changes row:** "2026-12-24 | Section 1: round 6, a declared exception to 'round 5 was the last'; the test
repeat count; the server-version rule. Section 3: withheld items as reported. Section 4: lines without
withheld items; a line under C5 | D-034: review 3 and a council, before `dev-freeze`; no threshold, test
statistic or scoring rule changes".

**DECISIONS:** <repo>/docs/DECISIONS.md ends at D-033. Add, above "Proposed for the owner's decision":
`## D-034 Round 6 before dev-freeze: the screen's rule in the passage prompts, one round for kg_sparql.
*Adopted 2026-12-24 by a council under the owner's delegation (papers in
[reviews/2026-12-24-freeze-council/](…)). A declared exception to "round 5 was the last". No threshold, test
statistic or scoring rule changes.*` Body: sections 2 to 5 here.

**Section 3, after the withheld bullet:** "Beside every result that includes (e), withheld items are printed
per arm and category, with the rule broken. On dev at the frozen configurations the screen withheld X of
`vector`'s 30 (e) items and Y of `hybrid_ppr`'s 30, none on (a)–(d) or (f), and none in `kg_sparql` or
`closed_book`, which are shown no local-use text. [The passage prompts state the 12-word rule. | No prompt
states the rule: a sentence stating it was tried in round 6 and dropped.] (e) has no dev gold, so no tuning
saw its score."

**Section 4, after the C4 and C5 bullet:** "**Withheld items (D-034).** A withheld answer scores 0 in every
test. C4, C5, PC1, PC2, H-S1 and H-S6 are also printed without the base questions on which either arm of the
pair had a withheld item: descriptive, with intervals and no p-value, supporting no claim alone."

**Under C5:** "**C5 and the KG arm's tuning (D-034).** `kg_sparql`'s own changes ended at configuration 04 (20
of 50) while the passage arms had two more rounds; round 6 gave it one ([kept | dropped]: N, N, N of 50). At
the freeze it answers N of 50 on dev, `hybrid_ppr` N. A KG arm tuned less than `hybrid_ppr` favours C5's
prediction, and the claim says so."

## 5. Repeat count and server version

- **Test repeat count: 1.** Repeats send one request (seed 42, temperature 0): a replay check, not a noise
  estimate; section 1 says so, with 2 to 3 of 50 as the yardstick. `acceptance.yaml` carries the repeat-1
  hashes, recomputed with `runner.frozen_sha256` at the freeze commit.
- **Ollama version.** Not frozen; the model digest is. The freeze names each final run's version (07:
  0.40.25) and corrects `eval/models.json` and section 1. All four test runs must record one
  `server_version`. If it differs from the final dev runs', each frozen configuration first runs once on dev,
  reported beside the frozen numbers; no setting changes on the result. If the server updates
  between test runs, the earlier arms run again; the same-version set is confirmatory, both committed.

## 6. Also before the freeze

- Review 3's text fixes (findings 1, 2, 4, 7 to 13), including the left-as-built lists (`kg_sparql`: `K` 4, 50
  rows, `LIMIT` 1,000, one retry) and "configurations tried" (8, 6, 8, 8, and 48 retrieval settings).
- The council papers and review 3 committed under <repo>/docs/reviews/.
- The SPARQL floor, measured once from the frozen `kg_sparql` configuration.
- An independent audit of the freeze commit.
