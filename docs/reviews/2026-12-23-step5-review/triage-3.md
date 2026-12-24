# Triage of review 3 (`280766a..8dffb8e`, before `dev-freeze`)

Every finding is accepted. Text and comment fixes are in `06dba6d`; the two decisions (findings 3 and 5) went
to a council under the owner's delegation, whose ruling (D-034, [the papers](../2026-12-24-freeze-council/README.md))
declares round 6 before any run of it.

| # | Severity | What was done |
|---|---|---|
| 1 | major | Accepted. `06dba6d`: EVAL_DESIGN and `config.py` say `rerank_n` 20 tied with 10 on both measures and the tie rule took 10; all 10 units fit the budget on 50 of 66 dev questions; `vector` fills a median 87% of it. The commit message of `9489ad4` cannot be changed and is superseded by this text. |
| 2 | major | Accepted. `06dba6d`: the repeats are replays of identical requests, a replay check; the yardstick between configurations is 3 of 50 (an edit aimed at other arms moved `kg_sparql` by 1 to 3). The CHANGELOG says so. D-034's keep rules use that yardstick. |
| 3 | major | Accepted; council. D-034, decision A: one sentence stating the screen's rule in `vector.txt` and `hybrid_ppr.txt`, run as configuration 08 with a keep rule fixed first; the withheld items are reported and the descriptive lines registered whichever way it goes. The round 5 paragraph gives the counts out of 30 (`06dba6d`). |
| 4 | major | Accepted (disclose, change nothing). `06dba6d`: the ranks 27, 96, 50 and 21, `factsheet_all` 1 strictly better at every other `b` and tied at 0.1, the category line's shared words, the paraphrase caveat and that dev scores are optimistic for test. The optional retrieval-only replay on test is not registered: it would read the test questions' slots before the seal for no confirmatory use. |
| 5 | major | Accepted; council. D-034, decision B: one round for `kg_sparql` from a fixed list (the retry message, at most three general lines, a schema-text rule), checked by an independent reader before it runs, kept only by a fixed rule. A line under C5 states the arms' tuning either way. |
| 6 | minor | Accepted. The test repeat count is 1 (D-034); the freeze commit records each arm's settings and hashes in `eval/dev-freeze.json`, with a command that checks them; `acceptance.yaml` (step 9) carries the repeat-1 hashes. |
| 7 | minor | Accepted. The freeze record and EVAL_DESIGN say that `RetrievalConfig.sha256` hashes a setting added in tuning only when it is not 0. |
| 8 | minor | Accepted. `06dba6d`: `search.py`, `config.py` and `vector.py` describe the fact sheet kept first and both grids; the section heading reads "The arms' settings (as built, with the values tuning changed)". |
| 9 | minor | Accepted. `06dba6d`: rank 473 is marked as measured once by hand; the prototype's measure and result are stated (its record was not kept). The step 5 README says the adviser's paper was committed after the round 5 runs it governs, while the code of its decisions (`7244640`) came before them. |
| 10 | minor | Accepted. Item 2: the arms' own changes are a sentence above the table, not a column (a column would repeat "What changed"). Item 3: `06dba6d` says the scoped instruction is kept on principle. Item 10: finding 7. |
| 11 | minor | Accepted. The count reads end-to-end configurations, and the 48 retrieval settings measured without a model, 32 of them twice. |
| 12 | minor | Accepted. `06dba6d`: the "name (id)" sentence is kept with no measured effect and cannot be told apart from template 4. |
| 13 | minor | Accepted. `06dba6d`: `kg_sparql` 07's length stop. The server version (D-034): not frozen, the digest is; the final runs' version is named and `eval/models.json`'s note corrected at the freeze; section 8's runtime estimate is replaced by the measured rates. |
| 14 | nit | Accepted. `06dba6d`: the measures' saturation is stated; the tie test is added; the grid refuses a questions file that is not dev; dev scores are called optimistic for test. |
