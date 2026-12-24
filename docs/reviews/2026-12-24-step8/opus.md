# Council answer (Claude Opus 5.5): two step-8 defaults

*Read-only. The maintainer's family, so not independent evidence (chair, section 5).*

## Default 1, a paraphrase that fails twice: adopt with three amendments

Reason: 528 is registered (EVAL_DESIGN section 2, `table.json`). Section 4 clusters each test on the canonical
question plus its paraphrase, so dropping an item or reusing the canonical changes n. D-033 gives drafting to
a non-maintainer session. No decision allows a replacement except (e)'s two reasons (D-027 A1.6).

1. *Which draft is used.* The rule has a gap: draft 1 passes the deterministic checks but fails the verifier,
   and drafts 2 and 3 fail the deterministic checks. Wording: "The first draft that passes the deterministic
   checks and the verifier is used. If none does, the last draft that passes the deterministic checks is
   used, flagged `unverified` with the verifier's reason code."
2. *What the council may do.* The prompts are frozen once the first test item is drafted (ruling 1.3 item 8).
   Add: "The council may change a prompt or checker only after a new dev rehearsal. The whole test
   paraphrase layer is then redrafted; no item is redrafted alone. Flags are counted over the final 264;
   orphans are counted apart." A selective redraft would choose with failures known.
3. *Reporting.* "The flagged pack is separate from section 9's 40 and its threshold. Before the tag, an item
   the owner rejects is handled as in ruling 1.6 item 3. If the pack is not returned, the flag stays. C1–C5
   are also printed without base questions whose paraphrase is flagged: descriptive, no p-value, as D-034
   does for withheld items."

## Default 2, (e) if the owner never confirms: adopt with two amendments

Reason: D-001 item 9 and D-033 ("No (e) drafting starts before that confirmation"; "Max off" is the
maintainer's reading, not the owner's words). Chair section 3: drafting stops on "on" or "don't know", and "no
model is pulled as a workaround". Chair Q2: no evaluated model sees test items. The result copies section 7's
registered failure path, so it adds no new kind of outcome.

1. *Name every statistic that reads (e) gold.* "PC1 is computed on (a)–(d). PC2 and H-S1 are not assessed.
   H-S6 is computed on (b)–(d). The memorisation sensitivity analysis leaves out (e). The 100 (e) correctness
   items are not drawn. The 60 support items and their re-labels stay as registered, because support needs no
   gold. Withheld counts (D-034) are reported as registered."
2. *End the provisional state.* "The (e) rows stay as the current census drew them. The manifest's status
   becomes '(e) anchors final, gold not drafted', which completes step 8 part B. The one page says that 'Max
   off' is a reading, not a confirmation, and names where the setting is."

## Third default: (e) gold that fails verification

A failed verification is not a FEASIBILITY replacement reason, so without a rule the maintainer decides:

"(e) gold follows Default 1's three drafts. A gold-writer rejection for 'section not found' or
'slice-answerable' is a replacement (A1.6), never a failure. A draft that fails a deterministic check is never
used. Otherwise the last draft that passes them is used, flagged `unverified`. (e) results are also printed
without flagged items (descriptive), and flagged spans go to the owner apart from the 20. If an anchor has no
draft that passes the deterministic checks, or more than 4 of 40 are flagged (section 9's 10%), step 8 stops
for a council under amendment 2 above."

Log all three in EVAL_DESIGN "Changes" and DECISIONS before the first test paraphrase; name them on the one page.
