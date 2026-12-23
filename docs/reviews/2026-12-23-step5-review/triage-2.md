# Triage of step 5 review 2 (`c53c639..58762c2`)

Every finding is accepted; none is rejected. Each line names the fix and where it can be checked.

| # | Severity | Decision | Fix |
|---|---|---|---|
| 1 | blocker | accept | The `-05` runs of `vector` and `hybrid_ppr` (factsheet-2) are committed with their rows before any later change; the freeze names only a configuration with committed runs |
| 2 | major | accept | A declared retrieval grid for `vector` (whose units `hybrid_ppr` shares), chosen on dev by retrieval-only measures written down before it ran (gold value in the shown context; the anchor's fact sheet shown), then the chosen setting run end to end; section 1 lists every knob varied and every knob left as built, with the reason; the table reports changes of each arm's own as well as runs |
| 3 | major | accept | Each arm's final configuration runs on dev at `--repeat 3`; the spread is stated, and each kept change is judged against it; the scoped instruction is stated as kept on principle, with no measured effect on (f) |
| 4 | major | accept | The `kg_sparql` 05 row and sentence are corrected (validator 3, the few-shot exclusion and the instruction's quotes line changed too); the generate call keeps the shared instruction, and its measured sensitivity (25 and 31 of 66 queries changed by an instruction edit; valid 35, 37, 39) is stated |
| 5 | major | accept | The left-out line is judged on its own (decision recorded with the `-05` runs: kept with an ablation or dropped) |
| 6 | minor | accept | Text: "37 of 37" called a consistency check, the 9 of 21 split into 5 fixed and 4 not, the over-512-token share re-measured on the final template |
| 7 | major | accept | `hybrid_ppr` and the `kg_sparql` answer step are told to cite an id without its label; the instruction asks for quotes of 20 words, which fit the 125-character cap (the record still checks 25); EVAL_DESIGN states the cut rate before and after |
| 8 | minor | accept | factsheet-3 writes a study region after its own country ("Kenya (country-KEN), study region Eastern Africa (…)"); section 1 discloses the join made in advance |
| 9 | minor | accept | The paragraph says `hybrid_ppr` 04 changed PageRank and retrieval at once; convergence is reported as measured (66 of 66, 102 to 137 iterations) |
| 10 | minor | accept | `RetrievalConfig.from_dict` documents that a dict without a setting reads with today's default; a test reads run 02's recorded config and gets its hash back only with `lexical_first: 0` |
| 11 | minor | accept | The index manifest records the SHA-256 of the vectors in corpus order; the arms record the index's identity (the manifest without timings and runtime), so a rebuild of the same vectors has the same identity; EVAL_DESIGN cites the commit for the build time |
| 12 | nit | accept | `search.py` names the fused set once; the run format's note says `reranked` is not score-sorted when `lexical_first` is above 0; two tests: BM25 found fewer units than `lexical_first`, and none |
| 13 | nit | accept | A transport-level test sends the server's recorded repeat-limit message over HTTP; the stub server ignores a client that hung up, so pytest prints no traceback |

**Later, from the three-repeat runs (round 4, `cc7d1e4`).** Two of these fixes were measured and found
wanting, and are recorded as such rather than rewritten above:
- **7, the quote line.** Asking for 20 words cut no fewer quotes: 30% of `vector`'s and 31% of `hybrid_ppr`'s
  reached the 125-character cap, as 25 to 31% had before. The line is kept (it changes no score, and it is
  the shared instruction and `kg_sparql`'s query-writing system message); the comment in
  `src/kglab/eval/prompts.py` and EVAL_DESIGN say so. The citation half worked: no citation was cut.
- **8, the study region after its country.** It cost `vector` the five ADB country questions (it gave the
  region as a second answer) and helped no region question. Fact sheet template 4 (`7244640`) puts the
  study regions on their own line again; see [consult-round5.md](consult-round5.md).
