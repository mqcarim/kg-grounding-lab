# D-034 B: independent reader's note on the kg_sparql round 6 bundle

Date: 2026-12-24. The reader did not build the bundle. Read-only: nothing in the repo or the worktree was
edited; no network; the Ollama server was not called.

## What was read

- Declaring commit `f300154` (D-034). Admissible list: `<repo>/docs/DECISIONS.md`, D-034 section "B: the
  `kg_sparql` round"; `<repo>/docs/reviews/2026-12-24-freeze-council/chair.md` section 3.
- The bundle: `<scratch>/kg-bundle.patch` against `f300154`, applied in `<scratch>/wt-b`. The worktree's
  `git diff f300154` equals the patch (index lines aside); no untracked files.
- The 07 prompt files (`git show f300154:eval/prompts/kg_sparql_generate.txt`, `..._retry.txt`), the
  unchanged checker `src/kglab/eval/sparql_check.py`, `kg_schema.load` and `schema_text`, and the dev
  templates in `<repo>/data/questions/v1/dev.jsonl` (field `question`).
- `git diff f300154 -- src/kglab/eval/sparql_check.py` in the worktree: empty. `KgSparql.attempt` and `_run`
  are not in the diff. No check's verdict code changed.

## Hunks

Line numbers are the worktree's (new file).

