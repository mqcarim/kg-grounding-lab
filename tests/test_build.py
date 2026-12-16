"""The graph builder: what each source record becomes, where it is stored, and that the result is valid.

Records are made with the real normalisers from small synthetic inputs, so the builder is tested on exactly
the shapes it receives in production.
"""

from __future__ import annotations

import dataclasses
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import pytest
import rdflib
from rdflib import RDF, SKOS, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, ORG, OWL, PROV

from kglab import build, organisations, shacl
from kglab.namespaces import (
    ER_GRAPH,
    GRAPH,
    KGL,
    KGV,
    MENTION,
    NODE,
    ORGANISATION,
    PROJECT,
    PROV_GRAPH,
    SOURCE_PROJECT,
)
from kglab.normalise import iati
from kglab.normalise import worldbank as wb
from kglab.tables import CodeRow, IatiRow, Tables, WbRow

PAGE_KE = "worldbank/projects/KE/page-0000.json"
PAGE_UG = "worldbank/projects/UG/page-0000.json"
AFDB = "iati/afdb/afdb-kenya.xml"
SECTOR = "iati/codelists/Sector.json"
CATEGORY = "iati/codelists/SectorCategory.json"
COUNTRY = "iati/codelists/Country.json"
CURRENCY = "iati/codelists/Currency.json"
MARKER = "iati/codelists/PolicyMarker.json"
REGION = "iati/codelists/Region.json"
WB_COUNTRIES = "worldbank/countries.json"
FILES = [PAGE_KE, PAGE_UG, AFDB, SECTOR, CATEGORY, COUNTRY, CURRENCY, MARKER, REGION, WB_COUNTRIES]
MANIFEST: dict[str, dict[str, object]] = {
    key: {
        "key": key,
        "url": f"https://example.org/{key}",
        "licence": "https://creativecommons.org/licenses/by/4.0/",
        "sha256": f"{i:064x}",
        "bytes": 1000 + i,
        "retrieved_at": "2026-12-14T10:00:00Z",
    }
    for i, key in enumerate(FILES)
}


def wb_project(**overrides: Any) -> wb.WbProject:
    record: dict[str, Any] = {
        "id": "P000001",
        "project_name": "Grid Extension",
        "status": "Active",
        "countrycode": ["KE"],
        "boardapprovaldate": "2015-06-30T00:00:00Z",
        "closingdate": "6/30/2021 12:00:00 AM",
        "totalcommamt": "150,000,000",
        "lendinginstrcode": "IPF",
        "lendinginstr": "Investment Project Financing",
        "envassesmentcategorycode": "F",
        "esrc_ovrl_risk_rate": "Substantial",
        "sectordata": "LT$Energy Transmission and Distribution$100",
        "themedata": "000811$Mitigation$40$000080$Environment$000081$Climate change,"
        "000086$Energy$101$000080$Environment$NA$NA",
        "fincrname": ["Ida Credit", "Borrower/Recipient", "Nordic Development Fund (Ndf)"],
        "fincr_usd_amt": ["100,000,000", "5,000,000", "45,000,000"],
        "fincr_curr_id": ["XDR", "USD", "USD"],
        "borrower": "Republic of Kenya",
        "impagency": "Kenya Power",
    }
    record.update(overrides)
    return wb.normalise_project(record, {})


