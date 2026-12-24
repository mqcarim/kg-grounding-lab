# Triage of the step 10 audit, by the maintainer (2026-12-24)

Every finding is accepted. The fixes are in the commit after `9b716fd`; the auditor's re-check of that commit
is [recheck.md](recheck.md).

| # | Severity | What was done |
|---|---|---|
| 1 | major | EVAL_DESIGN section 6 now gives the embargo seed and how it draws the embargoed projects (the round(0.2 × n) lowest SHA-256(seed, IRI) per stratum), the canaries and the probes' projects. Section 7 gives the judge's selection rule (section 1's rule for the API tiers, among models of no evaluated family or provider and not Anthropic's), the substitute (the next by the same rule), and the 160's draw: a seed, the order, the caps, the re-labels and the shuffle. `acceptance.yaml` holds the seeds, the share, the probe count and the selection rule; its test reads each from the design. A Changes row; written before any output exists, so not post hoc. |
| 2 | major | `kglab seal close-e --default` writes the manifest's status "(e) anchors final, gold not drafted (D-035: …)", once, after the pair is built; tested. Section 7's D-035 paragraph now says what happens under each answer: under the default `acceptance.yaml` takes that status before the tag; under "off", part B's code, gold prompts and dev rehearsal are committed first, and the sealed hashes, counts and `acceptance.yaml` change before the tag, after a repeat of steps 9 and 10. The CHANGELOG says step 9's file is final under the default only. |
| 3 | minor | `acceptance.yaml` gives the four `qwen2.5:3b` hashes; the test recomputes all eight from the final dev runs' manifests with `runner.frozen_sha256` and the digests in `eval/models.json`. The file states that an API tier's hashes are dated additions that differ in the model and digest only. |
| 4 | minor | The test manifest now holds counts per draft (`drafts`: rows, check codes, verdicts with their reasons). The sections 2 and (e) wording says "the model alias the session reports" instead of "a named snapshot". The facts the log does not hold are below. |
| 5 | minor | `take_verdicts` accepts only the seven codes of `paraphrase-verify.md` (and none on a pass); `take_drafts` refuses a draft a base question does not need, so draft 3 never skips draft 2. Both tested. |
| 6 | minor | `kglab seal check --split <s> [--copy <dir>]` compares every layer, the final pair (also rebuilt from the layers) and the salted list with the manifest, and a copy's files with the folder's, extra files included; counts only. Run on dev, on test and on the copy: no difference. |
| 7 | minor | EVAL_DESIGN section 2's note and H-S5 now carry the wording change (median 0.28; 3 add no word the question lacks; 7 under a tenth). "In a new order" was an inference and is withdrawn everywhere. No item redrafted (D-035). |
| 8 | minor | The header says what is checked against what, and what is frozen through the design's hash only. The test now reads `intervals.level`, `floor.rule` from the design, and every sequence from the raw text (the arms against the record, the statistic against section 4, the decisions, the selection rule, the API tiers' note); three mutations each fail it. |
| 9 | nit | Open items 5 and 6 carry closing notes. |
| 10 | nit | `contains` drops a number's group separators on both sides; `by_key` refuses a key collision; the synced-folder test matches "MEGA" only as a whole folder name. The stored check codes of every dev and test draft are unchanged under the new `contains` (recomputed: 0 differ). |
| 11 | nit | The owner-pack commands are committed with tests. A "different" verdict needs the owner's wording on a Replacement line, which must pass the deterministic checks; `build` then uses it, marked `owner_written` in the gold row, and the manifest counts it. `layout` now reads its root at call time, so a test cannot reach the real sealed folder. |

## Facts the drafting log does not hold (finding 4)

