"""World Bank record normalisation: amounts, dates, delimited theme and sector strings, and sector precedence.

The formats tested here were measured on the cached Projects API pages (RESEARCH_NOTES F3, F5); each test
names the quirk it pins.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from kglab.config import load_scope
from kglab.normalise import worldbank as wb
from kglab.normalise.errors import NormaliseError

# ------------------------------------------------------------------------------------------------ amounts


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", Decimal(0)),
        ("280,000,000", Decimal(280_000_000)),
        ("53,000,000.00", Decimal("53000000.00")),
        ("1,234.5", Decimal("1234.5")),
        ("999", Decimal(999)),
        ("1000", Decimal(1000)),  # no separators at all is also seen
        (".00", Decimal("0.00")),  # a zero financing line, written without a leading digit
    ],
)
def test_amounts_drop_thousands_separators(text: str, expected: Decimal) -> None:
    assert wb.parse_amount(text) == expected


@pytest.mark.parametrize(
    "text", ["", ".", "1.", "-5", "1,00", "1,0000", "12,345,67", "1.2.3", "USD 5", "5e3", " 5", "NaN"]
)
def test_malformed_amounts_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="amount"):
        wb.parse_amount(text)


@given(st.decimals(min_value=0, max_value=Decimal("1e13"), places=2))
@example(Decimal("0.00"))
@example(Decimal("1000.00"))
def test_amount_round_trip_through_us_formatting(value: Decimal) -> None:
    assert wb.parse_amount(f"{value:,.2f}") == value


# ------------------------------------------------------------------------------------------------ dates


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2024-12-19T00:00:00Z", date(2024, 12, 19)),  # boardapprovaldate: ISO 8601, UTC midnight
        ("12/31/2030 12:00:00 AM", date(2030, 12, 31)),  # closingdate: US month/day/year, 12-hour clock
        ("6/30/2029 12:00:00 AM", date(2029, 6, 30)),  # ... without zero padding
        ("1/5/2026 12:00:00 AM", date(2026, 1, 5)),
    ],
)
def test_both_date_formats_parse(text: str, expected: date) -> None:
    assert wb.parse_date(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "2024-12-19",  # a bare date is not a format the API uses
        "2024-12-19T13:00:00Z",  # not midnight: truncating to a date would lose information
        "12/31/2030 1:00:00 PM",
        "13/31/2030 12:00:00 AM",  # no month 13
        "2/30/2030 12:00:00 AM",  # no 30 February
        "31/12/2030 12:00:00 AM",  # day/month order is not the API's
    ],
)
def test_other_date_forms_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="date"):
        wb.parse_date(text)


@given(st.dates(min_value=date(1946, 1, 1), max_value=date(2100, 12, 31)))
def test_dates_round_trip_in_both_formats(d: date) -> None:
    assert wb.parse_date(f"{d.isoformat()}T00:00:00Z") == d
    assert wb.parse_date(f"{d.month}/{d.day}/{d.year} 12:00:00 AM") == d


# ------------------------------------------------------------------------------------------------ themes

T_MITIGATION = "000811$Mitigation$0$000080$Environment and Natural Resource Management$000081$Climate change"
T_WATER = (
    "000851$Water Institutions, Policies and Reform$25$000080$Environment and Natural Resource Management"
    "$000085$Water Resource Management"
)
T_ADAPTATION = "000812$Adaptation$13$000080$Environment and Natural Resource Management$000081$Climate change"


def test_theme_records_split_only_before_a_theme_code() -> None:
    # The theme name "Water Institutions, Policies and Reform" contains a comma: a naive split breaks it.
    themes = wb.parse_themes(f"{T_WATER},{T_MITIGATION}")
    assert [t.code for t in themes] == ["811", "851"]
    water = themes[1]
    assert water == wb.ThemeShare(
        code="851",
        name="Water Institutions, Policies and Reform",
        percent=Decimal(25),
        level1_code="80",
        level1_name="Environment and Natural Resource Management",
        level2_code="85",
        level2_name="Water Resource Management",
    )


def test_ancestors_marked_na_are_absent() -> None:
    # Measured: a level-2 theme lists NA for its level-2 ancestor (6,774 records); a level-1 theme lists NA
    # for both (170); two records have an empty theme name.
    level2 = "000081$Climate change$20$000080$Environment and Natural Resource Management$NA$NA"
    level1 = "000044$Data Development and Capacity Building$17$NA$NA$NA$NA"
    unnamed = "000673$$10$000060$Human Development and Gender$000067$Nutrition and Food Security"
    by_code = {t.code: t for t in wb.parse_themes(f"{level2},{level1},{unnamed}")}
    assert (by_code["81"].level1_code, by_code["81"].level2_code, by_code["81"].level2_name) == (
        "80",
        None,
        None,
    )
    assert (by_code["44"].level1_code, by_code["44"].level1_name, by_code["44"].level2_code) == (
        None,
        None,
        None,
    )
    assert by_code["673"].name is None
    assert list(by_code) == ["44", "81", "673"]  # numeric order, not text order


@pytest.mark.parametrize(
    "text",
    [
        "000811$Mitigation$0$NA$Environment$000081$Climate change",  # code NA but name given
        "000811$Mitigation$0$000080$NA$000081$Climate change",  # name NA but code given
        "000811$Mitigation$0$NA$NA$000081$Climate change",  # a level-2 ancestor without a level-1 ancestor
    ],
)
def test_inconsistent_ancestors_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="theme"):
        wb.parse_themes(text)


def test_repeated_theme_records_collapse_to_one() -> None:
    # Measured: one project repeats a record 1,557 times (RESEARCH_NOTES F3).
    text = ",".join([T_ADAPTATION] * 1557 + [T_MITIGATION] * 3)
    assert [t.code for t in wb.parse_themes(text)] == ["811", "812"]


def test_one_theme_with_two_percentages_is_an_error() -> None:
    with pytest.raises(ValueError, match="812"):
        wb.parse_themes(T_ADAPTATION + "," + T_ADAPTATION.replace("$13$", "$14$"))


@pytest.mark.parametrize(
    "text",
    [
        "000811$Mitigation$0",  # too few fields
        "000811$Mitigation$x$000080$E$000081$C",  # percent not a number
        "811$Mitigation$0$80$E$81$C",  # codes are six digits
    ],
)
def test_malformed_theme_records_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="theme"):
        wb.parse_themes(text)


def test_absent_themes_are_empty() -> None:
    assert wb.parse_themes(None) == ()
    assert wb.parse_themes("") == ()


@given(st.permutations([T_WATER, T_MITIGATION, T_ADAPTATION]), st.integers(1, 5))
def test_theme_parsing_ignores_order_and_repetition(records: list[str], times: int) -> None:
    once = wb.parse_themes(",".join([T_WATER, T_MITIGATION, T_ADAPTATION]))
    assert wb.parse_themes(",".join(records * times)) == once


# ------------------------------------------------------------------------------------------------ sectors


def _rec(**fields: Any) -> dict[str, Any]:
    return {"id": "P000001", **fields}


def _field(name: str, percent: int) -> dict[str, Any]:
    return {"Name": name, "Percent": percent}


def test_sectordata_complete_is_used_first() -> None:
    record = _rec(
        sectordata="WC$Water Supply$60,WA$Sanitation$40",
        sector1=_field("Water Supply", 60),
        sector2=_field("Sanitation", 40),
    )
    got = wb.sector_shares(record, crosswalk={})
    assert got.basis == "sectordata"
    assert got.shares == (
        wb.SectorShare(code="WA", name="Sanitation", percent=Decimal(40)),
        wb.SectorShare(code="WC", name="Water Supply", percent=Decimal(60)),
    )


def test_sectordata_zero_rows_beside_real_rows_are_dropped() -> None:
    # Measured: 340 projects list a code twice, once with 0 % and once with its share.
    record = _rec(sectordata='"WC$Water Supply$0,WA$Sanitation$0,WC$Water Supply$60,WA$Sanitation$40"')
    got = wb.sector_shares(record, crosswalk={})
    assert got.basis == "sectordata"
    assert {(s.code, s.percent) for s in got.shares} == {("WC", Decimal(60)), ("WA", Decimal(40))}


def test_one_sector_code_with_two_real_shares_is_an_error() -> None:
    with pytest.raises(ValueError, match="WC"):
        wb.sector_shares(_rec(sectordata="WC$Water Supply$60,WC$Water Supply$40"), crosswalk={})


def test_sector_names_with_commas_survive_splitting() -> None:
    text = "AK$Public Administration - Agriculture, Fishing & Forestry$30,WC$Water Supply$70"
    got = wb.sector_shares(_rec(sectordata=text), crosswalk={})
    assert [s.name for s in got.shares] == [
        "Public Administration - Agriculture, Fishing & Forestry",
        "Water Supply",
    ]


def test_unlabelled_sector_codes_keep_their_code() -> None:
    # Legacy codes appear with an empty name or the string "null".
    got = wb.sector_shares(_rec(sectordata="PP$null$50,BB$$50"), crosswalk={})
    assert [(s.code, s.name) for s in got.shares] == [("BB", None), ("PP", None)]


def test_incomplete_sectordata_falls_back_to_the_sector_fields() -> None:
    # sectordata all zero (135 projects) or incomplete: the sector1..5 fields carry the shares.
    record = _rec(
        sectordata="WC$Water Supply$0",
        sector1=_field("Water Supply", 70),
        sector2=_field("Roads and highways", 30),
    )
    got = wb.sector_shares(record, crosswalk={"Roads and highways": "TA"})
    assert got.basis == "sector-fields"
    assert got.shares == (
        wb.SectorShare(code="TA", name="Roads and highways", percent=Decimal(30)),  # from the crosswalk
        wb.SectorShare(code="WC", name="Water Supply", percent=Decimal(70)),  # from this record's sectordata
    )


def test_sector5_carries_its_own_code() -> None:
    record = _rec(sector1=_field("Water Supply", 82), sector5="Irrigation and Drainage!$!18!$!AI")
    got = wb.sector_shares(record, crosswalk={"Water Supply": "WC"})
    assert ("AI", "Irrigation and Drainage", Decimal(18)) in {(s.code, s.name, s.percent) for s in got.shares}


def test_a_name_the_crosswalk_cannot_resolve_has_no_code() -> None:
    got = wb.sector_shares(_rec(sector1=_field("Health", 100)), crosswalk={})
    assert got.shares == (wb.SectorShare(code=None, name="Health", percent=Decimal(100)),)


def test_empty_sector_fields_are_ignored() -> None:
    # sector1 is {"Name": "", "Percent": 0} when a project has no sectors (323 projects).
    got = wb.sector_shares(_rec(sector1=_field("", 0)), crosswalk={})
    assert got == wb.SectorAssignment(shares=(), basis="none")


def test_partial_shares_are_kept_and_marked() -> None:
    got = wb.sector_shares(_rec(sectordata="FL$Other Non-bank Financial Institutions$10"), crosswalk={})
    assert got.basis == "partial"
    assert got.shares == (
        wb.SectorShare(code="FL", name="Other Non-bank Financial Institutions", percent=Decimal(10)),
    )


def test_partial_sector_fields_are_kept_and_marked() -> None:
    got = wb.sector_shares(_rec(sector1=_field("Water Supply", 60)), crosswalk={"Water Supply": "WC"})
    assert got == wb.SectorAssignment((wb.SectorShare("WC", "Water Supply", Decimal(60)),), "partial")


def test_crosswalk_keeps_only_unambiguous_names() -> None:
    records = [
        _rec(sectordata="WC$Water Supply$100"),
        _rec(sectordata="JA$Health$100"),
        _rec(sectordata="HG$Health$100", sector5="Irrigation and Drainage!$!0!$!AI"),
        _rec(sectordata="PP$null$100"),
        _rec(sector1=_field("Uncoded Name", 100)),  # a name never seen with a code is not in the crosswalk
        _rec(sectordata="RD$Roads$100", sector5="Broken!$!x!$!RD"),  # malformed: skipped, reported per record
    ]
    assert wb.build_crosswalk(records) == {"Water Supply": "WC", "Irrigation and Drainage": "AI"}


# ------------------------------------------------------------------------------------------------ records

FULL: dict[str, Any] = {
    "id": "P000001",
    "project_name": "Example Water Supply Project",
    "status": "Active",
    "projectstatusdisplay": "Active",
    "countrycode": ["KE"],
    "countryshortname": "Kenya",
    "regionname": "Eastern and Southern Africa",
    "boardapprovaldate": "2021-06-30T00:00:00Z",
    "closingdate": "12/31/2027 12:00:00 AM",
    "approvalfy": "2021",
    "totalamt": "150,000,000",
    "totalcommamt": "150,000,000",
    "ibrdcommamt": "0",
    "idacommamt": "150,000,000",
    "grantamt": "0",
    "lendprojectcost": "160,000,000",
    "lendinginstr": "Investment Project Financing",
    "lendinginstrcode": "IPF",
    "borrower": "Republic of Kenya",
    "impagency": "Ministry of Water",
    "envassesmentcategorycode": "B",
    "esrc_ovrl_risk_rate": "Substantial",
    "sectordata": "WC$Water Supply$100",
    "sector1": {"Name": "Water Supply", "Percent": 100},
    "themedata": T_ADAPTATION,
    "fincrname": ["Borrower/Recipient", "Ida Credit"],
    "fincr_usd_amt": ["10,000,000.00", "150,000,000.00"],
    "fincr_curr_id": ["USD", "USD"],
    "project_abstract": {"cdata!": "The objective is to improve water supply."},
    "pdo": "To improve water supply.",
    "url": "https://projects.worldbank.org/en/projects-operations/project-detail/P000001",
    "parentprojid": ["P000000"],
    "supplementprojectflg": "N",
    "proj_last_upd_date": "2024-01-15T00:00:00Z",
}


def test_full_record_normalises() -> None:
    p = wb.normalise_project(FULL, crosswalk={})
    assert p.id == "P000001"
    assert p.title == "Example Water Supply Project"
    assert p.status == "Active"
    assert p.countries == ("KE",)
    assert p.approval_date == date(2021, 6, 30)
    assert p.closing_date == date(2027, 12, 31)
    assert p.approval_fy == 2021
    assert p.commitment_usd == Decimal(150_000_000)
    assert p.ida_usd == Decimal(150_000_000)
    assert p.ibrd_usd == Decimal(0)
    assert p.project_cost_usd == Decimal(160_000_000)
    assert (p.instrument_code, p.instrument_name) == ("IPF", "Investment Project Financing")
    assert (p.borrower, p.implementing_agency) == ("Republic of Kenya", "Ministry of Water")
    assert (p.ea_category, p.esf_risk) == ("B", "Substantial")
    assert p.sectors.basis == "sectordata"
    assert [t.code for t in p.themes] == ["812"]
    assert p.financiers == (
        wb.Financier(name="Borrower/Recipient", amount=Decimal("10000000.00"), currency="USD"),
        wb.Financier(name="Ida Credit", amount=Decimal("150000000.00"), currency="USD"),
    )
    assert p.abstract == "The objective is to improve water supply."
    assert p.pdo == "To improve water supply."
    assert p.parent_ids == ("P000000",)
    assert p.is_supplement is False
    assert p.last_updated == date(2024, 1, 15)


def test_financing_lines_keep_their_own_currency() -> None:
    # Measured: despite its name, fincr_usd_amt is in the currency of fincr_curr_id (here XDR, as in P146970).
    record = {**FULL, "fincr_curr_id": ["USD", "XDR"], "fincr_usd_amt": [".00", "6,600,000.00"]}
    lines = wb.normalise_project(record, crosswalk={}).financiers
    assert [(f.amount, f.currency) for f in lines] == [
        (Decimal("0.00"), "USD"),
        (Decimal("6600000.00"), "XDR"),
    ]


def test_minimal_record_normalises_with_absent_fields_as_none() -> None:
    minimal = {k: FULL[k] for k in ("id", "project_name", "status", "countrycode", "url")}
    p = wb.normalise_project(minimal, crosswalk={})
    assert p.approval_date is None
    assert p.closing_date is None
    assert p.commitment_usd is None
    assert p.borrower is None
    assert p.sectors == wb.SectorAssignment(shares=(), basis="none")
    assert p.themes == ()
    assert p.financiers == ()
    assert p.abstract is None
    assert p.is_supplement is None


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_strings_are_absent(blank: str) -> None:
    p = wb.normalise_project({**FULL, "borrower": blank, "pdo": blank}, crosswalk={})
    assert p.borrower is None
    assert p.pdo is None


def test_text_is_whitespace_normalised_but_not_otherwise_changed() -> None:
    p = wb.normalise_project({**FULL, "project_name": "  Example \n Water\tProject  "}, crosswalk={})
    assert p.title == "Example Water Project"


@pytest.mark.parametrize(
    ("field", "value", "match"),
    [
        ("boardapprovaldate", "30/06/2021", "boardapprovaldate"),
        ("totalcommamt", "lots", "totalcommamt"),
        ("themedata", "000811$Mitigation", "themedata"),
        ("fincr_usd_amt", ["1.00"], "financier lists differ in length"),  # parallel lists
        ("fincr_curr_id", ["USD", "usd"], "currency"),
        ("countrycode", "KE", "countrycode"),  # must be a list
        ("supplementprojectflg", "maybe", "supplementprojectflg"),
        ("approvalfy", "FY21", "approvalfy"),
        ("project_name", 5, "expected text"),
        ("sectordata", "W$Water$100", "malformed sector record"),
        ("sector1", 5, "malformed sector1"),
        ("sector5", "Irrigation!$!x!$!AI", "malformed sector5"),
        ("project_abstract", "an abstract", "expected an object"),
        ("project_abstract", {"cdata!": 5}, "expected text"),
    ],
)
def test_malformed_fields_raise_with_the_project_and_field(field: str, value: object, match: str) -> None:
    with pytest.raises(NormaliseError, match=match) as info:
        wb.normalise_project({**FULL, field: value}, crosswalk={})
    assert info.value.record_id == "P000001"
    assert info.value.field == field


def test_missing_identifier_is_an_error() -> None:
    with pytest.raises(NormaliseError, match="id"):
        wb.normalise_project({k: v for k, v in FULL.items() if k != "id"}, crosswalk={})


def test_personal_fields_are_never_read() -> None:
    # The fetcher strips them; the normaliser must not depend on that and must not carry them anywhere.
    record = {**FULL, "teamleadname": "A Person", "teamleademail": "person@example.org"}
    p = wb.normalise_project(record, crosswalk={})
    assert "A Person" not in repr(p)
    assert "person@example.org" not in repr(p)


# ------------------------------------------------------------------------------------------------ scope

_SCOPE = load_scope()


def _scoped(**overrides: Any) -> wb.WbProject:
    record: dict[str, Any] = {
        "id": "P000001",
        "status": "Active",
        "countrycode": ["KE"],
        "boardapprovaldate": "2015-06-30T00:00:00Z",
        "sectordata": "LD$Power$100",
    }
    record.update(overrides)
    return wb.normalise_project(record, {})


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({}, None),
        ({"status": "Dropped"}, "status Dropped"),
        ({"boardapprovaldate": None}, "no approval date"),
        ({"boardapprovaldate": "1999-12-31T00:00:00Z"}, "approved before 2000"),
        ({"boardapprovaldate": "2000-01-01T00:00:00Z"}, None),
        ({"countrycode": ["FR"]}, "no study country"),
        ({"sectordata": "EW$Workforce$100"}, "no sector in scope"),
        ({"sectordata": "WC$Water$60,EW$Workforce$40"}, None),
    ],
)
def test_scope_exclusion(overrides: dict[str, Any], reason: str | None) -> None:
    assert wb.scope_exclusion(_scoped(**overrides), _SCOPE) == reason


def test_sentences_naming_staff_are_dropped_from_free_text() -> None:
    # three in-scope development objectives name the co-task leader (RESEARCH_NOTES F5)
    p = _scoped(
        pdo="Maintain stability. Mr. Alder Quill is the co-task leader of this project.",
        project_abstract={"cdata!": "Mr. Alder Quill leads. Roads are built."},
        impagency="Dr. Alder Quill",
        borrower="Ministry of Finance",
    )
    assert (p.pdo, p.abstract, p.implementing_agency, p.borrower) == (
        "Maintain stability.",
        "Roads are built.",
        None,
        "Ministry of Finance",
    )
