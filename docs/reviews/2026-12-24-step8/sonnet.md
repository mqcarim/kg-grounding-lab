# Council answer (Sonnet 5.5): step 8 defaults

Paths: <repo> = the kg-grounding repository, <scratch> = the session scratchpad.
Read: ruling 1.3 and 1.7, EVAL_DESIGN sections 2, 4, 7 and 9, and D-033 as quoted in the ruling.

## Default 1: a paraphrase that fails twice. ADOPT, with two amendments.

Reason. EVAL_DESIGN section 2 fixes "one paraphrase per test question" and 528 items. Section 4's test is
clustered on the base question and its paraphrase. Dropping or replacing a base would change the registered
count, and the maintainer writing a paraphrase would break "a model that is not evaluated ... verified by a
different Claude model". Using a third draft that passes the deterministic checks keeps both. Section 9 already
makes the owner's check an audit, not a gate.

Amendment 1a (the flagged items and the owner's 40). Add: "Flagged items are reported in their own pack and do
not count toward section 9's threshold of more than 4 of 40 rejected; if a flagged item falls in the 40 it is
counted once, in the 40, and also listed in the flagged pack." Without this, an item can be counted twice, or
the threshold's meaning can shift after the draw.

Amendment 1b (the stop rule). Replace "more than 10 of 264" with "more than 10 of 264, or more than the number
the dev rehearsal gives as its flagged rate scaled to 264, rounded up, if that is lower; the rule is committed
before the first test item is drafted". The 10 is an unexplained number. Tie it to the rehearsal so a prompt
defect stops the run, and write the number down before the choice can follow the results. Keep "no draft passes
the deterministic checks: stop".

Also state that H-S5 with flagged items is the registered line and the line without them is descriptive only, as
proposed (section 4's pattern for withheld items, D-034). A bad paraphrase can only lower H-S5's robustness
reading, so say that direction in the claim.

## Default 2: (e) if the owner never confirms. ADOPT, with two amendments.

Reason. Section 7 already registers, for an unvalidated judge, "(e) is not assessed ... C4 and C5 are computed
on (a)-(d) only (n = 200)". The new default reaches the same end state by a different cause, so it adds no
analysis path that did not exist. D-001 item 9 and answer A2 bar sending chunks until the owner confirms.
Drafting gold with another model would be a workaround the memory index forbids. Putting the item on the tag's
page makes the choice before results.

Amendment 2a (the registered table). Section 4 lists C4 and C5 at n = 240. Say in the new text: "C4 and C5 are
registered at n = 240; if (e) is not assessed they are computed at n = 200, and this is the same line that
section 4 already prints as descriptive". Flag the change of n in section 4's table note, not only in section 7.
The power rows (section 4 table of effects) were set for 240; the claim says the power is lower.

Amendment 2b (the post hoc rule). Add: "Gold drafted after the tag is scored only against outputs already
produced, is labelled post hoc and exploratory, and no test statistic or claim in section 4 changes." The
maintainer will have seen (e) outputs by then, so the gold-writer must be a fresh session that sees no output.

## Third default the step needs

Judge validation under this default. The judge is used only on (e) (section 7: "not used for (a)-(d), (f)").
If (e) gold is not drafted, the 160-item sample (100 (e) correctness, 60 support) has no object. Register:
"If (e) is not assessed because gold was not drafted, the judge is not run, the 160-item pack is not offered, no
judge cost is spent, and section 7's bar is not applicable." Without this the one page asks the owner for 160
labels whose result cannot be used, and the owner's burden (section 9, about 280 judgements) is misstated.

Also record what "unanswered" means: the state of the owner's reply at the moment of the tag's yes. A
confirmation that arrives after the tag does not reopen the default. Gold drafting then is post hoc by 2b.

## Summary of rulings

1. Default 1: adopt, amend 1a and 1b.
2. Default 2: adopt, amend 2a and 2b.
3. Third default: judge not run when (e) gold is not drafted; the reply is read at the tag.
4. Log all three in EVAL_DESIGN "Changes" and a DECISIONS entry before `prereg-v1`, and name them on the one page.
5. No dissent on the ruling's reading of F1 to F4.
