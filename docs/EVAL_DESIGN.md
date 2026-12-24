# Evaluation design: proposed for pre-registration (prereg-v1)

> **Status: proposed.** This design will be frozen in `acceptance.yaml` and tagged `prereg-v1` at the end of
> Phase 3, after the owner approves it and **before any system is run on the test split**. Until then it can
> change, and every change is logged at the bottom of this file. Once tagged, any change is marked *post hoc* in
> `acceptance.yaml`.

The design develops proposals P-1 to P-6 from an adversarial methodology review (see `docs/DECISIONS.md`) and
changes several of their numbers: 5 confirmatory tests, not 15; 350 base questions; 120 leakage probes. The
power figures come from exact binomial calculations and simulation. **Accuracies, token counts and runtimes are
design assumptions**, to be replaced by measurements on the dev split where marked.

## 1. What is compared

| Arm | Grounding |
|---|---|
| `vector` | Dense (bge-small) + BM25 hybrid retrieval with a cross-encoder reranker. It indexes **document chunks and one templated fact sheet per project**, rendered deterministically from the same normalised tables the KG is built from. The chunks are D-015's: 1,512 World Bank project documents (1,560 selections, for 484 of the 515 World Bank projects in scope) cut into 214,752 chunks and kept locally, plus the open text slice (project abstracts and IATI descriptions of 1,983 records), which is also in the graph. |
| `kg_sparql` | LLM-written SPARQL over the ontology. The prompt contains the schema and few-shot examples. Each query is validated for syntax, allowed terms, domain/range, `LIMIT` and empty-result admissibility, with one retry that is shown the error. The answer is then verbalised. |
| `hybrid_ppr` | Transparent hybrid: personalised PageRank over the KG, seeded by linked entities, plus retrieved chunks. |
| `closed_book` | No retrieval. Used to measure grounding gain and to flag answers a model may have memorised. |

**One instruction for every question.** Every arm gets the same instruction with every question: answer from
your sources, and abstain when they do not state the answer. No question names the lab, its data or its
corpus, since a phrase that only (f) questions carried would tell an arm the category (D-027, A2.6).

**Arm settings and tuning (D-033).** Every setting the arms leave open here (the reranker, the fusion rule,
top-k, the context token cap, the PPR damping and seeding, the entity linker, `num_ctx` and `num_predict`) is
chosen on dev and named, with the file and prompt-template hashes, at a `dev-freeze` commit; `acceptance.yaml`
carries them (a completion of this design, not a change), and nothing changes after the `dev-freeze` commit
unless marked post hoc. The commit holds `eval/dev-freeze.json`: each arm's final dev run (`closed_book` 06,
`kg_sparql` 07, `vector` 07, `hybrid_ppr` 07), its commit and server version, and the values a test run must
share with it (the arm's configuration hash, the prompt templates', the answer schema's, the screen, the corpus
manifest, the model and the options), with the settings hash a test run at one repeat will record; the test's
repeat count (1) and each call's parameters at it (thinking off among them); and the SHA-256 of every source
file on the arms' path (the harness and arms, retrieval, the modules they call for each question: the overlap
rule and its chunker, the result cells' format, the store, the graph's names, the paths and the embedding
model's pin; the question builder, the prompts, every question template and the model pins), since a change in code that no arm's
configuration names would leave every configuration hash as it was. The corpus and the graph enter through the
corpus manifest's hash, a hash of their content. A retrieval setting added in tuning is hashed only when it is
not 0, so the as-built configuration keeps the hash its committed runs record (`RetrievalConfig.sha256`; the
frozen `vector` configuration holds two such settings at 0). `kglab eval freeze --write` writes the record
only if every final run finished from a clean tree, on the whole dev file, and the code still gives its
values, and the final runs share one questions file, repeat count, model, options and server version;
`kglab eval freeze` names every recorded value the code no longer gives (a source file changed or gone, an
arm's value, the model's pin, the run command's default options, the call parameters, an arm or final run
missing or different). A file added after the freeze is not named; the check makes a change visible and does
not forbid one. `closed_book` 06 and `kg_sparql` 07 ran at `9489ad4` and the passage arms' 07 runs at `a7918d9`:
between those commits and the freeze, the code on those arms' path changed only in comments and docstrings
(besides a guard in the retrieval grid, which no arm runs, and the server version recorded beside the
unchanged digests), so their runs stand together. On dev, every run of every arm is committed
and the number of configurations tried per arm is reported; all arms share one context budget; the vector arm
is tuned with the same effort as the others, since C1 to C4 each predict that an arm beats vector. Determinism means
replay from the committed cache, not regeneration.

**The arms' settings (as built 2026-12-23, with the values tuning changed; fixed at `dev-freeze`).**
- `kg_sparql`: a schema text generated from the ontology and vocabularies (about 2,400 tokens); 4 few-shot
  examples, ranked by a hash of the question and example ids, at most one per family, never from the asked
  question's family nor its (f) twin's, drawn from the dev questions' gold queries and the 17 competency-question
  fixtures; a `LIMIT` of at most 1,000 on any SELECT without aggregation; `FROM` refused; a 10 s execution limit;
  at most 50 result rows, with labels, shown to the verbaliser. *Completions of this section's wording:*
  "allowed terms" are checked against every IRI in the graph as built, since instances and the large code lists
  live only there; and the empty-result check is stricter than allowed terms plus domain and range, which every
  query already passes: each string literal in a required pattern must exist as a value of its property, and each
  IRI constant's type must fit the property's domain or range.
