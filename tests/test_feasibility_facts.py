"""The twins' own reading of the records (kglab.feasibility.facts): its mappings are the builder's."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from kglab import build, organisations, paths, tables
from kglab.documents import DocumentRecord
from kglab.feasibility import facts
from kglab.normalise import iati as ni
from kglab.normalise import worldbank as nw
from kglab.tables import CodeRow, IatiRow, Tables, WbRow


def test_the_restated_status_and_safeguard_mappings_are_the_builders() -> None:
    assert facts.WB_STATUS == build._WB_STATUS
    assert facts.EA == build._EA
    assert facts.ESF == build._ESF


def test_the_iati_milestone_kinds_are_the_builders() -> None:
    builders = {attr: kind.removeprefix("milestone-") for attr, kind in build._IATI_DATES.items()}
    assert builders == facts.IATI_DATES


def test_every_milestone_kind_has_its_shortcut_in_the_ontology() -> None:
    text = (paths.REPO / "ontology" / "vocab" / "schemes.ttl").read_text(encoding="utf-8")
    for kind, predicate in facts.DATE_PREDICATES.items():
        block = text.split(f"kgv:milestone-{kind} a skos:Concept", 1)[1].split(" .\n", 1)[0]
        assert f"kgl:shortcutProperty kgl:{predicate}" in block


def test_every_role_shortcut_is_the_vocabularys() -> None:
    text = (paths.REPO / "ontology" / "vocab" / "schemes.ttl").read_text(encoding="utf-8")
    for shortcut, role in facts.ROLE_SHORTCUTS.items():
        block = text.split(f"kgv:role-{role} a skos:Concept", 1)[1].split(" .\n", 1)[0]
        assert f"kgl:shortcutProperty kgl:{shortcut}" in block
    assert text.count("kgl:shortcutProperty kgl:") == len(facts.ROLE_SHORTCUTS) + len(facts.DATE_PREDICATES)


def test_the_study_regions_are_the_geography_vocabularys() -> None:
    text = (paths.REPO / "ontology" / "vocab" / "geography.ttl").read_text(encoding="utf-8")
    pairs = set(
        re.findall(
            r"kgv:(country-[A-Z]{3}) a skos:Concept[^.]*?kgl:inRegion kgv:(region-[a-z-]+)", text, re.S
        )
    )
    assert pairs == set(facts.of(tables.read_tables()).regions.items())
    assert len(pairs) == 13


def test_a_publishers_organisation_id_is_its_source_id_and_the_world_banks_is_named() -> None:
    registry = organisations.load_registry()
    for source in ("adb", "afdb", "ebrd", "gcf"):
        assert registry.reporter(source).id == source
    assert registry.reporter("worldbank").id == facts.WORLD_BANK


# ---------------------------------------------------------------------------------------------- fixtures


def _wb(pid: str, **changes: object) -> WbRow:
    fields: dict[str, object] = dict.fromkeys(nw.WbProject.__dataclass_fields__)
    fields |= {
        "id": pid,
        "countries": ("KE",),
        "sectors": nw.SectorAssignment((), "none"),
        "themes": (),
        "financiers": (),
        "parent_ids": (),
    }
    return WbRow("wb/page.json", nw.WbProject(**(fields | changes)))  # type: ignore[arg-type]


def _iati(identifier: str, **changes: object) -> IatiRow:
    fields: dict[str, object] = dict.fromkeys(ni.IatiActivity.__dataclass_fields__)
    fields |= {
        "source": "adb",
        "identifier": identifier,
        "reporting_org": "XM-DAC-46004",
        "descriptions": (),
        "orgs": (),
        "countries": (ni.CountryShare("KE", None),),
        "regions": (),
        "sectors": (),
        "policy_markers": (),
        "transactions": (),
        "commitment_providers": (),
        "documents": (),
        "other_identifiers": (),
    }
    return IatiRow("iati/adb.xml", ni.IatiActivity(**(fields | changes)))  # type: ignore[arg-type]


CODES = (
    CodeRow("c", "worldbank-countries", "KE", "Kenya", "KEN", False),
    CodeRow("c", "Sector", "21020", "Road transport", "210", False),
    CodeRow("c", "SectorCategory", "210", "Transport", None, False),
)


def _tx(kind: str, value: str, currency: str = "USD") -> ni.Transaction:
    return ni.Transaction(kind, date(2020, 1, 1), Decimal(value), currency, None)  # type: ignore[arg-type]


def test_a_world_bank_record_reads_as_the_builder_writes_it() -> None:
    share = nw.SectorShare
    p = _wb(
        "P1",
        status="Active",
        approval_date=date(2020, 5, 1),
        commitment_usd=Decimal(50),
        instrument_code="IPF",
        instrument_name="Investment Project Financing",
        ea_category="F",
        esf_risk="Low",
        sectors=nw.SectorAssignment(
            (share("TX", "Roads", Decimal(60)), share("ZZ", None, Decimal(40))), "partial"
        ),
        themes=(nw.ThemeShare("811", "Climate", Decimal(101), "8", "Env", "81", "Climate change"),),
        abstract="An abstract.",
    )
    r = facts.of(Tables((p,), (), CODES, "")).record("wb-P1")
    assert (r.status, r.countries, r.publisher) == ("status-2", ("country-KEN",), facts.WORLD_BANK)
    assert r.dates == {"approval": date(2020, 5, 1)}
    assert r.financings == (
        facts.Financing(Decimal(50), "currency-USD", "flow-commitment", "wb-instrument-IPF"),
    )
    assert r.safeguards == ("ea-FI", "esf-low")
    # a sector code never published with a name has no concept; a theme share over 100 is not stored
    assert r.classifications == (
        facts.Classification("wb-sector-TX", share=Decimal(60)),
        facts.Classification("wb-theme-811", share=None),
    )
    assert [(d.id, d.local) for d in r.documents] == [("wb-P1-abstract", False)]  # open text, not local-use


def test_an_iati_record_nets_its_flows_and_drops_a_net_below_zero() -> None:
    a = _iati(
        "XM-1",
        parent_project="60122-001",
        status="2",
        planned_end=date(2030, 12, 31),
        transactions=(_tx("commitment", "10"), _tx("commitment", "5"), _tx("disbursement", "-3"),
                      _tx("commitment", "0", "XDR")),
        sectors=(ni.Dac5Share("21020", Decimal(100)),),
        policy_markers=(ni.PolicyMarker("6", "2"),),
    )  # fmt: skip
    found = facts.of(Tables((), (a,), CODES, ""))
    r = found.record("iati-XM-1")
    assert r.financings == (
        facts.Financing(Decimal(15), "currency-USD", "flow-commitment"),
        facts.Financing(Decimal(0), "currency-XDR", "flow-commitment"),
    )
    assert r.classifications == (
        facts.Classification("dac5-21020", share=Decimal(100)),
        facts.Classification("iati-policy-marker-6", significance="significance-2"),
    )
    assert (r.source_project, r.dates, r.publisher) == (
        "adb-60122-001",
        {"end-planned": date(2030, 12, 31)},
        "adb",
    )
    assert found.adb_projects == {"adb-60122-001": ("iati-XM-1",)}
    assert found.broader["dac5-21020"] == "dac3-210"


def test_a_world_bank_document_of_several_projects_belongs_to_each() -> None:
    doc = {"title": "PAD", "date": "2021-02-03", "url": "u", "text_url": "t", "source_file": "s",
           "text_key": "k", "sha256": "h", "bytes": 1, "chunks": 1, "chunks_sha256": "c"}  # fmt: skip
    index = (
        DocumentRecord(id="wds-9", project="P1", doc_type="PAD", **doc),  # type: ignore[arg-type]
        DocumentRecord(id="wds-9", project="P2", doc_type="PAD", **doc),  # type: ignore[arg-type]
        DocumentRecord(id="wds-8", project="P404", doc_type="PID", **doc),  # type: ignore[arg-type]
    )
    found = facts.of(
        Tables((_wb("P1", abstract="Text."), _wb("P2")), (), CODES, ""), index
    )  # wds-9 is second
    owners = found.document("wds-9")
    assert [r.id for r, _ in owners] == ["wb-P1", "wb-P2"]
    assert {(d.type, d.issued, d.local) for _, d in owners} == {("doctype-PAD", date(2021, 2, 3), True)}
    assert found.document("wds-8") == []  # a document of a project outside the tables is not in the graph


def test_a_sector_label_is_its_most_common_name_ties_by_name_and_sectors_are_the_sector_schemes() -> None:
    def shares(*named: tuple[str, str]) -> nw.SectorAssignment:
        return nw.SectorAssignment(tuple(nw.SectorShare(c, n, Decimal(50)) for c, n in named), "sectordata")

    theme = nw.ThemeShare("811", "Climate", Decimal(10), "8", "Env", "81", "Climate change")
    rows = (
        _wb("P1", sectors=shares(("TX", "Highways"), ("TY", "B"))),
        _wb("P2", sectors=shares(("TX", "Roads"), ("TY", "A"))),
        _wb("P3", sectors=shares(("TX", "Roads")), themes=(theme,)),
    )
    a = _iati(
        "XM-1", sectors=(ni.Dac5Share("21020", Decimal(100)),), policy_markers=(ni.PolicyMarker("6", "2"),)
    )
    found = facts.of(Tables(rows, (a,), CODES, ""))
    assert (found.concepts["wb-sector-TX"], found.concepts["wb-sector-TY"]) == ("Roads", "A")
    # kgl:hasSector reads the World Bank's sectors and DAC purpose codes, never a theme or a policy marker
    assert found.sectors(found.record("wb-P3")) == {"wb-sector-TX"}
    assert found.sectors(found.record("iati-XM-1")) == {"dac5-21020"}
    assert found.located("wb-P3", "country-KEN")
    assert not found.located("wb-P3", "country-UGA")