AFDB_XML = """<iati-activity xml:lang="en" default-currency="XDR">
<iati-identifier>46002-P-KE-0001</iati-identifier><reporting-org ref="XM-DAC-46002"/>
<title><narrative xml:lang="fr">Projet d'eau</narrative></title>
<activity-status code="3"/>
<activity-date type="1" iso-date="2012-01-01"/><activity-date type="2" iso-date="2012-03-01"/>
<activity-date type="4" iso-date="2018-09-30"/>
<participating-org role="1" ref="XM-DAC-46003">
  <narrative>African Development Fund</narrative></participating-org>
<participating-org role="1" ref="XM-DAC-EIB">
  <narrative>European Investment Bank</narrative></participating-org>
<participating-org role="3" ref="KE-COA-GOV" type="10">
  <narrative>Government of Kenya</narrative></participating-org>
<participating-org role="3" type="21">
  <narrative>Some Agency</narrative></participating-org>
<participating-org role="4">
  <narrative>Water Board</narrative></participating-org>
<recipient-country code="KE" percentage="60"/><recipient-country code="SO" percentage="40"/>
<recipient-region code="298"/>
<sector code="14020"/>
<policy-marker code="7" significance="0"/>
<transaction><transaction-type code="2"/><transaction-date iso-date="2012-03-01"/>
  <value>40000000</value></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2013-01-01"/>
  <value>500</value></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2014-01-01"/>
  <value>-900</value></transaction>
</iati-activity>"""

CODES = (
    CodeRow(SECTOR, "Sector", "14020", "Water supply and sanitation - large systems", "140", False),
    CodeRow(CATEGORY, "SectorCategory", "140", "I.4. Water Supply & Sanitation", None, False),
    CodeRow(COUNTRY, "Country", "KE", "Kenya", None, False),
    CodeRow(COUNTRY, "Country", "SO", "Somalia", None, False),
    CodeRow(CURRENCY, "Currency", "USD", "US Dollar", None, False),
    CodeRow(CURRENCY, "Currency", "XDR", "SDR", None, True),
    CodeRow(MARKER, "PolicyMarker", "7", "Climate adaptation", None, False),
    CodeRow(REGION, "Region", "298", "Africa, regional", None, False),
    CodeRow(WB_COUNTRIES, "worldbank-countries", "KE", "Kenya", "KEN", False),
    CodeRow(WB_COUNTRIES, "worldbank-countries", "SO", "Somalia", "SOM", False),
)


def tables(*wb_rows: WbRow, iati_rows: tuple[IatiRow, ...] | None = None) -> Tables:
    afdb = iati.normalise_activity(ET.fromstring(AFDB_XML), "afdb")
    rows = iati_rows if iati_rows is not None else (IatiRow(AFDB, afdb),)
    return Tables(wb_rows or (WbRow(PAGE_KE, wb_project()),), rows, CODES, "scope")


REG = organisations.load_registry()


def py(node: rdflib.term.Node | None) -> object:
    """A literal's Python value (fails clearly if the node is missing or not a literal)."""
    assert isinstance(node, Literal), node
    return node.toPython()


@pytest.fixture(scope="module")
def built() -> tuple[rdflib.Dataset, build.BuildStats]:
    return build.build(tables(), REG, MANIFEST)


def graph(ds: rdflib.Dataset, key: str) -> rdflib.Graph:
    return ds.graph(build.source_graph(key))


def union(ds: rdflib.Dataset) -> rdflib.Graph:
    g = rdflib.Graph()
    for quad in ds.quads():
        g.add(quad[:3])
    return g


P = PROJECT["wb-P000001"]
A = PROJECT["iati-46002-P-KE-0001"]

# ------------------------------------------------------------------------------------------------ validity