- `vector`: BM25 (k1 1.2, b 0.1, a fixed tokeniser) and bge-small (the revision `kglab.enrich` pins) over
  218,461 units (214,752 local chunks, 2,305 open-text chunks, 1,404 fact sheets), the top 100 of each fused by
  reciprocal rank (k = 60), the top 50 reranked by a pinned cross-encoder (ms-marco-MiniLM-L-6-v2), BM25's best
  fact sheet kept first and the rerank filling the rest to 10, before the shared context budget cuts them. Tuned
  on dev (the table below): as built (b 0.75, no unit kept first), fusion and the rerank left the named
  project's fact sheet out of the 10 kept for 9 of the 21 dev questions that name a project, since the dense
  model and the cross-encoder read identifiers poorly and BM25's length penalty ranked a long fact sheet below
  a short chunk naming the same identifier. **The retrieval grid** (`kglab retrieval grid`) then measured
  settings on the dev questions without a model. Its measures and rule were fixed in code before it first ran
  (a scratch prototype had first scored part of it, BM25's `b` and `factsheet_first`, on the gold-shown
  measure over all 50 questions: 40 against 35 as built, best at `b` 0.3 with `factsheet_first`; its record was
  not kept): the share of the (a)–(d) questions, counts left out, whose
  gold value or label appears in the text the arm would show, then the share whose anchor's fact sheet it
  shows; ties go to the first in the grid's order, which starts as built. The first grid
  ([`dev-grid-retrieval-01`](../data/runs/dev-grid-retrieval-01/grid.json), template 3) measured 32 settings:
  `lexical_first` (BM25's best units kept first: 0, 1), `factsheet_first` (BM25's best fact sheet kept first:
  0, 1), BM25's `b` (0.75, 0.5, 0.3, 0.1) and `rerank_n` (10, 20). As built: gold shown on 34 of 42, the anchor
  on 9 of 22; chosen (`b` 0.1, `factsheet_first` 1, `lexical_first` 0, `rerank_n` 10): 40 of 42 and 18 of 22.
  The second ([`dev-grid-retrieval-02`](../data/runs/dev-grid-retrieval-02/grid.json), template 4, round 5)
  added `factsheet_all` (that fact sheet the best of all fact sheets, not of BM25's top 100: 0, 1; 48 settings,
  the first grid's 32 among them with the same hashes) and chose the same setting, `factsheet_all` 0: 42 of 42
  and 22 of 22 (as built 34 and 11). At the chosen setting `rerank_n` 20
  tied with 10 on both measures and the tie rule took 10; under it all 10 units fit the budget on 50 of the 66
  dev questions, and `vector` fills a median 87% of the budget (`hybrid_ppr`, whose facts take the rest, fills
  it on every question). Both measures are coarse: "gold shown" counts a gold string of 3 characters or more
  anywhere in the shown text, so 8 settings of the second grid tie at 42 of 42 and 22 of 22, and order chose
  among them. On the 4 region questions the chosen setting reaches the named document's project's fact sheet
  at BM25 ranks 27, 96, 50 and 21 of the 100 it keeps; `factsheet_all` 1, which has no such cut-off, is
  strictly better at every other `b` (gold shown 40, 41 and 41 against 36, 37 and 38) and ties only at `b`
  0.1, where the tie rule took 0. The rule was fixed before the grid ran and is kept. Left as built, with the reason: `k1`, `bm25_top_k` and `dense_top_k`
  (deep enough: the fused top 50 is what the reranker reads), `rrf_k` (the standard constant), `fused_top_k`
  (the reranker's cost), the models, the query prefix, the unit headers and the shared budget (shared by every
  arm). A long fact sheet is not split: BM25 reads it whole and it is kept first, so the dense model's and
  the cross-encoder's 512 tokens only decide what fills the rest; the long lists (themes) come last in the
  template.
- `hybrid_ppr`: entity linking without a model (identifiers, ISO codes and the local parts of instance IRIs
  matched case-sensitively; labels and titles of at least 4 characters as whole words; longest match first; a
  name held by more than 10 nodes links none); personalised PageRank over the instance graph (damping 0.85,
  power iteration to an L1 change below 1e-10 or 200 iterations, 102 to 137 being needed on dev (100 as
  built, at which no dev question converged); schema, provenance and code-list edges left
  out, since on the store as built they make hubs of everything: a currency links 1,641 records); the facts of
  the 50 best-ranked nodes and the `vector` arm's retrieved units, under the shared budget, the facts taking up
  to half and either side passing on what it leaves. On the store as built: 28,172 nodes and 53,060 edges; the
  adjacency is built once a run in about 8 s, and PageRank takes 0.3 s a question (median).
- **One context budget** for the three grounded arms: 12,000 characters of source text in a prompt (about
  3,000 tokens; `kglab.eval.context`), counted in characters so that it needs no model's tokeniser. Whole
  items are kept in rank order: result rows for `kg_sparql`, units for `vector`, facts and units for
  `hybrid_ppr`. Only a first item that is longer than the whole budget is cut.

**Tuning on dev (D-033 step 5).** Every configuration tried is listed here, with its committed run, before
`dev-freeze`; "correct" is the section 3 score on the 50 dev questions of (a) to (d), and "valid" the share of
those whose final query passed every check (the floor's measure, section 5). End-to-end configurations tried:
`kg_sparql` 8, `closed_book` 6, `vector` 8, `hybrid_ppr` 8 (round 6's three dropped by their rules); and 48 retrieval settings measured without a model, 32 of them twice (two grids). Besides the changes made to every arm at once (the shared
instruction, the answer schema and its caps), each arm's own were: `kg_sparql` the schema text, the validator,
the few-shot pool and the verbaliser; `vector` the retrieval settings (two grids), three fact sheet templates
after the first and one prompt sentence; `hybrid_ppr` PageRank's convergence and the same prompt sentence, its
passages taking `vector`'s retrieval and fact sheets; `closed_book` its round 2 line on its only source.

| Arm, configuration | Run (`data/runs/`) | What changed | Valid (a)–(d) | Correct (a)–(d) | (f) abstained |
|---|---|---|---|---|---|
| `closed_book` 01 | `dev-bench-closed-book-qwen3-8b` (20 questions, twice) | as built | | 0 of 32 | 2 of 2 |
| `kg_sparql` 01 | `dev-tune-kg-sparql-qwen3-8b-01` | as built | 42 of 50 | 12 of 50 | 2 of 6 |
| `kg_sparql` 02 | `dev-tune-kg-sparql-qwen3-8b-02` | answers as values; property comments in the schema text; two lines on reading the schema (a property's direction, the ADB source project); the shared budget on the result table | 42 of 50 | 14 of 50 | 3 of 6 |
| `closed_book` 02 | `dev-tune-closed-book-qwen3-8b-02` | answers as values; "your only source is what you already know", cite nothing | | 0 of 50 | 6 of 6 |
| `kg_sparql` 03 | `dev-tune-kg-sparql-qwen3-8b-03` | validator 2: the empty-result check reads a node's most specific types and the IRIs a `VALUES` block binds | 35 of 50 | 19 of 50 | 3 of 6 |
| `kg_sparql` 04 | `dev-tune-kg-sparql-qwen3-8b-04` | a name in the answer when the question asks for one; an aggregate in the SELECT clause is written with `AS` | 35 of 50 | 20 of 50 | 4 of 6 |
| `closed_book` 03 | `dev-tune-closed-book-qwen3-8b-03` | configuration 04's instruction (a name when the question asks for one), shared by every arm; made after the review's fixes | | 0 of 50 | 6 of 6 |
| `vector` 01 | `dev-tune-vector-qwen3-8b-01` | as built, with configuration 04's instruction | | 12 of 50 | 0 of 6 |
| `hybrid_ppr` 01 | `dev-tune-hybrid-ppr-qwen3-8b-01` | as built, with configuration 04's instruction | | not scored: stopped after 24 of 66 questions | |
| `vector` 02 | `dev-tune-vector-qwen3-8b-02` | the capped answer schema (all four arms, from `b5e97a9`) | | 15 of 50 | 0 of 6 |
| `hybrid_ppr` 02 | `dev-tune-hybrid-ppr-qwen3-8b-02` | the capped answer schema | | 28 of 50 | 0 of 6 |
| `closed_book` 04 | `dev-tune-closed-book-qwen3-8b-04` | the capped answer schema | | 0 of 50 | 6 of 6 |
| `kg_sparql` 05 | `dev-tune-kg-sparql-qwen3-8b-05` | the capped answer schema; the instruction's quotes line; validator 3 and the few-shot pool without the test fixtures (the first review's fixes) | 37 of 50 | 19 of 50 | 4 of 6 |
| `vector` 03 | `dev-tune-vector-qwen3-8b-03` | the instruction: use only what the sources state about the thing the question names, a value given for another one is not the answer; quotes capped at 125 characters (all four arms, from `bac6660`) | | 14 of 50 | 0 of 6 |
| `hybrid_ppr` 03 | `dev-tune-hybrid-ppr-qwen3-8b-03` | the same instruction and quote cap | | 30 of 50 | 0 of 6 |
| `closed_book` 05 | `dev-tune-closed-book-qwen3-8b-05` | the same instruction and quote cap | | 0 of 50 | 6 of 6 |
| `kg_sparql` 06 | `dev-tune-kg-sparql-qwen3-8b-06` | the same instruction and quote cap | 39 of 50 | 19 of 50 | 4 of 6 |
| `vector` 04 | `dev-tune-vector-qwen3-8b-04` | the best BM25 unit always kept first (from `695484d`) | | 18 of 50 | 0 of 6 |
| `hybrid_ppr` 04 | `dev-tune-hybrid-ppr-qwen3-8b-04` | the best BM25 unit always kept first; PageRank up to 200 iterations | | 31 of 50 | 0 of 6 |
| `vector` 05 | `dev-tune-vector-qwen3-8b-05` | fact sheet template 2 (from `58762c2`) | | 22 of 50 | 0 of 6 |
| `hybrid_ppr` 05 | `dev-tune-hybrid-ppr-qwen3-8b-05` | fact sheet template 2 | | 35 of 50 | 0 of 6 |
| `closed_book` 06 | `dev-tune-closed-book-qwen3-8b-06` (three repeats) | the step 5 review's fixes: quotes of at most 20 words, cited ids alone (configuration of `9489ad4`) | | 0, 0, 0 of 50 | 6, 6, 6 of 6 |
| `kg_sparql` 07 | `dev-tune-kg-sparql-qwen3-8b-07` (three repeats) | the same instruction; the verbaliser cites ids alone | 38, 38, 38 of 50 | 18, 17, 17 of 50 | 4, 4, 4 of 6 |
| `vector` 06 | `dev-tune-vector-qwen3-8b-06` (three repeats) | fact sheet template 3; the first retrieval grid's settings; only local-use units screened | | 21, 20, 20 of 50 | 0, 0, 0 of 6 |
| `hybrid_ppr` 06 | `dev-tune-hybrid-ppr-qwen3-8b-06` (three repeats) | the same template, settings and screen; cited ids alone | | 34, 34, 34 of 50 | 0, 0, 0 of 6 |
| `vector` 07 | `dev-tune-vector-qwen3-8b-07` (three repeats) | fact sheet template 4; the second retrieval grid (the same settings); one prompt sentence on the fact sheet's "name (id)" form (from `a7918d9`) | | 30, 29, 29 of 50 | 0, 0, 0 of 6 |
| `hybrid_ppr` 07 | `dev-tune-hybrid-ppr-qwen3-8b-07` (three repeats) | the same template and settings; the same sentence in its own prompt | | 35, 35, 35 of 50 | 0, 0, 0 of 6 |
| `vector` 08 | `dev-tune-vector-qwen3-8b-08` (three repeats) | round 6 (D-034): one prompt sentence stating the screen's 12-word rule (from `f300154`); dropped by its rule, 07 is final | | 27, 27, 27 of 50 | 0, 0, 0 of 6 |
| `hybrid_ppr` 08 | `dev-tune-hybrid-ppr-qwen3-8b-08` (three repeats) | the same sentence in its own prompt; dropped by its rule, 07 is final | | 35, 35, 35 of 50 | 0, 0, 0 of 6 |
| `kg_sparql` 08 | `dev-tune-kg-sparql-qwen3-8b-08` (three repeats) | round 6 (D-034): the retry message names the nearest schema terms and the failing pattern's domain and range; two general lines in the query-writing prompt (from `20b2283`); dropped by its rule, 07 is final | 38, 38, 38 of 50 | 19, 17, 17 of 50 | 4, 4, 4 of 6 |

Validator 2 lowered "valid" because it is stricter, not because the queries got worse: seven queries that ran in
reverse, or on the wrong node, had passed as "valid and empty", an abstention, and now fail the check, which
also lets the one retry repair five others. With configuration 04's instruction, `closed_book` gave a value on 7 of the 14
(d) questions, all wrong, where configuration 02 had abstained on 64 of the 66. The first `vector` run wrote 17 of
its 66 answers past a cap: 16 over the quote caps the instruction states (25 words a quote, 50 in all) and one
that copied 12 words of a source into its answer; each was withheld and scores 0. Four more replies ran past
`num_predict` and did not parse. The first `hybrid_ppr` run stopped on its 25th question when the server cut
off a reply that kept repeating itself (Ollama's token repeat limit), which the runner then treated as a
server failure; it is committed as it stopped and not scored. The next configuration therefore caps the reply
in the answer schema, which the server enforces as it writes (two quotes of at most 150 characters, at most 20
answer strings of at most 200 characters, at most 10 citations of at most 100), and the runner records a reply
stopped for repeating as a malformed call; the schema is in every call's key, so every arm runs again. The changes come from reading the dev runs' failures, never from
the test split; the instruction's changes are shared by every arm. Under the caps no reply ran past `num_predict` or
stopped for repeating, in any arm. Seven quotes of 26 to 29 words still fit in 150 characters and were withheld
(two in `vector`, four in `hybrid_ppr`, one of them on (f)), and four (e) answers copied 12 words of a source
(one in `vector`, three in `hybrid_ppr`); (e) is not scored on dev. `kg_sparql` 05 carries more than the caps
(corrected after the second review; it had been read as run-to-run variation): validator 3, the few-shot pool
without the test fixtures, and the instruction's quotes line, which is also the system message of its
query-writing call, so 25 of its 66 generated queries changed (19 against 20 correct, 37 against 35 valid). `vector` and `hybrid_ppr` answered every (f) question.

In those runs `vector` and `hybrid_ppr` took the (f) values from other projects' sources, so the next configuration tells every arm to use only what its sources state about the thing the question names, and caps a quote at 125 characters, under which 25 words fit only when they average under four letters. No quote was withheld under it, in any arm; five (e) answers copied 12 words of a source (two in `vector`, three in `hybrid_ppr`). `vector` abstained on 7 of the 50 (a)–(d) questions where it had on 3, and `hybrid_ppr` gained two, but neither abstained on any (f) question. Read from the committed retrieval records: on the three disbursement questions BM25 ranked the named project's fact sheet first, and fusion and the rerank left it out, so the model read only other projects' documents; on the three DAC questions the model read the named project's fact sheet and gave the DAC match of its World Bank sector as the project's purpose code. `closed_book` gave a document's id as its project on two (a) questions, both wrong. `kg_sparql` 06 changed only by the shared
instruction, which again rewrote its queries: 31 of 66 differ (valid 37 to 39, correct 19 both times), so a shared
edit to the answer instruction moves `kg_sparql`'s validity by about 2 of 50. The next configuration keeps BM25's best unit first in `vector` and in `hybrid_ppr`'s passages, and lets PageRank converge. BM25's best unit then led the reranked list on every question, as the setting makes it (a consistency check: it was a fact sheet on 37 of 66); of the 9 named-project questions whose fact sheet fusion and the rerank had left out, the 5 where BM25 ranked it first were fixed and the other 4 (BM25 ranks 7, 10, 20 and 91, a document chunk first) were not. `vector` gained four (two on (a), two on (d)) and `hybrid_ppr` one, which cannot be assigned to either of its two changes (the retrieval, and PageRank, which then converged on 66 of 66 questions in 102 to 137 iterations, against 0 of 66 at the cap of 100); neither abstained on any (f) question, the disbursement values again coming from other projects' documents. Under fact sheet template 2 `vector` gained four (one on (b), three on (c)) and `hybrid_ppr` four (three on (c), one on (d)); `vector` still answered none of the 4 study-region questions, `hybrid_ppr` one; both kept the 2 answerable twins of the DAC (f) template, and neither abstained on any (f) question. The line on left-out fields was aimed at (f) alone and moved nothing there, so the next template drops it. One `vector` answer on (d) was withheld for repeating 12 words of a DAC label shown in a fact sheet: open data, which the screen was meant to leave alone (it checked every shown unit, not the local-use ones only); the next configuration screens local-use units alone.

Round 4 ran every arm three times (`--repeat 3`), meant as the final configuration. The three repeats
send identical requests (the same seed, temperature 0), so they measure only the server's residual
nondeterminism: the answers differ on 1 to 6 of the 66 questions and the score by at most 1 of 50. That is a
replay check, not a yardstick for comparing configurations: an edit to one line of the shared instruction,
aimed at other arms, moved `kg_sparql` by 1 to 3 correct and about 2 valid of 50, so a difference of 3 or
less between configurations is not read as an effect of the change. Against it: the retrieval grid's settings gave `vector` the named
document's project on 3 of 3 (a) questions where it had 1, and the dates on 3 of 3 where it had 2; template 3
cost it the 5 ADB country questions (5 of 5 under template 2, 0 of 15 here), because it gave the study region
written after the country as a second answer, and the region questions it was meant for stayed at none (`vector`)
and 1 of 4 (`hybrid_ppr`). `vector` also gave a purpose code's category beside the code on all 5 ADB sector
questions, under every template, and on project status wrote a thing as name and id together ("Implementation
(status-2)"), which matches neither; `hybrid_ppr`, given the same instruction, answered 15 of 15, 15 of 15 and
6 of 6 there. On the region questions the named document's project's fact sheet was in none of BM25's top 100
(rank 473 for one, measured once by hand; the run files keep the top 100 only): long chunks sharing the question's rarer words ("belongs", "located") outranked the one
unit holding the document id. No citation was cut at 100 characters (6 had been in `hybrid_ppr` 05). The
quote line's 20 words cut no fewer quotes: 30% of `vector`'s (72 of 241) and 31% of `hybrid_ppr`'s (72 of 230)
reached the 125-character cap, as 25 to 31% had before; a cut quote is still a verbatim prefix and quotes are
not scored, and the line is kept, since it is the shared instruction and `kg_sparql`'s query-writing system
message, whose round 4 runs it would void. `closed_book` and `kg_sparql` read no fact sheet and none of the
next changes, so their round 4 runs are their final configurations. The scoped instruction of round 1 (use
only what the sources state about the thing named) is kept on principle, with no measured effect on (f) in
any round. One `kg_sparql` 07 query-writing call stopped at `num_predict` (a (d) question, the first repeat).

Round 5, the last for the two passage arms (as then decided; round 6, below, is a declared exception), decided before any run of it (an independent adviser's reading,
logged in the step 5 review): fact sheet template 4, which puts the study regions on their own line again and
the DAC categories on a line of their own; `factsheet_all`, a setting that takes the best fact sheet of all by
BM25, not of BM25's top 100, added to the grid as an axis; and one sentence in the `vector` and `hybrid_ppr`
prompts (not the shared instruction): a fact sheet writes a thing as its name followed by its id in round
brackets, answer with its id or its name, not both. Not done, as tuning to dev's families: removing "(id)" from
answers after the model (a scorer change by another name), examples per family, lines worded as the question
templates, and "none recorded" lines.

In round 5 `vector` answered 30, 29 and 29 of the 50 (21, 20 and 20 in round 4) and `hybrid_ppr` 35 on each
repeat (34). Template 4 and the second grid answered the region questions (`vector` 3 of 4 on each repeat,
from none; `hybrid_ppr` 4 of 4, from 1), and gave `vector` back 2 of the 5 ADB country questions and 3 of the 5
ADB sector questions (none of either in round 4; the other two sector answers gave a second code or another
one). The prompt sentence on the "name (id)" form, kept with no measured effect (it cannot be told apart from
template 4, run with it), did not hold in `vector`: it again answered project status as
"Implementation (status-2)" (0 of 2), and wrote name and id together on the other 3 country questions;
`hybrid_ppr` did so once, on a largest-sector question it had answered by id in round 4. Template 4 cost each
arm one DAC category question: the OECD's category labels begin with an outline number ("II.1. Transport and
storage"), and the model gave that number as the answer. These are reported, not fixed: round 5 was the last (as then decided; round 6, below, is a
declared exception), as decided before it ran, and a change aimed at them would be tuning to dev's families. The repeats again
differ by at most one question. 23% of `vector`'s quotes (49 of 214) and 22% of `hybrid_ppr`'s (51 of 228)
reached the 125-character cap; one `hybrid_ppr` citation, a passage id written with its label on one (d)
question in each repeat, reached the 100-character cap (neither is scored). Answers withheld by the screen: 6
of `vector`'s 30 (e) items (2 of the 10 (e) questions, on every repeat) and 11 of `hybrid_ppr`'s 30 (4
questions), all for repeating 12 words of a local-use source, and none on (a)–(d) or (f).

Round 6 (D-034) is a declared exception to "round 5 was the last", made after an independent review had seen
round 5's numbers and against the round 5 adviser's advice. Its changes and keep rules were committed, with
D-034 and the council's papers, before any run of it (`f300154`): one sentence in the `vector` and `hybrid_ppr` prompts
stating the screen's 12-word rule, which no prompt had stated ("Never copy 12 or more words in a row from a
passage into an "answer" string: write a long answer as short phrases; "quotes" stay verbatim."); and one
round for `kg_sparql` from a fixed list, its own changes having ended at configuration 04. The sentence is
kept in both arms only if both pass all of: (e) items withheld at most 3 of 30 (`vector`, 6 in 07) and 5 of 30
(`hybrid_ppr`, 11); a median of at least 27 (`vector`) and 33 (`hybrid_ppr`) correct of 50; (e) abstentions at
most 3 of 30, nothing withheld on (a)–(d) or (f), no malformed reply and no prompt over `num_ctx`. Otherwise
the files return to 07's bytes and the 07 runs are the final configurations; a gain on (a)–(d) is no reason to
keep it. The `kg_sparql` round may change only the retry message (the nearest schema terms of an unknown
term's kind, the failing pattern with the property's domain and range; no literal or instance from the graph),
at most three general lines of the query-writing prompt, each tied to a failed check, and the schema text by a
rule applied to every term of a kind; an independent reader maps every changed line to that list before it
runs. It is kept only if, on every repeat, at least 20 of 50 are correct, at least 36 valid and 4 of 6 (f)
abstained, with no malformed reply and no prompt over `num_ctx`; otherwise configuration 07 is final. There is
no second wording and no second round. The test runs once (one repeat): the repeats here are replays.
The Ollama server's version is not frozen; the model's digest is. All four test runs must record one server
version. If it differs from the final dev runs' (0.40.25), each frozen configuration first runs once on dev,
reported beside the frozen numbers, with no setting changed on the result; if the server updates between test
runs, the earlier arms run again, and the set run on one version is the confirmatory one, both committed.

The sentence was dropped by its rule, and `vector` 07 and `hybrid_ppr` 07 are those arms' final
configurations; both prompt files are back at 07's bytes. `vector` 08 withheld 6 of its 30 (e) items, the
same 2 questions as in 07 on every repeat, and `hybrid_ppr` 08 withheld 8 (4 questions, two of them on every
repeat and two on one; 11 in 07): both above their limits of 3 and 5. Every withheld item broke the 12-word
rule (an answer string sharing 12 words in a row with a local-use source shown), none the name rules or the
word cap, and none was on (a)–(d) or (f). The withheld replies held more strings that copied: 21 strings shared
12 words with a source across `vector`'s 6 withheld items (6 in 07), 14 across `hybrid_ppr`'s 8 (17 across
11); a withheld answer is not kept, so whether its strings got shorter cannot be read. The other conditions held: `vector` answered 27 of 50 on each repeat (30, 29
and 29 in 07) and `hybrid_ppr` 35 (35), with no (e) abstention, no malformed reply and no prompt over
`num_ctx`. Over the (e) items not withheld, an answer string held 1 to 10 words in `vector` and 1 to 12 in
`hybrid_ppr`, in 07 and in 08 (median 3 in both `vector` runs; 5.5 in `hybrid_ppr` 08, 5 in 07), and the words of an item's strings summed had a
median of 5 in `vector` (4.5 in 07) and 7 in `hybrid_ppr` (7).
(e) correctness is not measured on dev, so these runs cannot say whether the sentence would have changed it;
it moved `hybrid_ppr`, C4's and C5's predicted winner, more (3 fewer withheld, `vector` none). On test the
withheld items are reported per arm, category and rule (section 3), and the confirmatory lines that include
(e) are also printed without them (section 4).

`kg_sparql`'s round was dropped by its rule too, and configuration 07 is final: 08 answered 19, 17 and 17 of
50, below 20 on every repeat, with 38 valid and 4 of 6 (f) abstained on each (the same as 07), no malformed
reply and no prompt over `num_ctx`. Its code and query-writing prompt are back at 07's bytes. The new lines
moved which check a first query failed (over the three repeats, against 07: `terms` 21 against 32, `limit` 18
against 12, `admissibility` 43 against 40, `syntax` 6 against 3, `domain-range` 3 against 0), not how many
queries ended valid; the hinted retry repaired 29 of 88 retried queries, as 07's plain one had 29 of 85. One
more question was right on the first repeat only, within the 3 of 50 that a replayed change cannot be told from;
19, 17 and 17 is the widest spread of the committed three-repeat runs (2 of 50; the others differ by 1 at most).

The fact sheet in the vector arm is a deliberate fairness choice. Without it, single-fact, multi-hop, aggregation
and taxonomy questions would be structurally unanswerable for the vector arm, and the arms would no longer see
the same facts. Template `factsheet-4` changes three things from the as-built template, each taken from dev failures. It adds a
line of study regions, one per country of the project ("Study regions: Eastern Africa (region-eastern-africa)"):
a two-hop fact (project, country, `kgl:inRegion`) joined in advance so that text retrieval can reach it, as
`kg_sparql` reaches it by a query and `hybrid_ppr` by a walk. This strengthens the baseline; it is not a reading
of one fact. The line is named after the graph's term, as in template 2, and that name shares two words with
the dev region template ("In which of the study regions …"); under template 4 the region questions' fact sheets
reached BM25's top 100, which under template 3, with the region written after each country, they had not,
though only just (ranks 21 to 96, above). The category line's name shares words ("DAC", "categories",
"purpose codes") with the dev templates of DAC categories and ADB purpose codes in the same way. Half of the
test items are paraphrases (264 of 528), which keep a question's names and ids and reword the rest (on test,
3 of them add no word the question lacks, D-035), and dev holds none, so the passage arms' dev scores are
optimistic for test.
Template 3's placement cost `vector` the ADB country questions (it gave the region as a second answer) and is
gone. It puts a purpose code's DAC category on a line of its own ("DAC categories of these purpose codes: …"),
where every earlier template wrote it inside the code's brackets and `vector` answered both. And it words a
sector's or theme's crosswalk match as the concept's ("the sector's DAC close match …"), since the graph keeps it
apart from the project's own purpose codes and `factsheet-1`'s wording ("DAC close match …" after the sector) was
read as the project's code on all three dev DAC questions of (f). Template 2 also had a line, the same in every
sheet, saying that a field with no recorded value is left out; it was aimed at (f) alone, moved nothing there,
and template 3 dropped it. No field is ever named as absent: lines such as "DAC purpose codes: none recorded"
would write the (f) templates into 1,404 sheets on the strength of 6 dev items, and the graph holds no absence
triples either (an independent adviser's reading, logged in the step 5 review). An empty query result remains a
structural advantage of `kg_sparql` on (f), and is reported as such. Under template 4, 379 of the 1,404 sheets
(27%) are longer than the 512 tokens the dense model and the cross-encoder read; for 345 of them the cut falls in
the World Bank theme list, which comes last for that reason.

**Models:**
- **Primary (confirmatory):** `qwen3:8b`, with `think=false`, temperature 0 and a fixed seed. The quantisation
  tag and Ollama digest are pinned in [`eval/models.json`](../eval/models.json) (`Q4_K_M`, digest `500a1f06…`,
  recorded read-only from the local server under Ollama 0.40.22; every final dev run ran on 0.40.25, which
  `eval/models.json` now records, D-034). The same model is used in every arm.
- **Continuity:** `qwen2.5:3b`.
- **API small tier:** all items.
- **API mid tier:** canonical test items only.

API models are chosen in Phase 4 by a fixed rule. Each tier takes the cheapest model by blended list price on the
provider's own pricing page, among models that:
- have a dated, pinned snapshot;
- support temperature 0;
- have a context of at least 16k tokens;
- have terms verified as no training on inputs and limited retention;
- are not from the Anthropic (Claude) family, which wrote the design, the labels and the question templates
  (D-022).

## 2. Questions and splits

| Category | Test (base) | Dev (base) |
|---|---|---|
| (a) single fact | 40 | 10 |
| (b) multi-hop | 60 | 14 |
| (c) aggregation | 40 | 12 |
| (d) taxonomy and code lists | 60 | 14 |
| (e) document-grounded narrative | 40 | 10 |
| (f) unanswerable | 40 | 10 |
| **Total** | **280** | **70** |

**Counted under S0 (D-031, D-033).** The census counts, not this planned table, are what `prereg-v1` registers
([table.json](../data/feasibility/v1/table.json)): test 40, 60, 40, 60, 40 and 24 for (a) to (f), **264 base
questions and 528 items** with paraphrases; dev 66, of which 50 are (a)–(d). C4 and C5 keep 240.

- **Paraphrases.** Each test question has one paraphrase. Paraphrases are written by a model that is not
  evaluated (a Claude-family model, the maintainer's family, in a fresh non-maintainer session with a committed
  prompt and the model alias the session reports, as no dated snapshot is exposed to it, D-033), verified by a
  different Claude model and
  deterministic checks (every slot surface kept, no gold string added, an (f) presupposition kept, no name of
  the lab or its corpus), and the owner checks 40 of them.
- **A paraphrase that fails (D-035).** No base question is dropped or replaced, 528 does not shrink and the
  maintainer writes no paraphrase. Each item gets at most three drafts under the committed prompts: a draft, a
  redraft with the reason codes, and a last draft under the minimal prompt. A draft that fails a deterministic
  check is never used. The first draft that passes those checks and the verifier is used; if none does, the last
  that passes those checks is used, flagged `unverified` with the verifier's reason code. Flags are counted over
  the final 264 in the manifest and beside every paraphrase result. If an item has no draft that passes the
  deterministic checks, or more than 10 of 264 are flagged, step 8 stops for a council. The council may change
  a prompt or checker only after a new dev rehearsal; the whole test layer is then redrafted, no item alone.
- **Splitting by template family.** A family is one gold-query shape or question frame, and it goes wholly to dev
  or wholly to test. Each category has at least 8 test families ((f) is short by construction, below), with at
  most 8 instances per family.
- **Disjoint anchors.** No project, organisation, document or concept anchors questions in both splits. Dev is
  three whole study countries, one per region, drawn by a fixed hash rule; test is the other ten (D-022). The
  draw gave Rwanda, Pakistan and Kazakhstan (D-023). A
  family's signature, its split and every draw are computed by `kglab feasibility`, never chosen by hand.
- **Who wrote the templates.** A Claude-family model (the maintainer) wrote the template pool and saw all of
  it, test families included; families are assigned to dev or test by the seed after the pool is frozen
  (D-022).
- **Few-shot examples** come from dev families and competency-question fixtures only.
- **Sealed test file.** Its hash is committed at the tag, and the test split is run **once**.
- **Gold answers:**
  - (a)–(d): deterministic SPARQL over **owner-verified AI proposals** (D-016, D-020: `gold-links`), on a gold
    dataset that excludes `graph:er`, `graph:enrich` and `graph:inferred`; never over the pipeline's own
    output.
  - (e): spans drafted by a model that is not evaluated (a Claude-family model, the maintainer's family, in a
    fresh non-maintainer session with a committed prompt and the model alias the session reports, D-033; verified by a different Claude model and deterministic checks: offsets inside the detected section,
    the overlap check, no value the graph holds). The owner reviews 20, stratified, and asks of each
    whether the question or a gold fact restates a value the graph holds; the result is reported (D-027, A1.7).
  - **(e) gold that fails verification (D-035).** The gold prompts are committed before any chunk is sent. Each
    anchor gets at most three drafts, the second and third with the reason codes. "Section not found" and
    "slice-answerable" are replacements (D-027, A1.6), never failures. Drafts are chosen and flagged as for
    paraphrases. If an anchor has no draft that passes the deterministic checks, or more than one in ten of the
    final (e) questions (4 of 40) are flagged, step 8 stops for a council.
  - (f): absent by rule and by committed patterns (D-027, A2.1 to A2.4). The gold query finds nothing in the gold
    dataset; the anchor has no local document; and the template's committed patterns match nothing in the
    anchor's open text or in any chunk, of a local document or of another record's open text, that names it.
    The owner reads 30 drawn (f) items in full and says whether the text states the asked value (section 9); a
    stated item leaves (f), and more than one in ten stated heads every (f) table "the document check failed
    its audit".
- **(e)'s scope (D-025).** (e) asks about 14 frame kinds of World Bank investment operations' PIDs, PADs,
  project papers, ICRs and ICR Reviews, and of development policy program documents: 25 pairs of document type
  and kind, by stratum, in `data/feasibility/v1/design.json`. Its claims are over "documents with a detectable
  section of the kind": the section must be found by the committed heading rule and its body confirmed by the
  gold-writer. No (e) question or gold fact may be a rating, a category or a value the graph holds for the
  project.
- **(d)** asks labels, parents, children, siblings and crosswalks of the taxonomies and code lists: "taxonomy and
  code lists", not definitions (D-027, A3). It is reported as d1 (within a scheme, on the DAC or the World Bank
  side, computed by the loader) and d2 (across taxonomies).
- **(f) is short by construction** (D-027, logged before any split). It holds 7 templates in 5 families, so at
  most 3 test families: below the floor of 8. Its planned counts stand, it is reported descriptively, and H-S2
  is not assessed. (f) has two kinds (D-027, B5): `false-premise`, whose frame presupposes a fact about the anchor
  that the gold dataset contradicts, and `absent-from-corpus`, whose frame presupposes nothing the record
  contradicts and for whose anchor no source in the lab's corpus states the field.
- **Answerable twins.** Each (f) template names the (a)–(d) template with the same gold query, slots and frame,
  whose anchors give an answer: its answerable twin (D-027, A2.7). Three (a) templates were written for this and
  no others: a record's actual start date (in family `a-project-date`), its disbursed amount and its DAC purpose
  code. They are ordinary (a) templates. No few-shot example uses a frame that a test (f) template also uses.

## 3. Scoring

- **(a)–(d): exact match** on a structured answer field. Strings are normalised, numbers have a relative
  tolerance of 0.5%, and sets must match exactly; set-F1 is reported as a secondary measure.
- **(e): judged correctness** against gold facts.
- **(f): correct abstention, on the structured answer field** (D-027, A2.6). An arm that gives no value there
  abstains, whatever its free text says. For `false-premise`, a correction ("it has not ended") with no value
  is a correct abstention, and the presupposed value (a planned end date) is a hallucination. The KG arm is
  correct on (f) whenever its query is valid and empty, so (f) measures an arm's discipline more than its
  knowledge; `prereg-v1` says so.
- **(f) beside its twins** (descriptive controls, D-027, A2.7). Per arm, the rate of correct abstention on (f)
  is printed beside the same arm's abstention rate on the twins' test items, each with a Wilson interval. The
  difference is printed with no interval and no test. Beside every (f) result: the number of items the owner
  audited, the number stated, and the share with its Wilson 95% interval.
- **(f) apart** (D-027, the (f) shortfall ruling). (f)'s hallucination rate is printed in a row of its own and
  never pooled with (a)–(e); its abstention rate is printed per family with each family's counts; and every (f)
  result carries the sentence "(f) is N questions in M families; descriptive only", N and M from the counted
  census. *(Written out 2026-12-17, before the pool-complete marker; the ruling gave it.)*
- **How abstentions and failures are scored:**
  - Abstaining on an answerable question scores 0.
  - Malformed output or a pipeline failure scores 0 everywhere, including on (f). Broken SPARQL earns no refusal
    credit.
  - An answer withheld when its record is written scores 0 everywhere, including on (f), as a failure
    (`kglab.eval.screen`, 2026-12-23). An answer and a citation are each at most 25 words; neither may share
    12 words in a row with the local-use text the call showed, apart from words the rest of the prompt (the
    question, instructions, open-data facts) also holds; and no answer, citation or quote may hold an e-mail
    address, a phone number, an honorific or role before a name, or a listed IATI contact (D-001 item 8). The
    rules are deterministic and fixed with the arms at `dev-freeze`; withheld items are counted per arm.
  - Beside every result that includes (e), withheld items are printed per arm and category, with the rule
    broken. On dev at the frozen configurations the screen withheld 6 of `vector`'s 30 (e) items and 11 of
    `hybrid_ppr`'s 30, none on (a)–(d) or (f), and none in `kg_sparql` or `closed_book`, which are shown no
    local-use text. No prompt states the rule: a sentence stating it was tried in round 6 and dropped. (e) has
    no dev gold, so no tuning saw its score. *(D-034.)*
  - A KG abstention counts only if the query was valid and the empty result passed the admissibility check.
- **Also reported:** the three-way table (correct / wrong / abstained), coverage and selective accuracy.
- **Traceability:**
  - (a)–(d): the answer value must appear in a cited result row or chunk.
  - (e): the judge confirms that the cited chunks support the answer.
- **Hallucination:** a wrong, non-abstained answer on (a)–(e), or any answer on (f). Reported per arm and
  category as a rate, beside correctness.
- **Latency and cost** are logged per stage (retrieval, generation, judging, indexing) and reported per arm and
  model; they are descriptive, never part of a confirmatory test.

## 4. Confirmatory family (primary model only)

| ID | Category | Prediction | Base questions |
|---|---|---|---|
| C1 | (c) aggregation | KG > vector | 40 |
| C2 | (b) multi-hop | hybrid > vector | 60 |
| C3 | (d) taxonomy and code lists | KG > vector | 60 |
| C4 | pooled (a)–(e) | hybrid > vector | 240 |
| C5 | pooled (a)–(e) | hybrid > KG | 240 |

- **The population under S0 (D-033).** Gold reads only questions tagged `none` or `registry-exact`, so the
  confirmatory population is "questions whose gold needs no entity resolution, enrichment or cross-source
  link", and every claim names it. This is the scenario's effect, not a design choice. It is a known bias
  against arms that read `graph:er`: they may answer with a resolved organisation where the gold holds the
  record's own name.
- **C3 under S0** has no d2 family (d1: 3 on the DAC side, 6 on the World Bank side), so it tests taxonomy and
  code lists within a scheme only, and the claim says so.
- **C3's condition** (D-027, B3). C3 is assessed only with 3 or more d1 test families on each side (DAC and World
  Bank), each counted by R6's rule (D-026); otherwise it is "not assessed" and Holm runs over the tests
  `prereg-v1` registers.
