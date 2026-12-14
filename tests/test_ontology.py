"""Static checks on the ontology, vocabularies, shapes and rules."""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict
from pathlib import Path

import pytest
import rdflib
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS

from kglab import __version__, materialise, paths
from kglab.config import load_scope
from kglab.namespaces import KGL, KGS, KGV
from tests._paths import CQ_DIR, FIXTURE, REPO
from tests.shacl_cases import CASES

ONTOLOGY_IRI = rdflib.URIRef(str(KGL).rstrip("#"))
DECLARATION_TYPES = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty)

# Properties deliberately used on several classes: they declare no rdfs:domain, and a kgs:Domain-* shape
# constrains their subjects instead.
MULTI_DOMAIN = {KGL.visibility, KGL.sha256, KGL.matchProbability, KGL.matchMethod}
# xsd:date is outside the OWL 2 datatype map, so date-valued properties declare no rdfs:range (OWL 2 DL);
# SHACL enforces xsd:date.
DATE_VALUED = {
    KGL.approvalDate,
    KGL.plannedStartDate,
    KGL.actualStartDate,
    KGL.plannedEndDate,
    KGL.actualEndDate,
    KGL.closingDate,
    KGL.valueDate,
    KGL.milestoneDate,
}


def _graph(*files: Path) -> rdflib.Graph:
    g = rdflib.Graph()
    for f in files:
        g.parse(f)
    return g


def _ontology() -> rdflib.Graph:
    return _graph(paths.ONTOLOGY_FILE)


def _kgl_terms(g: rdflib.Graph) -> set[rdflib.URIRef]:
    out: set[rdflib.URIRef] = set()
    for t in DECLARATION_TYPES:
        out |= {s for s in g.subjects(RDF.type, t) if isinstance(s, rdflib.URIRef) and s.startswith(str(KGL))}
    return out


def _properties(g: rdflib.Graph) -> set[rdflib.URIRef]:
    return {
        p
        for p in _kgl_terms(g)
        if (p, RDF.type, OWL.ObjectProperty) in g or (p, RDF.type, OWL.DatatypeProperty) in g
    }


# ------------------------------------------------------------------------------------- ontology


def test_every_term_has_one_english_label_and_definition_and_is_defined_by_the_ontology() -> None:
    g = _ontology()
    problems = []
    for term in sorted(_kgl_terms(g)):
        labels = [o for o in g.objects(term, RDFS.label) if getattr(o, "language", None) == "en"]
        comments = [o for o in g.objects(term, RDFS.comment) if getattr(o, "language", None) == "en"]
        if len(labels) != 1 or len(comments) != 1:
            problems.append(f"{term}: {len(labels)} label(s), {len(comments)} comment(s)")
        if (term, RDFS.isDefinedBy, ONTOLOGY_IRI) not in g:
            problems.append(f"{term}: no rdfs:isDefinedBy")
    assert problems == []


def test_every_property_has_a_domain_and_range_unless_documented_otherwise() -> None:
    g = _ontology()
    problems = []
    for prop in sorted(_properties(g)):
        has_range = g.value(prop, RDFS.range) is not None
        if has_range == (prop in DATE_VALUED):
            problems.append(f"{prop}: range {'present' if has_range else 'missing'}")
        if (g.value(prop, RDFS.domain) is None) != (prop in MULTI_DOMAIN):
            problems.append(f"{prop}: domain does not match MULTI_DOMAIN")
    assert problems == []


def test_every_external_term_used_in_the_ontology_is_declared() -> None:
    """OWL 2 DL needs a declaration for every IRI used as a class or property (ROBOT also checks in CI)."""
    g = _ontology()
    builtin = (str(RDF), str(RDFS), str(OWL), "http://www.w3.org/2001/XMLSchema#")
    used: set[rdflib.term.Node] = set()
    for _s, p, o in g:
        if p in (RDFS.subClassOf, RDFS.domain, RDFS.range) and isinstance(o, rdflib.URIRef):
            used.add(o)
        if p == RDFS.subPropertyOf and isinstance(o, rdflib.URIRef):
            used.add(o)
        if not str(p).startswith(builtin):
            used.add(p)
    declared = {s for d in DECLARATION_TYPES for s in g.subjects(RDF.type, d)}
    undeclared = sorted(str(t) for t in used if not str(t).startswith(builtin) and t not in declared)
    assert undeclared == []


