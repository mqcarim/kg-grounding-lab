# Audit: D-033 step 10, before the owner's question B and the tag `prereg-v1`

*Auditor: Claude Fable 5.2, the maintainer's model family. This audit is not independent evidence (the
reviewer's standing dissent, `chair.md` section 5). Read-only: no file edited, nothing committed, no `kglab
seal`, `kglab questions` or `kglab eval run` command. Nothing under `<repo>/data/questions/v1/sealed/` or its
copy was opened, listed or hashed; no World Bank document text was read.*

**Audited:** `907fd40..HEAD` (`9b716fd`), as committed. Tests were run on a `git archive HEAD` export in
`<scratch>/step10/head`, which holds no sealed file.

## Verdict: ready after fixes

No blocker. Two major findings must be fixed or logged before question B is put; the rest are small. Counts:
blocker 0, major 2, minor 6, nit 3.

## Findings

**1. Major. Three things the chair's Q1 says the tag freezes are not in the frozen text.**
`<repo>/docs/reviews/2026-12-22-prereg-plan/chair.md:18-21` requires "the judge's selection rule, substitute
rule and sampling seed" and section 6 "with the embargo seed".
- `<repo>/docs/EVAL_DESIGN.md:575` says the tag freezes section 6 "with the embargo seed"; line 583 says only
  "a seeded `embargoed` flag". No seed value exists in the design, DECISIONS or `acceptance.yaml`.
- Section 7 (`EVAL_DESIGN.md:616-648`): the judge is "a mid-tier API model from a different family and
  provider"; no rule picks it among such models. "One substitute judge is tried" names no rule. The 160-item
  sample has strata but no draw rule and no seed.
- `<repo>/acceptance.yaml:85-92` holds the judge's thresholds only.

The sample is drawn after outputs exist, so an unregistered draw can follow the results. Fix before the tag
(then it is not post hoc): write the embargo seed, the judge's selection and substitute rules (for example
section 1's cheapest-by-list-price rule, then the next by the same rule) and the sample's draw rule and seed
into sections 6 and 7; mirror them in `acceptance.yaml` with tests; add a Changes row; re-hash.

**2. Major. The state the tag needs cannot be reached from the committed code, and what is frozen is still
provisional.**
- `<repo>/src/kglab/seal.py:551-558` hard-codes the test status as "...; (e) gold provisional".
  `acceptance.yaml:126` and `tests/test_acceptance.py:146` carry it. D-035 item 4 says the manifest reads
  "(e) anchors final, gold not drafted" under the default. No code writes that.
- Under "off", the (e) gold loop replaces anchors. Then `sealed.canonical_sha256`, both sealed hashes, the
  salted list, perhaps `counts.test.e` and the n of C4 and C5 change after the owner's yes and after this
  audit. Nothing for part B is committed: no gold prompts, no gold checks, no stop at 4 of 40, no second "no
  gold string" pass for (e) (ruling, section 2 item 2; `gold_strings` returns nothing for an (e) row today),
  and the person-name scan (`seal.py:766-768`) reads questions and paraphrases only, not gold facts.
- The ruling (section 2 item 7) says step 9 cannot close before part B or its default; the commit and
  CHANGELOG present step 9 as done.

Fix: add the default's status transition with a test; say on the one page which `acceptance.yaml` values are
final under each answer; log that under "off" part B's code, prompts and rehearsal get a re-check of steps 9
and 10 before the tag.

**3. Minor. Only the primary model can ever pass the guard.** `acceptance.yaml:107-115` gives
`frozen.<arm>.qwen3-8b` only. `guard.frozen_problem` (`<repo>/src/kglab/eval/guard.py:220-222`) refuses every
other model. `EVAL_DESIGN.md:309-311` registers test runs of `qwen2.5:3b` (pinned in `eval/models.json`) and
two API tiers. Each needs an edit of `acceptance.yaml` after the tag, which the file's header calls post hoc.
Fix: add the four `qwen2-5-3b` hashes now (`runner.frozen_for`, no run needed), and state in the file that an
API tier's hashes are dated additions that differ from the frozen ones in the model and digest only.

**4. Minor. The step 8 record lacks what the ruling asks of it.**
`<repo>/data/questions/v1/test-drafting-log.jsonl`:
- No counts by reason code (ruling 2.3). "3 failed on `hedge`" is in prose only. (261 of 261 and 3 of 3 do
  follow from the layer row counts and `final.unverified = 0`.)
- `time` is not the session's time: the four entries span 85 seconds (07:33:20Z to 07:34:45Z) and the
  verifier of draft 2 is logged before the verifier of draft 1. All four are within 5 min 17 s of the
  manifest commit `c9121c5` (07:29:28Z), and two census runs "of about 11 minutes" (`seal.py:219`) sit in
  the 17 minutes after `36ce46d` (07:12:30Z). The order claims ("before any test row", "pushed before any
  drafting") therefore rest on the maintainer's word. `c9121c5`'s manifest does show status "canonical", no
  paraphrase layer and the final prompt hashes.
- `model_as_reported` is an alias (`claude-sonnet-5-5`, `claude-haiku-5-5`). Ruling 3.4 asks the log to say
  "alias as reported, no dated snapshot exposed"; `EVAL_DESIGN.md:340` still says "a named snapshot".
- Not said: that the subagents received the memory index and git status (3.3); that their transcripts are a
  third plain copy (3.7); the scan's result (F4) and the copy's read-back (5.1), which are in CHANGELOG prose
  only.

Fix: one dated note in `docs/reviews/2026-12-24-step8/README.md` and on the one page, with the real times
(materialise start and end, push, each session), the reason counts and the four statements; correct "named
snapshot" in section 2 with a Changes row.

**5. Minor. A verifier's reason is not checked against the code list.** `seal.py:358` takes any string. It
goes to the next draft's input (`seal.py:633`) and, for a flagged item, into the committed manifest
(`seal.py:503-505`). A verifier that wrote a sentence could put test text in a public file. Nothing leaked
(no item is flagged). Fix: accept the seven codes of `paraphrase-verify.md`, else refuse. Also `take_drafts`
(`seal.py:311-342`) takes draft n for a key that does not need it, so draft 3 can skip draft 2; refuse it.

**6. Minor. No command checks the sealed layers or a copy against the manifest.** `materialise --check`
(`seal.py:593-602`) compares the canonical layer only. Ruling 2.4 asks that it verify every layer's hash and
rebuild the pair from the layers. `copy_sealed` (`seal.py:531-542`) reads back against the source file, not
the manifest (ruling 5.1), and leaves old files in the target. Ruling 5.4 promises the owner "one command
that verifies the hashes" for the backup; there is none. Fix: `kglab seal check [--copy <dir>]`, counts only,
its result recorded; run it before B.

**7. Minor. The weak paraphrases are disclosed outside the design.** `final.lexical_change`: 3 at 0, 7 below
0.10. `EVAL_DESIGN.md:288` says paraphrases keep names and ids "but not its other words". The disclosure is
in CHANGELOG, the step 8 README and the manifest, not in EVAL_DESIGN or beside H-S5. "In a new order" is an
inference: a change of 0 means no word was added, which a deletion also gives, and the maintainer saw counts
only. Fix: say "add no word the question lacks"; add a section 4 line that H-S5 is printed with this
distribution; name it on the one page. Redraft nothing (D-035).

**8. Minor. `acceptance.yaml` states values its test does not read.** The header (`acceptance.yaml:4`) says
"every value". Not read: `intervals.level` (line 81); every sequence (`primary.arms`, `confirmatory.statistic`,
`design.decisions`, `post_hoc`), which `flat_keys` skips by design, so `tests/test_acceptance.py:88` checks
the design against a constant, not the file; `floor.rule` against a constant (line 113); `dev_freeze.commit`
when the tag is absent (line 124). Section 9's thresholds, D-035's limits and the owner-check seed are frozen
through the design's hash and the manifest only; say so in the header. Fix: check the raw text of the
sequences, assert the level, correct the header.

**9. Nit.** `EVAL_DESIGN.md:780-781`: open items 5 and 6 carry no closing note, though the floor is measured
and the embedding runtime recorded.

**10. Nit.** `seal.py`: `contains` misses a number written another way ("1,234" against "1234"); `by_key`
(line 307) would merge two rows on a key collision without an error; `SYNCED`'s "mega" matches any folder
name that holds it.

**11. Nit.** During the audit the working tree gained uncommitted edits to `src/kglab/seal.py` and
`tests/test_seal.py` (owner-pack commands). They are outside this audit. Before B: commit them, rerun the
tests from a clean tree, and note that a "different" verdict has no path yet (section 9: redraft or the
owner's wording, before the tag).

## Checked and found sound

- **Tests (HEAD export):** `tests/test_acceptance.py` and `tests/test_seal.py`, 30 passed, 1 skipped (the
  on-disk hash test; I did not run it against the sealed files, so "the files on disk have the registered
  hashes" and "the copy is current" are not verified by me). `uv run kglab eval freeze`: "the code gives
  every value of dev-freeze.json", exit 0. `seal.py` is outside the record, as ruling F1 requires.
- **`guard.flat_keys` on `acceptance.yaml`:** 74 keys, none twice; the trailing comments and the wrapped
  sequence item parse as meant. `seal_problem` finds both sealed keys; `frozen_key` gives the four names the
  file uses; the four hashes equal `eval/dev-freeze.json`'s `test_frozen_sha256`.
- **Counts:** `table.json` S0, the manifest and `acceptance.yaml` agree: 40, 60, 40, 60, 40, 24; 264; 528;
  dev 66; 71 families, at most 8 instances each. The salted list has 528 distinct sorted hashes. The
  manifest's log equals the committed log file. Its four prompt hashes equal the files, unchanged since
  `36ce46d`.
- **The dev rehearsal reproduces from HEAD's code:** the manifest, the 132-row pair, input 1 and every check
  code, byte for byte; the canonical rows equal `dev.jsonl`. Inputs hold key, question and surfaces only;
  the verifier's adds the paraphrase. Question rows hold the runner's six fields, `base_id` and `variant`;
  gold rows hold the six fields the ruling names.
- **`choose`** follows D-035: first draft passing checks and verifier; else, after three drafts, the last
  passing the checks, flagged with the reason; else stop. `cmd_build` refuses a stop, more than 10 flags, or
  any base without a paraphrase. Orphans are dropped by the question hash.
- **Printing on test:** every command prints counts and hashes; `run_command` prints an error's class only
  and writes its text inside the sealed folder.
- **`score_with_gold`:** on test it refuses a gold file without the registered hash, refuses ids that
  differ or repeat, leaves `score.py` unedited and keeps `base_id` and `variant`.
- **The owner's draw:** seed and rule committed in `36ce46d` and in `c9121c5`'s manifest, before any
  paraphrase layer.
- **Disclosures the brief asks about** are all in the record: the three zero-change paraphrases, the
  discarded first rehearsal, the verifier's 264 of 264. Nothing is disclosed that should not be: the
  test manifest and log hold counts, hashes, family names and the draw rule only.
- CHANGELOG and README figures match the files.

## Before step 11 can be asked

1. Findings 1 and 2 fixed or logged; 3 to 8 fixed or logged; a clean tree.
2. The one page, from the record: 264 and 528; floor 0.78; runtime about 9.8 hours; the change table; the
   default labels. Its own item before B1: is "Help improve Claude" off (D-035), with what each answer does
   to (e), C4, C5 and the sealed hashes. B2: the 40 paraphrases now or the label; the 20 spans can only come
   after the gold loop and before the tag. The backup request with its check command, and the sentence
   "second copy: plain, same machine, not yet in the owner's encrypted backup". D-035's three defaults. The
   weak paraphrases. Post hoc: Anthropic's terms recorded after the earlier processing; the coder branch
   skipped; model aliases, no dated snapshot. No flagged pack (none flagged).
3. Not a finding: no code yet computes section 4's test; it is registered as text.