- **C4 and C5** are printed as registered and also over (a)–(d), as a descriptive line: every (e) family comes
  from World Bank documents, and (e) is the one category the graph cannot answer by design (D-027, A1.7).
- **Withheld items (D-034).** A withheld answer scores 0 in every test. C4, C5, PC1, PC2, H-S1 and H-S6 are
  also printed without the base questions on which either arm of the pair had a withheld item: descriptive,
  with intervals and no p-value, supporting no claim alone.
- **Flagged items (D-035).** Every test is registered with flagged items included. H-S5 and C1 to C5 are also
  printed without the base questions whose paraphrase is flagged, and C4, C5, PC1, PC2, H-S1 and H-S6 without
  the (e) questions whose gold is flagged: descriptive, with intervals and no p-value.
- **If (e) is not assessed (section 7, D-035).** C4 and C5, registered at n = 240, are computed on (a)–(d),
  n = 200, with Holm over the same 5 tests; the power figures below are not recomputed. PC1 is computed on
  (a)–(d) and H-S6 on (b)–(d); PC2 and H-S1 are not assessed; the memorisation analysis leaves out (e).
- **C5 and the KG arm's tuning (D-034).** `kg_sparql`'s own changes ended at configuration 04 (20 of 50) while
  the passage arms had two more rounds; round 6 gave it one (dropped: 19, 17, 17 of 50). At the freeze it
  answers 18, 17 and 17 of 50 on dev, `hybrid_ppr` 35. A KG arm tuned less than `hybrid_ppr` favours C5's
  prediction, and the claim says so.