def _kgl_names_in(text: str) -> set[str]:
    return set(re.findall(r"kgl:([A-Za-z][A-Za-z0-9]*)", text))


def test_no_undeclared_kgl_terms_anywhere() -> None:
    """Catches typos: every kgl: term used in shapes, vocabularies, rules, fixture or CQs is declared."""
    declared = {str(t).removeprefix(str(KGL)) for t in _kgl_terms(_ontology())}
    files = [
        paths.SHAPES_FILE,
        *paths.vocab_files(),
        *paths.RULES_DIR.glob("*.rq"),
        FIXTURE,
        *CQ_DIR.glob("*.rq"),
    ]
    files += [REPO / "src" / "kglab" / name for name in ("materialise.py", "store.py", "shacl.py")]
    undeclared = {
        f.name: sorted(extra)
        for f in files
        if (extra := _kgl_names_in(f.read_text(encoding="utf-8")) - declared)
    }
    assert undeclared == {}


def test_versions_agree() -> None:
    """Package, ontology, shapes and vocabularies carry one version, which the CHANGELOG documents."""
    with (REPO / "pyproject.toml").open("rb") as fh:
        version = tomllib.load(fh)["project"]["version"]
    onto = _ontology()
    assert str(onto.value(ONTOLOGY_IRI, OWL.versionInfo)) == version
    assert str(onto.value(ONTOLOGY_IRI, OWL.versionIRI)) == f"{ONTOLOGY_IRI}/{version}"
    shapes = _graph(paths.SHAPES_FILE)
    shapes_iri = rdflib.URIRef(str(KGS))
    assert str(shapes.value(shapes_iri, OWL.versionInfo)) == version
    assert str(shapes.value(shapes_iri, OWL.versionIRI)).endswith(f"/shapes/{version}")
    for f in paths.vocab_files():
        assert {str(v) for v in _graph(f).objects(None, OWL.versionInfo)} == {version}, f.name
    assert f"## [{version}]" in (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert __version__ == version


# ------------------------------------------------------------------------------------- vocabularies


def _vocab() -> rdflib.Graph:
    return _graph(paths.ONTOLOGY_FILE, *paths.vocab_files())


def _concepts(g: rdflib.Graph) -> set[rdflib.term.Node]:
    return set(g.subjects(SKOS.inScheme, None))


def test_every_concept_is_explicitly_a_skos_concept() -> None:
    g = _graph(*paths.vocab_files())
    assert sorted(str(c) for c in _concepts(g) if (c, RDF.type, SKOS.Concept) not in g) == []


def test_top_concepts_are_consistent() -> None:
    """In each scheme, a concept with no broader concept there is a top concept, declared both ways."""
    g = _graph(*paths.vocab_files())
    problems = []
    for scheme in set(g.subjects(RDF.type, SKOS.ConceptScheme)):
        members = set(g.subjects(SKOS.inScheme, scheme))
        top = {c for c in members if not (set(g.objects(c, SKOS.broader)) & members)}
        declared = set(g.objects(scheme, SKOS.hasTopConcept))
        inverse = set(g.subjects(SKOS.topConceptOf, scheme))
        if not (top == declared == inverse):
            problems.append(str(scheme))
    assert problems == []


def test_notations_are_unique_within_each_scheme() -> None:
    g = _graph(*paths.vocab_files())
    seen: dict[tuple[str, str], list[str]] = defaultdict(list)
    for concept, scheme in g.subject_objects(SKOS.inScheme):
        for notation in g.objects(concept, SKOS.notation):
            seen[(str(scheme), str(notation))].append(str(concept))
    assert {k: v for k, v in seen.items() if len(v) > 1} == {}


@pytest.mark.parametrize("scheme", ["org-role", "milestone-type"])
def test_each_role_and_milestone_type_names_one_project_shortcut(scheme: str) -> None:
    g = _vocab()
    for concept in g.subjects(SKOS.inScheme, KGV[scheme]):
        (shortcut,) = list(g.objects(concept, KGL.shortcutProperty))
        assert (shortcut, RDFS.domain, KGL.Project) in g, concept
    shortcuts = [
        o for c in g.subjects(SKOS.inScheme, KGV[scheme]) for o in g.objects(c, KGL.shortcutProperty)
    ]
    assert len(shortcuts) == len(set(shortcuts)), "two concepts share a shortcut"


def test_study_geography_matches_the_scope() -> None:
    g = _graph(paths.VOCAB_DIR / "geography.ttl")
    scope = load_scope()
    in_vocab = {
        str(g.value(c, KGL.iso3166Alpha2)): str(g.value(c, KGL.inRegion)).removeprefix(f"{KGV}region-")
        for c in g.subjects(RDF.type, KGL.Country)
    }
    in_scope = {iso2: region.id for region in scope.regions for iso2 in region.countries}
    assert in_vocab == in_scope


def test_every_country_links_to_the_eu_authority_by_its_alpha3_code() -> None:
    g = _graph(paths.VOCAB_DIR / "geography.ttl")
    for c in g.subjects(RDF.type, KGL.Country):
        alpha3 = str(g.value(c, KGL.iso3166Alpha3))
        assert str(c) == f"{KGV}country-{alpha3}"
        eu = rdflib.URIRef(f"http://publications.europa.eu/resource/authority/country/{alpha3}")
        assert (c, SKOS.exactMatch, eu) in g


# ------------------------------------------------------------------------------------- shapes


def _shapes() -> rdflib.Graph:
    return _graph(paths.SHAPES_FILE)


def test_every_property_shape_has_a_message() -> None:
    g = _shapes()
    missing = sorted(str(s) for s in g.subjects(RDF.type, SH.PropertyShape) if g.value(s, SH.message) is None)
    assert missing == []


def test_every_property_is_constrained_on_its_domain_shape() -> None:
    """For each property with a domain D, the shape targeting D has a property shape on that property."""
    onto, shapes = _ontology(), _shapes()
    problems = []
    for prop in sorted(_properties(onto) - MULTI_DOMAIN):
        domain = onto.value(prop, RDFS.domain)
        node_shapes = set(shapes.subjects(SH.targetClass, domain))
        paths_on_domain = {
            shapes.value(ps, SH.path) for ns in node_shapes for ps in shapes.objects(ns, SH.property)
        }
        if prop not in paths_on_domain:
            problems.append(f"{prop} (domain {domain})")
    assert problems == []


def test_every_property_has_a_domain_shape() -> None:
    """Every kgl property is the target of a kgs:Domain-* shape, so untyped subjects cannot escape."""
    onto, shapes = _ontology(), _shapes()
    targeted = set(shapes.objects(None, SH.targetSubjectsOf))
    assert sorted(str(p) for p in _properties(onto) - targeted) == []
    for shape in set(shapes.subjects(SH.targetSubjectsOf, None)):
        domains = {onto.value(p, RDFS.domain) for p in shapes.objects(shape, SH.targetSubjectsOf)}
        if domains != {None}:
            assert domains == {shapes.value(shape, SH["class"])}, shape


def test_every_shape_is_reachable_from_the_case_table() -> None:
    """Each named constraint is expected by at least one regression case (so it is demonstrably tested)."""
    g = _shapes()
    expected = {key for c in CASES for key in c.violations | c.warnings}
    named = {str(s).removeprefix(str(KGS)) for s in g.subjects(RDF.type, SH.PropertyShape)}
    named |= {str(o).removeprefix(str(KGS)) for o in g.objects(None, SH.sparql)}
    named |= {
        str(s).removeprefix(str(KGS))
        for s in g.subjects(RDF.type, SH.NodeShape)
        if (s, SH["class"], None) in g or (s, SH["or"], None) in g
    }
    assert sorted(named - expected) == []


# ------------------------------------------------------------------------------------- rules


def test_every_rule_is_a_construct_query_with_a_header_comment() -> None:
    for rule in materialise.rules():
        assert rule.query.startswith("# "), rule.name
        assert re.search(r"^CONSTRUCT\b", rule.query, re.MULTILINE), rule.name
