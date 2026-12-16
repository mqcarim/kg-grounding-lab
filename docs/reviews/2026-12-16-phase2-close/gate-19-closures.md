# Gate 19: rows closed after the evidence table

[findings-to-commits.md](findings-to-commits.md) was compiled at `70494bd` and is kept unedited. This file lists
each row closed after it, with the commit that closes it. It is the maintainer's own, not a reviewer's.

| Audit, row | What was done | Commit |
|---|---|---|
| Data 3 | The merges page states recall in D-019's order: scored and similar-name pairs, then the frame's point estimate with its heuristic floor and "not established at 95%", then the addendum | 0f613b9 |
| Data 4 | `kglab enrich --evaluate` reports coverage by use (5,016 of 7,516 uses, 67%), held by CI's diff gate; the README describes D-020's pack, not the 30-link spot-check. The pack itself waits for the owner (D-020) | 0f613b9 |
| Data 5 | D-013 has a marked note: fresh pairs over the same 953 records, intra-rater kappa void. Pack A waits for the owner (D-020) | 0f613b9 |
| Data 6 | EVAL_DESIGN: PC2's reason corrected, the corpus as built (1,512 documents, 214,752 chunks), section 8 on the larger corpus, eight items open before `prereg-v1`; DATA_SOURCES records the corpus as built | 0f613b9, b06844a |
| Data 6, 9 | CQ13 to CQ17, one per D-017 convention, lending windows included, each passing on the fixture | 13ee11d |
| Data 7 | The prompts, reports and run notes of D-012, D-013 and D-014 committed under each gold folder's `rounds/`, each folder saying they were committed after the labels | 02031e9 |
| Data 10 | "Rule of three" called a heuristic floor in the README, the merges page and PROPERTIES.md | 0f613b9 |
| Data 11 | DATA_SOURCES §2a states the licence-reading risk | 0f613b9 |
| Eng 4 | DATA_SOURCES date and corpus, ONTOLOGY "(planned)", D-012's pack note and the README status corrected | 0f613b9 |
| Eng 4 | `tests/test_doc_numbers.py` checks documents, chunks and named graphs; the build report records `named_graphs` | b06844a |
| Eng 9 | CI runs monthly on an unchanged `main` | 0f613b9 |
| Eng 12 | data/README has a row for `data/census/` | 0f613b9 |
| Eng 13b, 13c, 13f, 14a, 14c | Accepted as known limits, with reasons, in MAINTAINING §9; the owner may overrule | 0f613b9 |
| Eng 14b | `kglab serve` answers only a `localhost` or IP-literal Host, else 403 | 0f613b9 |
| Eng 14d | CI's test and graph jobs run Python 3.13 beside 3.12 on both systems | 0f613b9 |

Still open, and waiting for the owner: Data 1 (the census pack, then the `ProjectMatch` rebuild and the trigger
line), Data 2 and the packs of Data 4 and 5 (D-020), Eng 1 (the Zenodo login and the private backup), and Eng
11's w3id merge, which gates `prereg-v1`, not Phase 2.