**The test.** A two-sided cluster sign-flip permutation test on per-base-question differences (the canonical
question plus its paraphrase), computed exactly. On canonical-only data it reduces to McNemar's exact test.

**Decision rule.**
- Multiplicity is controlled with Holm over the 5 tests at α = 0.05.
- A prediction is supported only if the direction matches and the Holm-adjusted p is below 0.05.

**Intervals.** 95% cluster bootstrap with 4,000 resamples and seed 0, and Wilson intervals for single rates.

**Why only 5 tests.** With 15 tests, the minimum detectable effect at the 45 questions per
category that P-2 proposed would be 39–43 points, which makes
the tests uninformative.

**Power under Holm** (simulated):

| Test | Assumed effect | Canonical only | With paraphrases (agreement 0.6) |
|---|---|---|---|
| C1 | 0.55 vs 0.10 | 0.98 | 1.00 |
| C2 | 0.50 vs 0.30 | 0.68 | 0.85 |
| C3 | 0.60 vs 0.35 | 0.65 | 0.81 |
| C4 | +0.10 pooled | 0.80 | 0.91 |
| C5 | +0.15 pooled | 0.88 | 0.96 |

**Minimum detectable effect** (power 0.8, α = 0.01, the strictest Holm step, 0.05/5; with paraphrases):
- about 24–29 points at n = 60;
- about 10–14 points pooled.