| File | Lines | Item | Complies | Reason |
|---|---|---|---|---|
| eval/prompts/kg_sparql_generate.txt | 17 ("When you are not sure of an IRI ... dcterms:identifier or skos:notation ...") | (2), `terms` | yes | One of two added lines (cap 3). Tied to `terms` ("not in the graph" for a built IRI). Its terms (IRI, dcterms:identifier, skos:notation) are all in the 07 file; "node" is plain English, not a term, id or value. Generic: no family, template or dev wording; it applies to every family that names an id or a code. |
| eval/prompts/kg_sparql_generate.txt | 18 ("Each property's subject and object are of the classes listed for it above ...") | (2), `admissibility` | yes | Tied to `admissibility` (the empty-result message "X is a C, but P applies to D"). No term, id or value; restates the 07 rule on subject and object classes with the remedy. Not worded like a dev template; it names no class, so it is not keyed to the document-to-project or ADB families even though they can hit it. |
| eval/prompts/kg_sparql_retry.txt | 3 ("... that changes what the check names: the same query fails the same way.") | claimed (4) | no | (4) admits wording that carries (1). The hints already reach the model inside `{error}` (`feedback` joins them after the checks' messages), so no wording is needed to carry them, and this clause carries none of (1): it is a new instruction about retry behaviour (do not resend the same query). Revert to 07's bytes. |
| src/kglab/eval/kg_sparql.py | hunk @@ -8,7 +8,9 (module docstring, 11-13) | docs | yes | Describes the (1) hints. |
| src/kglab/eval/kg_sparql.py | hunk @@ -25,25 +27,30 (imports) | (1), support | yes | difflib, URIRef, schema helpers, `Terms`, `show` for the hints. |
| src/kglab/eval/kg_sparql.py | 70-73 (`FEEDBACK_VERSION`, `NEAREST = 3`, `HINT_CHARS = 600`) | (1) | yes | At most 3 nearest terms; the 600 cap; a version for the record. |
| src/kglab/eval/kg_sparql.py | 74-77 (`UNKNOWN_IRI_HINT`) | unmapped | no | A fixed instruction for an unknown instance IRI. (1) admits, for `terms`, only nearest classes or properties; nothing for an unknown instance IRI. It suggests no literal or graph IRI, but it is outside the list. (Generate line 17 carries the same advice, admissibly under (2).) |
| src/kglab/eval/kg_sparql.py | 78-81 (`DIRECTION_HINT`) | unmapped | no | A fixed instruction appended after the pattern lines. (1) admits the failing triple pattern and the property's domain and range, not a remedy. It is also appended when the only named failure is a literal miss ("no node has ... as its P"), where it does not apply. (Generate line 18 carries the same advice, admissibly under (2).) |
| src/kglab/eval/kg_sparql.py | 119-121 (`feedback`) | (1) | yes | The checks' messages exactly as in 07, then the hint lines, one per line. |
| src/kglab/eval/kg_sparql.py | 124-139 (`similarity`, `_local`, `nearest`) | (1) | partly | One fixed measure: the Ratcliff-Obershelp ratio (`difflib.SequenceMatcher`, autojunk off) of case-folded local names, in a fixed argument order; ties sorted by the compact form. That complies. The candidate pool does not: the caller passes `schema.classes` and `schema.properties`, which hold 9 terms the schema text does not show (dcat:Distribution, dcterms:Location, dcterms:created, dcterms:description, dcterms:license, dcterms:modified, dcterms:title, vann:preferredNamespacePrefix, vann:preferredNamespaceUri). (1) says "from the schema text". Replayed on 07's failed queries, 16 of 25 nearest-term lines name one of them (for example dcterms:description, dcat:Distribution). They come from the ontology files, not the graph's instances, so the "no literal or instance IRI" rule holds. Fix: candidates are only the classes and properties `schema_text` writes. |
| src/kglab/eval/kg_sparql.py | 149-158 (`hints`: "X is not a property / class; the nearest are ...") | (1), `terms` | yes, with the pool fix | One line for each IRI used as a property or class that the graph does not hold as one; the candidates are of the same kind. The line repeats the model's own term, which the graph did not suggest. |
| src/kglab/eval/kg_sparql.py | 162-164 (unknown-IRI line) | unmapped | no | Emits `UNKNOWN_IRI_HINT`; see 74-77. |
| src/kglab/eval/kg_sparql.py | 165-172 (pattern lines: "in S P O: P goes from D to R") | (1), admissibility and domain-range | yes | Only for a schema property that an `admissibility` or `domain-range` message names. S and O come from `show` on the model's own query (`analysis.patterns`). D and R come from the schema (`_ends`); an xsd range is shown as its datatype, never a value. No graph lookup. Note: it prints every pattern of that property in the query, not only the failing one. All of them are the model's own text, so this is not a suggestion from the graph. |
| src/kglab/eval/kg_sparql.py | 173-174 (direction line) | unmapped | no | Emits `DIRECTION_HINT`; see 78-81. |
| src/kglab/eval/kg_sparql.py | 175-180 (cap) | (1) | yes for the hints; see note | Whole lines, deduplicated, cut at the first line that would pass 600 characters, newlines counted. The bundle caps the hints, not the whole message. On 07 the hints reach at most 430 characters. The check messages alone never pass 600, but with the (1) hints alone (after the removals), 3 of 141 failed attempts have a whole retry message over 600. (1) says "the retry message ... at most 600 characters", so count the checks' messages as well and drop the hint lines that would pass 600; the checks' messages stay as they are. |
| src/kglab/eval/kg_sparql.py | 183-192 (`_ends`) | (1) | yes | Domain and range from the schema. Cosmetic: a datatype property with no range reads "any" here and "literal" in the schema text. |
| src/kglab/eval/kg_sparql.py | 301 (`retry_feedback` in `config`) | (1), record | yes | `config_sha` covers `config`, so 08's arm hash differs from 07's. The template SHAs in `config` also change with any prompt file. |
| src/kglab/eval/kg_sparql.py | 381-383 (call site) | (1) | yes | The retry gets `feedback(failures, hints(...))`. Retry count unchanged (`RETRIES` untouched). |
| tests/test_eval_kg_sparql.py | hunk @@ -12,11 +12,13 (imports) | tests only | yes | |
| tests/test_eval_kg_sparql.py | 377-429 (four hint tests) | tests only | yes | They test the (1) code. The assertions on `UNKNOWN_IRI_HINT` (397, 419) and `DIRECTION_HINT` (416) go with those removals. The "offered <= schema_terms" assertion (398-400) should compare with the schema text's terms, so it would catch the pool problem. |

Not touched, as required: the few-shot count, pool and exclusions; `RETRIES`; every check and verdict;
`MAX_LIMIT`, `ROWS_SHOWN`, `CELL_CHARS`, the budget and the timeout; `instruction.txt` and
`kg_sparql_verbalise.txt`; the answer schema, options, model, graph, gold, scorer and post-processing; the
schema text (item (3) is not used).

## Verdict test

From `<repo>`, with the worktree's code (`KGLAB_ROOT=<repo>`, `PYTHONPATH=<scratch>/wt-b/src`,
`<scratch>/reader/verdict_replay.py data/runs`), last line:

    queries replayed: 283; same verdict and checks: 283; different: 0

