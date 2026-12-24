# Ruling: D-033 step 8, materialising and sealing the test split

*Independent methodologist (Claude Fable 5.2, the maintainer's model family: this ruling is not independent
evidence, as the reviewer's standing dissent in `chair.md` section 5 says). Read-only. No test instance was
opened, no `kglab questions` or `kglab eval run` command was run, no document text was read.*

**Read:** the brief; `docs/reviews/2026-12-22-prereg-plan/` (chair, delivery, methodology); `docs/EVAL_DESIGN.md`
sections 1 (freeze text), 2, 3, 4 (the test), 7, 9 and "Changes"; `<repo>/DATA_SOURCES.md` section 2a (the file
is at the repository root, not under `docs/`); `docs/DECISIONS.md` D-001, D-027 (A1.1, A1.6), D-033, D-034;
`docs/FEASIBILITY.md` (replacement rules); `src/kglab/questions.py`, `eval/guard.py`, `eval/score.py`,
`eval/freeze.py`, `eval/runner.py` (question fields), `feasibility/surfaces.py`, `cli.py` (`_questions`);
templates `e-icr-achievement`, `e-pid-context-problem`, `f-wb-dac`; two committed dev (e) rows and one (a) row.

## 0. Four findings that change the plan

**F1. The plan edits files that `dev-freeze` hashes.** `eval/dev-freeze.json` records the SHA-256 of
`src/kglab/eval/*.py` and `src/kglab/questions.py` (`freeze.SOURCES`). Point 1 extends `questions.py`, point 3
adds `--check-paraphrases` to it, point 4 changes `eval/score.py`, and a gold-hash check would change
`eval/guard.py`. Each would make `kglab eval freeze` report "changed since dev-freeze", and EVAL_DESIGN
section 1 says "nothing changes after the `dev-freeze` commit unless marked post hoc". None of these edits is
needed. Put all step-8 code in a new module outside the hashed globs (for example `src/kglab/seal.py`, wired in
`cli.py`, which is not hashed) that imports `questions`, `score` and `guard` unchanged. `kglab eval freeze`
must still report nothing after step 8; make that a step-8 gate.

**F2. (e) replacements change the test set after "canonical now".** D-027 A1.6 and FEASIBILITY: a gold-writer's
rejection ("section not found", "slice-answerable") is a line in the committed
`data/feasibility/v1/e-replacements.jsonl`, the census is rerun (`--write --census`, `--log-change ... "D-027,
A1.6"`), and the family's next reserve instance is drawn. `questions.census()` refuses unless the census files
are as committed, so every replacement forces a new canonical file with different (e) rows. The plan's point 1
treats canonical as final and point 2 paraphrases 264 rows once. Neither holds for (e) until its gold is drafted.

**F3. An (e) question holds no document text.** The `reference` surface prints the document id, its project id
or ids and its date (D-027 A1.1; `surfaces.py`); both committed dev (e) rows confirm it. All three are in the
committed document index, which DATA_SOURCES section 2a lists as allowed. No template prints a document title.

**F4. The sealed folder is git-ignored, so the hooks do not scan it.** `kglab overlap` reads "any file git
tracks or would track". The sealed files are published after the run "once the overlap and person-name scans
pass" (chair Q4). If those scans first run after the test run, a hit forces a gold or question change after
results. They must pass on the sealed files before the tag.

## 1. Rulings on the eight points

### 1. Canonical test now: adopt with changes

Reason: chair Q5 (materialised after the freeze by a command that prints only hashes and counts) and step 8's
gate.

Changes:
1. New module, per F1. `questions.py` and `cli._questions`' refusal stay; the new command (say `kglab seal
   materialise`) calls `questions.load_pool`, `census`, `select`, `materialise` as they are.
2. Commit `.gitignore`'s `data/questions/v1/sealed/` line before the first materialisation, in its own commit.
3. **Errors must not print an instance.** `QuestionError` messages carry template ids and slot values
   (`gold()`, `_binding()`). On the test split the command catches every exception, prints the exception class
   and a count only, and writes the message to a log inside the sealed folder.
4. Add a `surfaces` field to the canonical layer (slot name to printed surface). A row's `slots` holds the
   entity id, not what the question prints (the (e) row holds `wds-...`, the question holds the id with project
   and date), so "every slot surface kept" cannot be checked from `slots`.
5. `test-questions.jsonl` rows hold exactly the runner's six fields (`runner.QUESTION_FIELDS`) plus `base_id`
   and `variant`; drop `slots` as well as `gold` and `tags` (the runner reads none of them). `test-gold.jsonl`
   holds `id`, `base_id`, `variant`, `gold`, `tags`, `slots`.
6. The canonical file is a layer, not the sealed file: its manifest entry says so, and the manifest is
   recommitted as each layer lands. Until (e) gold is settled the manifest's status reads "(e) provisional".
7. The per-item list covers the final 528 items, not the 264 canonical rows: SHA-256(salt, id, canonical JSON
   of the question row, canonical JSON of the gold row), listed sorted by hash, without ids. `--check` reads
   the existing salt; it never draws a new one. The salt is not a credential and is published with the files.
8. After any census change (F2) the command proves that every (a)–(d) and (f) row is byte-identical to the
   previous canonical file and that only (e) rows changed, printing counts.
9. The manifest commit is pushed when made. The seal is trust-only (chair, dissents); a public timestamp per
   layer is the only outside evidence of order.

### 2. Layers: adopt with changes

Reason: delivery.md section 6 (a separate layered file, or `--check --census` breaks) and EVAL_DESIGN section 4
(the test is clustered on the canonical question plus its paraphrase).

Changes:
1. Each paraphrase row carries the SHA-256 of the canonical question it was written for. The build takes a
   paraphrase only if its base id is in the current canonical file and that hash matches; rows of replaced (e)
   anchors stay in the layer as orphans and are counted.
2. The build refuses unless every base has exactly one paraphrase: 528 or nothing.
3. `<id>~p` is fine (ids already hold `|`). Paraphrase rows keep the base's `category`, `family` and `template`,
   so the few-shot family exclusion applies to them unchanged.
4. Model outputs are not reproducible. `--check` verifies layer hashes and rebuilds the final pair from the
   layers; it reruns only the canonical layer. The manifest says which is which.
5. `e-gold.jsonl` holds document id, character offsets and the fact in the lab's own words, never a copied
   passage (DATA_SOURCES 2a table).

### 3. The drafting session as a subagent: adopt with changes

Reason: EVAL_DESIGN section 2 and D-033 ("a fresh non-maintainer session with a committed prompt and a named
snapshot; a different Claude model verifies").

**Is a subagent acceptable?** Yes, under these conditions, and disclosed as "a subagent launched by the
maintainer's session":
1. Not a fork. A fork inherits the maintainer's whole context and runs on the maintainer's model; it is the
   maintainer. Use a fresh agent on another model than the maintainer's.
2. The launch prompt is the committed file verbatim plus the input and output paths, and nothing else. Its
   hash, as sent, is in the manifest. No follow-up message except the committed redraft prompt.
3. "Fresh" is not "empty": the harness gives a subagent the project's memory index and git status (this
   session received both). Say so in the drafting log. The lab's name reaches the drafter that way, so the
   deterministic "no name of the lab or its corpus" check is necessary, not a formality.
4. **Named snapshot.** The subagent tool takes a family name, not a model id. The session reports its own exact
   model id into the log; if that id is an alias with no date, the log says "alias as reported, no dated
   snapshot exposed". Do not write an id the session did not report.
5. The drafter never opens `test-canonical.jsonl`, which holds gold. The command writes a drafting input file
   with an opaque item key, the question and its surfaces, and no id, category, template, gold or tags. An id
   begins with its category, so an opaque key keeps the drafter from treating (f) differently; the instruction
   to keep every presupposition is given for all items. The verifier's input is key, question, surfaces and
   paraphrase. Neither model sees gold; "no gold string added" is deterministic only.
6. The report format is fixed in the committed prompt (counts only). If a report holds item text, the
   maintainer records a breach in the log with the count of items exposed; it is not hidden.
7. The subagents' transcripts under `<home>` are a third plain copy of the items. The log names their
   existence; the maintainer does not open them.
8. **Rehearse on dev first.** Run drafter, verifier and deterministic checks on the 66 dev questions, read the
   results (the maintainer may read dev), fix the prompts and checks, commit both prompts, and only then touch
   test. The dev paraphrases are a pipeline rehearsal: they are committed, labelled as such, and are never run
   through an arm (that would be a dev run after the freeze). After the first test item is drafted the prompts
   do not change.
9. Deterministic checks, each printing counts by reason code: every surface present verbatim; no gold value or
   label present on a token boundary unless the canonical question holds it; not identical to the canonical
   question after normalisation; none of a committed list of the lab's and the corpus's names; for (f), none of
   a committed list of hedges that cancel a presupposition ("if any", "whether", and the like). A lexical-change
   measure is reported as a distribution, not as a gate (EVAL_DESIGN section 1: paraphrases "keep a question's
   names and ids but not its other words").

**A paraphrase that fails twice.** The count stays 528, no base question is dropped or replaced, and the
maintainer writes nothing. No decision provides a replacement for (a)–(d) or (f), and (e)'s two reasons
(FEASIBILITY) do not include a paraphrase. The rule:
1. Draft, one redraft with the reason code (as planned), then one third and last draft under a committed
   "minimal" prompt (change the syntax, keep every content word's meaning).
2. A draft that fails a deterministic check is never used.
3. If the third draft passes the deterministic checks but the verifier still fails it, it is used, flagged
   `unverified` with the reason code. The count is in the manifest and beside every paraphrase result, and
   H-S5 is also printed without the flagged items (descriptive). All flagged items are offered to the owner in
   a pack of their own, apart from the 40, whose draw they do not alter.
4. If no draft of an item passes the deterministic checks, or more than 10 of 264 are flagged, step 8 stops and
   goes to a council: it is a defect in a prompt or a checker, not a reason to change the test set.

This is a new default. Log it in EVAL_DESIGN "Changes" before the tag and name it on the owner's one page
(methodology.md Q6, item 5).

### 4. The scorer reads gold from a separate file: adopt with changes

Reason: chair Q4 (`test-gold`, scorer only).

Changes:
1. Do not edit `eval/score.py` (F1). A wrapper in the new module calls `score.checked_questions` on the
   questions file, joins gold by id in memory, and calls `score.score_run` and `score.summary` unchanged.
2. The join refuses unless the two files hold the same ids, each once.
3. `guard.py` checks only `sealed.test_questions`. `acceptance.yaml` also gives `sealed.test_gold` and
   `sealed.test_gold_sha256`, and the wrapper refuses a test score unless the gold file has that hash, reading
   the keys with `guard.flat_keys`. `guard.py` is not edited.
4. The wrapper's output keeps `base_id` and `variant`: section 4's test needs the cluster, H-S5 the variant.
5. Tests use synthetic fixtures. CI has no sealed file, so step 9's acceptance test checks hashes and counts
   against the manifest and skips, by name, what needs the files.

### 5. The second copy: adopt with changes

Reason: chair Q4 ("a second copy outside the working tree (the encrypted backup) before the tag") and "integrity,
not secrecy".

**Must it be encrypted now?** No. Nothing in the sealed folder is secret or local-use: (a)–(d) and (f) derive
from public files, (e) questions hold public metadata (F3), and (e) gold holds offsets and the lab's own words.
The maintainer must not create or hold a key: that is a secret the owner did not issue, and a lost key destroys
the copy. "The encrypted backup" names where the owner keeps it, and only the owner can put it there.

Changes:
1. Copy plain, then re-hash every file of the copy against the manifest and record the result.
2. The folder must not be inside a cloud-synced directory. A home folder on this platform is often synced;
   copying there would send the files to a third party without the owner's word. Check, and choose a path that
   is not synced.
3. Copy after each layer, not once. The canonical layer can be regenerated; the paraphrases, (e) gold and the
   salt cannot.
4. The log and the one page say: "second copy: plain, same machine, not yet in the owner's encrypted backup".
   A same-machine copy does not survive the disk. Question B asks the owner to copy it, with one command that
   verifies the hashes. If the owner does not, the tag's summary keeps the sentence.

### 6. The owner's 40-paraphrase check: adopt with changes

Reason: EVAL_DESIGN section 9, "Defaults for the paraphrase and (e) checks".

Changes:
1. The draw rule and its seed are committed before the first test paraphrase exists: the 40 lowest of
   SHA-256(seed, base id) over the final 264.
2. The pack is built only when the paraphrase layer is final (after (e) replacements), so it cannot hold an
   orphan.
3. A rejected paraphrase is redrafted by the same pipeline, or replaced by the owner's own wording, recorded as
   owner-written. The maintainer does not edit one by hand.
4. Thresholds and labels are section 9's, unchanged. The (e) span pack shows document text and so is local
   only, by the same command.

### 7. (e) test gold waits: adopt with changes

Reason: D-033 ("No (e) drafting starts before that confirmation"); chair section 3 ("no model is pulled as a
workaround").

**Do the (e) paraphrases need the privacy answer?** No. By F3 the drafter is sent a frame the lab wrote and a
document id, project id and date from the committed index: no local-use text (DATA_SOURCES 2a). The owner's
answer 1 covers who drafts paraphrases; answer 2 and the confirmation concern sending document text, which
this does not. Condition: the (e) drafting input comes from the canonical layer alone, and the drafter opens
no file under the document cache.

**But order matters (F2).** Paraphrase the current 40 (e) rows with the rest; after each replacement, paraphrase
the new anchors in a further logged session. Orphans stay in the layer, counted.

**The (e) gold loop**, once the owner confirms: a command gives the gold-writer the anchors the ladder selects
with earlier lines applied (D-027 A1.6), appends rejections to `e-replacements.jsonl`, reruns the census and
repeats. The one-line justification is the gold-writer's own words; the file is tracked, so the overlap hook
reads it. After every census rerun: `kglab questions --split dev --check` unchanged and `kglab eval freeze`
silent, or stop (a test replacement that moved dev would be a change after the freeze). If (e) ends below 40,
the totals change with `table.json` and that is logged as an outcome of A1.6. The drafting sessions send no
feedback or rating (DATA_SOURCES, the channel's condition).

**If the owner never answers.** The tag needs the owner's yes in any case (step 11), so put the confirmation on
the one page as its own closed item, before B1. If the owner gives B1's yes and leaves the confirmation
unanswered or answers "on" or "don't know":
1. (e) gold is not drafted, no (e) anchor is replaced, and no other model drafts it. The only local models are
   the evaluated ones, and "no evaluated model sees test items before the run" (chair Q2).
2. The 40 (e) questions and their paraphrases stay in the sealed file (528 items) and are run; the screen
   applies; withheld items are reported.
3. (e) is registered as "not assessed (gold not drafted: no confirmation that local-use text may be sent)", and
   C4 and C5 are computed on (a)–(d) only, n = 200: the path section 7 already registers for an unvalidated
   judge. The judge sample's 100 (e) items are not drawn.
4. (e)'s scope sentence ("its body confirmed by the gold-writer", section 2) is marked as not met.
5. Gold drafted after the tag is post hoc and exploratory, never confirmatory, and replaces no anchor.

This is a new default that can move C4 and C5. It must be logged in EVAL_DESIGN "Changes" and in a DECISIONS
entry before the tag, and named on the one page, so that the choice cannot follow the results. I would have a
council adopt it, since it is the same kind of rule as D-033's judge default, which took two of three members.

### 8. Breaches of D-033, EVAL_DESIGN, the seal or the hard rules

- F1 is the one breach in the plan as written: edits to frozen files. Fixed by the new module.
- F2 and F4 are gaps, not breaches. Fixed above and below.
- Public data only: holds. No secrets: holds if no key is made (point 5). Never quote document text: holds if
  the sealed files and `e-replacements.jsonl` pass the overlap scan.
- No labelling without the owner's yes: answer 1 covers drafting paraphrases and (e) gold; verification by a
  second Claude model is D-033's own text. Sending chunks is not covered until the confirmation.
- "The maintainer sees only counts and hashes": holds with point 1 item 3 and point 3 items 5 to 7.

## 2. What the plan misses

1. **Scans before the tag (F4).** Run the 12-word overlap check and the person-name scan on every sealed file
   and layer, by explicit path, printing counts. A hit is fixed through the drafting pipeline before the tag.
2. **"No gold string" again for (e)** once (e) gold exists: no (e) question or paraphrase holds a rating,
   category or value the graph holds for the project (D-025, section 2).
3. **The drafting log's fields:** per session the time, the role, the model id as the session reported it, the
   prompt hash as sent, input and output hashes, counts by reason code, and any breach. No item text.
4. **Disclosure line in the manifest:** "AI-drafted, Claude family, the maintainer's family; drafter and
   verifier were subagents launched by the maintainer's session".
5. **Batching.** The committed prompt fixes the batch size and order (file order), so the session cannot
   choose which items share a context.
6. **`acceptance.yaml` (step 9)** reads the totals from `table.json` after the last census, and carries both
   sealed hashes.
7. **Step 8 is "done" in two parts.** Part A, now: canonical, paraphrases, checks, second copy, manifest. Part
   B, on the owner's confirmation or its default: (e) gold, replacements, the last paraphrases, the final pair.
   Step 9 cannot close before part B or its default.

## 3. Build list, in order

1. Commit the `.gitignore` line for the sealed folder; commit the draw rule and seed for the 40.
2. Write the new module and its commands (materialise, build, check-paraphrases, score wrapper, copy, scans),
   with synthetic-fixture tests; no edit to `questions.py` or any `eval/*.py`. Gate: `kglab eval freeze` silent.
3. Write both drafting prompts and the minimal prompt; rehearse drafter, verifier and checks on dev; commit the
   prompts, the rehearsal output (labelled, never run) and the fails-twice rule.
4. Log the two new defaults (fails-twice; (e) not drafted) in EVAL_DESIGN "Changes" and DECISIONS, by council.
5. Materialise the canonical layer; double run with `--check`; commit and push the manifest ("(e) provisional").
6. Draft, verify and check the 264 paraphrases; hash the layer into the manifest; write the log; copy.
7. Build the provisional 528-item pair; run the overlap and person-name scans on the sealed folder.
8. Put the confirmation, the 40-pair pack, the flagged pack and the backup request on the owner's page.
9. On the confirmation: the (e) gold loop with replacements, dev and freeze checks after each census, new
   (e) paraphrases, the 20-span pack. Without it: the registered default.
10. Final build, scans, `--check --census`, second copy verified, manifest committed and pushed; then step 9.