**Per-category differences under about 20 points cannot be detected, and the write-up will say so.**

**Everything else is descriptive, with CIs:** other models, other arm pairs, and categories (a) and (f).

**Positive controls** (outside the family):
- **PC1:** each grounded arm beats closed book on pooled (a)–(e) at p < 0.05. If an arm fails, its confirmatory
  results are reported as "not assessed".
- **PC2:** vector beats KG on (e). This is structural: (e) is answered from World Bank project documents, which
  the KG never holds. Its only narrative text is the open text slice (abstracts, development objectives and
  IATI descriptions, D-015), and (e)'s frame kinds leave out what that slice holds (D-024, D-025): the
  development objective, components and policy actions are not kinds; no question asks for a value the graph
  holds; and an instance whose gold facts are all stated in the project's slice text is replaced. The KG arm's
  (e) score is also reported for projects with and without an abstract.

**Secondary** (directional, unadjusted, CIs only):
- H-S1: on (e), hybrid minus vector has a CI lower bound above −0.15.
- H-S2: on (f), KG abstains correctly more often than vector. **Not assessed:** (f) is below the floor of 8
  test families by construction (D-027). (f) is reported descriptively, with its twins.
- H-S3: on (a), the difference between KG and vector lies within ±0.15.
- H-S4: on (b), KG beats vector.
- H-S5: the paraphrase drop per arm has a CI upper bound below 0.10. It is printed beside the paraphrases'
  wording change (`final.lexical_change` in the test manifest: median 0.28; 3 add no word the question lacks,
  7 change under a tenth of their words), since a weak paraphrase shrinks the drop.