def test_the_built_graph_passes_shacl_with_no_warnings(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    report = shacl.validate_dataset(built[0])
    assert report.integrity == ()
    assert report.results == ()


def test_a_build_from_one_publisher_only_is_valid() -> None:
    ds, stats = build.build(dataclasses.replace(tables(), worldbank=()), REG, MANIFEST)
    assert stats.projects == {"afdb": 1}
    assert (KGV["wb-sector"], None, None) not in union(ds)  # no empty World Bank schemes
    report = shacl.validate_dataset(ds)
    assert (report.integrity, report.results) == ((), ())


def test_the_build_is_deterministic() -> None:
    first = build.to_nquads(build.build(tables(), REG, MANIFEST)[0])
    again = build.to_nquads(build.build(tables(), REG, MANIFEST)[0])
    assert first == again
    assert "_:" not in first  # no blank nodes: every node has a stable IRI


# ------------------------------------------------------------------------------------------------ World Bank


def test_a_world_bank_project(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    g = graph(built[0], PAGE_KE)
    assert (P, DCTERMS.identifier, Literal("P000001")) in g
    assert (P, DCTERMS.title, Literal("Grid Extension", lang="en")) in g
    assert (P, KGL.reportedBy, ORGANISATION["world-bank"]) in g
    assert (P, KGL.hasStatus, KGV["status-2"]) in g  # harmonised: Active is IATI implementation
    assert (P, KGL.sourceStatus, KGV["wb-status-active"]) in g
    assert (P, KGL.locatedIn, KGV["country-KEN"]) in g
    assert set(g.objects(P, KGL.hasSafeguardCategory)) == {KGV["ea-FI"], KGV["esf-substantial"]}


def test_world_bank_financing_and_milestones(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    g = graph(built[0], PAGE_KE)
    (fin,) = g.objects(P, KGL.hasFinancing)
    assert py(g.value(fin, KGL.amount)) == Decimal(150000000)
    assert g.value(fin, KGL.currency) == KGV["currency-USD"]
    assert g.value(fin, KGL.flowType) == KGV["flow-commitment"]
    assert g.value(fin, KGL.instrument) == KGV["wb-instrument-IPF"]
    assert g.value(fin, KGL.provider) == ORGANISATION["world-bank"]
    types = {
        g.value(m, KGL.milestoneType): str(g.value(m, KGL.milestoneDate))
        for m in g.objects(P, KGL.hasMilestone)
    }
    assert types == {KGV["milestone-approval"]: "2015-06-30", KGV["milestone-closing"]: "2021-06-30"}


def test_world_bank_participations(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    ds, stats = built
    g = graph(ds, PAGE_KE)
    roles = {
        (g.value(part, KGL.participationRole), str(g.value(g.value(part, KGL.orgMention), KGL.mentionName)))
        for part in g.objects(P, KGL.hasParticipation)
    }
    assert roles == {
        (KGV["role-lender"], "Ida Credit"),
        (KGV["role-cofinancier"], "Nordic Development Fund (Ndf)"),
        (KGV["role-borrower"], "Republic of Kenya"),
        (KGV["role-implementing"], "Kenya Power"),
    }  # "Borrower/Recipient" is a category of funding, not an organisation
    er = ds.graph(URIRef(str(ER_GRAPH)))
    resolved = {m: er.value(m, KGL.resolvedTo) for m in er.subjects(KGL.resolvedTo, None)}
    assert resolved[MENTION["wb-P000001-1"]] == ORGANISATION["ida"]  # the window the line names (D-017)
    assert er.value(ORGANISATION["ida"], ORG.subOrganizationOf) == ORGANISATION["world-bank"]
    assert er.value(MENTION["wb-P000001-1"], KGL.matchMethod) == Literal(build.SOURCE_METHOD)
    assert MENTION["wb-P000001-2"] not in resolved  # the co-financier waits for entity resolution
    assert stats.skipped["World Bank financing lines of a generic category"] == 1


def test_world_bank_classifications(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    ds, stats = built
    g = graph(ds, PAGE_KE)
    shares = {
        g.value(c, KGL.classifiedAs): g.value(c, KGL.sharePercent)
        for c in g.objects(P, KGL.hasClassification)
    }
    assert py(shares[KGV["wb-sector-LT"]]) == Decimal(100)
    assert py(shares[KGV["wb-theme-811"]]) == Decimal(40)
    assert (
        shares[KGV["wb-theme-86"]] is None
    )  # 101% is a source error: the classification stays, the share goes
    assert stats.skipped["World Bank theme percentage over 100 (share not stored)"] == 1


def test_world_bank_concepts_have_hierarchy_and_live_in_their_first_page(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    g = graph(built[0], PAGE_KE)
    assert (KGV["wb-theme-811"], SKOS.broader, KGV["wb-theme-81"]) in g
    assert (KGV["wb-theme-81"], SKOS.broader, KGV["wb-theme-80"]) in g
    assert (KGV["wb-theme-80"], SKOS.topConceptOf, KGV["wb-theme"]) in g
    assert (KGV["wb-theme-86"], SKOS.broader, KGV["wb-theme-80"]) in g  # NA level 2: hangs from level 1
    assert (
        KGV["wb-sector-LT"],
        SKOS.prefLabel,
        Literal("Energy Transmission and Distribution", lang="en"),
    ) in g
    assert (KGV["wb-instrument-IPF"], RDF.type, KGL.FinancingInstrument) in g


def test_a_sector_label_is_the_most_common_name_and_the_others_are_alternatives() -> None:
    rows = (
        WbRow(PAGE_KE, wb_project(sectordata="EW$Workforce Development/Skills$100")),
        WbRow(
            PAGE_UG,
            wb_project(id="P000002", sectordata="EW$Workforce Development and Vocational Education$100"),
        ),
        WbRow(PAGE_UG, wb_project(id="P000003", sectordata="EW$Workforce Development/Skills$100")),
    )
    ds, _ = build.build(tables(*rows), REG, MANIFEST)
    g = graph(ds, PAGE_KE)
    assert g.value(KGV["wb-sector-EW"], SKOS.prefLabel) == Literal("Workforce Development/Skills", lang="en")
    assert g.value(KGV["wb-sector-EW"], SKOS.altLabel) == Literal(
        "Workforce Development and Vocational Education", lang="en"
    )
    assert (KGV["wb-sector-EW"], None, None) not in graph(ds, PAGE_UG)  # defined once, in the first page


def test_a_concept_is_defined_once_by_its_first_use() -> None:
    renamed = wb_project(
        id="P000002", themedata="000811$Climate mitigation$100$000080$Environment$000081$Climate change"
    )
    ds, _ = build.build(tables(WbRow(PAGE_KE, wb_project()), WbRow(PAGE_UG, renamed)), REG, MANIFEST)
    labels = set(union(ds).objects(KGV["wb-theme-811"], SKOS.prefLabel))
    assert labels == {Literal("Mitigation", lang="en")}


def test_unmapped_world_bank_values_are_counted_not_guessed() -> None:
    row = WbRow(PAGE_KE, wb_project(envassesmentcategorycode="U", sectordata="LT$$60,XX$$40"))
    ds, stats = build.build(tables(row), REG, MANIFEST)
    g = graph(ds, PAGE_KE)
    assert not set(g.objects(P, KGL.hasSafeguardCategory)) - {KGV["esf-substantial"]}
    assert stats.skipped["World Bank EA category 'U' (undocumented)"] == 1
    assert stats.skipped["World Bank sector code without a name (no concept label)"] == 2
    assert stats.skipped["World Bank sector share without a code"] == 2


# ------------------------------------------------------------------------------------------------ IATI


def test_an_iati_activity(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    g = graph(built[0], AFDB)
    assert (A, DCTERMS.title, Literal("Projet d'eau", lang="fr")) in g
    assert (A, KGL.reportedBy, ORGANISATION["afdb"]) in g
    assert (A, KGL.hasStatus, KGV["status-3"]) in g
    assert set(g.objects(A, KGL.locatedIn)) == {
        KGV["country-KEN"],
        KGV["country-SOM"],
        KGV["iati-region-298"],
    }
    types = {g.value(m, KGL.milestoneType) for m in g.objects(A, KGL.hasMilestone)}
    assert types == {
        KGV["milestone-start-planned"],
        KGV["milestone-start-actual"],
        KGV["milestone-end-actual"],
    }


def test_iati_roles(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    ds, stats = built
    g = graph(ds, AFDB)
    roles = {
        (g.value(part, KGL.participationRole), str(g.value(g.value(part, KGL.orgMention), KGL.mentionName)))
        for part in g.objects(A, KGL.hasParticipation)
    }
    assert roles == {
        (KGV["role-lender"], "African Development Fund"),  # funding, and of the reporting group
        (KGV["role-cofinancier"], "European Investment Bank"),  # funding, from outside the group
        (KGV["role-borrower"], "Government of Kenya"),  # extending, a government
        (KGV["role-implementing"], "Water Board"),
    }
    assert stats.skipped["IATI extending organisation of type 21 (no lab role)"] == 1
    er = ds.graph(URIRef(str(ER_GRAPH)))
    lender = next(
        g.value(p, KGL.orgMention)
        for p in g.objects(A, KGL.hasParticipation)
        if g.value(p, KGL.participationRole) == KGV["role-lender"]
    )
    assert er.value(lender, KGL.resolvedTo) == ORGANISATION["african-development-fund"]
    assert er.value(lender, KGL.matchMethod) == Literal(build.IATI_REF_METHOD)


def _roles(ds: rdflib.Dataset) -> set[tuple[rdflib.term.Node | None, str | None]]:
    """(role, IATI reference of the mention) for each participation of the AfDB activity."""
    g = graph(ds, AFDB)
    out = set()
    for part in g.objects(A, KGL.hasParticipation):
        ref = g.value(g.value(part, KGL.orgMention), KGL.mentionRef)
        out.add((g.value(part, KGL.participationRole), None if ref is None else str(ref)))
    return out


ADF_PROVIDER = iati.OrgMention("funding", "African Development Fund", "46003", "40")
EIB_PROVIDER = iati.OrgMention("funding", "European Investment Bank", "XI-EIB", "40")


def test_commitment_providers_stand_in_only_where_no_funder_is_named() -> None:
    afdb = tables().iati[0].activity
    unfunded = dataclasses.replace(
        afdb,
        orgs=tuple(o for o in afdb.orgs if o.role != "funding"),
        commitment_providers=(ADF_PROVIDER, EIB_PROVIDER),
    )
    ds, stats = build.build(tables(iati_rows=(IatiRow(AFDB, unfunded),)), REG, MANIFEST)
    assert {(r, ref) for r, ref in _roles(ds) if r in (KGV["role-lender"], KGV["role-cofinancier"])} == {
        (KGV["role-lender"], "46003"),
        (KGV["role-cofinancier"], "XI-EIB"),
    }
    assert stats.rules["IATI funder from commitment providers (no funding organisation named)"] == 1
    assert stats.resolved_mentions[build.IATI_REF_METHOD] == 1

    named = dataclasses.replace(afdb, commitment_providers=(EIB_PROVIDER,))
    ds, stats = build.build(tables(iati_rows=(IatiRow(AFDB, named),)), REG, MANIFEST)
    assert (KGV["role-cofinancier"], "XI-EIB") not in _roles(ds)  # the named funders win
    assert not stats.rules


def test_an_activity_of_a_numbered_project_is_part_of_its_source_project(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    """D-017: ADB publishes one activity per loan or grant; each is part of the project ADB numbers."""
    assert graph(built[0], AFDB).value(A, KGL.partOfSourceProject) is None  # no project number, no group
    one = dataclasses.replace(tables().iati[0].activity, parent_project="35242-013")
    ds, _ = build.build(tables(iati_rows=(IatiRow(AFDB, one),)), REG, MANIFEST)
    g = graph(ds, AFDB)
    group = SOURCE_PROJECT["afdb-35242-013"]
    assert g.value(A, KGL.partOfSourceProject) == group
    assert set(g.objects(group, RDF.type)) == {KGL.SourceProject}
    assert g.value(group, DCTERMS.identifier) == Literal("35242-013")


def test_iati_flows_are_netted_and_a_negative_net_is_not_stored(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    ds, stats = built
    g = graph(ds, AFDB)
    flows = {(g.value(f, KGL.flowType), py(g.value(f, KGL.amount))) for f in g.objects(A, KGL.hasFinancing)}
    assert flows == {(KGV["flow-commitment"], Decimal(40000000))}
    assert stats.skipped["IATI net flow below zero (reported, not stored)"] == 1
    (fin,) = g.objects(A, KGL.hasFinancing)
    assert g.value(fin, KGL.currency) == KGV["currency-XDR"]  # the activity's default currency


def test_positive_flows_of_one_kind_and_currency_are_summed() -> None:
    afdb = tables().iati[0].activity
    commitment = next(t for t in afdb.transactions if t.value > 0)
    twice = dataclasses.replace(
        afdb, transactions=(commitment, dataclasses.replace(commitment, value=Decimal(2)))
    )
    ds, _ = build.build(tables(iati_rows=(IatiRow(AFDB, twice),)), REG, MANIFEST)
    g = graph(ds, AFDB)
    assert [py(g.value(f, KGL.amount)) for f in g.objects(A, KGL.hasFinancing)] == [Decimal(40000002)]


def test_iati_classifications(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    g = graph(built[0], AFDB)
    found = {
        g.value(c, KGL.classifiedAs): (g.value(c, KGL.sharePercent), g.value(c, KGL.significance))
        for c in g.objects(A, KGL.hasClassification)
    }
    assert py(found[KGV["dac5-14020"]][0]) == Decimal(100)
    assert found[KGV["iati-policy-marker-7"]] == (None, KGV["significance-0"])


# ------------------------------------------------------------------------------------------------ code lists


def test_code_lists_have_their_own_graphs(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    ds = built[0]
    sectors = ds.graph(build.codelist_graph(SECTOR))
    assert (KGV["dac5-14020"], SKOS.broader, KGV["dac3-140"]) in sectors
    assert (KGV["dac3-140"], RDF.type, KGL.Sector) in ds.graph(build.codelist_graph(CATEGORY))
    assert (KGV["currency-XDR"], OWL.deprecated, Literal(True)) in ds.graph(build.codelist_graph(CURRENCY))


def test_study_countries_come_from_the_curated_vocabulary_only(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    ds = built[0]
    countries = ds.graph(build.codelist_graph(COUNTRY))
    assert (KGV["country-KEN"], None, None) not in countries  # vocab/geography.ttl has Kenya
    assert (KGV["country-SOM"], KGL.iso3166Alpha2, Literal("SO")) in countries
    assert (KGV["country-SOM"], SKOS.topConceptOf, None) not in countries
    # the alpha-3 code comes from another file, so it sits in that file's graph
    assert (KGV["country-SOM"], KGL.iso3166Alpha3, Literal("SOM")) in ds.graph(
        build.codelist_graph(WB_COUNTRIES)
    )


# ------------------------------------------------------------------------------------------------ provenance


def test_every_graph_is_described_with_its_source_file(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    ds = built[0]
    prov = ds.graph(URIRef(str(PROV_GRAPH)))
    graphs = {g.identifier for g in ds.graphs() if len(g) and g.identifier != URIRef(str(PROV_GRAPH))}
    for g in graphs - {URIRef(str(ER_GRAPH))}:
        (src,) = prov.objects(g, PROV.wasDerivedFrom)
        key = next(k for k in FILES if build.source_graph(k) == g or build.codelist_graph(k) == g)
        assert prov.value(src, DCAT.downloadURL) == URIRef(f"https://example.org/{key}")
        assert prov.value(src, KGL.sha256) == Literal(MANIFEST[key]["sha256"])
        assert (g, RDF.type, KGL.AssertionGraph) in prov
    assert (URIRef(str(ER_GRAPH)), RDF.type, KGL.DerivedGraph) in prov
    described = set(prov.subjects(RDF.type, KGL.AssertionGraph))
    assert described == graphs - {URIRef(str(ER_GRAPH))}  # no description of a graph that has no triples
    assert GRAPH[f"src-{build.file_slug(PAGE_UG)}"] not in graphs  # an unused file makes no empty graph


def test_a_file_missing_from_the_manifest_fails_the_build() -> None:
    manifest = {k: v for k, v in MANIFEST.items() if k != AFDB}
    with pytest.raises(LookupError, match=r"afdb-kenya\.xml is not in the raw manifest"):
        build.build(tables(), REG, manifest)


def test_a_country_without_an_alpha3_code_fails_the_build() -> None:
    t = tables()
    t = Tables(
        t.worldbank,
        t.iati,
        tuple(c for c in t.codes if c.code != "SO" or c.list != "worldbank-countries"),
        "s",
    )
    with pytest.raises(LookupError, match="no alpha-3 code for country 'SO'"):
        build.build(t, REG, MANIFEST)


def test_a_study_country_listed_without_an_alpha3_code_fails_the_build() -> None:
    t = tables()
    codes = tuple(
        dataclasses.replace(c, parent=None) if (c.list, c.code) == ("worldbank-countries", "KE") else c
        for c in t.codes
    )
    with pytest.raises(LookupError, match="no alpha-3 code for country 'KE'"):
        build.build(dataclasses.replace(t, codes=codes), REG, MANIFEST)


def test_a_project_in_a_country_missing_from_the_tables_fails_the_build() -> None:
    with pytest.raises(LookupError, match="no alpha-3 code for country 'FR'"):
        build.build(tables(WbRow(PAGE_KE, wb_project(countrycode=["FR"]))), REG, MANIFEST)


def test_a_title_without_a_language_fails_the_build() -> None:
    activity = iati.normalise_activity(ET.fromstring(AFDB_XML), "afdb")
    no_lang = dataclasses.replace(activity, title_lang=None)
    with pytest.raises(ValueError, match="a title without a language"):
        build.build(tables(iati_rows=(IatiRow(AFDB, no_lang),)), REG, MANIFEST)


def test_the_manifest_is_read_by_key(tmp_path: Path) -> None:
    path = tmp_path / "raw.jsonl"
    path.write_text('{"key": "a/b.json", "url": "u"}\n\n{"key": "c.xml", "url": "v"}\n', encoding="utf-8")
    assert build.read_manifest(path) == {
        "a/b.json": {"key": "a/b.json", "url": "u"},
        "c.xml": {"key": "c.xml", "url": "v"},
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [("P000001", "P000001"), ("XM-DAC-41317-FP049", "XM-DAC-41317-FP049"), ("a b/c", "a%20b%2Fc")],
)
def test_identifiers_become_safe_iri_segments(text: str, expected: str) -> None:
    assert build.slug(text) == expected


def test_node_iris_are_typed_by_namespace(built: tuple[rdflib.Dataset, build.BuildStats]) -> None:
    g = graph(built[0], PAGE_KE)
    assert all(str(n).startswith(str(NODE)) for n in g.objects(P, KGL.hasClassification))


def test_mention_rows_are_the_mentions_the_build_writes(
    built: tuple[rdflib.Dataset, build.BuildStats],
) -> None:
    """The Python twins of the feasibility census read mentions from these rows (D-022 F1): every mention the
    graph holds, with its project, role, printed name and reference, and its exact link where it has one."""
    ds, _ = built
    g, er = union(ds), ds.graph(URIRef(str(ER_GRAPH)))
    rows = build.mention_rows(tables(), REG, MANIFEST)
    expected = set()
    for project, part in g.subject_objects(KGL.hasParticipation):
        mention = g.value(part, KGL.orgMention)
        name, ref = g.value(mention, KGL.mentionName), g.value(mention, KGL.mentionRef)
        org = er.value(mention, KGL.resolvedTo)
        expected.add(
            (
                str(mention).rsplit("/", 1)[1],
                str(project).rsplit("/", 1)[1],
                str(g.value(part, KGL.participationRole)).removeprefix(str(KGV["role-"])),
                None if name is None else str(name),
                None if ref is None else str(ref),
                None
                if org is None
                else (str(org).removeprefix(str(ORGANISATION)), str(er.value(mention, KGL.matchMethod))),
            )
        )
    assert {(r.mention, r.project, r.role, r.name, r.ref, r.exact) for r in rows} == expected
    assert len(rows) == len(expected) > 0
    assert any(r.exact is None for r in rows) and any(r.exact is not None for r in rows)
    assert [r.mention for r in rows] == sorted(r.mention for r in rows)
    assert all(r.record.startswith("r-") for r in rows)
