# Resolution: the feasibility tool's open questions (chair: Fable 5.2)

Disclosure: the chair and both members (Opus 5.5, Sonnet 5.5) are Claude-family models, so agreement among us is not independent evidence.

Chair's counts (`data/er`, `ontology/`, read-only):
- 688 clusters, 115 with several records. 573 single-record clusters carry 1,043 mentions, 400 of them with one mention.
- Pack B frame: 148 clusters, 58 several-record and 90 one-record. The `multi` cluster is one-record, so the frame of 147 is 58 and 89. Every country has both strata.
- 6 clusters hold a registry organisation, and all 6 have 2 or more records, so all are pack A groups. Their 18 non-registry mentions are all co-financier: KGZ 1, UZB 1, KEN 1 (GCF), TZA 4 (IDA, named on AfDB records, clustered with the World Bank), BGD 2 (ADB), ETH 4 and TZA 4 (AfDB), KAZ 1 (EBRD). The African Development Fund cluster has none.

## Q1. Signature: (b), methodology's map
**Amendment to F1** ("sorted predicates"). All IRIs are in `https://w3id.org/kg-grounding-lab/ont#`.
- `class:role` replaces `financedBy`, `coFinancedBy`, `hasBorrower`, `implementedBy`, `accountableOrganisation`, and the rule body `hasParticipation` + `participationRole` <role constant> + `orgMention` + `resolvedTo`.
- `class:date` replaces `approvalDate`, `plannedStartDate`, `actualStartDate`, `plannedEndDate`, `actualEndDate`, `closingDate`, and `hasMilestone` + `milestoneType` <type constant> + `milestoneDate`.
- A qualified path that does not complete a rule body (for example one ending in `mentionName`) keeps its predicates, with the role or type constant written as `const:role` or `const:milestone`.
- `hasSector`, `hasTheme`, `correspondsTo`, `hasClassification` and `classifiedAs` each stay their own predicate.
- A sequence path equals its expanded triples. ORDER BY + LIMIT 1 equals MAX or MIN of the same direction.

Reason: only these two groups come from one rule driven by `kgl:shortcutProperty` (`shortcut-participation.rq`, `shortcut-milestone.rq`; 5 and 6 mappings in `ontology/vocab/schemes.ttl`). Sector and theme have separate rules, the theme rule has a significance filter, F3 treats them differently, and C3's side count needs them apart.
Dissent: the reviewer would also collapse the classification shortcuts.

## Q2. Pack B strata: (a), frame 147
**Reading**, with an erratum: F2's "93 and 55" was the chair's miscount. A record is the resolver's name record. The frame is 58 and 89. Rounds 1 to 3 stand, and no turn passes, so the draw is still 17 and 13. Report 17 of 30 against 58 of 147, and (b) results per stratum. Not adjusted. No dissent.

## Q3. Unmerged organisations: (a) for single answers, pack B for slots
**Reading.**
- The answer is the name the record prints, read through `orgMention` and `mentionName`, and tagged `none`.
- Bare gold holds no self-link for an unmerged mention. A query that uses `resolvedTo` or a role shortcut is never tagged `none`.
- The frame does not claim identity ("named on the record as").
- A set of organisations as the answer needs every merge group its mentions touch. Unmerged members need nothing.
- Any aggregate over an unmerged organisation slot needs pack B, and is unavailable if the anchor was not drawn.
- The table reports how many `none` instances answer with an unmerged organisation, and the slot instances lost.

No dissent.

## Q4. Registry organisations in clusters: (b), per instance
**Amendment to F1.** F1 asks for pack B for an organisation slot with a set or count, and registry organisations are barred from pack B. For them pack A stands in.
- An instance whose lookups, in its country and role scope, touch a non-registry record of the registry organisation's cluster is tagged `registry-exact` and `er-verified`, with that pack A group as its required item. Every other instance stays `registry-exact`.
- The tool derives this from the lookups. No country list is typed. Today it is the co-financier role in the seven countries above. KAZ is a dev country.
- The table states that pack A verifies the merge, not that no mention was missed.

Reason: under (a), gold for "projects in Tanzania co-financed by AfDB" would leave out 4 printed "African Development Bank" mentions. "As the publisher reports itself" does not describe a co-financier named on another publisher's record. The IDA and World Bank merge is a real judgement that the owner should see. All 6 groups are already in pack A, so it costs no owner time.
Dissent: the reviewer chose (a), because gold then depends on a pack the owner may skip. Answer: such an instance becomes unavailable. Its gold does not become wrong.

## Q5. Other aggregates: (a)
**Reading** of F1 ("reads an anchor's mention set"). Sum, superlative, set and count over an organisation slot all need pack B. No dissent.

## Q6. (e) and (f): adopt, amended
**(e): amendment** (F1 has no signature without gold SPARQL).
- The signature is category, document type, frame kind and slot types.
- Frame kinds are a fixed, enumerated list, defined by what is asked. It is committed in `design.json` **before the tool counts any (e) anchor** and before any template. Wording variants are not kinds.
- The status is "anchors eligible, gold pending". It is never "reached", never counts as margin, and shows as "not evidenced" for C4 and C5. The ladder runs again when gold exists.
- Source flag: **flagged** "source-dominated (by construction)". This is a reading: F5 flags and explains, and it does not exempt.

Dissent: the reviewer would exempt (e).

**(f): amendment** for the inverted check. The absence kind in the signature is a reading of F7.13.
- Both implementations must give nothing on bare gold and on the S4 stand-ins.
- Methodology's extra check is adopted: the query must also give nothing on the full build graph. It runs through a separate read-only path that writes a flag only. The gold-isolation test still covers every gold evaluation. A non-empty result rejects the instance, and the reason is logged. Reason: the stand-ins omit the 13 `skos:broader` triples and anything else the build adds, and the KG arm queries the full graph.
- "No local document" is one absence kind, worded "absent from the lab's corpus" and never split by source.
- "Document check pending" counts towards no family and no status.
- Report (f) by absence kind, with answerable twins.

## What the maintainer implements
1. Record this as a marked amendment to D-022 (Q1, Q4, Q6) with the Q2 erratum, pushed before any template exists.
2. Commit the Q1 class map and normalisations with unit tests. The family digest depends on them.
3. Commit the (e) frame-kind list before any anchor count.
4. Set the pack B frame to 147 (58 and 89). Report the ratio and the per-stratum results.
5. Derive tags per instance through `Links`: unmerged name answers are `none`, registry-cluster reads need the pack A group, and every organisation-slot aggregate needs pack B.
6. Add the (f) full-graph check as a separate path, and the pending and by-kind counts.
7. Flag (e) "source-dominated (by construction)". Report unmerged-answer and lost-instance counts in `TABLE.md`.