- **Times.** The log's `time` is when the maintainer logged a session, not when it ran. The order, from the
  commits: D-035 pushed in `36ce46d` (07:12:30Z); the test split materialised twice (about 11 minutes each) and
  its manifest committed in `c9121c5` (07:29:28Z) and pushed, with status "canonical" and no paraphrase
  layer; then the four sessions: the drafter (about 76 s), the verifier of draft 1 and the redraft in parallel
  (about 59 s and 6 s), the verifier of draft 2 (about 7 s), each logged on its return, so draft 2's verifier is
  logged before draft 1's.
- **Counts by reason.** Draft 1: 261 passed the checks, 3 failed on `hedge`; the verifier passed 261. Draft 2:
  3 passed the checks and the verifier. Now in the manifest's `drafts`.
- **Models.** `claude-sonnet-5-5` and `claude-haiku-5-5` are aliases as each session reported them; no dated
  snapshot is exposed to a session.
- **What each session received beyond the prompt.** Each subagent's context carried the maintainer's memory
  index and the repository's git status, as the harness adds them; the committed prompt was pasted verbatim
  with the two paths.
- **Copies.** The sessions' transcripts, which hold the test questions and paraphrases, are a third plain copy
  on the same machine, in the harness's local session folder. The questions and paraphrases were sent to
  Anthropic through this session, the channel D-033 names; the (e) questions hold no document text.
- **The scan and the copy.** `kglab seal scan --split test`: 0 overlaps against 1,512 documents, no
  person-name hit in 531 texts. `kglab seal copy`: 14 files read back; `kglab seal check --copy`: the copy
  matches the folder.

## The re-check's items (A to I), after `2411338`

All accepted, in the commit after `2411338`:
- **A, B, D, E, F, G, H (the one page).** [PREREG_ONE_PAGE.md](../../PREREG_ONE_PAGE.md) now says that "off"
  sends World Bank passages to Anthropic through this session and what follows (the 20 facts or their label,
  the paid judge, the 160 labels and 30 re-labels within 30 days); that any other answer is final, with PC2
  and H-S1 not assessed; which labels are settled (D-031, D-032, D-012) and which one the owner can change;
  that only Anthropic's terms are marked post hoc; that only the `qwen3:8b` run is free and spending waits for
  the owner; that the backup is asked for after the answers are applied, and the transcripts are a third
  copy; what "now" involves for the 40 checks, and the order in which the answers are applied.
  `close-e --default` prints the "then: copy and check" line, and `owner-pack` prints the file's path.
- **C.** EVAL_DESIGN: every SHA-256 of a list is of its parts as UTF-8 text joined by a NUL byte, lowest
  first; "3 per base question", a canonical item and its paraphrase being one question across arms; a
  shortfall of judge-negatives is filled in the same order and reported. The Changes row names D-033 step 10.
- **I.** `owner-take` refuses a second run and reports a failing replacement by the pack's item number and
  its check codes, no text. `contains` counts a number found as written or with its group separators dropped
  (comma, thin or no-break space; a plain space is not one), so no form is missed; the stored check codes of
  every dev and test draft are unchanged (recomputed: 0 differ). D-033's "a named snapshot" carries a marked
  reading. Logged for part B: verdicts are keyed by key and draft without the question's hash, which matters
  only if a base keeps its id while its question changes (not reachable now: ids hold the anchor); part B's
  code adds the hash before any (e) anchor is replaced.

## The final check's nits, after `82245d1`

The verdict is "ready for the owner's question B". Of its seven nits: 1, 3 and 4 (the one page's wording on
the labels, the optional GraphRAG line, "the tag follows with no (e) gold loop"), 6 (`owner-take` names a
failing item by its heading's number) and 7 (a wrapped line, the design re-hashed) are fixed in the next
commit. Nit 2 is kept as written: the page binds the maintainer to spend nothing without the owner's yes,
which is stricter than the record. Nit 5 is logged: `contains` finds "234" inside "1,234" as written, which
errs toward refusing a paraphrase and misses an added value only if the question holds "1,234", the gold is
"234" and a later draft adds a bare "234"; it can touch only an owner replacement or a later draft.
