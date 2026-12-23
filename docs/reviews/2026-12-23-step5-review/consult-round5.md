# Round 5 of dev tuning: the adviser's reading (2026-12-23)

After the round 4 runs (`cc7d1e4`, every arm at three repeats), the maintainer put the evidence and a proposal
to an independent adviser (a Claude Fable subagent, Claude-family, disclosed; read-only, no model calls). This
records its answer, summarised; the decisions follow it, and were made before any run of round 5.

**The evidence put to it.** Fact sheet template 3 wrote each study region after its country; `vector` then gave
the region as a second answer on the ADB country questions (5 of 5 under template 2, 0 of 15). On the ADB
sector questions `vector` gave a purpose code and its category together under every template (0 of 15); on
project status it wrote "Implementation (status-2)". `hybrid_ppr`, with the same instruction, answered 15 of 15,
15 of 15 and 6 of 6. The template 3 change aimed at the region questions had helped none.

**Its reading.**
1. Template 4 as proposed (the study regions on their own line again; the DAC categories on their own line,
   named as derived from the purpose codes) is right. It will not fix the region questions: on all four, the
   project's fact sheet was in none of BM25's top 100, a retrieval failure, not a wording one.
2. Re-run the retrieval grid on the new index (its rule is fixed, so this adds no discretion) and re-run
   `hybrid_ppr` too, since it reads the same passages. `kg_sparql` and `closed_book` read no fact sheet; their
   round 4 runs stand.
3. Keep the 20-word quote line: reverting the shared instruction would void the `kg_sparql` and `closed_book`
   runs, for an unscored field with no measured effect. Record it as "no effect, kept".
4. Add one sentence on the source format to the `vector` and `hybrid_ppr` prompts, not to the shared
   instruction. For the region questions, either report a retrieval limit or make one general rule for both
   passage arms, decided before the new run. Make this the last round for the passage arms.
   Not to do: strip "(id)" from answers after the model (a scorer change by another name), examples per
   family, lines worded to mirror the question templates, "none recorded" lines, re-tuning after the round 5
   results, or any change to `kg_sparql` or `closed_book`.

**What was done.** All of 1 to 4 (`7244640`, `5a3c329`, `a7918d9`). The general rule is `factsheet_all` (the
best fact sheet of all by BM25, not of BM25's top 100), added to the grid as an axis; the grid kept it at 0,
since under template 4 its first choice already showed every anchor. That is partly because the restored
"Study regions" line, named as in template 2 after the graph's term, shares two words with the region
question; EVAL_DESIGN says so.
