# Final check of the re-check's items (commit `82245d1`), before the owner's question B

*Auditor: Claude Fable 5.2, the maintainer's model family; not independent evidence. Read-only, under the
brief's rules: nothing under `<repo>/data/questions/v1/sealed/` or its copy was opened, listed, searched or
hashed by me; no World Bank document text was read.*

**Run:** `uv run pytest -q tests/test_acceptance.py tests/test_seal.py` in `<repo>` (clean tree at `82245d1`):
36 passed, none skipped. SHA-256 of `<repo>/docs/EVAL_DESIGN.md` equals `acceptance.yaml`'s (`b52ca7d5…`).

**Not verified by me:** the triage's "0 differ" recomputation of the stored check codes; `kglab seal check`
on test and on the copy. The code items are from reading the diff and the tests.

## 1. Items A to I

| Item | State |
|---|---|
| A | Closed. "Off" says passages go to Anthropic through this session, what the setting decides, the 20 facts or their label, the paid judge, the labels. Wording nit 1 below. |
| B | Closed. "This is final: a later 'off' does not reopen it"; PC2 and H-S1 not assessed (section 4, line 476; section 7). |
| C | Closed. Section 6 gives the joining rule for sections 6 and 7 (UTF-8 parts, a NUL byte, hexadecimal, lowest first), which is what `owner_draw` and `key_of` do; "3 per base question" and the shortfall are stated; the Changes row names D-033 step 10; the hash is renewed. |
| D | Closed. Two labels settled (D-031 with D-032, D-012), one still open (question 3). |
| E | Closed. Only Anthropic's terms are "marked post hoc"; the other two are "also disclosed". |
| F | Closed. Nits 2 and 3 below. |
| G | Closed. The backup section comes after the answers and after a refreshed copy; the transcripts are named; `close-e` prints the "then" line. |
| H | Closed. The path (printed by `owner-pack`), the window, the replacement's rule, the hashes, 4 of 40 (`OWNER_LIMIT`), the order. |
| I | Closed. `owner-take` refuses a second run only once the verdict file is written, so a refused take can be repeated; failures are item numbers and check codes, no text. `_GROUPED` no longer takes a plain space; the three new assertions pass. D-033 carries the marked reading. The verdict key without the question hash is logged for part B. |

## 2. New defects in `82245d1`

No blocker, no major, no minor. Nits, to log or fix at will; none changes what the owner is asked:

1. `<repo>/docs/PREREG_ONE_PAGE.md:40-41`, "you label 160 of its verdicts plus 30 again within 30 days".
   Section 7: the owner labels 160 judged items blind (100 (e) answers, 60 support verdicts) within 30 days
   of delivery; the 30 re-labels come 7 days or more after. Clearer: "you label 160 judged items within 30
   days, and 30 of them again a week or more later".
2. `PREREG_ONE_PAGE.md:17`, "any spending waits for your yes in Phase 4". The record holds this only for the
   floor rule's API branch (section 5) and gives a dry run before each paid run (section 8). The page is
   stricter than the record, which is safe; the maintainer is then bound by it, the judge under "off"
   included.
3. `PREREG_ONE_PAGE.md:16` leaves out the optional GraphRAG line (USD 3.50, section 8). It is inside the cap.
4. `PREREG_ONE_PAGE.md:44`, "The tag follows at once", beside the Order paragraph (answer 3 is applied
   first). "At once" reads as "with no gold loop"; say so if a word is spare.
5. `contains` (`<repo>/src/kglab/seal.py`): with "either form counts", a needle "234" is found in "1,234" as
   written. For "gold-added" this errs toward refusal when the paraphrase holds the grouped number, and
   toward a miss only if the question holds "1,234", the gold is "234" and the paraphrase adds a bare "234".
   Remote; it touches only an owner replacement or a later draft.
6. `cmd_owner_take` numbers failures by position in the file, not by the heading's number (`_KEY_LINE`
   group 1). The same unless the owner reorders the pack.
7. `<repo>/docs/EVAL_DESIGN.md`, section 6: the new sentence leaves one line over the wrap width.

`cmd_close_e` and `cmd_owner_pack`: one printed line each, no change of behaviour; the path printed is a
path, not content. The section 6 and 7 sentences add a rule where none stood and contradict no other
sentence: 40 (e) base questions at 3 each allow the 100 items.

## 3. Verdict

**ready for the owner's question B**
