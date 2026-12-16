"""The SHACL regression table.

Each case applies one SPARQL Update to the valid fixture and states *exactly* which constraints must fire
(by the local name of the property shape, the SPARQL constraint, or the node shape for node-level
constraints). A case with nothing expected is a *positive* case: valid data that must not be flagged. The
same table drives the shape mutation check (scripts/shape_mutation.py): deleting or weakening a constraint
must make at least one case fail.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import rdflib
from rdflib.namespace import OWL, RDF, RDFS

from kglab import paths
from kglab.namespaces import KGL, sparql_prologue

PREFIXES = sparql_prologue()

P1 = "project:wb-P000001"
AFDB = "project:iati-46002-XX-0001"
GCF = "project:iati-XM-DAC-47000-FP000"
WB_GRAPH = "graph:src-wb-fixture"
AFDB_GRAPH = "graph:src-afdb-fixture"
CODELISTS = "graph:codelists-fixture"
ER_GRAPH = "graph:er"
PROV_GRAPH = "graph:prov"
FIN1 = "node:wb-P000001-financing-1"
PART1 = "node:wb-P000001-participation-1"
PART3 = "node:wb-P000001-participation-3"
MENTION1 = "mention:wb-1"
MENTION3 = "mention:wb-3"
MS1 = "node:wb-P000001-milestone-approval"
CLASS1 = "node:wb-P000001-classification-1"
GCF_MARKER = "node:iati-XM-DAC-47000-FP000-classification-2"
DOC_LOCAL = "document:wb-D000001"
DOC_OPEN = "document:wb-P000001-abstract"
DOC_LINK = "document:iati-46002-XX-0001-appraisal"
CHUNK_LOCAL = "chunk:0a1b2c3d4e5f6a7b"
CHUNK_OPEN = "chunk:1a1b2c3d4e5f6a7b"
WB_FILE = "srcfile:wb-fixture"
WB_ASSERTION = "graph:src-wb-fixture"
WORLD_BANK = "organisation:world-bank"
SUB_ORGANIZATION_OF = "http://www.w3.org/ns/org#subOrganizationOf"
MATCH_OK = "match:iati-46002-XX-0001--iati-XM-DAC-47000-FP000"
MATCH_REJECTED = "match:wb-P000001--iati-46002-XX-0001"
SOM = "kgv:country-SOM"
SECTOR = "kgv:dac5-14020"
HASH_A = '"' + "a" * 64 + '"'


def drop(s: str, p: str) -> str:
    """Delete every value of s/p, in whichever graph it lives."""
    return f"DELETE {{ GRAPH ?g {{ {s} {p} ?o }} }} WHERE {{ GRAPH ?g {{ {s} {p} ?o }} }}"


def delete(s: str, p: str, o: str) -> str:
    """Delete one triple, in whichever graph it lives."""
    return f"DELETE {{ GRAPH ?g {{ {s} {p} {o} }} }} WHERE {{ GRAPH ?g {{ {s} {p} {o} }} }}"


def add(s: str, p: str, o: str, graph: str = WB_GRAPH) -> str:
    return f"INSERT DATA {{ GRAPH {graph} {{ {s} {p} {o} }} }}"


def move(s: str, p: str, o: str, new_s: str) -> str:
    """Re-attach the triple s/p/o to a different subject, in the same graph."""
    return (
        f"DELETE {{ GRAPH ?g {{ {s} {p} {o} }} }} INSERT {{ GRAPH ?g {{ {new_s} {p} {o} }} }} "
        f"WHERE {{ GRAPH ?g {{ {s} {p} {o} }} }}"
    )


def swap(s: str, p: str, o: str) -> str:
    """Replace every value of s/p with o, in the same graph."""
    return (
        f"DELETE {{ GRAPH ?g {{ {s} {p} ?o }} }} INSERT {{ GRAPH ?g {{ {s} {p} {o} }} }} "
        f"WHERE {{ GRAPH ?g {{ {s} {p} ?o }} }}"
    )


def untype(s: str) -> str:
    """Remove every rdf:type of s (the node keeps its other properties)."""
    return drop(s, "a")


def seq(*updates: str) -> str:
    return " ;\n".join(updates)


@dataclass(frozen=True)
class Case:
    id: str
    update: str
    violations: frozenset[str]
    warnings: frozenset[str] = field(default_factory=frozenset)


def case(cid: str, update: str, *violations: str, warnings: tuple[str, ...] = ()) -> Case:
    return Case(cid, update, frozenset(violations), frozenset(warnings))


def _date_cases() -> list[Case]:
    out = []
    for prop in ("approvalDate", "plannedStartDate", "actualStartDate", "plannedEndDate", "actualEndDate"):
        out += [
            case(f"project-{prop}-not-date", add(P1, f"kgl:{prop}", '"2021"'), f"Project-{prop}"),
            case(
                f"project-{prop}-two-values",
                seq(
                    add(P1, f"kgl:{prop}", '"2010-01-01"^^xsd:date'),
                    add(P1, f"kgl:{prop}", '"2010-01-02"^^xsd:date'),
                ),
                f"Project-{prop}",
            ),
        ]
    out += [
        case(
            "project-closingDate-not-date",
            add(P1, "kgl:closingDate", '"2027-12-31T00:00:00"^^xsd:dateTime'),
            "Project-closingDate",
        ),
        case(
            "project-closingDate-two-values",
            seq(
                add(P1, "kgl:closingDate", '"2027-12-31"^^xsd:date'),
                add(P1, "kgl:closingDate", '"2028-12-31"^^xsd:date'),
            ),
            "Project-closingDate",
        ),
    ]
    return out


def _pointer_cases() -> list[Case]:
    """A shortcut or link property pointing at a node of the wrong class fires exactly its property shape."""
    props = {
        "hasDocument": "Project-document",
        "hasFinancing": "Project-financing",
        "hasSector": "Project-sector",
        "hasTheme": "Project-theme",
        "hasParticipation": "Project-participation",
        "hasClassification": "Project-classification",
        "hasMilestone": "Project-milestone",
        "financedBy": "Project-financedBy",
        "coFinancedBy": "Project-coFinancedBy",
        "implementedBy": "Project-implementedBy",
        "hasBorrower": "Project-hasBorrower",
        "accountableOrganisation": "Project-accountableOrganisation",
    }
    return [
        case(f"project-{p}-wrong-class", add(P1, f"kgl:{p}", "kgv:ea-A"), key) for p, key in props.items()
    ]


# Properties used on several classes have no rdfs:domain; one named shape constrains their subjects instead.
MULTI_DOMAIN_SHAPES = {
    "visibility": "Domain-visibility",
    "sha256": "Domain-sha256",
    "matchProbability": "Domain-matchEvidence",
    "matchMethod": "Domain-matchEvidence",
}


def _domain_cases() -> list[Case]:
    """One case per property: an untyped subject using only that property must break its domain shape.

    Expectations come from the ontology's rdfs:domain declarations, not from the shapes under test, so a
    domain shape that stops targeting a property is caught (a case with several properties would hide it).
    """
    g = rdflib.Graph().parse(paths.ONTOLOGY_FILE)
    out = []
    for kind, value in ((OWL.ObjectProperty, "node:domain-probe-object"), (OWL.DatatypeProperty, '"probe"')):
        for prop in sorted(str(p) for p in g.subjects(RDF.type, kind) if str(p).startswith(str(KGL))):
            name = str(prop).removeprefix(str(KGL))
            domain = g.value(rdflib.URIRef(prop), RDFS.domain)
            expected = MULTI_DOMAIN_SHAPES.get(name) or (
                f"Domain-{str(domain).removeprefix(str(KGL))}" if domain is not None else None
            )
            if expected is None:
                continue  # unconstrained (tests/test_ontology.py keeps this list in step with MULTI_DOMAIN)
            out.append(
                case(f"domain-probe-{name}", add(f"node:domain-probe-{name}", f"kgl:{name}", value), expected)
            )
    return out


RULES_RUN = "activity:rules-probe"
SCHEMA_GRAPH = "graph:vocab-probe"


def _rule_activity(*extra: tuple[str, str]) -> str:
    triples = [("a", "kgl:RuleActivity"), ("kgl:rulesSha256", HASH_A), *extra]
    return seq(*(add(RULES_RUN, p, o, PROV_GRAPH) for p, o in triples))


def _schema_graph(*extra: tuple[str, str]) -> str:
    triples = [
        ("a", "kgl:SchemaGraph"),
        ("prov:wasDerivedFrom", "kgv:schemes"),
        ("kgl:sha256", HASH_A),
        *extra,
    ]
    return seq(*(add(SCHEMA_GRAPH, p, o, PROV_GRAPH) for p, o in triples))


def _provenance_cases() -> list[Case]:
    """The provenance nodes the store and rules engine write (not in the raw fixture), valid and broken."""
    hash_b = '"' + "b" * 64 + '"'
    return [
        case("rule-activity-valid", _rule_activity()),
        case(
            "rule-activity-two-hashes",
            _rule_activity(("kgl:rulesSha256", hash_b)),
            "RuleActivity-rulesSha256",
        ),
        case(
            "rule-activity-hash-not-string",
            _rule_activity().replace(HASH_A, f"{HASH_A}^^xsd:normalizedString"),
            "RuleActivity-rulesSha256",
        ),
        case("schema-graph-valid", _schema_graph()),
        case(
            "schema-graph-two-sources",
            _schema_graph(("prov:wasDerivedFrom", "kgv:geography")),
            "SchemaGraph-derivedFrom",
        ),
        case("schema-graph-two-hashes", _schema_graph(("kgl:sha256", hash_b)), "SchemaGraph-sha256"),
        case(
            "schema-graph-hash-upper-case",
            _schema_graph().replace(HASH_A, '"' + "A" * 64 + '"'),
            "SchemaGraph-sha256",
        ),
        case(
            "schema-graph-hash-not-string",
            _schema_graph().replace(HASH_A, f"{HASH_A}^^xsd:normalizedString"),
            "SchemaGraph-sha256",
        ),
    ]


def _datatype_cases() -> list[Case]:
    """A value of the right shape but the wrong datatype, for constraints no other case reaches."""
    return [
        case("chunk-section-not-string", swap(CHUNK_LOCAL, "kgl:section", "5"), "Chunk-section"),
        case("mention-method-not-string", swap(MENTION1, "kgl:matchMethod", "1"), "OrgMention-method"),
        case("match-method-not-string", swap(MATCH_OK, "kgl:matchMethod", "1"), "ProjectMatch-method"),
        case(
            "scheme-two-labels-one-language",
            add("kgv:org-role", "skos:prefLabel", '"Another name"@en', CODELISTS),
            "ConceptScheme-prefLabel",
        ),
        case("scheme-labels-two-languages", add("kgv:org-role", "skos:prefLabel", '"Rôles"@fr', CODELISTS)),
    ]


CASES: list[Case] = [
    # ---------------------------------------------------------------- Domain shapes (untyped subjects)
    case(
        "domain-project-untyped",
        untype(P1),
        "Domain-Project",
        "Participation-project",
        "Financing-project",
        "Classification-project",
        "Milestone-project",
        "Document-project",
        "ProjectMatch-projects",
    ),
    case(
        "domain-project-property-on-document",
        add(DOC_LOCAL, "kgl:hasStatus", "kgv:status-2"),
        "Domain-Project",
    ),
    case("domain-country-untyped", untype(SOM), "Domain-Country"),
    case(
        "domain-mention-untyped",
        untype(MENTION3),
        "Domain-OrgMention",
        "Domain-matchEvidence",
        "Participation-mention",
    ),
    # The mention of an untyped participation is orphaned too (its user is no longer a kgl:Participation).
    case(
        "domain-participation-untyped",
        untype(PART3),
        "Domain-Participation",
        "Project-participation",
        "OrgMention-participation",
    ),
    case("domain-match-untyped", untype(MATCH_REJECTED), "Domain-ProjectMatch", "Domain-matchEvidence"),
    case("domain-classification-untyped", untype(CLASS1), "Domain-Classification", "Project-classification"),
    case("domain-financing-untyped", untype(FIN1), "Domain-Financing", "Project-financing"),
    case("domain-milestone-untyped", untype(MS1), "Domain-Milestone", "Project-milestone"),
    case(
        "domain-document-untyped",
        untype(DOC_LOCAL),
        "Domain-Document",
        "Domain-sha256",
        "Project-document",
        "Chunk-document",
    ),
    case("domain-chunk-untyped", untype(CHUNK_LOCAL), "Domain-Chunk"),
    case(
        "domain-rule-activity",
        add("activity:loose", "kgl:rulesSha256", HASH_A, PROV_GRAPH),
        "Domain-RuleActivity",
    ),
    case(
        "domain-visibility-on-organisation",
        add(WORLD_BANK, "kgl:visibility", "kgv:visibility-public"),
        "Domain-visibility",
    ),
    case("domain-sha256-on-project", add(P1, "kgl:sha256", HASH_A), "Domain-sha256"),
    case(
        "domain-match-evidence-on-participation",
        add(PART1, "kgl:matchProbability", "0.5"),
        "Domain-matchEvidence",
    ),
    # ---------------------------------------------------------------- Project
    case("project-no-status", drop(P1, "kgl:hasStatus"), "Project-status"),
    case("project-two-statuses", add(P1, "kgl:hasStatus", "kgv:status-4"), "Project-status"),
    case("project-status-source-scheme", swap(P1, "kgl:hasStatus", "kgv:wb-status-active"), "Project-status"),
    case("project-status-not-a-status", swap(P1, "kgl:hasStatus", "kgv:country-KEN"), "Project-status"),
    case(
        "project-two-source-statuses",
        add(P1, "kgl:sourceStatus", "kgv:wb-status-closed"),
        "Project-sourceStatus",
    ),
    case(
        "project-source-status-not-status",
        swap(P1, "kgl:sourceStatus", "kgv:country-KEN"),
        "Project-sourceStatus",
    ),
    case("project-no-location", drop(P1, "kgl:locatedIn"), "Project-country"),
    case(
        "project-location-not-a-place",
        swap(P1, "kgl:locatedIn", SECTOR),
        "Project-location",
        "Project-country",
    ),
    case("project-region-only", swap(P1, "kgl:locatedIn", "kgv:region-eastern-africa"), "Project-country"),
    case("project-region-and-country", add(P1, "kgl:locatedIn", "kgv:region-eastern-africa")),
    case("project-no-identifier", drop(P1, "dcterms:identifier"), "Project-identifier"),
    case("project-empty-identifier", swap(P1, "dcterms:identifier", '""'), "Project-identifier"),
    case("project-two-identifiers", add(P1, "dcterms:identifier", '"P999999"'), "Project-identifier"),
    case("project-identifier-not-string", swap(P1, "dcterms:identifier", "1"), "Project-identifier"),
    case("project-no-title", drop(P1, "dcterms:title"), "Project-title"),
    case("project-two-english-titles", add(P1, "dcterms:title", '"Another title"@en'), "Project-title"),
    case("project-title-without-language", swap(P1, "dcterms:title", '"Plain title"'), "Project-title"),
    case("project-titles-in-two-languages", add(P1, "dcterms:title", '"Projet exemple"@fr')),
    case("project-no-reporter", drop(P1, "kgl:reportedBy"), "Project-reportedBy"),
    case("project-two-reporters", add(P1, "kgl:reportedBy", "organisation:afdb"), "Project-reportedBy"),
    case("project-reporter-not-org", swap(P1, "kgl:reportedBy", "kgv:country-KEN"), "Project-reportedBy"),
    case(
        "project-safeguard-not-category",
        swap(P1, "kgl:hasSafeguardCategory", "kgv:status-2"),
        "Project-safeguard",
    ),
    case("project-two-ea-categories", add(P1, "kgl:hasSafeguardCategory", "kgv:ea-A"), "Project-eaCategory"),
    case(
        "project-two-esf-ratings",
        seq(
            add(P1, "kgl:hasSafeguardCategory", "kgv:esf-high"),
            add(P1, "kgl:hasSafeguardCategory", "kgv:esf-low"),
        ),
        "Project-esfRisk",
    ),
    case("project-ea-category-and-esf-rating", add(P1, "kgl:hasSafeguardCategory", "kgv:esf-moderate")),
    *_date_cases(),
    *_pointer_cases(),
    case(
        "project-two-visibility-labels",
        seq(
            add(P1, "kgl:visibility", "kgv:visibility-public"),
            add(P1, "kgl:visibility", "kgv:visibility-embargoed"),
        ),
        "Project-visibility",
    ),
    case("project-visibility-invalid", add(P1, "kgl:visibility", "kgv:tier-open"), "Project-visibility"),
    case(
        "project-two-approval-milestones",
        seq(
            add(P1, "kgl:hasMilestone", "node:extra-milestone"),
            add("node:extra-milestone", "a", "kgl:Milestone"),
            add("node:extra-milestone", "kgl:milestoneType", "kgv:milestone-approval"),
            add("node:extra-milestone", "kgl:milestoneDate", '"2021-07-01"^^xsd:date'),
        ),
        "Project-milestoneTypeUnique",
    ),
    case(
        "project-corresponds-to-non-project",
        add(P1, "kgl:correspondsTo", "kgv:ea-A"),
        "Project-correspondsTo",
        "Project-correspondsToBacked",
    ),
    case(
        "project-corresponds-and-same-as",
        seq(add(P1, "kgl:correspondsTo", AFDB), add(P1, "owl:sameAs", AFDB)),
        "Project-correspondsTo",
        "Project-correspondsToBacked",
    ),
    case(
        "project-corresponds-to-itself",
        add(P1, "kgl:correspondsTo", P1),
        "Project-correspondsToSelf",
        "Project-correspondsToBacked",
    ),
    case(
        "project-corresponds-on-rejected-match",
        add(P1, "kgl:correspondsTo", AFDB),
        "Project-correspondsToBacked",
    ),
    case("project-corresponds-on-accepted-match", add(AFDB, "kgl:correspondsTo", GCF, AFDB_GRAPH)),
    case(
        "project-approval-after-closing",
        seq(
            add(P1, "kgl:approvalDate", '"2028-01-01"^^xsd:date'),
            add(P1, "kgl:closingDate", '"2027-12-31"^^xsd:date'),
        ),
        warnings=("Project-approvalBeforeClosing",),
    ),
    case(
        "project-planned-start-after-end",
        seq(
            add(P1, "kgl:plannedStartDate", '"2030-01-01"^^xsd:date'),
            add(P1, "kgl:plannedEndDate", '"2029-01-01"^^xsd:date'),
        ),
        warnings=("Project-plannedStartBeforeEnd",),
    ),
    case(
        "project-actual-start-after-end",
        seq(
            add(P1, "kgl:actualStartDate", '"2030-01-01"^^xsd:date'),
            add(P1, "kgl:actualEndDate", '"2029-01-01"^^xsd:date'),
        ),
        warnings=("Project-actualStartBeforeEnd",),
    ),
    case(
        "project-same-start-and-end",
        seq(
            add(P1, "kgl:actualStartDate", '"2030-01-01"^^xsd:date'),
            add(P1, "kgl:actualEndDate", '"2030-01-01"^^xsd:date'),
        ),
    ),
    # Sector shares: CLASS1 gives P1 100.0 in the World Bank sector scheme; add a second sector in the same
    # scheme. The tolerance is +0.5: 100.5 passes, 100.6 warns.
    *[
        case(
            f"project-sector-shares-sum-{100 + float(extra)}",
            seq(
                add(P1, "kgl:hasClassification", "node:extra-classification"),
                add("node:extra-classification", "a", "kgl:Classification"),
                add("node:extra-classification", "kgl:classifiedAs", "kgv:wb-sector-LX"),
                add("node:extra-classification", "kgl:sharePercent", extra),
            ),
            warnings=warned,
        )
        for extra, warned in (
            ("0.5", ()),
            ("0.6", ("Project-sectorShareSum",)),
            ("50.0", ("Project-sectorShareSum",)),
        )
    ],
    # ---------------------------------------------------------------- Project matches
    case("match-one-project", delete(MATCH_REJECTED, "kgl:matchedProject", AFDB), "ProjectMatch-projects"),
    case(
        "match-three-projects",
        add(MATCH_REJECTED, "kgl:matchedProject", GCF, ER_GRAPH),
        "ProjectMatch-projects",
    ),
    case(
        "match-of-non-project",
        seq(
            delete(MATCH_REJECTED, "kgl:matchedProject", AFDB),
            add(MATCH_REJECTED, "kgl:matchedProject", DOC_LOCAL, ER_GRAPH),
        ),
        "ProjectMatch-projects",
    ),
    case("match-no-probability", drop(MATCH_REJECTED, "kgl:matchProbability"), "ProjectMatch-probability"),
    case(
        "match-probability-over-1",
        swap(MATCH_REJECTED, "kgl:matchProbability", "1.01"),
        "ProjectMatch-probability",
    ),
    case(
        "match-probability-negative",
        swap(MATCH_REJECTED, "kgl:matchProbability", '"-0.01"^^xsd:decimal'),
        "ProjectMatch-probability",
    ),
    case(
        "match-probability-integer",
        swap(MATCH_REJECTED, "kgl:matchProbability", "0"),
        "ProjectMatch-probability",
    ),
    case(
        "match-two-probabilities",
        add(MATCH_REJECTED, "kgl:matchProbability", "0.5", ER_GRAPH),
        "ProjectMatch-probability",
    ),
    case("match-no-method", drop(MATCH_REJECTED, "kgl:matchMethod"), "ProjectMatch-method"),
    case("match-empty-method", swap(MATCH_REJECTED, "kgl:matchMethod", '""'), "ProjectMatch-method"),
    case(
        "match-two-methods",
        add(MATCH_REJECTED, "kgl:matchMethod", '"manual-1"', ER_GRAPH),
        "ProjectMatch-method",
    ),
    case("match-no-decision", drop(MATCH_REJECTED, "kgl:matchDecision"), "ProjectMatch-decision"),
    case(
        "match-decision-invalid",
        swap(MATCH_REJECTED, "kgl:matchDecision", "kgv:status-2"),
        "ProjectMatch-decision",
    ),
    case(
        "match-two-decisions",
        add(MATCH_REJECTED, "kgl:matchDecision", "kgv:match-review", ER_GRAPH),
        "ProjectMatch-decision",
    ),
    # ---------------------------------------------------------------- Organisations, mentions, participations
    case("org-no-label", drop(WORLD_BANK, "skos:prefLabel"), "Organisation-prefLabel"),
    case(
        "org-part-of-a-non-organisation",
        add(WORLD_BANK, f"<{SUB_ORGANIZATION_OF}>", "kgv:ea-A", ER_GRAPH),
        "Organisation-subOrganizationOf",
    ),
    case(
        "org-part-of-two-organisations",
        seq(
            add("organisation:ida", "rdf:type", "kgl:Organisation", ER_GRAPH),
            add("organisation:ida", "skos:prefLabel", '"International Development Association"@en', ER_GRAPH),
            add("organisation:ibrd", "rdf:type", "kgl:Organisation", ER_GRAPH),
            add("organisation:ibrd", "skos:prefLabel", '"IBRD"@en', ER_GRAPH),
            add("organisation:ida", f"<{SUB_ORGANIZATION_OF}>", WORLD_BANK, ER_GRAPH),
            add("organisation:ida", f"<{SUB_ORGANIZATION_OF}>", "organisation:ibrd", ER_GRAPH),
        ),
        "Organisation-subOrganizationOf",
    ),
    case(
        "project-part-of-a-non-source-project",
        add(P1, "kgl:partOfSourceProject", "kgv:ea-A"),
        "Project-partOfSourceProject",
    ),
    case(
        "source-project-without-a-number",
        add("sourceproject:adb-1", "rdf:type", "kgl:SourceProject"),
        "SourceProject-identifier",
    ),
    case(
        "project-part-of-two-source-projects",
        seq(
            *(add(f"sourceproject:adb-{n}", "rdf:type", "kgl:SourceProject") for n in (1, 2)),
            *(add(f"sourceproject:adb-{n}", "dcterms:identifier", f'"2652{n}-023"') for n in (1, 2)),
            *(add(P1, "kgl:partOfSourceProject", f"sourceproject:adb-{n}") for n in (1, 2)),
        ),
        "Project-partOfSourceProject",
    ),
    case(
        "source-project-with-two-numbers",
        seq(
            add("sourceproject:adb-1", "rdf:type", "kgl:SourceProject"),
            add("sourceproject:adb-1", "dcterms:identifier", '"26522-023"'),
            add("sourceproject:adb-1", "dcterms:identifier", '"26522-024"'),
        ),
        "SourceProject-identifier",
    ),
    case(
        "source-project-with-a-number-not-a-string",
        seq(
            add("sourceproject:adb-1", "rdf:type", "kgl:SourceProject"),
            add("sourceproject:adb-1", "dcterms:identifier", '"26522"^^xsd:integer'),
        ),
        "SourceProject-identifier",
    ),
    case(
        "source-project-with-an-empty-number",
        seq(
            add("sourceproject:adb-1", "rdf:type", "kgl:SourceProject"),
            add("sourceproject:adb-1", "dcterms:identifier", '""'),
        ),
        "SourceProject-identifier",
    ),
    case(
        "source-project-with-a-number",
        seq(
            add("sourceproject:adb-1", "rdf:type", "kgl:SourceProject"),
            add("sourceproject:adb-1", "dcterms:identifier", '"26522-023"'),
            add(P1, "kgl:partOfSourceProject", "sourceproject:adb-1"),
        ),
    ),
    case(
        "org-two-english-labels",
        add(WORLD_BANK, "skos:prefLabel", '"The World Bank"@en', ER_GRAPH),
        "Organisation-prefLabel",
    ),
    case(
        "org-label-without-language",
        swap(WORLD_BANK, "skos:prefLabel", '"World Bank"'),
        "Organisation-prefLabel",
    ),
    case("mention-no-name-no-ref", drop(MENTION1, "kgl:mentionName"), "OrgMentionIdentityShape"),
    case(
        "mention-ref-only", seq(drop(MENTION1, "kgl:mentionName"), add(MENTION1, "kgl:mentionRef", '"44000"'))
    ),
    case("mention-empty-name", swap(MENTION1, "kgl:mentionName", '""'), "OrgMention-name"),
    case("mention-two-names", add(MENTION1, "kgl:mentionName", '"World Bank"'), "OrgMention-name"),
    case("mention-name-not-string", swap(MENTION1, "kgl:mentionName", "42"), "OrgMention-name"),
    case(
        "mention-two-refs",
        seq(add(MENTION1, "kgl:mentionRef", '"44000"'), add(MENTION1, "kgl:mentionRef", '"XM-DAC-44000"')),
        "OrgMention-ref",
    ),
    case("mention-ref-not-string", add(MENTION1, "kgl:mentionRef", "44000"), "OrgMention-ref"),
    case("mention-empty-ref", add(MENTION1, "kgl:mentionRef", '""'), "OrgMention-ref"),
    case(
        "mention-resolved-twice",
        add(MENTION1, "kgl:resolvedTo", "organisation:afdb", ER_GRAPH),
        "OrgMention-resolvedTo",
    ),
    case(
        "mention-resolved-to-non-org",
        swap(MENTION1, "kgl:resolvedTo", "kgv:country-KEN"),
        "OrgMention-resolvedTo",
    ),
    case(
        "mention-probability-over-1", swap(MENTION1, "kgl:matchProbability", "1.5"), "OrgMention-probability"
    ),
    case(
        "mention-probability-negative",
        swap(MENTION1, "kgl:matchProbability", '"-0.1"^^xsd:decimal'),
        "OrgMention-probability",
    ),
    case(
        "mention-probability-not-decimal",
        swap(MENTION1, "kgl:matchProbability", '"high"'),
        "OrgMention-probability",
    ),
    case(
        "mention-probability-integer", swap(MENTION1, "kgl:matchProbability", "1"), "OrgMention-probability"
    ),
    case(
        "mention-two-probabilities",
        add(MENTION1, "kgl:matchProbability", "0.5", ER_GRAPH),
        "OrgMention-probability",
    ),
    case(
        "mention-two-methods", add(MENTION1, "kgl:matchMethod", '"manual-1"', ER_GRAPH), "OrgMention-method"
    ),
    case("mention-empty-method", swap(MENTION1, "kgl:matchMethod", '""'), "OrgMention-method"),
    case(
        "mention-resolved-without-probability",
        drop(MENTION1, "kgl:matchProbability"),
        "OrgMention-resolutionEvidence",
    ),
    case(
        "mention-resolved-without-method", drop(MENTION1, "kgl:matchMethod"), "OrgMention-resolutionEvidence"
    ),
    case(
        "mention-orphan",
        seq(
            add("mention:orphan", "a", "kgl:OrgMention"), add("mention:orphan", "kgl:mentionName", '"Unused"')
        ),
        "OrgMention-participation",
    ),
    case("participation-orphan", delete(P1, "kgl:hasParticipation", PART3), "Participation-project"),
    case(
        "participation-two-projects",
        add(AFDB, "kgl:hasParticipation", PART1, AFDB_GRAPH),
        "Participation-project",
    ),
    case(
        "participation-of-non-project",
        move(P1, "kgl:hasParticipation", PART3, DOC_LOCAL),
        "Participation-project",
        "Domain-Project",
    ),
    case("participation-no-role", drop(PART3, "kgl:participationRole"), "Participation-role"),
    case(
        "participation-two-roles",
        add(PART3, "kgl:participationRole", "kgv:role-lender"),
        "Participation-role",
    ),
    case(
        "participation-role-iati-scheme",
        swap(PART3, "kgl:participationRole", "kgv:iati-org-role-4"),
        "Participation-role",
    ),
    case(
        "participation-role-not-role",
        swap(PART3, "kgl:participationRole", "kgv:status-2"),
        "Participation-role",
    ),
    case(
        "participation-no-mention",
        drop(PART3, "kgl:orgMention"),
        "Participation-mention",
        "OrgMention-participation",
    ),
    case("participation-two-mentions", add(PART3, "kgl:orgMention", MENTION1), "Participation-mention"),
    case(
        "participation-mention-not-mention",
        swap(PART3, "kgl:orgMention", WORLD_BANK),
        "Participation-mention",
        "OrgMention-participation",
    ),
    # ---------------------------------------------------------------- Financing
    case("financing-negative-amount", swap(FIN1, "kgl:amount", '"-0.01"^^xsd:decimal'), "Financing-amount"),
    case("financing-zero-amount", swap(FIN1, "kgl:amount", "0.00")),
    case("financing-integer-amount", swap(FIN1, "kgl:amount", "150000000"), "Financing-amount"),
    case("financing-no-amount", drop(FIN1, "kgl:amount"), "Financing-amount"),
    case("financing-two-amounts", add(FIN1, "kgl:amount", "1.00"), "Financing-amount"),
    case("financing-no-currency", drop(FIN1, "kgl:currency"), "Financing-currency"),
    case("financing-two-currencies", add(FIN1, "kgl:currency", "kgv:currency-XDR"), "Financing-currency"),
    case(
        "financing-currency-not-currency", swap(FIN1, "kgl:currency", "kgv:country-KEN"), "Financing-currency"
    ),
    case("currency-bad-code", swap("kgv:currency-XDR", "skos:notation", '"Xdr"'), "Currency-code"),
    case("currency-no-code", drop("kgv:currency-XDR", "skos:notation"), "Currency-code"),
    case("currency-two-codes", add("kgv:currency-XDR", "skos:notation", '"SDR"', CODELISTS), "Currency-code"),
    case("financing-no-flow-type", drop(FIN1, "kgl:flowType"), "Financing-flowType"),
    case(
        "financing-two-flow-types", add(FIN1, "kgl:flowType", "kgv:flow-disbursement"), "Financing-flowType"
    ),
    case("financing-flow-type-invalid", swap(FIN1, "kgl:flowType", "kgv:status-2"), "Financing-flowType"),
    case(
        "financing-two-instruments",
        seq(
            add("kgv:wb-instrument-grant", "a", "kgl:FinancingInstrument", CODELISTS),
            add("kgv:wb-instrument-grant", "skos:inScheme", "kgv:wb-instrument", CODELISTS),
            add("kgv:wb-instrument-grant", "skos:prefLabel", '"Grant"@en', CODELISTS),
            add(FIN1, "kgl:instrument", "kgv:wb-instrument-grant"),
        ),
        "Financing-instrument",
    ),
    case(
        "financing-instrument-not-instrument",
        swap(FIN1, "kgl:instrument", "kgv:status-2"),
        "Financing-instrument",
    ),
    case("financing-provider-not-org", swap(FIN1, "kgl:provider", "kgv:country-KEN"), "Financing-provider"),
    case("financing-two-providers", add(FIN1, "kgl:provider", "organisation:afdb"), "Financing-provider"),
    case("financing-value-date-not-date", swap(FIN1, "kgl:valueDate", '"2021-06-30"'), "Financing-valueDate"),
    case(
        "financing-two-value-dates",
        add(FIN1, "kgl:valueDate", '"2021-07-30"^^xsd:date'),
        "Financing-valueDate",
    ),
    case("financing-orphan", drop(P1, "kgl:hasFinancing"), "Financing-project"),
    case("financing-two-projects", add(AFDB, "kgl:hasFinancing", FIN1, AFDB_GRAPH), "Financing-project"),
    case(
        "financing-of-non-project",
        move(P1, "kgl:hasFinancing", FIN1, MS1),
        "Financing-project",
        "Domain-Project",
    ),
    # ---------------------------------------------------------------- Classification and milestones
    case("classification-no-concept", drop(CLASS1, "kgl:classifiedAs"), "Classification-concept"),
    case(
        "classification-concept-literal", swap(CLASS1, "kgl:classifiedAs", '"LT"'), "Classification-concept"
    ),
    case(
        "classification-concept-not-sector-or-theme",
        swap(CLASS1, "kgl:classifiedAs", "kgv:status-2"),
        "Classification-concept",
    ),
    case("classification-two-concepts", add(CLASS1, "kgl:classifiedAs", SECTOR), "Classification-concept"),
    case(
        "classification-share-over-100",
        swap(CLASS1, "kgl:sharePercent", "100.1"),
        "Classification-share",
        warnings=(),
    ),
    case(
        "classification-share-far-over-100",
        swap(CLASS1, "kgl:sharePercent", "120.0"),
        "Classification-share",
        warnings=("Project-sectorShareSum",),
    ),
    case(
        "classification-share-negative",
        swap(CLASS1, "kgl:sharePercent", '"-0.1"^^xsd:decimal'),
        "Classification-share",
    ),
    case("classification-share-integer", swap(CLASS1, "kgl:sharePercent", "100"), "Classification-share"),
    case(
        "classification-two-shares",
        add(CLASS1, "kgl:sharePercent", "10.0"),
        "Classification-share",
        warnings=("Project-sectorShareSum",),
    ),
    case("classification-orphan", delete(P1, "kgl:hasClassification", CLASS1), "Classification-project"),
    case(
        "classification-of-non-project",
        move(P1, "kgl:hasClassification", CLASS1, MS1),
        "Classification-project",
        "Domain-Project",
    ),
    case(
        "classification-two-projects",
        add(AFDB, "kgl:hasClassification", CLASS1, AFDB_GRAPH),
        "Classification-project",
    ),
    case(
        "classification-two-significances",
        add(GCF_MARKER, "kgl:significance", "kgv:significance-1"),
        "Classification-significance",
    ),
    case(
        "classification-significance-invalid",
        swap(GCF_MARKER, "kgl:significance", "kgv:status-2"),
        "Classification-significance",
    ),
    case("milestone-no-date", drop(MS1, "kgl:milestoneDate"), "Milestone-date"),
    case(
        "milestone-datetime",
        swap(MS1, "kgl:milestoneDate", '"2021-06-30T00:00:00"^^xsd:dateTime'),
        "Milestone-date",
    ),
    case("milestone-two-dates", add(MS1, "kgl:milestoneDate", '"2021-07-30"^^xsd:date'), "Milestone-date"),
    case("milestone-no-type", drop(MS1, "kgl:milestoneType"), "Milestone-type"),
    case(
        "milestone-two-types",
        add(MS1, "kgl:milestoneType", "kgv:milestone-closing"),
        "Milestone-type",
        "Project-milestoneTypeUnique",
    ),
    case("milestone-type-invalid", swap(MS1, "kgl:milestoneType", "kgv:status-2"), "Milestone-type"),
    case(
        "milestone-type-source-status",
        swap(MS1, "kgl:milestoneType", "kgv:wb-status-active"),
        "Milestone-type",
    ),
    case("milestone-orphan", delete(P1, "kgl:hasMilestone", MS1), "Milestone-project"),
    case("milestone-two-projects", add(AFDB, "kgl:hasMilestone", MS1, AFDB_GRAPH), "Milestone-project"),
    # ---------------------------------------------------------------- Geography and concepts
    case("country-no-alpha2", drop(SOM, "kgl:iso3166Alpha2"), "Country-alpha2"),
    case("country-alpha2-lower-case", swap(SOM, "kgl:iso3166Alpha2", '"so"'), "Country-alpha2"),
    case("country-alpha2-not-string", swap(SOM, "kgl:iso3166Alpha2", '"SO"^^xsd:token'), "Country-alpha2"),
    case("country-two-alpha2", add(SOM, "kgl:iso3166Alpha2", '"SM"', CODELISTS), "Country-alpha2"),
    case("country-no-alpha3", drop(SOM, "kgl:iso3166Alpha3"), "Country-alpha3"),
    case("country-alpha3-bad", swap(SOM, "kgl:iso3166Alpha3", '"SOMALIA"'), "Country-alpha3"),
    case("country-alpha3-not-string", swap(SOM, "kgl:iso3166Alpha3", '"SOM"^^xsd:token'), "Country-alpha3"),
    case("country-two-alpha3", add(SOM, "kgl:iso3166Alpha3", '"SMA"', CODELISTS), "Country-alpha3"),
    case("country-region-not-region", add(SOM, "kgl:inRegion", SECTOR, CODELISTS), "Country-region"),
    case("concept-no-scheme", drop(SECTOR, "skos:inScheme"), "Concept-scheme"),
    case("concept-scheme-not-scheme", swap(SECTOR, "skos:inScheme", "kgv:ea-A"), "Concept-scheme"),
    case("concept-no-label", drop(SECTOR, "skos:prefLabel"), "Concept-prefLabel"),
    case(
        "concept-two-english-labels",
        add(SECTOR, "skos:prefLabel", '"Water"@en', CODELISTS),
        "Concept-prefLabel",
    ),
    case("concept-label-without-language", swap(SECTOR, "skos:prefLabel", '"Water"'), "Concept-prefLabel"),
    case("concept-broader-not-concept", add(SECTOR, "skos:broader", DOC_LOCAL, CODELISTS), "Concept-broader"),
    case("scheme-no-label", drop("kgv:dac5", "skos:prefLabel"), "ConceptScheme-prefLabel"),
    case(
        "scheme-label-without-language",
        swap("kgv:dac5", "skos:prefLabel", '"DAC"'),
        "ConceptScheme-prefLabel",
    ),
    # ---------------------------------------------------------------- Documents
    case("document-orphan", delete(P1, "kgl:hasDocument", DOC_LOCAL), "Document-project"),
    case(
        "document-of-non-project",
        add(MS1, "kgl:hasDocument", DOC_LOCAL),
        "Document-project",
        "Domain-Project",
    ),
    case("document-two-english-titles", add(DOC_LOCAL, "dcterms:title", '"Another"@en'), "Document-title"),
    case("document-title-without-language", swap(DOC_LOCAL, "dcterms:title", '"PAD"'), "Document-title"),
    case("document-no-source", drop(DOC_LOCAL, "dcterms:source"), "Document-source"),
    case(
        "document-source-literal",
        swap(DOC_LOCAL, "dcterms:source", '"https://example.org/x.txt"'),
        "Document-source",
    ),
    case(
        "document-two-sources",
        add(DOC_LOCAL, "dcterms:source", "<https://example.org/y.txt>"),
        "Document-source",
    ),
    case("document-no-license", drop(DOC_LOCAL, "dcterms:license"), "Document-license"),
    case("document-license-literal", swap(DOC_LOCAL, "dcterms:license", '"CC BY"'), "Document-license"),
    case(
        "document-two-licenses",
        add(DOC_LOCAL, "dcterms:license", "<https://example.org/other-terms>"),
        "Document-license",
    ),
    case("document-no-tier", drop(DOC_LOCAL, "kgl:accessTier"), "Document-tier"),
    case("document-two-tiers", add(DOC_LOCAL, "kgl:accessTier", "kgv:tier-open"), "Document-tier"),
    case(
        "document-tier-invalid", swap(DOC_LOCAL, "kgl:accessTier", "kgv:visibility-public"), "Document-tier"
    ),
    case("document-fetched-without-checksum", drop(DOC_LOCAL, "kgl:sha256"), "Document-fetchedHasChecksum"),
    case("document-open-without-checksum", drop(DOC_OPEN, "kgl:sha256"), "Document-fetchedHasChecksum"),
    case("document-link-only-without-checksum", drop(DOC_LINK, "kgl:sha256")),
    case("document-bad-checksum", swap(DOC_LOCAL, "kgl:sha256", '"ABC"'), "Document-sha256"),
    case(
        "document-checksum-not-string",
        swap(DOC_LOCAL, "kgl:sha256", '"' + "4" * 64 + '"^^xsd:token'),
        "Document-sha256",
    ),
    case("document-two-checksums", add(DOC_LOCAL, "kgl:sha256", '"' + "8" * 64 + '"'), "Document-sha256"),
    case("document-two-types", add(DOC_LOCAL, "kgl:documentType", "kgv:doctype-abstract"), "Document-type"),
    case("document-type-invalid", swap(DOC_LOCAL, "kgl:documentType", "kgv:status-2"), "Document-type"),
    case(
        "document-two-visibility-labels",
        seq(
            add(DOC_LOCAL, "kgl:visibility", "kgv:visibility-public"),
            add(DOC_LOCAL, "kgl:visibility", "kgv:visibility-embargoed"),
        ),
        "Document-visibility",
    ),
    case(
        "document-visibility-invalid",
        add(DOC_LOCAL, "kgl:visibility", "kgv:tier-open"),
        "Document-visibility",
    ),
    # ---------------------------------------------------------------- Chunks (non-redistribution policy)
    case(
        "chunk-text-on-local-use-document",
        add(CHUNK_LOCAL, "kgl:chunkText", '"Copied passage."'),
        "Chunk-noTextUnlessOpen",
    ),
    case(
        "chunk-text-on-link-only-document",
        swap(CHUNK_OPEN, "kgl:chunkOf", DOC_LINK),
        "Chunk-noTextUnlessOpen",
        "Chunk-minimumSpan",
    ),
    case("chunk-two-texts", add(CHUNK_OPEN, "kgl:chunkText", '"Second text."'), "Chunk-text"),
    case("chunk-text-not-string", swap(CHUNK_OPEN, "kgl:chunkText", "42"), "Chunk-text"),
    case("chunk-local-span-199", swap(CHUNK_LOCAL, "kgl:charEnd", "1399"), "Chunk-minimumSpan"),
    case("chunk-local-span-200", swap(CHUNK_LOCAL, "kgl:charEnd", "1400")),
    case("chunk-no-document", drop(CHUNK_LOCAL, "kgl:chunkOf"), "Chunk-document"),
    case("chunk-two-documents", add(CHUNK_LOCAL, "kgl:chunkOf", DOC_OPEN), "Chunk-document"),
    case("chunk-document-not-document", swap(CHUNK_LOCAL, "kgl:chunkOf", P1), "Chunk-document"),
    case(
        "chunk-offsets-reversed",
        seq(swap(CHUNK_LOCAL, "kgl:charStart", "2400"), swap(CHUNK_LOCAL, "kgl:charEnd", "1200")),
        "Chunk-order",
        "Chunk-minimumSpan",
    ),
    case(
        "chunk-offsets-empty-span",
        swap(CHUNK_LOCAL, "kgl:charEnd", "1200"),
        "Chunk-order",
        "Chunk-minimumSpan",
    ),
    case("chunk-no-start", drop(CHUNK_LOCAL, "kgl:charStart"), "Chunk-start"),
    case("chunk-start-negative", swap(CHUNK_LOCAL, "kgl:charStart", "-1"), "Chunk-start"),
    case("chunk-start-decimal", swap(CHUNK_LOCAL, "kgl:charStart", "1200.0"), "Chunk-start"),
    case("chunk-two-starts", add(CHUNK_LOCAL, "kgl:charStart", "1100"), "Chunk-start"),
    case("chunk-no-end", drop(CHUNK_LOCAL, "kgl:charEnd"), "Chunk-end"),
    case("chunk-end-zero", swap(CHUNK_OPEN, "kgl:charEnd", "0"), "Chunk-end", "Chunk-order"),
    case("chunk-end-string", swap(CHUNK_LOCAL, "kgl:charEnd", '"2400"'), "Chunk-end", "Chunk-order"),
    case("chunk-end-decimal", swap(CHUNK_LOCAL, "kgl:charEnd", "2400.0"), "Chunk-end"),
    case("chunk-two-ends", add(CHUNK_LOCAL, "kgl:charEnd", "2500"), "Chunk-end"),
    case(
        "chunk-no-section-no-page",
        seq(drop(CHUNK_LOCAL, "kgl:section"), drop(CHUNK_LOCAL, "kgl:page")),
        "ChunkLocatorShape",
    ),
    case("chunk-page-only", drop(CHUNK_LOCAL, "kgl:section")),
    case("chunk-two-sections", add(CHUNK_LOCAL, "kgl:section", '"B. Components"'), "Chunk-section"),
    case("chunk-empty-section", swap(CHUNK_LOCAL, "kgl:section", '""'), "Chunk-section"),
    case("chunk-page-zero", swap(CHUNK_LOCAL, "kgl:page", "0"), "Chunk-page"),
    case("chunk-page-string", swap(CHUNK_LOCAL, "kgl:page", '"7"'), "Chunk-page"),
    case("chunk-page-decimal", swap(CHUNK_LOCAL, "kgl:page", "7.0"), "Chunk-page"),
    case("chunk-two-pages", add(CHUNK_LOCAL, "kgl:page", "8"), "Chunk-page"),
    case("chunk-no-text-hash", drop(CHUNK_LOCAL, "kgl:textSha256"), "Chunk-textSha256"),
    case("chunk-bad-text-hash", swap(CHUNK_LOCAL, "kgl:textSha256", '"5555"'), "Chunk-textSha256"),
    case(
        "chunk-text-hash-not-string",
        swap(CHUNK_LOCAL, "kgl:textSha256", '"' + "5" * 64 + '"^^xsd:token'),
        "Chunk-textSha256",
    ),
    case(
        "chunk-two-text-hashes", add(CHUNK_LOCAL, "kgl:textSha256", '"' + "9" * 64 + '"'), "Chunk-textSha256"
    ),
    case("chunk-no-normaliser", drop(CHUNK_LOCAL, "kgl:normaliserVersion"), "Chunk-normaliser"),
    case("chunk-two-normalisers", add(CHUNK_LOCAL, "kgl:normaliserVersion", '"norm-2"'), "Chunk-normaliser"),
    case("chunk-normaliser-not-string", swap(CHUNK_LOCAL, "kgl:normaliserVersion", "1"), "Chunk-normaliser"),
    case("chunk-empty-normaliser", swap(CHUNK_LOCAL, "kgl:normaliserVersion", '""'), "Chunk-normaliser"),
    case("chunk-no-chunker", drop(CHUNK_LOCAL, "kgl:chunkerVersion"), "Chunk-chunker"),
    case("chunk-two-chunkers", add(CHUNK_LOCAL, "kgl:chunkerVersion", '"chunk-2"'), "Chunk-chunker"),
    case("chunk-chunker-not-string", swap(CHUNK_LOCAL, "kgl:chunkerVersion", "1"), "Chunk-chunker"),
    case("chunk-empty-chunker", swap(CHUNK_LOCAL, "kgl:chunkerVersion", '""'), "Chunk-chunker"),
    case(
        "chunk-two-visibility-labels",
        seq(
            add(CHUNK_LOCAL, "kgl:visibility", "kgv:visibility-public"),
            add(CHUNK_LOCAL, "kgl:visibility", "kgv:visibility-embargoed"),
        ),
        "Chunk-visibility",
    ),
    case("chunk-visibility-invalid", add(CHUNK_LOCAL, "kgl:visibility", "kgv:tier-open"), "Chunk-visibility"),
    # ---------------------------------------------------------------- Provenance
    case("source-file-no-url", drop(WB_FILE, "dcat:downloadURL"), "SourceFile-url"),
    case(
        "source-file-url-literal",
        swap(WB_FILE, "dcat:downloadURL", '"https://example.org/x"'),
        "SourceFile-url",
    ),
    case(
        "source-file-two-urls",
        add(WB_FILE, "dcat:downloadURL", "<https://example.org/y>", PROV_GRAPH),
        "SourceFile-url",
    ),
    case("source-file-no-license", drop(WB_FILE, "dcterms:license"), "SourceFile-license"),
    case(
        "source-file-license-literal", swap(WB_FILE, "dcterms:license", '"CC BY 4.0"'), "SourceFile-license"
    ),
    case(
        "source-file-two-licenses",
        add(WB_FILE, "dcterms:license", "<https://example.org/l>", PROV_GRAPH),
        "SourceFile-license",
    ),
    case("source-file-no-checksum", drop(WB_FILE, "kgl:sha256"), "SourceFile-sha256"),
    case("source-file-bad-checksum", swap(WB_FILE, "kgl:sha256", '"1111"'), "SourceFile-sha256"),
    case(
        "source-file-upper-case-checksum",
        swap(WB_FILE, "kgl:sha256", '"' + "A" * 64 + '"'),
        "SourceFile-sha256",
    ),
    case(
        "source-file-checksum-not-string",
        swap(WB_FILE, "kgl:sha256", '"' + "1" * 64 + '"^^xsd:token'),
        "SourceFile-sha256",
    ),
    case("source-file-two-checksums", add(WB_FILE, "kgl:sha256", HASH_A, PROV_GRAPH), "SourceFile-sha256"),
    case("source-file-no-retrieval-time", drop(WB_FILE, "prov:generatedAtTime"), "SourceFile-generatedAt"),
    case(
        "source-file-retrieval-date-only",
        swap(WB_FILE, "prov:generatedAtTime", '"2026-12-14"^^xsd:date'),
        "SourceFile-generatedAt",
    ),
    case(
        "source-file-two-retrieval-times",
        add(WB_FILE, "prov:generatedAtTime", '"2026-12-15T00:00:00Z"^^xsd:dateTime', PROV_GRAPH),
        "SourceFile-generatedAt",
    ),
    case("source-file-no-size", drop(WB_FILE, "dcat:byteSize"), "SourceFile-byteSize"),
    case("source-file-negative-size", swap(WB_FILE, "dcat:byteSize", "-1"), "SourceFile-byteSize"),
    case("source-file-zero-size", swap(WB_FILE, "dcat:byteSize", "0")),
    case("source-file-size-decimal", swap(WB_FILE, "dcat:byteSize", "48211.0"), "SourceFile-byteSize"),
    case("source-file-two-sizes", add(WB_FILE, "dcat:byteSize", "1", PROV_GRAPH), "SourceFile-byteSize"),
    case(
        "assertion-graph-no-source", drop(WB_ASSERTION, "prov:wasDerivedFrom"), "AssertionGraph-derivedFrom"
    ),
    case(
        "assertion-graph-two-sources",
        add(WB_ASSERTION, "prov:wasDerivedFrom", "srcfile:afdb-fixture", PROV_GRAPH),
        "AssertionGraph-derivedFrom",
    ),
    case(
        "assertion-graph-source-not-file",
        swap(WB_ASSERTION, "prov:wasDerivedFrom", P1),
        "AssertionGraph-derivedFrom",
    ),
    case(
        "assertion-graph-no-activity", drop(WB_ASSERTION, "prov:wasGeneratedBy"), "AssertionGraph-generatedBy"
    ),
    case(
        "assertion-graph-two-activities",
        seq(
            add("activity:other", "a", "kgl:IngestActivity", PROV_GRAPH),
            add(WB_ASSERTION, "prov:wasGeneratedBy", "activity:other", PROV_GRAPH),
        ),
        "AssertionGraph-generatedBy",
    ),
    case(
        "assertion-graph-activity-not-ingest",
        swap(WB_ASSERTION, "prov:wasGeneratedBy", "activity:er-fixture"),
        "AssertionGraph-generatedBy",
    ),
    case("derived-graph-no-activity", drop(ER_GRAPH, "prov:wasGeneratedBy"), "DerivedGraph-generatedBy"),
    case(
        "derived-graph-ingest-activity",
        swap(ER_GRAPH, "prov:wasGeneratedBy", "activity:ingest-fixture"),
        "DerivedGraph-generatedBy",
    ),
    case(
        "derived-graph-two-activities",
        seq(
            add("activity:rules-x", "a", "kgl:RuleActivity", PROV_GRAPH),
            add("activity:rules-x", "kgl:rulesSha256", HASH_A, PROV_GRAPH),
            add(ER_GRAPH, "prov:wasGeneratedBy", "activity:rules-x", PROV_GRAPH),
        ),
        "DerivedGraph-generatedBy",
    ),
    case(
        "rule-activity-no-hash",
        add("activity:rules-x", "a", "kgl:RuleActivity", PROV_GRAPH),
        "RuleActivity-rulesSha256",
    ),
    case(
        "rule-activity-bad-hash",
        seq(
            add("activity:rules-x", "a", "kgl:RuleActivity", PROV_GRAPH),
            add("activity:rules-x", "kgl:rulesSha256", '"abc"', PROV_GRAPH),
        ),
        "RuleActivity-rulesSha256",
    ),
    case(
        "schema-graph-undescribed-source",
        seq(
            add("graph:vocab-test", "a", "kgl:SchemaGraph", PROV_GRAPH),
            add("graph:vocab-test", "kgl:sha256", HASH_A, PROV_GRAPH),
        ),
        "SchemaGraph-derivedFrom",
    ),
    case(
        "schema-graph-source-literal",
        seq(
            add("graph:vocab-test", "a", "kgl:SchemaGraph", PROV_GRAPH),
            add("graph:vocab-test", "kgl:sha256", HASH_A, PROV_GRAPH),
            add("graph:vocab-test", "prov:wasDerivedFrom", '"schemes.ttl"', PROV_GRAPH),
        ),
        "SchemaGraph-derivedFrom",
    ),
    case(
        "schema-graph-no-hash",
        seq(
            add("graph:vocab-test", "a", "kgl:SchemaGraph", PROV_GRAPH),
            add("graph:vocab-test", "prov:wasDerivedFrom", "kgv:schemes", PROV_GRAPH),
        ),
        "SchemaGraph-sha256",
    ),
    *_domain_cases(),
    *_provenance_cases(),
    *_datatype_cases(),
]