The worktree's tests: `tests/test_eval_kg_sparql.py`, 19 passed.

## Hunks to remove

1. `eval/prompts/kg_sparql_retry.txt` line 3: back to 07's bytes.
2. `UNKNOWN_IRI_HINT` (kg_sparql.py 74-77) and its lines in `hints` (162-164).
3. `DIRECTION_HINT` (kg_sparql.py 78-81) and its lines in `hints` (173-174).
4. From `nearest`'s candidates, every class or property that the schema text does not show. The candidates
   become those `schema_text` writes.
5. Hint lines that would take the whole retry message (checks' messages and hints) over 600 characters.

Also adjust the tests and the `hints` docstring to match 2 to 5. Items 4 and 5 narrow code already in (1); they
add nothing. The checker stays untouched, so the verdict test needs no rerun. Before the run, re-read the
revised diff for these five points only.

## Verdict

The bundle may run after removing: the kg_sparql_retry.txt change; UNKNOWN_IRI_HINT and its use; DIRECTION_HINT and its use; the schema terms the schema text does not show from nearest()'s candidates; and hint lines that take the whole retry message over 600 characters.

## Addendum, 2026-12-24: the revised bundle

I read `<scratch>/kg-bundle-2.patch` against `f300154`. It is the same as the worktree's `git diff f300154`
(index lines aside). I compared it line by line with the first patch.

The five points:

1. `eval/prompts/kg_sparql_retry.txt`: no diff against `f300154`. Done.
2. `UNKNOWN_IRI_HINT`, its lines in `hints` and its test assertions are gone. A test now checks that an
   unknown instance gets no line. Done.
3. `DIRECTION_HINT`, its lines in `hints` and its test assertions are gone. Done.
4. `nearest` now takes only the schema's classes and properties whose compact form occurs in
   `shown_terms(schema_text)`: a regex over the arm's own schema text, the one the generate prompt shows.
   Measured: 111 candidates, and each one is written in the text as a property entry, a class entry or a
   superclass. The 7 excluded are dcterms:created, dcterms:description, dcterms:license, dcterms:modified,
   dcterms:title and the two vann properties. On 07's failed queries, every term in the 25 nearest-term lines
   is a candidate. Done.
   Correction to my first note: dcat:Distribution and dcterms:Location are in the schema text, as
   superclasses. My first check looked only for class entries and missed them. So the first bundle offered 7
   terms from outside the text, not 9.
5. `MESSAGE_CHARS = 600` now caps the whole retry message in `feedback`. The checks' messages are always kept
   whole. Hint lines (deduplicated) are added only while the total, newlines counted, stays within 600; the
   first line that would pass it stops the adding. On 07's 141 failed attempts: longest message 554
   characters, 0 over 600. On the 29 failed first attempts of repeat 0, 16 get hints, the longest 554
   (matches the builder's figures). Done.

Nothing else changed beyond what these points need:
- `import re`.
- A `shown_terms` property on the arm, built from `schema_text`. It is not a new setting:
  `schema_text_sha256` already covers it.
- The `hints` signature takes `shown`; the call site passes `self.shown_terms`.
- The config key is now `message_chars`, and `retry_feedback` is still in `config`, so 08's hash differs.
- The docstrings now match the code.
- The tests are updated.

`kg_sparql_generate.txt` has the same two added lines as before. `sparql_check.py` is still unchanged. Every
remaining hunk maps to (1) or (2), or is tests or docs; none is unmapped.

Verdict test, rerun with the revised worktree code, last line:

    queries replayed: 283; same verdict and checks: 283; different: 0

The worktree's tests: `tests/test_eval_kg_sparql.py`, 19 passed.

Hunks to remove: none.

Verdict on the revised bundle: the bundle may run as is.
