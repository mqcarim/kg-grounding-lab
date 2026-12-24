# Council brief: two defaults for D-033 step 8, before the tag `prereg-v1`

Repo `<repo>` (public): a pre-registered comparison of four QA arms over a development-finance knowledge
graph. `dev-freeze` is tagged; the SPARQL floor is measured. Step 8 materialises and seals the test split (264
base questions under S0: a 40, b 60, c 40, d 60, e 40, f 24; 528 items with one paraphrase each). An
independent methodologist (Fable 5.2) ruled on the maintainer's step 8 plan (`<scratch>/step8/ruling.md`, to
be committed under `docs/reviews/2026-12-24-step8/`) and named two new defaults that must be logged before the
tag because the choice could otherwise follow the results. You are asked to adopt, amend or reject each.

Read: the ruling (sections 1.3 "A paraphrase that fails twice" and 1.7 "If the owner never answers");
`docs/EVAL_DESIGN.md` sections 2 ("Paraphrases"), 4 (C4, C5, H-S5, the test), 7 (judge validation, its
failure path) and 9 ("Defaults for the paraphrase and (e) checks"); `docs/DECISIONS.md` D-001 (item 9),
D-027, D-033, D-034; `docs/reviews/2026-12-22-prereg-plan/chair.md`.

Facts:
- The paraphrase pipeline (`src/kglab/seal.py`, `eval/drafting/*.md`): a drafter subagent (Sonnet 5.5) and a
  verifier subagent (Haiku 5.5), committed prompts, deterministic checks (empty, unchanged, surface-missing,
  gold-added, lab-name, hedge); up to three drafts (draft, redraft with reason codes, a "minimal" syntax-only
  draft). It is being rehearsed on dev now.
- (e) gold drafting sends World Bank document text (local-use) to a Claude drafting session. D-001 item 9 and
  the owner's answer to D-033's question A2 ("Max off"): no chunk goes to a drafting session until the owner
  confirms, in their own words, that "Help improve Claude" is off. The owner has not answered yet and is away;
  they have delegated decisions to councils and Fable, and will act at the end on what only they can do. The
  tag `prereg-v1` itself needs the owner's explicit yes on a one-page summary (step 11).

## Default 1: a paraphrase that fails twice (ruling 1.3)

Proposed: never drop or replace the base question, never shrink 528, the maintainer writes none. Draft 1,
redraft 2 with the reason codes, then a third and last draft under the committed minimal prompt. A draft that
fails a deterministic check is never used. A third draft that passes the deterministic checks but not the
verifier is used, flagged `unverified`; the count is in the manifest and beside every paraphrase result, H-S5
is also printed without flagged items (descriptive), and flagged items go to the owner in a pack of their own.
If any item has no draft passing the deterministic checks, or more than 10 of 264 are flagged, step 8 stops
for a council.

## Default 2: (e) if the owner never confirms (ruling 1.7)

Proposed: put the confirmation on the tag's one page as its own item. If the owner gives the tag's yes but
not the confirmation (unanswered, "on" or "don't know"): (e) gold is not drafted, no (e) anchor is replaced,
no other model drafts it; the 40 (e) questions and their paraphrases stay in the sealed file and are run, the
screen applies and withheld items are reported; (e) is "not assessed (gold not drafted: no confirmation that
local-use text may be sent)"; C4 and C5 are computed on (a)–(d) only, n = 200 (the path section 7 already
registers for an unvalidated judge); the judge sample's (e) items are not drawn; (e)'s scope sentence is
marked not met; gold drafted after the tag is post hoc and exploratory only.

## Your answer

For each default: adopt, amend (exact wording) or reject (what instead), with the reason tied to a committed
document; and any third default the step needs that neither names. Under 600 words.