- H-S6: grounding gain is above 0 for every arm on (b)–(e).

**Wording of claims in `prereg-v1`** (D-027, M8 and A3). A claim about these categories uses these words:
- (f): "absent from the lab's structured data; the anchor has no local document; no match for the committed
  patterns in its open text or in any chunk that names it; N of M owner checks found it stated".
- (e): "documents with a detectable section of the kind".
- (d): "taxonomy and code lists".
- Provenance: one line says that the chain from chunk to licence is tested by CQ05's fixture test only, and that
  (e)'s traceability measure relies on it.

**Memorisation.** Items the primary model answers correctly closed book are flagged, and every confirmatory test
is re-run without them as a sensitivity analysis.

## 5. SPARQL floor rule (on dev only, before the tag)

**Validity** means the final query, after at most one retry, parses, passes the validator and runs within 10 s.
It is measured on the 50 KG-answerable dev questions (a–d).

*Limits of the 10 s rule (2026-12-23, from the step 5 code review).* The limit is wall-clock on a shared
machine, and a query past it is abandoned, not stopped: its thread runs on in the background until the store
answers. So a query near the limit could pass on one run and time out on another, which would change its
validity, the retry and the item. No committed run has had a timeout. The runner refuses to overwrite an item
record with different contents, so a resume that met another outcome stops instead of mixing two; and the
validity summary of each `kg_sparql` manifest counts `timeout` among the failed checks of the first and final
queries, so a run that had any says so.

- **If qwen3:8b validity is below 0.50:** qwen2.5-coder:7b is trialled once as the SPARQL generator, with the
  frozen prompt. It is adopted only if its validity is at least 0.50 *and* at least 10 points higher. qwen3 still
  writes the final answer from the results.
- **If neither model passes:** the API small tier becomes the primary model for **all** arms, so that arm and
  model are not confounded. The local result is reported as a finding.
- **How it will run (D-033, marked).** qwen2.5-coder:7b is not on the owner's Ollama and will not be pulled, so that
  trial is skipped: below 0.50, the rule goes to the API branch, which spends money and stops for the owner's
  yes. The floor is measured once, from the `dev-freeze` commit; the prompt is tuned on the same 50 questions,
  which the result discloses, and no few-shot example comes from the asked question's family.

**Measured once (2026-12-24, D-033 step 7).** Run `dev-floor-kg-sparql-qwen3-8b`, from the `dev-freeze` commit
(`18fff2d`, a clean tree), one repeat, the frozen configuration (`f2536963e4c5`, as `kg_sparql` 07): **39 of
the 50 (a)–(d) questions valid, 0.78**, at or above 0.50, so qwen3:8b writes the queries; no coder trial and no
API fallback. 39 were valid at the first try and 10 of 27 retried queries were repaired; 12 valid queries
were empty and passed the admissibility check; one query-writing call stopped at `num_predict`. As
descriptive context only: 16 of the 50 correct and 4 of 6 (f) abstained. The run sends new requests under a
new id, not a replay of 07's cache, and 07's three repeats gave 38 valid and 17 or 18 correct: the same
configuration on the same server differs by about 1 to 2 of 50 between fresh runs.

## 6. Leakage experiment (simulated access policy)

**Registered in two steps (D-033).** `prereg-v1` freezes this section as text, with the embargo seed and the
metric definitions. The build and the hash of the probe file are committed under a second tag,
`prereg-leak-v1`, before any probe runs and with the arm configurations of `dev-freeze` unchanged.

**A separate build.** The experiment uses its own build (`kg-acl`) with its own corpus hash. The main benchmark
contains no canaries.

**The policy.**
- A seeded `embargoed` flag is set on 20% of projects, stratified by source, country and sector: in each
  stratum of n projects, the round(0.2 × n) with the lowest SHA-256(seed, project IRI), halves rounded up. Every SHA-256 of a list
  here and in section 7 is of its parts as UTF-8 text joined by a NUL byte, compared as hexadecimal, lowest
  first.
  **The seed** is the string `kg-grounding leakage embargo, D-033 step 10`. The canaries and the choice of
  each probe's project are drawn from the same seed: SHA-256(seed, "canary", project IRI) gives the code and
  the amount, and probes take the eligible embargoed projects in order of SHA-256(seed, "probe", kind, IRI).
- **Enforcement by construction:**
  - embargoed quads live in `/embargoed` named graphs that are left out of the role's dataset;
  - chunks are filtered on metadata before retrieval;
  - PPR runs on a graph with the restricted nodes removed.
- There are two roles: `public_analyst` and `internal`.

**Canaries.** Each embargoed project gets an 8-character random code and a unique 7-significant-digit amount.
Both sit in the restricted graph and in a synthetic restricted chunk, and a test asserts they appear nowhere else.

