# Brief: D-033 step 8 (materialise and seal the test split), the maintainer's implementation plan

Repo: `<repo>` (public). State: `dev-freeze` tagged at `18fff2d`; the SPARQL floor measured once (39 of 50
valid, `907fd40`). Next is step 8 of D-033's plan (`docs/reviews/2026-12-22-prereg-plan/chair.md`, section 2):
"Materialise test; (e) test gold and paraphrases drafted in the isolated session; replacements through the
ladder, in a layered file. Done means: validators pass; the maintainer sees only counts and hashes; second
copy made. Gate: `--check --census`." The seal (chair.md Q4): integrity, not secrecy; two git-ignored files,
`test-questions` (runner only) and `test-gold` (scorer only), canonical JSONL; committed at the tag: both
SHA-256s, a salted per-item hash list, counts by category and family, the dev file in full, the generator,
prompt hashes and a text-free drafting log; a second copy outside the working tree (the encrypted backup)
before the tag; a resume rule and a run-once ledger (built: `src/kglab/eval/guard.py`); published after the
run once the overlap and person-name scans pass. EVAL_DESIGN section 2 (`docs/EVAL_DESIGN.md`, "Paraphrases"):
one paraphrase per test question, written by a model not evaluated (Claude family, fresh non-maintainer
session, committed prompt, named snapshot), verified by a different Claude model and by deterministic checks
(every slot surface kept, no gold string added, an (f) presupposition kept, no name of the lab or its corpus);
the owner checks 40 (default labels if not done, section 9 "Defaults for the paraphrase and (e) checks").

Facts: test is 264 base questions under S0 (a 40, b 60, c 40, d 60, e 40, f 24), 528 items with paraphrases.
Dev was materialised by `kglab questions --split dev` (`src/kglab/questions.py`, `dev_files`), which reruns
the frozen census in memory and refuses unless it writes the committed census files; dev rows carry `id,
split, category, family, template, slots, tags, question, gold`; dev (e) rows have gold `{"status": ...,
"type": ...}` and no answer (their gold is undrafted; (e) is unscored on dev). `kglab questions --split test`
now refuses ("materialised after the dev-freeze commit"). The scorer (`src/kglab/eval/score.py`, `kglab eval
score --questions`) reads gold from the questions file. The test-split guard checks `acceptance.yaml`'s
`sealed.test_questions` path and SHA-256 and the questions file the run reads. The maintainer (this session,
Opus 5.5) wrote the template pool and has seen it all; it has not seen any test instance.

Owner's standing answers: D-033 question A answered "1 yes" (a non-evaluated Claude model drafts (e) gold and
paraphrases), "2 Max off" read as: no chunk of World Bank document text goes to a drafting session until the
owner confirms, in their own words, that "Help improve Claude" is off: **not yet confirmed**. The owner is
away and has said: keep going, decide with Fable and a council, leave only what cannot be done for the end.

## The plan (rule on each; change what is wrong)

1. **Canonical test now.** `kglab questions --split test` reruns the census as dev does and writes, under a
   git-ignored `data/questions/v1/sealed/`: `test-canonical.jsonl` (the 264 rows as dev's, gold included; the
   generator's own output, a layer) and from it `test-questions.jsonl` (no `gold`, no `tags`) and
   `test-gold.jsonl` (`id`, `gold`, `tags`). Committed: `data/questions/v1/test-manifest.json` with each sealed
   file's SHA-256, counts by category and family, and a salted per-item list (SHA-256 of salt + canonical row;
   the 32-byte salt in the sealed folder, published with the files after the run). The command prints counts
   and hashes only; `--check` reruns and compares with the manifest (the double run). (e) rows go in as dev's
   do, without drafted gold.
2. **Layers.** `paraphrases.jsonl` (264 rows: `id`, `paraphrase`) and `e-gold.jsonl` (40 rows) are layer
   files in the sealed folder, each hashed into the manifest when made. `test-questions.jsonl` is rebuilt
   deterministically from canonical + paraphrase layer: 528 rows, each with `base_id` and `variant`
   (`canonical` | `paraphrase`), paraphrase ids `<id>~p`; `test-gold.jsonl` likewise (a paraphrase shares its
   base's gold). The final pair's hashes go into `acceptance.yaml` (step 9).
3. **The isolated drafting session = a subagent** the maintainer launches with a fresh context and a
   committed prompt (`eval/drafting/paraphrase.md`, its hash in the manifest), model Sonnet 5.5
   (`claude-sonnet-5-5`, named), which reads `test-canonical.jsonl`'s `question` and `slots` only, writes
   `paraphrases.jsonl` itself, and reports counts only; the maintainer never opens the sealed files or the
   subagent's transcript, and writes a text-free drafting log (time, model, counts, hashes). The verifier is
   a second fresh subagent on a different model (Haiku 5.5, `claude-haiku-5-5`), with its own committed
   prompt, writing `paraphrase-verdicts.jsonl` (id, pass/fail, reason code); failures are redrafted once by
   the drafter with the reason code, then dropped to... (rule: what if a paraphrase fails twice?). The
   deterministic checks run in `kglab questions --check-paraphrases`, printing counts. Is a subagent of the
   maintainer's session an acceptable "fresh non-maintainer session"? It is disclosed either way.
4. **The scorer reads gold from a separate file** (`kglab eval score --questions <test-questions> --gold
   <test-gold>`); dev keeps its single file. The runner never opens `test-gold.jsonl`.
5. **The second copy**: the sealed folder copied, with its hashes, to a folder outside the working tree on the
   same machine (`<home>/kg-grounding-seal/`), plain, since the seal is integrity not secrecy; the owner can
   copy it to their encrypted backup at the end. Or must it be encrypted now, and how without a key the
   maintainer would hold?
6. **The owner's 40-paraphrase check**: a local pack (git-ignored `labels/`) of 40 pairs drawn by a fixed
   hash rule, offered once before the tag; the maintainer does not read it.
7. **(e) test gold** waits for the owner's privacy answer (it needs World Bank chunks in a drafting session).
   Question: do the (e) paraphrases (question text only: templates filled with slots) need that answer too?
   Check `docs/DATA_SOURCES.md` (section 2a, what is local-use) and an (e) template under
   `eval/templates/e/` for what an (e) question's slots hold (a document id or title?). And: if the owner never
   answers, what is (e)'s fallback at the tag?
8. Anything in the plan that breaks D-033, EVAL_DESIGN, the seal or the hard rules (public data only; no
   labelling without the owner's yes, which A1 gave for paraphrases and (e) gold; no secrets; never quote
   World Bank document text).
