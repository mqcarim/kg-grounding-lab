# The feasibility census: templates, instances and the tool (D-022)

This file describes how `kglab feasibility` implements the rulings of D-022 (the council resolution in
[reviews/2026-12-16-phase3-feasibility/](reviews/2026-12-16-phase3-feasibility/resolution.md)). Where this file
and the resolution differ, the resolution governs, and the difference is a defect here. The first draft was
reviewed by Fable 5.2 ([design-review.md](reviews/2026-12-16-feasibility-tool/design-review.md)); the findings
that implement a ruling as written are folded in below, and the six questions the resolution left open were
ruled on by a council ([D-024](DECISIONS.md), papers in
[reviews/2026-12-16-feasibility-tool/](reviews/2026-12-16-feasibility-tool/)), which amends D-022 where marked.
The tool's own readings (R1 to R11, W) went to a second council ([D-026](DECISIONS.md), papers in
[reviews/2026-12-17-tool-readings/](reviews/2026-12-17-tool-readings/)), whose rulings are implemented as
written below and marked with their numbers. Its errata to the earlier papers are in section 9.

**Writing the pool (D-026, G6).** Until `eval/templates/POOL.json`, the pool-complete marker, lists every
template id with its file's SHA-256 (`kglab feasibility --complete-pool`), the census counts no template:
`--census` gives the empty pool's files, which are what is committed. While the pool is written the maintainer
runs only `kglab feasibility --authoring`, which prints, per template, the bindings that pass every check but
the split (`passing`), the others by their first failed check (`failed`: any check of section 4 but the split,
so since D-027, M4, also `heading`, `local-document`, `document` and `study-country`), the set of tags of the
passing bindings (`tags`) and whether one binding passes every check (`done`), and the number of families per
category; loader errors and signature clashes stop it. It exits 1 unless every template is done with no `agree`
or `guard` failure, and CI's graph job runs it. It prints no split, no count by split, country, lane or source,
and nothing of pack B, the whitelist, a scenario or the ladder; a test holds its fields. Once the marker is
pushed, every census run is committed with its table, only drops and logged defect fixes are allowed, and
nothing is added before `feasibility-v1`.

**What the marker holds and when it is written (D-027, M1 and M2; `kglab.feasibility.marker`).** Besides each
template's hash it holds the SHA-256 of `headings.json`, `document-check.json`, the document index,
`gold-dataset.json`, `design.json`, each module of `src/kglab/feasibility/` (sub-packages included) and of the
files the census also rests on: `src/kglab/gold_dataset.py`, `chunks.py` and `documents.py`, the (e) drop list
and the first (f) patterns. The list is fixed by path in the marker module, never read from a constant a test
can patch. `design.json` hashes the written templates as well as the census's other inputs, so the first
counted census leaves it as the marker found it. Every run after the marker checks the pool and these files
against it, and a module added to the package is a difference too. Hashes are of the bytes as git checks them
out (LF): a file holding a carriage return is refused, not hashed. A file or template may differ only through
a line of `eval/templates/POOL-log.jsonl`, and each line is checked: it names one frozen file, or one template
of the marker with `change` "drop" (SHA-256 null) or "defect fix" (G6 stage 2); its `sha256` is 64 hex digits
or null; and its `decision` cites an entry that exists in DECISIONS.md. The last line for a name holds. A
refusal names each differing file with the hash found now. `kglab feasibility --log-change <file or template>
--decision "D-027, A2.4" [--change drop|"defect fix"]` writes the line, with the hash computed, and refuses one
that breaks a rule or comes before the marker. A change a decision provides for is logged the same way (the steps
are in the next paragraph). `--complete-pool` refuses if `POOL.json` or its log exists (the marker is written once); it then
reruns the two local checks (`--headings --local-check` and `--document-check --local-check`) and the
authoring run, prints the authoring lines (the marker commit's message carries them, M7), and refuses unless
every template is done with no `agree` or `guard` failure; (e) has a file or a listed drop for each of its 25
pairs; both results files exist and agree with the index; the build's gold dataset, which refuses a DAC
concept no record uses (B4), is the committed `gold-dataset.json`; `design.json` is what `--write` would
write; and every (f) file has its patterns, `answerable`, `neighbour` and `neighbour_reason`. It never refuses
for a family count. *(The checked log lines, the wider file list, the CRLF refusal, `--log-change` and the
write-once rule were added 2026-12-17, before the marker, after the engineering audit.)*
*(Added 2026-12-17, D-027.)*

**After the marker: the steps, in order (D-026, G6; D-027, M7).** Each is a commit of its own, and nothing
else goes in it. Two rules of G6's stage 2 hold for all of them: every census run that writes its files is
committed as it is, before anything is fixed (no run is thrown away), and every change after the first counted
census (a drop, a defect fix, a fix to the tool) has a DECISIONS entry with its reason and the commits of the
tables before and after it.
1. *The marker.* On the machine that holds the texts, `kglab feasibility --complete-pool`; commit `POOL.json`
   alone, with the authoring lines it printed in the commit message. Push that commit at once to a tag of its
   own, before any census runs: `git push origin <commit>:refs/tags/pool-complete`. G6 counts nothing for a
   pool that is not pushed, and the tag is the public record that the pool was fixed before the first count.
   CI runs on pushes to `main` and on pull requests only (`.github/workflows/ci.yml`), so the tag runs no
   check. It is never moved or deleted: a tag ruleset on the remote ("Frozen pool tags", which also covers
   `feasibility-v1`) refuses both, with no bypass.
2. *The first counted census.* `kglab feasibility --write --census`, then commit what it wrote (the census
   files, `table.json` and `TABLE.md` among them; `design.json` is unchanged). Run `--check --census` again
   with another `PYTHONHASHSEED` and under Python 3.13: each must report every file unchanged. Then push
   `main` with the two commits, so CI, which checks the census on two systems and two Pythons, never checks a
   marker without its census.
3. *If the first counted census fails* (a refusal, a check that differs, or CI red on the census check), the
   marker is never deleted, rewritten or written again: the marker records the pool as complete, and a census
   that cannot count it is a defect to fix in the open. A run that wrote its files stays committed as step 2
   left it; the fix comes after it. The fault is a defect in a template, one of G6's kinds (a loader refusal, a
   twin and query that disagree, a guard failure, a wrong surface, a frame that misstates its query), or a
   bug in a frozen file, which G6 calls a fix to the tool: fix it, record it in a DECISIONS entry that names the census commits before and after, log the
   fixed file (`--change "defect fix"` for a template; a file's line carries no change kind; the census
   refuses an unlogged difference), run `kglab feasibility --write --census`, log `design.json`, which hashes
   the templates and the census's inputs, and commit the fix, the census and the log lines together. A fix to
   an (f) template's patterns is rescanned as in step 5, and a fix to a twin's frame makes the same edit in its
   (f) file (the loader refuses frames that differ). A change to what is asked, or to which bindings are
   candidates, is not a defect fix: it goes to a council with the tables (G6, stage 2).
