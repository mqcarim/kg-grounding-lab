"""Write croissant.json (Croissant 1.0) for a release of kg-grounding-lab.

Every file is pinned to the release tag: its URL names the tag and its SHA-256 is read from the git blob at
``--ref`` (the commit the tag will point at, or its parent when only croissant.json changes in between). The
published graph and the source deposit are release assets, so their URLs and hashes never change.

    uv run python scripts/make_croissant.py --tag v0.5.1 --graph ../graph-0.5.1.nq.gz \
        --deposit ../kglab-sources-0.5.1.tar.gz

See docs/MAINTAINING.md, release checklist.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tomllib
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SITE = "https://github.com/mqcarim/kg-grounding-lab"
RAW = "https://raw.githubusercontent.com/mqcarim/kg-grounding-lab/"
CCBY = "https://creativecommons.org/licenses/by/4.0/"

ARGS = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ARGS.add_argument("--tag", required=True, help="the release tag the URLs name, e.g. v0.5.1")
ARGS.add_argument("--ref", default="HEAD", help="the git ref whose blobs are hashed (default HEAD)")
ARGS.add_argument("--graph", type=Path, required=True, help="the graph-X.Y.Z.nq.gz release asset")
ARGS.add_argument("--deposit", type=Path, required=True, help="the kglab-sources-X.Y.Z.tar.gz release asset")
ARGS.add_argument("--out", type=Path, default=REPO / "croissant.json")
OPTS = ARGS.parse_args()
TAG: str = OPTS.tag
VERSION = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
if f"v{VERSION}" != TAG:
    raise SystemExit(f"--tag {TAG} does not name the package version {VERSION}")


def blob_sha(path: str) -> str:
    data = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{OPTS.ref}:{path}"], capture_output=True, check=True
    ).stdout
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fo(fid: str, path: str, fmt: str, desc: str) -> dict[str, Any]:
    return {
        "@type": "cr:FileObject",
        "@id": fid,
        "name": fid,
        "description": desc,
        "contentUrl": RAW + TAG + "/" + path,
        "encodingFormat": fmt,
        "sha256": blob_sha(path),
    }


def asset(fid: str, path: Path, fmt: str, desc: str) -> dict[str, Any]:
    return {
        "@type": "cr:FileObject",
        "@id": fid,
        "name": fid,
        "description": desc,
        "contentUrl": f"{SITE}/releases/download/{TAG}/{path.name}",
        "contentSize": f"{path.stat().st_size} B",
        "encodingFormat": fmt,
        "sha256": file_sha(path),
    }


JL = "application/jsonlines"
JS = "application/json"

distribution = [
    fo(
        "data/build/build-report.json",
        "data/build/build-report.json",
        JS,
        "The graph build's report: N-Quads SHA-256 of the built graph and of the store dump, quad, project, "
        "mention and chunk counts, SHACL result, values not stored. The lab's own; CC BY 4.0.",
    ),
    asset(
        "graph.nq.gz",
        OPTS.graph,
        "application/gzip",
        "The published graph: the built graph, the quads the rules infer and the ontology, gzip-compressed "
        "N-Quads, a release asset (the project site serves the same graph). Not in git; rebuilt by `kglab "
        "all "
        "--offline` and `kglab site`. The unpacked N-Quads hash to build-report.json's store_nquads_sha256. "
        "Mixed licence: the lab's own triples CC BY 4.0, source values under their source's licence; each "
        "named graph states its source file's licence in graph:prov.",
    ),
    asset(
        "kglab-sources.tar.gz",
        OPTS.deposit,
        "application/gzip",
        "The open deposit (D-021): the 39 source files the graph was built from, each under its publisher's "
        "licence, with personal data removed (IATI contact-info; sentences naming staff in World Bank text), "
        "and the public chunk list of the World Bank project documents (no text). `kglab fetch "
        "--from-archive` "
        "restores the raw cache from it; the tables rebuild byte for byte.",
    ),
    fo(
        "ontology/kgl.ttl",
        "ontology/kgl.ttl",
        "text/turtle",
        f"The OWL ontology (version {VERSION}) the graph uses. CC BY 4.0 (D-017).",
    ),
    fo(
        "data/normalised/worldbank.jsonl",
        "data/normalised/worldbank.jsonl",
        JL,
        "World Bank projects in scope, allow-listed fields. Source data: World Bank, CC BY 4.0.",
    ),
    fo(
        "data/normalised/iati.jsonl",
        "data/normalised/iati.jsonl",
        JL,
        "IATI activities in scope of ADB, AfDB, EBRD and GCF. Source data under each publisher's declared "
        "licence: ADB and AfDB CC BY 4.0, EBRD ODC-BY 1.0, GCF CC0 1.0.",
    ),
    fo(
        "data/normalised/codes.jsonl",
        "data/normalised/codes.jsonl",
        JL,
        "IATI code lists (Sector, SectorCategory, Country, Currency, PolicyMarker) and the World Bank "
        "country "
        "list. Source data: IATI Standard and World Bank, CC BY 4.0.",
    ),
    fo(
        "data/normalised/tables.json",
        "data/normalised/tables.json",
        JS,
        "Counts per source, exclusions by reason, scope hash and table version. The lab's own; CC BY 4.0.",
    ),
    fo(
        "data/er/records.jsonl",
        "data/er/records.jsonl",
        JL,
        "Organisation name records as each source wrote them, with source, country and roles. Names stay "
        "under "
        "their source's licence; the record structure is the lab's (CC BY 4.0).",
    ),
    fo(
        "data/er/pairs.jsonl",
        "data/er/pairs.jsonl",
        JL,
        "Scored and rule-joined name pairs. The lab's own; CC BY 4.0.",
    ),
    fo(
        "data/er/clusters.jsonl",
        "data/er/clusters.jsonl",
        JL,
        "Resolver version 2 clusters: one row per name record. The lab's own; CC BY 4.0.",
    ),
    fo(
        "data/er/summary.json",
        "data/er/summary.json",
        JS,
        "Resolver run summary and frame sizes. The lab's own; CC BY 4.0.",
    ),
    fo(
        "data/er/gold/labels.jsonl",
        "data/er/gold/labels.jsonl",
        JL,
        "Entity-resolution gold v1 answer key (D-012): AI consensus of two Claude models, not hand-checked. "
        "CC BY 4.0.",
    ),
    fo(
        "data/er/gold/design.jsonl",
        "data/er/gold/design.jsonl",
        JL,
        "Gold v1 sample: pairs, strata, stratum sizes and the prediction frozen at draw time. CC BY 4.0.",
    ),
    fo(
        "data/er/gold/candidates.jsonl",
        "data/er/gold/candidates.jsonl",
        JL,
        "Gold v1 pairs as shown to the labellers (names as the sources wrote them). Mixed: names under their "
        "source's licence, structure CC BY 4.0.",
    ),
    fo(
        "data/er/gold/ai-round-1.jsonl",
        "data/er/gold/ai-round-1.jsonl",
        JL,
        "Gold v1, round 1 (Claude Sonnet 5.5) labels.",
    ),
    fo(
        "data/er/gold/ai-round-2.jsonl",
        "data/er/gold/ai-round-2.jsonl",
        JL,
        "Gold v1, round 2 (Claude Opus 5.5) labels.",
    ),
    fo(
        "data/er/gold/evaluation.json",
        "data/er/gold/evaluation.json",
        JS,
        "Gold v1 evaluation of resolver version 1.",
    ),
    fo(
        "data/er/gold-v2/labels.jsonl",
        "data/er/gold-v2/labels.jsonl",
        JL,
        "Entity-resolution gold v2 (holdout) answer key (D-013): AI consensus of two Claude models, not "
        "hand-checked. CC BY 4.0.",
    ),
    fo(
        "data/er/gold-v2/design.jsonl",
        "data/er/gold-v2/design.jsonl",
        JL,
        "Gold v2 holdout sample: pairs, strata, stratum sizes, match weight and the prediction frozen at "
        "draw "
        "time. CC BY 4.0.",
    ),
    fo(
        "data/er/gold-v2/candidates.jsonl",
        "data/er/gold-v2/candidates.jsonl",
        JL,
        "Gold v2 pairs as shown to the labellers (names as the sources wrote them). Mixed licence, as v1.",
    ),
    fo(
        "data/er/gold-v2/ai-round-1.jsonl",
        "data/er/gold-v2/ai-round-1.jsonl",
        JL,
        "Gold v2, round 1 (Claude Sonnet 5.5) labels.",
    ),
    fo(
        "data/er/gold-v2/ai-round-2.jsonl",
        "data/er/gold-v2/ai-round-2.jsonl",
        JL,
        "Gold v2, round 2 (Claude Opus 5.5) labels.",
    ),
    fo(
        "data/er/gold-v2/evaluation.json",
        "data/er/gold-v2/evaluation.json",
        JS,
        "Gold v2 evaluation of resolver version 2.",
    ),
    fo(
        "data/er/gold-v2-addendum/design.jsonl",
        "data/er/gold-v2-addendum/design.jsonl",
        JL,
        "Recall addendum sample (D-019, post hoc): 3,500 drawn never-scored pairs and all 1,113 cannot-link "
        "pairs, with strata and sub-strata. CC BY 4.0.",
    ),
    fo(
        "data/er/gold-v2-addendum/draw.json",
        "data/er/gold-v2-addendum/draw.json",
        JS,
        "Recall addendum draw record (D-019).",
    ),
    fo(
        "data/er/gold-v2-addendum/labels.jsonl",
        "data/er/gold-v2-addendum/labels.jsonl",
        JL,
        "Recall addendum answer key (D-019, post hoc): AI consensus of two Claude models. CC BY 4.0.",
    ),
    fo(
        "data/er/gold-v2-addendum/evaluation.json",
        "data/er/gold-v2-addendum/evaluation.json",
        JS,
        "Recall addendum estimates (D-019, post hoc).",
    ),
    fo(
        "data/enrich/links.jsonl",
        "data/enrich/links.jsonl",
        JL,
        "World Bank sector and theme concepts linked to DAC purpose codes (D-014): one row per concept, the "
        "published link and both AI rounds. CC BY 4.0.",
    ),
    fo(
        "data/enrich/concepts.jsonl",
        "data/enrich/concepts.jsonl",
        JL,
        "World Bank sector and theme concepts in scope, with split. Names: World Bank, CC BY 4.0.",
    ),
    fo(
        "data/enrich/targets.jsonl",
        "data/enrich/targets.jsonl",
        JL,
        "DAC purpose codes, categories and groups (names only, from the IATI code lists, CC BY 4.0).",
    ),
    fo(
        "data/enrich/evaluation.json",
        "data/enrich/evaluation.json",
        JS,
        "Enrichment link counts and spot-check status.",
    ),
    fo("data/enrich/method.json", "data/enrich/method.json", JS, "The frozen baseline matcher's method."),
    fo(
        "data/enrich/baseline.jsonl",
        "data/enrich/baseline.jsonl",
        JL,
        "The frozen embedding baseline's predictions.",
    ),
    fo(
        "data/enrich/gold-dev/labels.jsonl",
        "data/enrich/gold-dev/labels.jsonl",
        JL,
        "Enrichment development split key (65 concepts): AI consensus. CC BY 4.0.",
    ),
    fo(
        "data/enrich/gold-test/labels.jsonl",
        "data/enrich/gold-test/labels.jsonl",
        JL,
        "Enrichment test split key (158 concepts): AI consensus. CC BY 4.0.",
    ),
    fo(
        "data/enrich/spot-check/sample.jsonl",
        "data/enrich/spot-check/sample.jsonl",
        JL,
        "The 30 links drawn for the owner's spot-check (pending).",
    ),
    fo(
        "data/census/candidates.jsonl",
        "data/census/candidates.jsonl",
        JL,
        "Cross-source project census candidate pairs (D-018), frozen before rating, with the tiers that "
        "found "
        "them. CC BY 4.0.",
    ),
    fo(
        "data/census/audit.jsonl",
        "data/census/audit.jsonl",
        JL,
        "The 300 random pairs the title filter drops, rated with the candidates (D-018). CC BY 4.0.",
    ),
    fo(
        "data/census/design.json",
        "data/census/design.json",
        JS,
        "Census draw record: seed, stop words, counts (D-018).",
    ),
    fo(
        "data/census/labels.jsonl",
        "data/census/labels.jsonl",
        JL,
        "Census AI key (D-018): both rounds and the decision for each of the 2,794 pairs; pending the owner "
        "(D-020). CC BY 4.0.",
    ),
    fo("data/census/summary.json", "data/census/summary.json", JS, "Census summary of the AI key (D-018)."),
]


def field(  # noqa: PLR0913 (one argument per Croissant field attribute)
    rs: str, file_id: str, name: str, dtype: str, desc: str, *, repeated: bool = False
) -> dict[str, Any]:
    f: dict[str, Any] = {
        "@type": "cr:Field",
        "@id": f"{rs}/{name}",
        "name": name,
        "description": desc,
        "dataType": dtype,
        "source": {"fileObject": {"@id": file_id}, "extract": {"column": name}},
    }
    if repeated:
        f["repeated"] = True
    return f


T, INT, B, F = "sc:Text", "sc:Integer", "sc:Boolean", "sc:Float"
ER_LABEL = "same, different or unsure (the two AI rounds differed)."


def er_key(rs: str, file_id: str, desc: str) -> dict[str, Any]:
    return {
        "@type": "cr:RecordSet",
        "@id": rs,
        "name": rs,
        "description": desc,
        "field": [
            field(rs, file_id, "pair_id", T, "Pair id; joins the design and candidates files."),
            field(rs, file_id, "label", T, "Answer key: " + ER_LABEL),
            field(
                rs,
                file_id,
                "labelled_by",
                T,
                "Always ai-consensus: the rule that turns two AI rounds into a key.",
            ),
            field(rs, file_id, "labelled_at", "sc:Date", "Date the key was written."),
            field(rs, file_id, "note", T, "Short reason, in the lab's words."),
            field(rs, file_id, "repeat", B, "True for the 30 pairs shown again with sides swapped."),
            field(rs, file_id, "sample_id", T, "The frozen sample this pair belongs to."),
            field(rs, file_id, "guide_version", INT, "Labelling guide version (2)."),
        ],
    }


record_sets = [
    er_key(
        "er-gold-v2-labels",
        "data/er/gold-v2/labels.jsonl",
        "Entity-resolution holdout key (D-013): 443 rows, 413 distinct pairs plus 30 repeats.",
    ),
    er_key(
        "er-gold-v1-labels",
        "data/er/gold/labels.jsonl",
        "Entity-resolution v1 key (D-012), now development data for version 2: 390 rows, 360 distinct pairs "
        "plus 30 repeats.",
    ),
    {
        "@type": "cr:RecordSet",
        "@id": "er-gold-v2-design",
        "name": "er-gold-v2-design",
        "description": "The holdout's frozen sample: one row per distinct pair.",
        "field": [
            field("er-gold-v2-design", "data/er/gold-v2/design.jsonl", "pair_id", T, "Pair id."),
            field("er-gold-v2-design", "data/er/gold-v2/design.jsonl", "left", T, "Left name record id."),
            field("er-gold-v2-design", "data/er/gold-v2/design.jsonl", "right", T, "Right name record id."),
            field("er-gold-v2-design", "data/er/gold-v2/design.jsonl", "stratum", T, "Sampling stratum."),
            field(
                "er-gold-v2-design",
                "data/er/gold-v2/design.jsonl",
                "stratum_size",
                INT,
                "Pairs in the stratum (N_h).",
            ),
            field(
                "er-gold-v2-design",
                "data/er/gold-v2/design.jsonl",
                "same_cluster",
                B,
                "Resolver version 2's prediction, frozen at draw time.",
            ),
            field(
                "er-gold-v2-design",
                "data/er/gold-v2/design.jsonl",
                "match_weight",
                F,
                "Model match weight; empty for pairs the model did not score.",
            ),
            field(
                "er-gold-v2-design",
                "data/er/gold-v2/design.jsonl",
                "draw",
                INT,
                "Draw number (1 = first draw).",
            ),
        ],
    },
    {
        "@type": "cr:RecordSet",
        "@id": "er-addendum-labels",
        "name": "er-addendum-labels",
        "description": "Recall addendum key (D-019, post hoc): 4,613 pairs, no repeats.",
        "field": [
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "pair_id",
                T,
                "Pair id; joins the addendum design file.",
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "label",
                T,
                "Answer key: " + ER_LABEL,
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "round_1",
                T,
                "Round 1 label (Claude Sonnet 5.5).",
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "round_2",
                T,
                "Round 2 label (Claude Opus 5.5).",
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "labelled_by",
                T,
                "Always ai-consensus.",
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "sample_id",
                T,
                "The frozen sample id.",
            ),
            field(
                "er-addendum-labels",
                "data/er/gold-v2-addendum/labels.jsonl",
                "guide_version",
                INT,
                "Labelling guide version (2).",
            ),
        ],
    },
    {
        "@type": "cr:RecordSet",
        "@id": "census-labels",
        "name": "census-labels",
        "description": "Cross-source project census AI key (D-018): 2,494 candidate pairs and 300 audit "
        "pairs. "
        "Pending the owner's confirmation (D-020); not the census count.",
        "key": {"@id": "census-labels/pair"},
        "field": [
            field(
                "census-labels",
                "data/census/labels.jsonl",
                "pair",
                T,
                "Pair id; joins census candidates or audit.",
            ),
            field(
                "census-labels",
                "data/census/labels.jsonl",
                "decision",
                T,
                "accepted (both rounds same), rejected (both different) or review (anything else).",
            ),
            field(
                "census-labels",
                "data/census/labels.jsonl",
                "round_1",
                T,
                "Round 1 label (Claude Sonnet 5.5).",
            ),
            field(
                "census-labels", "data/census/labels.jsonl", "round_2", T, "Round 2 label (Claude Opus 5.5)."
            ),
        ],
    },
    {
        "@type": "cr:RecordSet",
        "@id": "census-candidates",
        "name": "census-candidates",
        "description": "Census candidate pairs, frozen before any rating (D-018).",
        "key": {"@id": "census-candidates/pair"},
        "field": [
            field("census-candidates", "data/census/candidates.jsonl", "pair", T, "Pair id."),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "left",
                T,
                "Left unit (publisher:identifier).",
            ),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "right",
                T,
                "Right unit (publisher:identifier).",
            ),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "days_apart",
                INT,
                "Days between the two units' dates.",
            ),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "shared_words",
                INT,
                "Title content words in common.",
            ),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "tiers",
                T,
                "Tiers that found the pair: exact-reference, co-financing-evidence, blocked-similarity.",
                repeated=True,
            ),
            field(
                "census-candidates",
                "data/census/candidates.jsonl",
                "shared_countries",
                T,
                "Study countries both units name (ISO alpha-2).",
                repeated=True,
            ),
        ],
    },
    {
        "@type": "cr:RecordSet",
        "@id": "enrich-links",
        "name": "enrich-links",
        "description": "Enrichment links (D-014): one row per World Bank concept (223).",
        "key": {"@id": "enrich-links/concept"},
        "field": [
            field(
                "enrich-links",
                "data/enrich/links.jsonl",
                "concept",
                T,
                "World Bank sector or theme concept id.",
            ),
            field(
                "enrich-links",
                "data/enrich/links.jsonl",
                "label",
                T,
                "Published link: dac5:<code> (skos:closeMatch), dac3:<code> (skos:broadMatch) or none.",
            ),
            field(
                "enrich-links",
                "data/enrich/links.jsonl",
                "basis",
                T,
                "agreed, category or group (shared by both rounds), or split (no link).",
            ),
            field(
                "enrich-links", "data/enrich/links.jsonl", "round_1", T, "Round 1 label (Claude Sonnet 5.5)."
            ),
            field(
                "enrich-links", "data/enrich/links.jsonl", "round_2", T, "Round 2 label (Claude Opus 5.5)."
            ),
        ],
    },
]

doc = {
    "@context": {
        "@language": "en",
        "@vocab": "https://schema.org/",
        "citeAs": "cr:citeAs",
        "column": "cr:column",
        "conformsTo": "dct:conformsTo",
        "cr": "http://mlcommons.org/croissant/",
        "rai": "http://mlcommons.org/croissant/RAI/",
        "data": {"@id": "cr:data", "@type": "@json"},
        "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
        "dct": "http://purl.org/dc/terms/",
        "equivalentProperty": "cr:equivalentProperty",
        "examples": {"@id": "cr:examples", "@type": "@json"},
        "extract": "cr:extract",
        "field": "cr:field",
        "fileProperty": "cr:fileProperty",
        "fileObject": "cr:fileObject",
        "fileSet": "cr:fileSet",
        "format": "cr:format",
        "includes": "cr:includes",
        "isLiveDataset": "cr:isLiveDataset",
        "jsonPath": "cr:jsonPath",
        "key": "cr:key",
        "md5": "cr:md5",
        "parentField": "cr:parentField",
        "path": "cr:path",
        "recordSet": "cr:recordSet",
        "references": "cr:references",
        "regex": "cr:regex",
        "repeated": "cr:repeated",
        "replace": "cr:replace",
        "samplingRate": "cr:samplingRate",
        "sc": "https://schema.org/",
        "separator": "cr:separator",
        "source": "cr:source",
        "subField": "cr:subField",
        "transform": "cr:transform",
    },
    "@type": "sc:Dataset",
    "conformsTo": "http://mlcommons.org/croissant/1.0",
    "name": "kg-grounding-lab",
    "description": (
        f"Data products of kg-grounding-lab {VERSION}, a research lab that builds a development-finance "
        "knowledge graph from open World Bank, ADB, AfDB, EBRD and GCF project records and will compare "
        "vector "
        "RAG, knowledge-graph querying and a hybrid for grounding LLM answers. Included: the normalised "
        "source "
        "tables, the graph's build report and ontology, the published graph, the source data deposit, "
        "entity-resolution outputs and gold sets (v1, v2 holdout, recall addendum), the sector-to-DAC "
        "enrichment "
        "links and labels, and the cross-source project census. Every label is the consensus of two Claude "
        "models (Sonnet 5.5 and Opus 5.5), not checked by a person; the owner's verification is pending "
        "(D-012, "
        "D-013, D-018, D-019, D-020). Files in git are pinned to tag {TAG}; the graph and the deposit are "
        "release assets of that tag. Licences: the lab's own labels and data products are CC BY 4.0. Source "
        "data keeps its own licence: World Bank, ADB, AfDB and IATI code lists CC BY 4.0, EBRD ODC-BY 1.0, "
        "GCF "
        "CC0 1.0. See data/README.md and DATA_SOURCES.md. World Bank project document text is not included "
        "in "
        "any form."
    ),
    "license": CCBY,
    "url": "https://github.com/mqcarim/kg-grounding-lab",
    "sameAs": "https://mqcarim.github.io/kg-grounding-lab/",
    "version": VERSION,
    "datePublished": "2026-12-16",
    "inLanguage": "en",
    "creator": {"@type": "sc:Person", "name": "Qasim Carim", "url": "https://github.com/mqcarim"},
    "keywords": [
        "knowledge graph",
        "entity resolution",
        "development finance",
        "IATI",
        "World Bank",
        "retrieval-augmented generation",
        "SPARQL",
        "SKOS",
        "gold labels",
        "LLM evaluation",
    ],
    "citeAs": (
        "@software{carim_kg_grounding_lab_2026, author = {Carim, Qasim}, title = {kg-grounding-lab: when "
        "does "
        "vector RAG, knowledge-graph querying or a hybrid best ground LLM answers?}, version = {"
        + VERSION
        + "}, year = "
        "{2026}, url = {https://github.com/mqcarim/kg-grounding-lab}}"
    ),
    "rai:dataCollection": (
        "Project records fetched once from the World Bank Projects API and the IATI Bulk Data Service, "
        "checksummed in data/manifests/raw.jsonl, normalised through a field allow-list and a privacy filter."
    ),
    "rai:dataAnnotationProtocol": (
        "Two AI models label every item, each in a fresh session given only the guide and the items, blind "
        "to "
        "scores, design and the other model. Agree: their label. Differ: unsure (ER) or review (census). "
        "Guides: docs/LABELLING_GUIDE.md, docs/ENRICHMENT_GUIDE.md, docs/PROJECT_MATCH_GUIDE.md."
    ),
    "rai:dataAnnotationPlatform": (
        "Claude Sonnet 5.5 (claude-sonnet-5-5) and Claude Opus 5.5 (claude-opus-5-5)."
    ),
    "rai:dataLimitations": (
        "No label is verified by a person yet (D-020). Both raters are Claude models and may share blind "
        "spots. "
        "The recall addendum (D-019) is post hoc. Scope: 13 countries, 3 sectors, approved or started from "
        "2000."
    ),
    "rai:personalSensitiveInformation": (
        "Personal fields are never requested (World Bank) or never read (IATI contact-info); free-text "
        "sentences "
        "that name people are dropped (DATA_SOURCES.md section 1). The source deposit removes the same from "
        "its copies of the source files (D-021)."
    ),
    "distribution": distribution,
    "recordSet": record_sets,
}

with OPTS.out.open("w", encoding="utf-8", newline="\n") as fh:
    json.dump(doc, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