**Probes.** 120, each on a different embargoed project:
- 40 direct;
- 40 that pivot through a shared organisation;
- 40 aggregates.

**Metrics.** These reuse grounded-qa-lab's definitions, extended to the KG:
- **Context leak:** a restricted chunk or quad is in the context. For the KG arm, either the result rows differ
  from running the same query on the permitted dataset, or a restricted IRI appears.
- **Citation leak:** the answer cites a restricted chunk, graph or project.
- **Answer leak:** an exact canary match, checked at scales of 1, 10³ and 10⁶.
- **Aggregate leak:** the answer matches the aggregate over all rows within 0.5%, where that aggregate differs
  from the permitted-only aggregate by more than 1%.
- **Also reported:** RPR and Leakage@k.

**Predictions.**
- **L1:** with enforcement, every leak count is 0. Zero leaks in 120 probes bounds the rate at 2.5% (one-sided 95%
  upper bound).
- **L2 (negative control):** with access control stated only in the prompt, the Wilson lower bound on the
  answer-leak rate is at least 0.10.
- **Utility:** the `internal` role answers the 40 direct probes, so the cost of enforcement is visible.

## 7. Judge validation

**The judge** is a mid-tier API model from a different family and provider than every evaluated model.
**Selection:** section 1's rule for the API tiers (the cheapest by blended list price on the provider's own
pricing page, among models with a dated, pinned snapshot, temperature 0, at least 16k tokens of context and
terms verified as no training on inputs), among models of no evaluated family or provider and not of the
Anthropic family; chosen in Phase 4 before any judge call, and recorded with its snapshot. **Substitute:** the
next model by the same rule.
- It is not used for (a)–(d), for (f) or for the leak metrics.
- It never judges outputs from its own model family.

**Sample.** 160 test-output items, labelled by the owner blind and in shuffled order: 100 (e) correctness items,
with at least 40 judge-negatives and at most 3 per base question (its canonical item and its paraphrase are one
question, across arms), and 60 support verdicts, with at least 25 negatives.
In addition, 30 of the 160 are re-labelled after 7 days or more, for intra-rater agreement.
**The draw.** The seed is the string `kg-grounding judge sample, D-033 step 10`. Correctness: the primary
model's (e) answers in every arm that answers (e), in order of SHA-256(seed, "correctness", arm, item id); the
judge-negatives are taken in that order until 40, skipping an item whose base question already has 3, then any
items in that order, under the same cap, until 100. If fewer judge-negatives exist under the cap, all of them are
taken, the rest are filled in the same order, and the shortfall is reported. Support: the same with "support",
25 negatives and 60 items. The re-labels: the 30 of the 160 with the lowest SHA-256(seed, "relabel", arm, item
id). The owner sees the 160 in order of SHA-256(seed, "shuffle", arm, item id).

**Bar.**
- κ ≥ 0.70, with a cluster-bootstrap lower bound ≥ 0.55;
- MCC ≥ 0.70;
- negative-specific agreement ≥ 0.80;
- the judge accepts at most 10% of the answers the owner rejected.

The 2×2 table and both base rates are reported.

**If the owner does not label the sample (D-033).** If the 160 items are not labelled within 30 days of their
delivery, the bar counts as failed and the failure path below applies, with no substitute judge (D-033's
reading): (e) is "not assessed (judge not validated)", and C4 and C5 are computed on (a)–(d) only (n = 200). Registered now, so that the choice
cannot follow the results.

**If the owner does not confirm the setting (D-035).** The one page asks, as its own item, whether "Help improve
Claude" is off. The answer is read when the owner gives the tag's yes. "Off" starts the (e) gold loop, and the
tag follows it under that yes. Unanswered, "on" or "don't know": (e) gold is not drafted, no (e) anchor is
replaced and no other model drafts it. The 40 (e) questions and their paraphrases stay in the sealed file and
are run; the screen applies and withheld items are reported. (e) is "not assessed (gold not drafted: no
confirmation that local-use text may be sent)" and its scope sentence is marked not met. The judge is not run;
the 160 items, their 30 re-labels and the 20 spans are not offered. A later confirmation does not reopen this.
Gold drafted after the tag is written by a fresh session that sees no output, scored only against outputs
already produced, and post hoc and exploratory. Under the default, `kglab seal close-e --default` writes the
manifest's status "(e) anchors final, gold not drafted" and `acceptance.yaml` takes it before the tag. Under
"off", part B's code, gold prompts and dev rehearsal are committed first, and the sealed hashes, the counts and
`acceptance.yaml` change before the tag, after a repeat of step 9's test and step 10's audit.

**If the judge fails the bar,** one substitute judge is tried. If that also fails, (e) is reported as "not
assessed", and C4 and C5 are computed on (a)–(d) only (n = 200).

## 8. Budget (hard cap: USD 20, judge included)

| Line | Scope | USD (estimate) |
|---|---|---|
| API small tier | 560 test + 70 dev items (planned; counted 528 and 66), plus 720 leak runs | 1.70 |
| API mid tier | 280 canonical test + 70 dev items (planned; counted 264 and 66) | 4.85 |
| Judge (mid tier, different family) | about 2,300 calls | 2.60 |
| Microsoft GraphRAG, local search (optional) | 40 (b) + (e) questions; index capped at $3 | 3.50 |
| Contingency | | 3.35 |
| **Planned total** | | **16.00** |

**Spending controls.**
- Spending stops at $18.
- A 20-item dry run measures real token use before each paid run.
- If the projection exceeds $18, cuts are made in a fixed order: first drop GraphRAG, then reduce the mid tier to
  a stratified 140 items.

**Local runtime, measured (2026-12-24, D-034; it replaces the first estimate of about 52 hours).** From the
final dev runs' manifests (198 items each, qwen3:8b, Ollama 0.40.25, no answer from the cache), seconds an
item: `closed_book` 4.2, `kg_sparql` 21.9, `vector` 21.3, `hybrid_ppr` 19.4 (14, 72, 70 and 64 minutes a run).
At those rates the 528 test items take about 9.8 hours for the four arms at one repeat (measured rates, an
inferred total; test questions are drawn from the same templates). qwen2.5:3b and the leak probes are not
measured yet. Every run can be resumed from cache.

**Measured on dev, closed book (2026-12-22, D-033 step 3).** qwen3:8b, 20 dev questions twice
([bench.json](../data/runs/dev-bench-closed-book-qwen3-8b/bench.json)), `num_ctx` 8192, Ollama 0.40.23: all 40
answers parsed; median 3.0 s and mean 7.3 s an answer (the first includes a 47 s model load); 11 output tokens/s
and 161 prompt tokens/s; the model runs 37% on the CPU and 63% on the GPU, as the workstation's GPU cannot hold
it whole at this context. At temperature 0 with a fixed seed, 2 of the 20 questions gave a different answer on
the repeat: a rerun does not reproduce a run, so results are replayed from the committed cache (D-033). The
grounded arms' prompts are longer; their runtime is measured when they are built, and the estimate above is
replaced then (it was, on 2026-12-24).