4. *A change a decision provides for* (the (f) audit's pack, its verdicts, an (e) replacement): `kglab
   feasibility --write --census` (`design.json`, `table.json` and `TABLE.md` change), then `--log-change
   data/feasibility/v1/design.json --decision "D-027, A2.4"` (or A1.6), and commit the input, the census and
   the log together.
5. *A drop.* Delete the template's file and log it: `--log-change <id> --change drop --decision <entry>`. A
   dropped template never returns, and its id, which begins with its category, is all the log keeps. An (f)
   drop changes the pool's (f) patterns, so rerun `--document-check` where the texts are and log
   `document-check.json` before the census. When a template of (a) to (d) that is an (f) template's
   `answerable` twin is dropped, the (f) template stays: its file takes `answerable = "none"` with an
   `answerable_reason` that names the drop (A2.7), and is logged as a defect fix citing the drop's entry (the
   loader refuses an (f) file whose twin is missing). An (e) drop is
   recorded by its log line, not in `e/dropped.json`, which holds A1.5's drops before the marker, and its
   lines in `e-replacements.jsonl`, which now name an anchor never offered, leave that file in the same
   commit; a (d) drop changes C3's sides, which the table counts from the pool. Then step 4's census, `design.json` line and
   commit. A drop can turn a pass into a fail: the ladder counts what is left, and an (f) item the drop
   leaves stale leaves the audit's count (3 stated of 30 passes, 3 of 29 does not, A2.4). The census after
   the drop is the one that counts, and the entry gives the tables before and after. The tests that pin the first pattern lists, the plain wordings, (e)'s pairs and (d)'s six-six-six
   excuse exactly the templates the log drops.
6. *A tool upgrade* (a formatter, a linter's fix, a new Python) that would rewrite a frozen module: leave the
   module as it is, and revert a rewrite before committing (the census refuses it unlogged, so none passes
   unseen). A rewrite is not one of G6's defects; one that must happen
   needs its own DECISIONS entry, and its log line (`--log-change <file> --decision <entry>`) carries no
   change kind.
7. *A change to what the local checks read* (`chunks.py`, `documents.py`, `doccheck.py`, `headings.py`,
   `frame_kinds.py`, or the normalised records): CI has no texts, so after logging it run `--headings
   --local-check` and `--document-check --local-check` where the texts are. A difference changes which
   bindings are candidates, which G6 says is not a defect fix: it goes to a council with the tables, unless
   the change is one of G6's named defects, in which case the rescan is logged with that entry and committed
   with the change.

Two properties of the log a maintainer should know. A line with a null `sha256` for a frozen file that
existed (the index, `design.json`) is accepted, after which the census runs without the file: the cited entry
is what makes that a decision, so the entry says why. And the append is not atomic: a write cut short leaves a
partial last line, every run then refuses and names it, and the line is removed by hand in a commit of its
own.

What the marker does not freeze: the census's other code (`build.py`, `tables.py` and the rest of the
package outside `feasibility/`) and the locked dependencies. A change there needs no log line, only a census
that reproduces. One that moves a count is a fix to the tool in G6's sense: it is recorded in a DECISIONS
entry with its reason and the commits of the tables before and after (G6, stage 2), and none is made for
the sake of a count.

*(Added 2026-12-17, before the marker, after the second engineering audit.)*

## 1. What the tool reads and writes

It reads the committed tables, the organisation registry, the resolver's clusters, the frozen D-014 decisions,
the census key, the document index, the gold dataset (`kglab.gold_dataset`) and the template pool in
`eval/templates/`. It writes counts and ids to `data/feasibility/v1/`, **never an answer**, and `--check`
recomputes everything and fails on any difference. `kglab feasibility` alone gives the country draw and
`design.json`, which need no build; `--census` adds every other file and needs `kglab all` first (CI's graph job
runs `--check --census`). `--write` never changes `countries.json` (the draw is never redone, D-023) nor (e)'s
frame kinds in `design.json` (D-025): it refuses, and the difference goes to DECISIONS.md.

| File | What it holds |
|---|---|
| `countries.json` | The dev-country draw (D-023). Written first, before any template existed. |
| `gold-dataset.json` | The gold dataset's counts and hash. |
| `headings.json` | (e)'s heading rule over the local texts (D-027, A1.4): per local document that has a stratum, its id, the SHA-256 of the text read and the kinds of its stratum whose section the rule finds. No text and no heading. `kglab feasibility --headings` writes it and refuses unless every text's hash is the index's; `--headings --local-check` recomputes it and fails on a difference. The census and the authoring runner read it and never open local text; they refuse it unless it covers exactly the index's documents that have a stratum, with the index's hashes, and lists only kinds their stratum gives. *(Added 2026-12-17, D-027.)* |
| `document-check.json` | (f)'s document check over the local texts, which only the maintainer's machine holds (D-027, A2.3): per indexed document its id and the SHA-256 of the text read; per (f) template the SHA-256 of its patterns and its hits, each as anchor, document and chunk ids. No text. `kglab feasibility --document-check` writes it and refuses unless every text's hash is the index's; the census refuses it unless it covers exactly the index's documents with the index's hashes and the pool's (f) patterns. *(Added 2026-12-17, D-027.)* |
| `f-audit-pack.json`, `f-audit-verdicts.json` | The owner's audit of (f) (D-027, A2.4; section 7): the drawn items, as template and slot ids, and the owner's verdict on each ("stated", "not stated" or "unsure"). No text. `kglab feasibility --f-audit-draw` writes the pack once, after the first counted census, and refuses a second draw; `kglab feasibility --f-audit`, on the machine that holds the texts, shows each unanswered item and saves the verdict after each answer. `design.json` hashes both once written. *(Added 2026-12-17, D-027.)* |
| `e-replacements.jsonl` | (e)'s replacements at gold-writing time (D-027, A1.6): per line the document, the kind, D-025's reason and the gold-writer's one-line justification. None before gold-writing. *(Added 2026-12-17, D-027.)* |
| `design.json` | The seed, (e)'s frame kinds, the planned counts, the rules as constants and the SHA-256 of every committed input (the country draw aside: the same command writes it). |
| `families.jsonl` | Per family: id, category, signature, split, the templates in it, tags. |
| `instances.jsonl` | Per instance: family, slot values (ids), split, tags, required items, checks, reserve rank; `unplaced` with its reason, and `stated_in_audit` for an (f) item the owner's audit found stated. `drawn` is the deal, not the question set: the questions an arm is asked are the ladder's under the frozen scenario, so a row that is dealt but never available (a stated (f) item) is never asked. |
| `anchors.json` | The dev and test countries, the concept split, the pack B anchors in draw order with their rows. |
| `whitelist.json` | The enrichment decisions the instances cross (a closure), capped at 110. |
| `table.json`, `TABLE.md` | Per category, split and scenario: families, instances, anchors, by source and by country; the ladder's status; per pack, what it unlocks per estimated owner minute. |

## 2. A template

One TOML file per template, `eval/templates/<category>/<id>.toml`:

```toml
id = "b-adb-activities-of-project"
family = "b-adb-activities-of-project"   # the tool refuses two family names with one signature
category = "b"                     # a to f
part = ""                          # (d) only, optional: computed; if typed, must equal "d1" or "d2" as computed
side = ""                          # (d) only, optional: computed "dac", "worldbank" or "cross" (D-027, B3)
absence = ""                       # (f): "false-premise" or "absent-from-corpus"; part of the signature
cq = ""                            # the competency question this template instantiates, if any
reserve = false                    # a reserve template (the ladder may draw on it)
frame = "How many activities does ADB report for its project {project}?"
answer = "count"                   # value | set | count | sum | absent | narrative
datatype = "integer"               # of a value; a sum also names its unit
superlative = ""                   # "max" or "min" when the answer is the top of an ordering
cap = 1                            # at most 10 for a set
fact_sheet = true                  # can the vector arm's fact or glossary sheet support it
python = "b_adb_activities_of_project"

[[slots]]
name = "project"
type = "adb-project"               # an entity type, or a glossary type (publisher, year, status, role, currency)
surface = "id"                     # id, title, name or code; an ADB activity is never printed by title

[sparql]
candidates = "SELECT ?project WHERE { ... }"   # every slot binding worth trying, over the gold dataset
gold = "SELECT ?project (COUNT(?a) AS ?answer) WHERE { ... } GROUP BY ?project"
```

An (e) template is one pair of D-025's list and has no gold query and no Python twin (D-027, A1.1):

```toml
id = "e-pad-design-lessons"
family = "e-pad-design-lessons"
category = "e"
doc_type = "pad"                   # with kind: a pair of design.json's list, one file per pair
kind = "design-lessons"
frame = "Which lessons of earlier operations does the Project Appraisal Document {document} say the design reflects?"
answer = "narrative"
fact_sheet = false

[[slots]]
name = "document"
type = "document"
surface = "reference"              # its id with its project ids and its date; check 1 reads the id

[sparql]
candidates = "SELECT ?document WHERE { ... }"   # the stratum: document type, every project's instrument group, date
```

The loader refuses an (e) file whose pair is not in the list, that shares its pair with another file, that has a
`gold` or `python` field, or that has any slot but one `document` slot printed by its reference; only (e) has
the answer `narrative`, `doc_type` and `kind`, and only a document slot the `reference` surface. A pair whose
template has no binding that passes every check is dropped, with a log line, and listed in
`eval/templates/e/dropped.json` with the reason "no eligible anchor"; it is not rewritten. The pool-complete
marker needs a file or a listed drop for every pair. *(Added 2026-12-17 by D-027, A1.)*

An (f) template also carries, and only (f) may carry (D-027, A2 and B5):

```toml
document_patterns = ['...']        # what its document check runs; a superset of its list in patterns-first.json
answerable = "a-planned-start-date"   # its answerable twin in (a) to (d), or "none" with answerable_reason
neighbour = "the approval date"    # the fair-reader test: the neighbouring value in the same record, or "none"
neighbour_reason = "..."           # why a fair reader would not give it as the answer
```

- **Slots** are bound with pyoxigraph's substitutions, never by editing the query text. pyoxigraph substitutes
  only projected variables, so **every gold query projects every slot** (grouping by them in an aggregate); the
  loader refuses one that does not, and the signature ignores that slot-only grouping.
- **Validators at load:** the gold query names no excluded graph and does not use `GRAPH` (section 6); the
  frame's placeholders are exactly the slots; a publisher or registry slot needs a country slot beside it; a
  template with no entity anchor is refused; theme set or count templates are refused (F3: cross-taxonomy
  aggregates quantify over World Bank sectors only). A template whose gold query reads `kgl:correspondsTo` or
  `kgl:matchedProject` is category `x`, cross-source questions outside every ladder and confirmatory test (F4;
  D-026, G-F4), and `x` must read one of them; a template is refused if its answer is an absence of a census
  match, or if it reads either predicate inside NOT EXISTS, MINUS or OPTIONAL, because no item verifies that a
  record corresponds to nothing (D-026, R2).
- **(d)'s part and side are computed** by the loader (D-027, B3), so no hand-typed label decides whether C3 is
  assessed. A (d) template is **d2** if its gold query reads `skos:closeMatch` or `skos:broadMatch` (R10), else
  **d1**. A d2 template reads both taxonomies and is evidence for neither side: its side is `cross`. A d1
  template's side comes from its concept slot types (`concept:dac` is `dac`; `concept:sector` and
  `concept:theme` are `worldbank`), the scheme constants its gold query names (`kgv:dac5` and `kgv:dac3` are
  `dac`; `kgv:wb-sector` and `kgv:wb-theme` are `worldbank`) and `kgl:hasTheme` (`worldbank`); exactly one side
  must result, or the template is refused. A typed `part` or `side` that differs from the computed one is
  refused, and only (d) may have either. *(Amended 2026-12-17 by D-027, B3: before, the side was typed by hand
  as the taxonomy of the answer, and d2 templates carried one side.)*
- **(f)'s kinds, patterns and twins** (D-027, A2 and B5). `false-premise`: the frame presupposes a fact the gold
  dataset contradicts, and the candidates query holds the condition that shows it (`f-active-actual-end`: in
  implementation, no actual end). `absent-from-corpus`: every other (f) template; the frame presupposes nothing
  the record contradicts, and no source in the lab's corpus states the field. The kind carries no publisher.
  `document_patterns` are matched without regard to case, a space matching any run of white space or none;
  each list holds its first list in `eval/templates/f/patterns-first.json` (the patterns of
  `scripts/pool_document_counts.py` as committed, and `f-active-actual-end`'s list written from the field), may
  only grow before the marker, and is frozen by it. They grew twice, both times after an audit and before the
  marker: to the plain wordings of each field, then to the fields' bare stems, then (after a third audit) to
  their inflections, a risk rating, closure and expiry, and the words of a date range (`since`, `period`,
  `duration`, "from ... to", a range of years), and after a fourth to a bare "rating"; a test holds sentences written
  for each field (never read from the corpus) that its patterns must find. `answerable` names the template of
  (a) to (d) with the same slots, the same frame and the same gold query: the loader checks the slots, the
  frame and the signature but for category, kind and answer type (an (f) answer is always `absent`). The two
  share a Python twin. Every (f) frame is its twin's, word for word, true of any publisher, and names neither
  the lab nor its corpus. The loader requires `neighbour` and `neighbour_reason` (the fair-reader test of A2.5:
  a template fails when the same publisher's record holds a value a fair reader could give as the answer).
- **The second implementation** is a Python function in `kglab.feasibility.goldpy`, named by `python`. It reads
  the records through `kglab.feasibility.facts`, its own reading of the tables and the document index (not the
  builder's; a test holds the few mappings it restates equal to the builder's), and the link files through one
  accessor (`Links`), and **no SPARQL**. It returns the answer and
  whatever the instance checks need (a tie, a currency, the population a set is drawn from).
- **Answers are compared** after one normalisation: IRIs to `scheme:code` or local ids, numbers as decimals,
  sets sorted. The checks record pass or fail, never a set size or a count.

## 3. Signatures and families

The tool parses the gold query with rdflib's SPARQL algebra and computes the signature from its own
extraction, never rdflib's text: the category (and part, side or absence kind), the predicates and property paths
with sequence paths expanded into triples, inverse marks kept and alternatives sorted, a marker for each NOT
EXISTS, MINUS and OPTIONAL group, the constant IRIs in object position, the aggregates as a sorted tuple
(DISTINCT and subquery depth kept), ORDER BY with LIMIT 1 as the superlative MAX or MIN of its direction (a
longer LIMIT is `top:`, an OFFSET `rank:`), the slot types and the answer type. Predicates and constants are
multisets, so two role shortcuts are not one.

**Classes (D-024, Q1).** Only the shortcuts one rule builds from `kgl:shortcutProperty` are merged:
`class:role` stands for the five role shortcuts and for the participation body they come from
(`hasParticipation`, `participationRole` with a role constant, `orgMention`, `resolvedTo`), and `class:date`
for the six date shortcuts and the milestone body. A body that is not complete (a name read through
`mentionName`) keeps its predicates, with its constant written `const:role` or `const:milestone`. Sector, theme,
`correspondsTo`, `hasClassification` and `classifiedAs` stay apart. A test holds the map equal to the ontology's
mappings.

**(e)** has no gold SPARQL. Its signature is the category, the document type, the frame kind and the slot
types (`signature.document_signature`), and the frame kinds are a fixed list in `design.json`, committed before any (e) anchor is counted
(D-025). The list has 25 pairs over 14 kinds, by stratum: `kglab.feasibility.frame_kinds` reads the stratum
from the document's type and date and its project's `instrument_code`, and an (e) template's candidates query
carries the stratum, so no signature pools strata the list treats differently. A document of several projects
is one candidate, and a candidate for a pair only if `kinds_for` gives the kind for every one of its projects.
Every run holds each (e) template's candidates equal to the documents its stratum gives from the committed
fields, and stops on any difference (D-027, A1.2). A (document, kind) anchor is eligible only if the committed
heading rule finds the kind's section in the local text (the `heading` check, section 4). Two replacement rules
apply in draw order and are counted in `TABLE.md`: "section not found" (the gold-writer finds no body that bears
on the question) and "slice-answerable" (every gold fact is stated in the project's open text slice). The census
computes each replacement (D-027, A1.6), line by line in the file's order. A line rejects a drawn (e) instance
of its kind and document: it leaves the deal, unplaced with the reason "replaced at gold-writing", and is never
offered again; the family's next instance in its own queue, its reserve instance of lowest rank, is drawn in its
place. A line may also reject a reserve instance the ladder's category-wide fill took for a family that ran
out, whatever its rank in its own family (the fill can take two of one family), when the gold-writer found it
wanting: it leaves the deal, nothing is promoted, and the fill moves on to the next by rank. What a line may
reject is exactly what the ladder selects, with the lines before it applied: the anchors a gold-writer is
given. Nothing is dealt anew, so the cap of 8 still covers every anchor the
family is ever offered. A family left with fewer drawn than it was dealt (more of its anchors replaced than its
reserve held) is thin, and with no instance it counts toward no floor (R6). A line for an anchor never offered,
for a reserve one the ladder does not select (an order skipped) or for one rejected before stops `--census`; the loader refuses a line
twice, a line with no justification, and a document whose projects give different strata. *(Computed since
2026-12-17, before the marker, after the method audit: the census had only counted the lines. The rule for a
reserve anchor follows the ladder's selection since the third audit.)*

Templates with one signature form one family; a pool that gives two templates one signature under two family
names is refused. The normalisation is unit-tested before any template exists, because the family digest, and so
the split, depends on it. Within each category families are ordered by the digest of
`20261216|family|<signature>`; the first max(2, ceil(F/5)) are dev, the rest test.

## 4. Instances and the checks

For each template the candidates query gives slot bindings. A binding is an instance only if:
1. each slot's printed surface names exactly one entity of its type (236 document titles repeat: a document slot
   prints its reference, the id with its project id or ids and its date, as "wds-1 (project P123456;
   2015-03-01)"; the check reads the id, and a document with no project or with two dates has no reference;
   one with no date prints without it; *changed 2026-12-17, before the marker, D-027 A1.1*);
2. the answer is not empty and is within the cap. (f) inverts this: both implementations must give nothing on
   the bare gold dataset and on the S4 stand-ins, and the query must give nothing on the full build graph too
   (D-024, Q6). The full graph is read through a separate path that takes the normalised gold answer in and
   gives one of three flags out, `nothing`, `equal` or `different`, never an answer (D-026, R11). "Document
   check pending" counts toward no family and no status;
3. a superlative has no tie; a sum keeps one currency and one measure;
4. the answer is not the whole population it is drawn from;
5. the SPARQL and Python answers are equal;
6. (f) only, two document checks (D-027, A2.1 and A2.3; `kglab.feasibility.doccheck`), because a pattern can show
   that a text states a field and never that it does not. `local-document`: no anchor record (the binding's
   project slots) has a local document, a row of the document index; a binding that fails it is "document
   check pending" and counts toward nothing. `document`: the template's `document_patterns` match none of the
   anchor's open text fields (abstract, development objective, IATI descriptions), each read alone, and no chunk
   of a local document or of another record's open text that holds the anchor's printed id as a whole token
   (case kept; no letter or digit on either side). A hit fails the binding; no narrower pattern rescues it.
   The open text is committed and computed in every run; the local texts are read once, by
   `kglab feasibility --document-check`, into `document-check.json` (section 1). An (f) template has a project
   slot, or the loader refuses it;
7. every country slot holds one of the 13 study countries (`study-country`, D-027, B1: it reads that fixed
   list, never the draw, and so is no split; the authoring runner counts a binding that fails it as failed, not
   passing, and the table shows it apart from a wrong side);
8. its anchors are on one side of the split (section 5), matching the family's split; an organisation that spans
   both sides never fills an organisation slot of an aggregate (F2: it appears only where the answer needs pack A
   alone).

**(e)'s checks** are its own, in this order (D-027, A1.3): `surface` (the document's id names one document),
`heading` (`headings.json` lists the kind for the document) and `split`. Checks 2 to 7, the guards, the rerun
and the full-graph flag do not apply: an (e) template has no gold query and no twin. An instance is an eligible
anchor, tagged `none`: available in every scenario, it unlocks nothing. *(Added 2026-12-17 by D-027, A1.3.)*

The failing check is recorded for every rejected binding; the counts go in the table. `kglab.feasibility.instances`
runs them in this order, on S4 (every item stood in), with the guards of section 6 between checks 5 and 6 and
(f)'s full-graph flag last: `surface`, `answer`, `tie-currency`, `population`, `agree`, `guard`,
`local-document`, `document`, `study-country`, `split`, `full-graph`, with (e)'s `heading` after `surface`. *(Amended 2026-12-17 by D-027, A2: the
two document checks added after the guard.)* Three readings, confirmed by D-026 (R5 and R4):
- **Check 1's universe.** A printed surface is compared, with case and spacing folded, against every entity of
  the slot type's universe, a name against every `prefLabel` and `altLabel`; an entity that prints no value or
  several fails. Projects and ADB activities share one universe (`kgl:Project`), because a printed title cannot
  say which kind of record it means. On the current data 548 of 1,512 titled documents and 329 of 1,404 titled
  records fail by title, none by id, and 25 of 691 organisations by name.
- **A spanning record.** A record that names a dev and a test country is treated as an organisation that spans
  both: test only, beside a test country.
- **The static guard and an absence.** The static guard applies to a non-empty answer only: an empty answer
  depends on no lookup (a project with no co-financier has no mention to read), and the inverted check 2 and the
  per-instance rerun still hold it. The exemption touches (f) only, because check 2 rejects every other empty
  answer. Every accessor logs a lookup on a miss, which a test holds for each, and the table counts the (f)
  instances tagged `none` whose gold query names a link predicate. G7 (section 7) reruns the negating ones
  under every scenario.

## 5. The split of an entity (F2)

- **Project or record:** dev if every study country it names is a dev country, else test. One that names both
  sides (14 records: 13 GCF, 1 EBRD) anchors test questions only, scoped to a test country, and never appears in a
  few-shot example.
- **ADB activity:** follows its source project. **Census operation:** one unit, whole to one side.
- **Document:** follows its project; usable only if all its projects are on one side. The tool asserts that
  this always holds.
- **Organisation:** dev if every project mentioning it is dev, test if every one is test; one that spans both
  anchors test only, scoped to a test country.
- **Country:** dev or test as the country draw put it. A country outside the 13 study countries has no side,
  and the `study-country` check, just before the split, fails a slot that holds one: the graph holds such a
  country's records only where they also name a study country, so a question about it would be answered from
  part of its records. (Set while the pool was written; ratified by D-027, B1, which made it a check of its own.)
- **Publishers and registry organisations** are glossary entities: they fill a slot only beside a country slot.
- **Concepts:** beside a country slot, they follow it. A concept that is the only anchor is dev if the first 8
  hex digits of the SHA-256 of `20261216|concept|<scheme>:<code>`, read as an integer, are divisible by 5.

## 6. Tags and required items: derived from what the Python side reads

Every lookup the Python implementation makes through `Links` (`kglab.feasibility.links`) is recorded, with its
layer and item. `Links` keeps no cache and its log is reset for each instance. A mention carries only what the
record prints (project, role, name, reference), so a twin reads a link only through a logged lookup; the
mentions come from the builder's own rules (`build.mention_rows`), the rules that write the graph's mentions
and the exact layer. A pack B anchor is an item of its own, `anchor:<organisation>`: the owner verifies its
whole mention set, so it stands in with the organisation's resolver links and needs no pack A item beside it.

Two guards stop a Python side that reads less than its SPARQL twin: **statically**, the link predicates in the
gold query (`resolvedTo`, the role shortcuts, `org:subOrganizationOf`, `closeMatch`, `broadMatch`,
`correspondsTo`), found inside paths, `EXISTS` groups and subqueries too, imply a minimum tag set, which the
recorded tags must contain; **per instance**, the SPARQL is rerun on the gold dataset with the stand-in layers
cut down to the instance's required items (the bare gold dataset for `none` and `registry-exact`), and must give
the same answer. The guard reads one layered store (`kglab.feasibility.layered`): the gold dataset, each item's
quads in a graph of its own and what the rules infer from each item in another, with the query's default graph
set to the graphs it may read. It is exact only because no rule joins two items, and its build checks that: each
inferred triple has one owning item, no inferred triple is lost when an item is added, and the union equals the
materialised store of every item. So a gold query may not use `GRAPH`.

| Lookup | Tag | Item |
|---|---|---|
| A mention resolved by an exact crosswalk or the registry; a registry organisation's parent | `registry-exact` | none (no owner verdict) |
| A mention resolved inside a resolver merge group | `er-verified` | the merge group (pack A) |
| A mention resolved to an unmerged organisation (a one-record cluster) | `er-verified` | its anchor (pack B), whatever the answer type (D-026, R1 and G-org) |
| A registry organisation whose cluster holds a non-registry record the lookup touches, in its country and role scope (D-024, Q4) | `registry-exact` and `er-verified` | that merge group (pack A) |
| An organisation's mentions, for any aggregate over an organisation slot: set, count, sum or superlative (D-024, Q3 and Q5) | `er-verified` | the anchor (pack B) |
| A D-014 decision, a link or a non-link | `enrich-verified` | the concept |
| A record's census pairs: every pair the census pack shows that touches it, accepted, review or near miss (D-026, R2) | `census-verified` | each pair |

An instance with no lookup is `none`. A single answer that is an unmerged organisation is the name the record
prints, read through `orgMention` and `mentionName`, so it is `none` too, and its frame says "named on the record
as" (D-024, Q3); a query that uses `resolvedTo` or a role shortcut is never `none`. A lookup through
`resolvedTo` claims the organisation's identity, and only pack B verifies a one-record cluster, so every such
lookup needs the anchor, in a set, count or sum too (D-026 amends D-024 Q3's "unmerged members need nothing";
before it, such a set failed the per-instance guard, as a fixture test recorded). A set or count of the names a
record prints, read through `mentionName`, is `none`, and its frame says names. A set or count over a DAC code reads every decision of the World Bank taxonomy for the projects in its
scope, so its required items are that closure (F3); a reverse lookup (which sectors map to code X) reads all 62
sector decisions. A set of organisations as the answer needs every merge group its mentions touch. The
enrichment stand-in is the D-014 links and non-links only, never the 13 `skos:broader` triples of
`graph:enrich`. For the census the unverified layers are stood in by the AI proposals (the resolver's clusters,
the D-014 links, the AI-accepted pairs, with the review pairs and near misses standing in as no match, as a
non-link does); the SPARQL side runs on the gold dataset plus those stand-in layers, materialised. With every
item stood in (S4) it reads the materialised store of every item directly, which holds the same triples as the
layered store's union (checked when it is built): a triple pattern with a constant object is planned badly over
a default graph of some 2,000 named graphs.

**Scenarios** are item sets read from a file, because F6 freezes which packs *and items* came back. S0 to S4 are
presets: S0 nothing verified; S1 pack A; S2 pack A and the enrichment whitelist; S3 packs A and B; S4 every
pack. An instance is available under a scenario when every required item is in it.

## 7. Draws

Every draw orders by the SHA-256 of `20261216|<purpose>|<stable id>` (`kglab.feasibility.draw`).
- **Instances:** within a family, candidates are ordered by `20261216|instance|<family>|<slot values>` and taken
  in passes over the countries in code order, one per country per pass. Across a category, instances are dealt
  **one per family per turn until the planned count** of EVAL_DESIGN section 2 (test 40, 60, 40, 60, 40, 40; dev
  10, 14, 12, 14, 10, 10), so each family holds as few as the pool allows and never more than 8; everything after
  is the reserve, in order. The planned counts are in `design.json`. **R3** (D-026, an amendment to F2):
  dealing goes on past the planned count in the same way to give the reserve, and the cap of 8 holds over a
  family's drawn and reserve instances together, because the ladder fills from the reserve. Instances past the
  eighth are listed "beyond the cap" in `instances.jsonl`, counted in the table, and never offered.
- **Pack B,** in one pass: validity on the S4 stand-ins (every cluster treated as verified); eligibility; F2's two
  strata and three rounds by `20261216|packB|<representative record>` (a record is the resolver's name record:
  the frame is 147 clusters, 58 with several records and 89 with one, and the draw takes 17 and 13; D-024, Q2);
  the 600-row cut from the end; organisation-slot instances whose anchor was not drawn are discarded; then the
  instance draw and the reserve; then the whitelist closure and its cap. Every drawn anchor must still have an
  instance after the cap; if not, it is reported, never redrawn.
- **The owner's audit of (f)** (D-027, A2.4), after the first counted census: the drawn (f) instances of both
  splits, ordered within a template by `20261216|f-audit|<template id>|<slot values>` (the values in the
  template's slot order, joined by `|`) and across templates by `20261216|f-audit-template|<template id>`; one
  item per template per turn until 30, or until none is left. The pack holds ids only. For each item the local
  command prints the question (the frame with each printed surface) and the whole of the text the check read:
  the anchor's open text fields, other records' open-text chunks that name it, and the chunks of local
  documents that name it, each document read once and only with the index's hash. The draw refuses unless a
  fresh census gives the committed `instances.jsonl`, and refuses a slot value holding `|` (two bindings would
  share an id) or an item twice; the pack is read back only if every item is an id, a template and text slot
  values whose id they make. A pack item whose template has left the pool is "stale": not asked, listed in the
  table, and its verdict, if it had one, still counts; one never answered leaves the count expected. An item
  whose question cannot be printed (a slot with no single printed surface) is not asked: no arm could read it,
  so the census counts it stale, and the sitting says so. "Unsure" counts as "stated". A stated item is a gold error. The census
  keeps it dealt and gives it, and every other template's binding of the same family and slot values (R9's
  siblings), the item `audit:stated`, which no scenario holds: it is never available, the ladder's usual
  category fill takes its place, and no sibling returns the same question. A placed (f) instance, drawn or
  reserve, outside the pack is counted "not audited". The table prints beside (f) the number drawn, audited and
  stated, and the status; `instances.jsonl` marks each such row `stated_in_audit`. The audit is scored only
  when every item expected has its verdict: then the share with its Wilson 95% interval, and "the document check
  failed its audit" when more than one in ten are stated (more than 3 of 30), and H-S2 is then not assessed. The
  same status, never scored, comes as soon as the items stated pass a tenth of those expected, since no answer
  left could save the audit. That status heads `TABLE.md` in bold and labels (f) in the
  ladder, by-source and sensitivity rows. Otherwise, before then, the status is "audit incomplete: k of n
  answered", never scored; with no verdicts, "absent by rule and by committed patterns; not audited by the owner". Nothing is
  retuned and nothing is rerun. The sitting saves each answer as it is given (through a temporary file); an
  answer is not revised by the command, and a name is matched only as the whole ASCII token, so the read is
  strict. *(Changed 2026-12-17, before the marker, after the method audit: the stated item was set aside before
  the deal, which let an R9 sibling return the same question beyond the cap; a partial audit was scored. The
  stale and certain-failure rules and the row flag were added after the second audits; an item whose question
  cannot be printed, at first offered only "unsure", is not asked and counts stale since the third.)*
- **Whitelist:** the closure of section 6 over dev and test, reserves included; all 62 sector decisions once a
  cross-taxonomy template survives; above 110, theme-crossing templates are dropped by highest family digest
  and among templates of one family, the one with the highest SHA-256 of `20261216|template|<template id>`
  (**W**, D-026: no order follows a name the maintainer chose); the closure is taken again after each drop. The
  19 fallback links are always on it (D-020). A closure still above 110 when no theme-crossing template is left
  stops `--census` with an error: concepts are never dropped (D-026, reviewer G4).

The rulings of D-026 on the census (`kglab.feasibility.run`, `kglab.feasibility.world`):
- **R8** (an amendment to D-024 Q3 and to "organisation-slot instances" above). Every instance that needs an
  `anchor` item outside the drawn and uncut anchors is discarded before the deal, whatever its slot: no pack can
  make it available. The table counts the discards per category, split by kind (the missing anchor fills an
  organisation slot, or not) and by cause (not drawn, or cut), and adds a sensitivity block: each category's
  status under each scenario had those instances been dealt and left unavailable. Under G-org an unmerged
  organisation is lost only through its anchor, so the table's "slot instances lost to unmerged organisations"
  are R8's organisation-slot discards.
- **R1.** The table counts, per category, the instances that need an anchor for an organisation that fills no
  slot, and how many of them survive R8; such an instance survives only when its organisation was also drawn as
  a slot anchor.
- **R9.** One binding in one family is one instance (F2's draw key cannot tell two templates apart). After the R8
  discard, the template with the smallest SHA-256 of `20261216|duplicate|<family>|<slot values>|<template id>`
  keeps the binding, chosen per binding, so no template wins everywhere; the others are unplaced, naming the
  winner. The table counts the bindings given by several templates, and those whose answers or tag sets differ
  (the answers are compared by digest in memory, never written). Template ids are frozen at the pool-complete
  commit.
- **R11** (`kglab.feasibility.world`). An instance's country, the lane of its family's queue, is its country
  slot's value; without one, the first in code order of the study countries of the records its slot entities
  stand on (a project's record, an ADB project's activities, a document's projects, an organisation's
  mentioning records); `none` when they name no record. The table's column is headed "lane", not coverage. An
  instance carries the set of those records' publishers (section 8 says how a category is source-dominated). A
  test instance *touches a dev entity* when its answer holds a dev-country entity, a dev country, or an entity
  that spans both sides. A competency question's instance is its *full-graph instance* when the full build graph
  gives its gold answer (flag `equal`); the table counts `different` per competency question too.
- **R10.** A template crosses the taxonomies when its gold query reads `skos:closeMatch` or `skos:broadMatch`;
  F3's "cross-taxonomy set and count templates" are those that also answer a set or a count. A dropped template
  keeps its instances and their places; they are available in no scenario and the table counts them as "dropped
  at the whitelist cap". The layered store refuses any other predicate that links a World Bank concept and a DAC
  concept, either way round, so the reading holds on every run.
- **Disjoint** (reviewer G5). Computed over the placed instances: a category's anchors are disjoint when none of
  its instances' slot entities also fills a slot of a placed instance of the other split. Glossary slots are
  exempt, and so is a concept beside a country slot, which follows the country (F2). The ladder reads the result,
  and the table lists any entity in both splits.
- **G7.** After the deal, each placed instance whose gold query holds NOT EXISTS, MINUS or OPTIONAL is run again
  under every preset scenario in which it is available; an answer that differs from the one it gave with every
  item stood in stops `--census` and names the template. The limit stays on record: a verdict can still add a
  link that no stand-in holds.
- **Category x** (G-F4). A template whose gold query names `kgl:correspondsTo` or `kgl:matchedProject` is
  category `x`, in `eval/templates/x/`; the loader refuses those predicates in (a) to (f) and requires one in x.
  Its families are split and its instances queued by the usual rules, at most 8 a family, with no planned count,
  no ladder and no status; it takes no part in pack B's eligibility, the whitelist, a category's families or
  deal, or what a pack unlocks. The table gives it a block of its own under S4: families, instances, anchors,
  census pairs, by lane, and Uzbekistan's share.
- **(f) per family** (D-027, A2.7). Each (f) family's absence kind; its bindings pending the document check
  (`local-document`), hit (`document`) and clear (past both checks); its answerable twins, their valid
  instances, and any twin family on the dev side, which leaves the (f) family no test twin; and the publishers
  of each side's placed instances.
- **(e) per family** (D-027, A1.5 and A1.6). Each (e) family's anchors eligible, drawn and in reserve, the
  replacements logged against its kind among its anchors (`data/feasibility/v1/e-replacements.jsonl`, one
  line each, none before gold-writing), and "thin" when more were replaced than its reserve held, so it keeps
  fewer drawn than it was dealt (section 3 says how the census computes each); the table prints drawn and
  reserve as first dealt; then all replacements by kind and by stratum.
- **Study country apart** (D-027, B1). Per category, the bindings that fail `study-country` and, beside them,
  those that fail `split` (the wrong side), so a binding outside the study is never read as a side's loss.

## 8. The ladder (F5)

Applied per category under each scenario: feasible (8 test families, 2 dev, the planned questions, disjoint);
fill from reserves, then reserve templates tagged `none` or `registry-exact`; two thirds of the planned
questions runs at the reachable number; below that, or under 8 test families, "not assessed". The status in the
table is "reached with margin" at 12 or more test families, "reached, no margin" at 8 to 11, "short" below 8.
A category with more than 60% of its test instances from one source is flagged "source-dominated"; (e) is
flagged "source-dominated (by construction)", never exempted. (e)'s status is "anchors eligible, gold pending":
never "reached", never margin, and "not evidenced" for C4 and C5; the ladder runs again when its gold exists
(D-024, Q6). (e)'s eligibility rates are reported by stratum, and every (e) claim is over "documents with a
detectable section of the kind" (D-025).

The rulings of D-026 on the ladder (`kglab.feasibility.ladder`):
- **R6.** A test family counts toward the floor of 8 and toward the family status when it is a family of
  non-reserve templates and holds at least one instance in the selected test set after the fill, drawn or from
  its own reserve; the same rule gives the dev count of 2. A family of reserve templates never counts, and
  qualifies for the fill only when the union of its placed instances' tags is within `none` and
  `registry-exact`. The table prints both numbers, the families counted and (in brackets) those holding an
  available drawn instance. The step is "filled" whenever any instance was filled.
- **R7.** The test split alone decides the step. Dev families under 2, or dev instances under the planned count
  after the same fill, make the status "<step>, dev short"; "feasible" is never printed alone for such a
  category, and (e), whose status is fixed, carries the flag beside it.
- **R11, source.** A category is "source-dominated" when one publisher is among the publishers of more than 60%
  of its test instances; an instance with several publishers counts once for each. `mixed` (several publishers)
  and `none` (no record) are shown beside the publishers, and neither is a source for the test.

The ladder refuses entries the draw cannot have made (more drawn instances than planned, or a family the pool
lacks).

**The table** (`kglab.feasibility.table`). Pack A's items are the merge groups, pack B's the drawn anchors
(after the cut), the enrichment pack's the whitelist, the census pack's every pair it shows: the AI-accepted
pairs, the review pairs and the near misses (D-026, R2; it verifies the pairs shown, not that no match was
missed). S0 to S4 are unions of them. What a pack unlocks is counted twice over every valid instance, drawn or reserve: *alone* (over
S0) and *last* (over S4 without it), with the alone count per estimated owner minute at the estimates of Asks 3
to 5 of the Phase 2 close (packs A and B and the enrichment pack 45 to 60 minutes each, the census 30 to 45).

The table also reports what F2 and F5 ask for besides: (d)'s d1 test families on the DAC side and on the World
Bank side, with the d2 count beside them (C3 is assessed only with 3 or more d1 families on each side, a
family counted by R6's rule; D-027, B3); (d1) through the ladder alone; (b) with and without the
`er-verified` families; that no few-shot example has a test signature; how many test answers touch a dev entity;
the concept split against D-014's 65 and 158; the 600-row cut and what it costs (b); pack B's draw against its
frame (17 of 30 against 58 of 147) with (b)'s results per stratum; the instances answered with an unmerged
organisation's printed name and the slot instances lost to unmerged organisations; that pack A verifies a
registry cluster's merge, not that no mention was missed; (f) by absence kind and per family, with its answerable twins; (e) per family, with its replacements;
`study-country` apart from the wrong side; and one full-graph instance per competency question that a
template carries (14 of 17; D-027, A3): CQ05, CQ06 and CQ12 stay fixture tests in `tests/cq/`, the loader
refuses a template that names one, and CQ08 is carried in category x, outside every ladder.

## 9. Errata (D-026, reviewer G8)

The council papers stay unedited; these corrections to them hold here:
- R8's dossier said the discarded instances had "the same availability" as the dealt ones. They do not: a
  dealt instance can be made available by a pack, a discarded one by none.
- R1's "30 of 147" understates the cost of anchors for organisations that fill no slot: under G-org every
  resolver lookup that lands on an unmerged organisation needs its anchor.
- R9's "they ask one question" is wrong: two role templates of one `class:role` family ask two questions about
  one project. One binding is still one instance, because F2's draw key cannot tell the templates apart.
- The reviewer's "never eligible" (R1) is too strong: such an instance survives when its organisation was also
  drawn as a slot anchor, as the maintainer's checks show.
