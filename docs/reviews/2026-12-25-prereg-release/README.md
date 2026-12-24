# How to release at `prereg-v1` (2026-12-25)

D-033's plan, step 11, says "the tag, a release and a Software Heritage save". The maintainer found that the
usual release (MAINTAINING section 3) bumps the ontology's version, which changes the store's N-Quads hash and so
4 of the 8 frozen settings hashes in `acceptance.yaml`, and logs a line in `eval/templates/POOL-log.jsonl`, one
of the files `eval/dev-freeze.json` hashes. The question went to a council.

- [brief.md](brief.md): the question, the facts and three options.
- [sonnet.md](sonnet.md), [opus.md](opus.md): the members (both option A).
- [chair.md](chair.md): the ruling. Option A, the tag and a Software Heritage save, no GitHub release and no
  DOI until the results release 0.6.0; no new decision entry; no test question run before the save's visit is
  confirmed; nothing new for the owner.

Recorded in the one page (`docs/PREREG_ONE_PAGE.md`, "Then: the public record"). It changes no frozen file and no
value the step 10 audit approved.
