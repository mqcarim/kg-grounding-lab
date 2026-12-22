# Sceptical reviewer (Claude Sonnet 5.5), written blind

*The member's reply, as returned. It read the brief, EVAL_DESIGN lines 50–90 and 340–367, and the D-031/D-032
headers; it did not re-read D-001 or DATA_SOURCES, so its answer to question 2 rests on the brief's quotation.*

**Q1. Scope.** The plan is incomplete. Add four items and define "closed" for each.
- Leakage build (section 6): build it, or the plan says in writing that it is deferred. If it is skipped, the
  tag freezes a design whose probes were never built. Closed: the probe set exists and is hashed, with its
  canary checks run on dev.
- Judge-validation sample: the 160 items follow the test run, so only the rule must be frozen now. Closed: the
  sampling rule and the item-selection seed are in `acceptance.yaml`.
- GraphRAG: closed means the cut-order text is kept; state "dropped unless budget allows", fixed in advance.
- Dev-contamination guard: the maintainer sees the dev set while building arms. Closed: a stated rule that no
  template, surface or prompt changes after the floor measurement.

Item 8 is a doc line and is fine. Item 7 is partial, as drafted. Cost: 1 to 2 days.

**Q2. Who drafts (e) gold and paraphrases.** I disagree with the draft. A non-evaluated Claude model is not
independent of the maintainer, only of the evaluated arms; it is the same family grading its own homework.
Recording Anthropic's terms satisfies D-001 item 9's letter, not the family-bias objection, and the plan must
not present it as doing so. A local non-evaluated model would mean pulling onto the owner's Ollama, which is
not available without the owner's word. Recommended: Claude drafts, disclosed everywhere as "drafted by a
Claude-family model, maintainer family"; a second, different model checks each paraphrase for semantic drift
(an evaluated local model may do this only as a flagging check, never as author); increase the owner sample or
label the residual unverified. Claude-style phrasing may also bias results; name it as a limitation. Record
the terms (URL, date, quoted clauses) and commit them before any local-use chunk is sent. Cost: about an hour
for the terms; some local inference; a weaker claim.

**Q3. Owner checks.** A default with a label is acceptable, but as a marked post-hoc rule, "applied under
standing delegation, reversible", never "the owner approved the default". If the checks are not done by the
tag: "model-drafted, owner-unchecked"; claims on (e) and paraphrase sensitivity are descriptive, or carry that
label. If the owner later finds problems, the items are excluded or re-flagged, stated now. Do not batch them
silently at the end: ask once before the tag (about an hour of the owner's time). The 160 judge items need no
default now. Cost: demoted claims if the owner skips the checks.

**Q4. Sealed test file.** Seal test questions, gold and paraphrases outside git. Commit at the tag: the
file's SHA-256; counts per category and family; the dev file in full; the generator seed, template hashes and
the frozen-deal hash, so the file is re-derivable. (e) gold: IDs, offsets and hashes only, never text. Risks:
the seal is trust-only (record an access log or state the limit); "run once" needs a pre-stated resume rule
for a crash; keep a second copy and its hash outside the working tree, for example with the owner. Cost: small.

**Q5. Order and gates.** Mostly right. Dev-only runs are allowed before the tag (arms, floor, dry runs);
anything from dev that changes the design goes into the acceptance file before the audit. Run the floor once;
if the arms are rebuilt, it is measured again, stated before the measurement. Gate each step with an
independent check, not self-review. Before the tag the owner sees the acceptance file, the audit, the sealed
hash, the two checks and the default labels; "I approve all" is a general delegation, so ask for one explicit
yes to the frozen acceptance file. The paid runs are a separate, explicit ask. Cost: one pause for the owner.

**Q6. Criterion changes.** `acceptance.yaml` must be a pure transcription; any differing number is marked post
hoc. S0's counts and (f)'s 24/40, "not assessed", go in as stated. D-031 and D-032 stay marked and cited in
the tag notes. "Gold reads only `none` or `registry-exact`" is a scenario effect, not a design choice; mark it
so. The paraphrase and (e) fallbacks are marked deviations. Do not change families, seeds or the dev/test
assignment after seeing dev results. Cost: one deviation table in the tag notes.