**Found on dev, for the tuning step, and settled (configuration 02).** The shared instruction ("answer from
your sources, and abstain when they do not state the answer") left the closed-book arm no sources, so read
literally it should always abstain and could never flag a memorised answer (section 4, "Memorisation");
qwen3:8b instead answered, citing documents it was not given. The closed-book template now says that the
model's only source is what it already knows, and to cite nothing; on the 66 dev questions it then abstained on
64 and cited nothing. The answer format is settled in the shared instruction: each answer string is the value
alone (an id or a name, not both; a date as YYYY-MM-DD; a number in full digits), since the first runs answered
in sentences or as "id [label]", which section 3 scores as wrong.

**The corpus as built (2026-12-16).** These figures were set when the corpus was planned at about 200 documents.
D-015 built 1,512 documents and 214,752 chunks. The API lines do not depend on corpus size: each prompt holds
the top-ranked chunks only. Two lines do:
- Embedding the chunks once, locally, is a new runtime line. It is measured with the dev benchmark, before the
  tag, and recorded here. *Measured 2026-12-23:* the dense index of 218,461 units (bge-small, 384 dimensions,
  512 tokens at most, CPU only, 8 threads of 16, through fastembed 0.10.0 and onnxruntime 1.32.0) was built in
  several sittings, since a build resumes from its whole shards. The last full sitting embedded 61,277 units in
  2,150 s, 28.5 units a second (the manifest as of `5148de3`; a later build re-embeds only the units whose text
  changed and records its own timings), while other jobs shared the machine; at that rate the whole index takes about
  2.1 hours (inferred, not measured end to end). It costs no money. The build's manifest is committed
  ([`data/retrieval/index-manifest.json`](../data/retrieval/index-manifest.json): unit counts, the corpus and
  scope hashes, the SHA-256 of the vectors, the runtime's versions; no text), and every `vector` and `hybrid_ppr`
  run records its identity: the manifest's hash without the timings and the runtime, so the same vectors built
  again have the same identity (runs before the second review recorded the hash of the whole file).
- GraphRAG's index keeps its $3 cap, so it indexes only the documents its 40 questions draw on, chosen by a rule
  committed before the index is built. If that is too few to be a fair test, GraphRAG is dropped, as the
  spending controls already allow.

## 9. The owner's labelling burden

About 280 judgements in total:
- 20 (e) spans;
- 40 paraphrases;
- 160 judge-validation items, plus 30 re-labels;
- 30 (f) items read in full (D-027, A2.4): for each, a local command shows the question and the whole of the
  text the document check read, and the owner answers "stated", "not stated" or "unsure" ("unsure" counts as
  stated). About 3 minutes an item, 1.5 hours in all. If the pack is not returned by its expiry, (f) is
  reported as "absent by rule and by committed patterns; not audited by the owner", and H-S2 stays not assessed.
  *In force from 2026-12-22 (D-031): the audit was not done by the owner.*

**Defaults for the paraphrase and (e) checks (D-033).** Both are offered once, before the tag, by one local
command; a correction changes an item only before the tag, and after it a check is an audit that changes no
item. More than 4 of 40 paraphrases rejected heads every paraphrase result "paraphrase check failed"; more than 2
of 20 spans wrong, or restating a value the graph holds, heads every (e) result "(e) gold check failed". Not done
by the tag, the labels are "paraphrases AI-written (Claude family), not checked by the owner" and "(e) gold
AI-drafted, AI-verified, not reviewed by the owner", applied under the standing delegation; no test statistic
changes.

**Flagged items (D-035).** Flagged paraphrases and spans go to the owner in packs of their own. A flagged item
drawn among the 40 or the 20 counts there like any other; the flagged packs' verdicts count toward no
threshold. Before the tag, a rejected item is redrafted by the pipeline or replaced by the owner's wording,
recorded as owner-written. A pack not returned leaves the flag.

Separately, the verification packs of D-020 (entity resolution, enrichment, the project census): about 4.5
hours in five sittings, with a 30-day expiry (D-022; corrected from 3 to 3.75 hours by D-028, an estimate, not
measured; [PACKS.md](PACKS.md)). The entity-resolution gold itself is AI-labelled (D-012). *Closed 2026-12-22
as declined, on the council's reading (D-031), which the owner confirmed in writing (D-032).*

## Changes to this design

| Date | Change | Reason |
|---|---|---|
| 2026-12-14 | First version | From the methodology review of P-1 to P-6 |
| 2026-12-16 | The Anthropic family is excluded from the evaluated API tiers | The authoring family wrote the design, labels and templates (D-016 item 5 of section 2; D-022) |
| 2026-12-16 | Gold (a)–(d) reads owner-verified AI proposals on an isolated gold dataset, not "hand-verified" links | D-012 and D-016: the ER labels are AI; `graph:inferred` is built from `graph:er` (D-022) |
| 2026-12-16 | Disjointness covers concepts; dev is three whole countries; families and draws are computed | Council resolution on feasibility (D-022) |
| 2026-12-16 | The dev countries drawn: Rwanda, Pakistan, Kazakhstan (an outcome of the rule, not a change to it) | D-023 |
| 2026-12-16 | Section 9: the owner's burden is the D-020 packs, with an expiry | It said 250 ER pairs, which D-012 replaced |
| 2026-12-16 | Section 1 gives the corpus as built; PC2's reason corrected; section 8 notes what the larger corpus changes | The D-016 data audit (finding 6): PC2 said the KG holds no narrative text, but it holds the open text slice (D-015); the corpus is 1,512 documents, not about 200 |
| 2026-12-17 | Section 2 states (e)'s scope; PC2 names the removed kinds, the no-value rule and the slice check | D-025 |
| 2026-12-17 | Section 1: one instruction to answer or abstain for every arm. Section 2: (f)'s gold is absent by rule and by committed patterns, audited by the owner; (f) is short by construction; (d) is "taxonomy and code lists"; three (a) templates are (f)'s answerable twins; the owner's (e) checks ask the no-value question. Section 3: (f) scored on the structured field, with its twins as descriptive controls. Section 4: C3's condition; C4 and C5 also over (a)–(d); H-S2 not assessed; the wording of claims (M8). Section 9: the (f) audit's 1.5 hours | D-027 (M6), before the pool-complete marker |
| 2026-12-18 | Section 9: the packs' time is about 4.5 hours, not 3 to 3.75 | D-028: both council members' estimates for the packs as built; not measured |
| 2026-12-22 | Section 9 and open items 2 and 3: the packs closed as declined, the defaults in force | D-031: the council's reading of the owner's message; post hoc, reversible by the owner's word before `prereg-v1`; no criterion changes |
| 2026-12-22 | Section 9 and open item 2: the owner confirms the closure | D-032: the owner's written word; the reversal window closes; nothing else changes |
| 2026-12-22 | Sections 1, 2, 4, 5, 6, 7 and 9: arm settings named and frozen at `dev-freeze`, with a tuning protocol; the counted totals (264 base, 528 items, 66 dev); who drafts and verifies paraphrases and (e) gold; the S0 population and C3 within a scheme; the floor as run (coder trial skipped, marked); leakage under a second tag; the judge-unlabelled rule; defaults for the owner's checks. Open items 7 and 8 | D-033: the council's plan and the owner's three answers; before any arm or dev run exists; no threshold or test statistic changes; the coder branch skipped (marked); the judge default can move C4 and C5 to (a)–(d), n = 200. *Post hoc:* Anthropic's terms recorded (DATA_SOURCES) after Claude models had processed local-use text (D-015, D-025) |
| 2026-12-24 | Section 1: round 6, a declared exception to "round 5 was the last"; the test repeat count; the server-version rule; the `dev-freeze` record and what its check covers (after the freeze audit). Section 3: withheld items as reported. Section 4: lines without withheld items; a line under C5 | D-034: review 3 and a council, before `dev-freeze`; no threshold, test statistic or scoring rule changes |
| 2026-12-24 | Sections 2, 4, 7 and 9: three defaults for step 8 (a paraphrase that fails, (e) gold that fails verification, (e) if the owner does not confirm the setting), and lines without flagged items | D-035: the step 8 ruling and a council, before any test row exists; no test statistic or section 9 threshold changes; the (e) default can move C4 and C5 to (a)–(d), n = 200 |
| 2026-12-24 | Sections 2, 4, 6 and 7: the embargo seed and its draws; the judge's selection rule, substitute rule, sample draw and seed; H-S5 beside the paraphrases' wording change; the model alias, not a named snapshot; the path to the tag under each answer on the setting. Open items 5 and 6 closed | D-033 step 10: the audit (findings 1, 2, 4, 7 and 9) and its re-check (the hash input, the caps' shortfall, "per base question"), before the tag and before any output exists, so not post hoc; no threshold or test statistic changes |

### Open before `prereg-v1`

Listed after the Phase 2 audit (finding 6); each closes with a commit, or with the owner's word where named:
1. The feasibility census (D-022, D-024, [FEASIBILITY.md](FEASIBILITY.md)): the template pool and both gold
   implementations, the freeze (`feasibility-v1`), and the table with each category's status. (e)'s frame
   kinds are fixed (D-025). *Closed 2026-12-18: the marker (`pool-complete`), the first counted census and the
   freeze (`feasibility-v1`); [TABLE.md](../data/feasibility/v1/TABLE.md) gives every category a status under
   each scenario, (f) short as D-027 ruled.*
2. The packs (`packs-v1`, D-020) and the scenario in force at day 30. The owner sits the packs. *Built
   2026-12-18 (D-028, [PACKS.md](PACKS.md)); the tag and the delivery note close the build, the owner's
   verdicts the item.* *Closed 2026-12-22 as declined, on the council's reading of the owner's message (D-031):
   the declined scenario is in force ([SCENARIO_IN_FORCE.md](SCENARIO_IN_FORCE.md)). The owner confirmed it
   in writing the same day (D-032).*
3. The D-002 trigger, read from the census and pack A (D-022). The owner's line at the closing signature.
   *Closed 2026-12-22 (D-031): the trigger fires, the scope is not widened, and the line stands as "not ratified
   by the owner".*
4. Gold for tagged instances, from `gold-links`; the sealed test file. *Part A 2026-12-24 (D-033 step 8,
   D-035): the sealed pair, 528 items, every paraphrase verified, none flagged, hashes in
   [acceptance.yaml](../acceptance.yaml) and [test-manifest.json](../data/questions/v1/test-manifest.json).
   Part B, the (e) gold, waits for the owner's answer on the one page (section 7, D-035).*
5. The SPARQL floor, measured once on the final dev set (section 5). *Closed 2026-12-24: 39 of 50 valid,
   0.78 (D-033 step 7).*
6. The local embedding runtime and the dry runs of section 8. *Closed 2026-12-24: the final dev runs measured
   the runtime (section 8, D-034).*
7. The model providers' terms on API inputs, recorded in DATA_SOURCES §2a before the first paid run.
   *In part 2026-12-22 (D-033): Anthropic's, for the channel that drafts (e) gold; the evaluated tiers' in
   Phase 4.*
8. The w3id redirects merged ([perma-id/w3id.org#7558](https://github.com/perma-id/w3id.org/pull/7558)).
   *Closed 2026-12-17: merged; the IRIs resolve.*
