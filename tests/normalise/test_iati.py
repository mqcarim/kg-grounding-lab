"""IATI activity normalisation: escaping, language choice, sector shares, transactions, files and scope.

The formats tested here were measured on the cached files of the four IATI publishers (RESEARCH_NOTES F6);
each test names the quirk it pins. Activities are built as small XML strings in the publishers' shapes.
"""

from __future__ import annotations

import gc
import html
import weakref
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab.config import load_scope
from kglab.normalise import iati
from kglab.normalise.errors import NormaliseError

ID = "XM-DAC-46004-35242-013-LN2188"


def activity(
    body: str, *, attrs: str = 'xml:lang="en" default-currency="USD"', identifier: str = ID
) -> ET.Element:
    xml = (
        f"<iati-activity {attrs}><iati-identifier>{identifier}</iati-identifier>"
        '<reporting-org ref="XM-DAC-46004" type="40">'
        "<narrative>Asian Development Bank</narrative></reporting-org>"
        f"{body}</iati-activity>"
    )
    return ET.fromstring(xml)


def norm(body: str = "", **kwargs: str) -> iati.IatiActivity:
    return iati.normalise_activity(activity(body, **kwargs), "adb")


def fails(body: str, field: str, match: str, **kwargs: str) -> None:
    with pytest.raises(NormaliseError, match=match) as info:
        norm(body, **kwargs)
    assert info.value.field == field
    assert info.value.record_id == kwargs.get("identifier", ID)


# ------------------------------------------------------------------------------------------------ text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Power &amp; Energy", "Power & Energy"),  # EBRD and GCF titles are escaped twice
        ("Women&apos;s", "Women's"),  # ADB
        ("&quot;a&quot; &lt;b&gt;", '"a" <b>'),
        ("a&nbsp;b", "a b"),  # GCF
        ("&amp;amp;", "&amp;"),  # one level only: never decode down to a bare "&"
        ("&#233;t&#xE9;", "été"),
        ("R&DD; and &M;", "R&DD; and &M;"),  # ADB: text that only looks like an entity stays as written
        ("&copy; &bogus;", "&copy; &bogus;"),  # not on the allow-list
        ("&#0; &#xD800; &#x110000;", "&#0; &#xD800; &#x110000;"),  # not characters
        ("plain", "plain"),
    ],
)
def test_entities_are_decoded_once_from_an_allow_list(text: str, expected: str) -> None:
    assert iati.decode_entities(text) == expected


@given(st.text())
def test_decoding_undoes_exactly_one_level_of_escaping(text: str) -> None:
    assert iati.decode_entities(html.escape(text, quote=True)) == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [(None, None), ("", None), ("  \n\t ", None), ("  a \n  b ", "a b"), ("x&amp;&nbsp;", "x&")],
)
def test_clean_text_collapses_whitespace_and_blank_means_absent(
    text: str | None, expected: str | None
) -> None:
    assert iati.clean_text(text) == expected


def test_narrative_prefers_english() -> None:
    # AfDB: English and French titles on every bilingual activity
    el = ET.fromstring(
        '<title><narrative xml:lang="fr">Projet routier</narrative>'
        '<narrative xml:lang="en">Road project</narrative></title>'
    )
    assert iati.narrative(el, "en") == "Road project"
    assert iati.narrative(el, "fr") == "Road project"


def test_narrative_takes_unmarked_text_of_an_english_activity() -> None:
    el = ET.fromstring(
        '<title><narrative xml:lang="fr">Projet</narrative><narrative>Project</narrative></title>'
    )
    assert iati.narrative(el, "en") == "Project"
    assert iati.narrative(el, None) == "Project"
    # In a French activity unmarked text is French: the first narrative is as good as any other.
    assert iati.narrative(el, "fr") == "Projet"


@pytest.mark.parametrize(
    ("xml", "activity_lang", "expected"),
    [
        (
            '<t><narrative xml:lang="fr">Projet</narrative><narrative xml:lang="en">Project</narrative></t>',
            "fr",
            ("Project", "en"),
        ),
        ("<t><narrative>Project</narrative></t>", "en", ("Project", "en")),
        ("<t><narrative>Project</narrative></t>", None, ("Project", None)),
        ('<t><narrative xml:lang="fr">Projet</narrative></t>', "en", ("Projet", "fr")),
        ("<t><narrative>Projet</narrative></t>", "fr", ("Projet", "fr")),
        ("<t/>", "en", None),
    ],
)
def test_narrative_language(
    xml: str, activity_lang: str | None, expected: tuple[str, str | None] | None
) -> None:
    assert iati.narrative_with_lang(ET.fromstring(xml), activity_lang) == expected


def test_a_french_only_title_is_tagged_french() -> None:
    a = norm('<title><narrative xml:lang="fr">Projet routier</narrative></title>')
    assert (a.title, a.title_lang) == ("Projet routier", "fr")


def test_narrative_falls_back_to_the_first_with_text() -> None:
    el = ET.fromstring(
        '<title><narrative xml:lang="fr"> </narrative><narrative xml:lang="fr">Projet</narrative></title>'
    )
    assert iati.narrative(el, "en") == "Projet"
    assert iati.narrative(ET.fromstring("<title/>"), "en") is None
    assert iati.narrative(None, "en") is None


# ------------------------------------------------------------------------------------------------ values


@pytest.mark.parametrize(
    ("text", "expected"), [("2019-06-30", date(2019, 6, 30)), ("2000-02-29", date(2000, 2, 29))]
)
def test_iso_dates(text: str, expected: date) -> None:
    assert iati.parse_iso_date(text) == expected


@pytest.mark.parametrize(
    "text", ["2019-6-30", "2019-06-30T00:00:00", "30/06/2019", "", "2019-02-30", "2019-13-01"]
)
def test_malformed_iso_dates_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="date"):
        iati.parse_iso_date(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1000", Decimal(1000)),
        (" 12.5 ", Decimal("12.5")),
        ("-250000.00", Decimal("-250000.00")),
        (".5", Decimal(".5")),
        ("7.", Decimal(7)),
    ],
)
def test_values_are_plain_decimals_and_may_be_negative(text: str, expected: Decimal) -> None:
    assert iati.parse_value(text) == expected


@pytest.mark.parametrize("text", ["", "1,000", "1e3", "USD 5", "--1", "NaN", "Infinity", "."])
def test_malformed_values_are_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="decimal"):
        iati.parse_value(text)


@given(st.decimals(allow_nan=False, allow_infinity=False, places=2, min_value=-(10**12), max_value=10**12))
def test_value_round_trip(value: Decimal) -> None:
    assert iati.parse_value(str(value)) == value


@pytest.mark.parametrize(
    ("text", "ok"), [("0", True), ("100", True), ("33.33", True), ("100.01", False), ("-1", False)]
)
def test_percentages_lie_between_0_and_100(text: str, ok: bool) -> None:
    if ok:
        assert iati.parse_percent(text) == Decimal(text)
    else:
        with pytest.raises(ValueError, match="range"):
            iati.parse_percent(text)


# ------------------------------------------------------------------------------------------ whole activities

FULL = """
<title><narrative>Power Transmission &amp;amp; Distribution</narrative></title>
<description type="1"><narrative>General text.</narrative></description>
<description type="2"><narrative>Objectives text.</narrative></description>
<description type="1"><narrative>General text.</narrative></description>
<description><narrative>Untyped is general.</narrative></description>
<activity-status code="2"/>
<activity-date type="1" iso-date="2016-01-01"/>
<activity-date type="2" iso-date="2016-03-15"/>
<activity-date type="3" iso-date="2021-12-31"/>
<activity-date type="4" iso-date=""/>
<contact-info type="1">
  <organisation><narrative>Project Officer Unit</narrative></organisation>
  <person-name><narrative>Zebedee Quistgaard</narrative></person-name>
  <telephone>+63 2 555 0199</telephone>
  <email>z.quistgaard@example.org</email>
  <mailing-address><narrative>6 Example Avenue</narrative></mailing-address>
</contact-info>
<participating-org role="2" ref="XM-DAC-46004" type="40">
  <narrative>Asian Development Bank</narrative></participating-org>
<participating-org role="4" type="10"><narrative>Ministry of Energy</narrative></participating-org>
<participating-org role="4" type="10"><narrative>Ministry of Energy</narrative></participating-org>
<recipient-country code="bd" percentage="100"/>
<recipient-region code="798" vocabulary="1"/>
<recipient-region code="X1" vocabulary="99"/>
<location><name><narrative>Site of Zebedee Quistgaard</narrative></name></location>
<sector code="23630" vocabulary="1" percentage="60"/>
<sector code="23630" vocabulary="1" percentage="20"/>
<sector code="21020" percentage="20"/>
<sector code="ENERGY" vocabulary="99"/>
<policy-marker code="6" vocabulary="1" significance="1"/>
<policy-marker code="7" significance="2"/>
<policy-marker code="Gender equity" vocabulary="99" significance="1"/>
<transaction><transaction-type code="2"/><transaction-date iso-date="2016-03-15"/>
  <value value-date="2016-03-15">150000000</value></transaction>
<transaction><transaction-type code="3"/><transaction-date iso-date="2017-01-10"/>
  <value currency="EUR" value-date="2017-01-09">-2500.50</value></transaction>
<transaction><transaction-type code="1"/><transaction-date iso-date="2016-01-01"/>
  <value>1</value></transaction>
<document-link url="https://example.org/doc.pdf" format="application/pdf">
  <title><narrative>Report and Recommendation</narrative></title>
  <category code="A01"/><category code="A01"/><category code="A07"/>
  <document-date iso-date="2015-11-30"/>
</document-link>
<result><title><narrative>Zebedee Quistgaard result</narrative></title></result>
"""


def test_a_full_activity() -> None:
    a = norm(FULL, attrs='xml:lang="en" default-currency="USD" last-updated-datetime="2024-05-01T10:00:00Z"')
    assert a.source == "adb"
    assert a.identifier == ID
    assert a.reporting_org == "XM-DAC-46004"
    assert a.parent_project == "35242-013"  # ADB: one activity per loan; the project number groups them
    assert a.title == "Power Transmission & Distribution"  # published escaped twice: "&amp;amp;" in the XML
    assert a.descriptions == (("1", "General text."), ("2", "Objectives text."), ("1", "Untyped is general."))
    assert a.status == "2"
    assert (a.planned_start, a.actual_start, a.planned_end, a.actual_end) == (
        date(2016, 1, 1),
        date(2016, 3, 15),
        date(2021, 12, 31),
        None,
    )
    assert a.start == date(2016, 3, 15)
    assert a.default_currency == "USD"
    assert a.orgs == (
        iati.OrgMention("accountable", "Asian Development Bank", "XM-DAC-46004", "40"),
        iati.OrgMention("implementing", "Ministry of Energy", None, "10"),
    )
    assert a.countries == (iati.CountryShare("BD", Decimal(100)),)
    assert a.regions == ("798",)
    assert a.sectors == (iati.Dac5Share("23630", Decimal(80)), iati.Dac5Share("21020", Decimal(20)))
    assert a.policy_markers == (iati.PolicyMarker("6", "1"), iati.PolicyMarker("7", "2"))
    assert a.transactions == (
        iati.Transaction("commitment", date(2016, 3, 15), Decimal(150000000), "USD", date(2016, 3, 15)),
        iati.Transaction("disbursement", date(2017, 1, 10), Decimal("-2500.50"), "EUR", date(2017, 1, 9)),
    )
    assert a.documents == (
        iati.DocumentLink(
            "https://example.org/doc.pdf",
            "application/pdf",
            "Report and Recommendation",
            ("A01", "A07"),
            date(2015, 11, 30),
        ),
    )
    assert a.last_updated == "2024-05-01T10:00:00Z"


@pytest.mark.parametrize(
    "needle",
    ["Zebedee", "Quistgaard", "example.org/", "555 0199", "@example", "Example Avenue", "Project Officer"],
)
def test_no_contact_location_or_result_text_survives(needle: str) -> None:
    # contact-info holds staff names, emails and telephone numbers in all four publishers' data
    a = norm(FULL.replace('url="https://example.org/doc.pdf"', 'url="https://docs.test/doc.pdf"'))
    assert needle not in repr(a)


def test_a_minimal_activity() -> None:
    a = norm("", attrs="", identifier="XI-IATI-EBRD-56258")
    assert a.parent_project is None
    assert a.title is None
    assert a.status is None
    assert a.start is None
    assert a.default_currency is None
    empty = (a.orgs, a.countries, a.regions, a.sectors, a.policy_markers, a.transactions, a.documents)
    assert all(part == () for part in empty)
    assert a.descriptions == ()
    assert a.last_updated is None


def test_start_falls_back_to_the_planned_date() -> None:
    a = norm('<activity-date type="1" iso-date="2005-01-01"/><activity-date type="3" iso-date="2009-01-01"/>')
    assert a.start == date(2005, 1, 1)


def test_the_same_date_given_twice_is_accepted() -> None:
    a = norm('<activity-date type="2" iso-date="2005-01-01"/><activity-date type="2" iso-date="2005-01-01"/>')
    assert a.actual_start == date(2005, 1, 1)


# ------------------------------------------------------------------------------------------------ sectors


def test_a_single_sector_without_a_percentage_has_the_whole_activity() -> None:
    # 897 ADB and all AfDB activities: one sector, no percentage
    assert norm('<sector code="23630" vocabulary="1"/>').sectors == (iati.Dac5Share("23630", Decimal(100)),)


def test_a_single_sector_keeps_a_published_percentage_even_zero() -> None:
    assert norm('<sector code="23630" percentage="60"/>').sectors == (iati.Dac5Share("23630", Decimal(60)),)
    assert norm('<sector code="23630" percentage="0"/>').sectors == (iati.Dac5Share("23630", Decimal(0)),)


def test_a_repeated_code_without_percentages_is_one_row() -> None:
    assert norm('<sector code="23630"/><sector code="23630"/>').sectors == (
        iati.Dac5Share("23630", Decimal(100)),
    )


def test_a_repeated_code_adds_its_shares() -> None:
    # ADB 44167-013: 43060 at 33% and at 34%, beside 14010 at 33%
    a = norm(
        '<sector code="43060" percentage="33"/><sector code="14010" percentage="33"/>'
        '<sector code="43060" percentage="34"/>'
    )
    assert a.sectors == (iati.Dac5Share("43060", Decimal(67)), iati.Dac5Share("14010", Decimal(33)))


def test_published_thirds_within_rounding_are_accepted() -> None:
    a = norm(
        '<sector code="23630" percentage="33.5"/><sector code="21020" percentage="33.5"/>'
        '<sector code="14010" percentage="33.5"/>'
    )
    assert sum(s.percent for s in a.sectors) == Decimal("100.5")


def test_non_dac_vocabularies_are_skipped() -> None:
    assert norm('<sector code="ENERGY" vocabulary="99"/><sector code="1" vocabulary="2"/>').sectors == ()


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ('<sector code="2363"/>', "DAC 5-digit"),
        ("<sector/>", "DAC 5-digit"),
        ('<sector code="23630" percentage="101"/>', "range"),
        ('<sector code="23630" percentage="x"/>', "decimal"),
        ('<sector code="23630"/><sector code="21020" percentage="50"/>', "no percentage for 23630"),
        ('<sector code="23630" percentage="50"/><sector code="23630"/>', "once without a percentage"),
        ('<sector code="23630" percentage="70"/><sector code="21020" percentage="31"/>', "over 100"),
    ],
)
def test_sector_problems_are_refused(body: str, match: str) -> None:
    fails(body, "sector", match)


# -------------------------------------------------------------------------------------------- other elements


@pytest.mark.parametrize(
    ("body", "field", "match"),
    [
        ('<policy-marker code="13" significance="1"/>', "policy-marker", "policy marker code"),
        ('<policy-marker code="x" significance="1"/>', "policy-marker", "policy marker code"),
        ('<policy-marker code="6" significance="5"/>', "policy-marker", "PolicySignificance"),
        ('<policy-marker code="6"/>', "policy-marker", "PolicySignificance"),
        (
            '<policy-marker code="6" significance="1"/><policy-marker code="6" significance="2"/>',
            "policy-marker",
            "two significances",
        ),
        ('<activity-status code="9"/>', "activity-status", "ActivityStatus"),
        ("<activity-status/>", "activity-status", "ActivityStatus"),
        ('<activity-date type="5" iso-date="2005-01-01"/>', "activity-date", "ActivityDateType"),
        ('<activity-date type="1" iso-date="2005-1-1"/>', "activity-date", "ISO date"),
        (
            '<activity-date type="1" iso-date="2005-01-01"/><activity-date type="1" iso-date="2006-01-01"/>',
            "activity-date",
            "two different dates",
        ),
        (
            '<participating-org role="9"><narrative>X</narrative></participating-org>',
            "participating-org",
            "OrganisationRole",
        ),
        ('<participating-org role="4" type="10"/>', "participating-org", "neither name nor ref"),
        ('<recipient-country code="BGD"/>', "recipient-country", "alpha-2"),
        ('<recipient-country code="KE" percentage="120"/>', "recipient-country", "range"),
        (
            '<recipient-country code="KE" percentage="50"/><recipient-country code="ke" percentage="40"/>',
            "recipient-country",
            "twice",
        ),
        ('<document-link format="application/pdf"/>', "document-link", "without a url"),
        ('<document-link url="ftp://example.org/x.pdf"/>', "document-link", "http"),
        (
            '<document-link url="https://e.org/x"><document-date iso-date="2015"/></document-link>',
            "document-link",
            "ISO date",
        ),
    ],
)
def test_malformed_elements_are_refused_naming_the_element(body: str, field: str, match: str) -> None:
    fails(body, field, match)


def test_an_org_known_only_by_ref_is_kept() -> None:
    assert norm('<participating-org role="1" ref="XM-DAC-41317"/>').orgs == (
        iati.OrgMention("funding", None, "XM-DAC-41317", None),
    )


def test_policy_markers_from_other_vocabularies_are_skipped() -> None:
    # ADB publishes free-text markers under vocabulary 99
    assert norm('<policy-marker code="Gender equity" vocabulary="99" significance="1"/>').policy_markers == ()


def test_the_same_marker_twice_is_one_marker() -> None:
    body = (
        '<policy-marker code="6" significance="1"/><policy-marker code="6" vocabulary="1" significance="1"/>'
    )
    assert norm(body).policy_markers == (iati.PolicyMarker("6", "1"),)


def test_a_country_listed_twice_identically_is_one_country() -> None:
    assert norm('<recipient-country code="KE"/><recipient-country code="KE"/>').countries == (
        iati.CountryShare("KE", None),
    )


def test_regions_skip_other_vocabularies_and_blanks() -> None:
    body = (
        '<recipient-region code="298"/><recipient-region code="298" vocabulary="1"/>'
        '<recipient-region code=" "/><recipient-region code="A" vocabulary="2"/>'
    )
    assert norm(body).regions == ("298",)


def test_a_document_without_optional_parts() -> None:
    (doc,) = norm('<document-link url="http://e.org/x"/><document-link url="http://e.org/x"/>').documents
    assert doc == iati.DocumentLink("http://e.org/x", None, None, (), None)


# ---------------------------------------------------------------------------------------------- transactions


def tx(
    kind: str = "2",
    *,
    when: str = '<transaction-date iso-date="2018-01-01"/>',
    value: str = "<value>10</value>",
) -> str:
    return f'<transaction><transaction-type code="{kind}"/>{when}{value}</transaction>'


@pytest.mark.parametrize("kind", ["1", "4", "5", "6", "11", ""])
def test_only_commitments_and_disbursements_are_kept(kind: str) -> None:
    assert norm(tx(kind)).transactions == ()


def test_a_transaction_without_a_type_is_skipped() -> None:
    assert (
        norm(
            '<transaction><transaction-date iso-date="2018-01-01"/><value>1</value></transaction>'
        ).transactions
        == ()
    )


def test_the_value_currency_wins_over_the_default() -> None:
    # AfDB reports in XDR by default; EBRD and GCF name the currency on every value
    (t,) = norm(tx(value='<value currency="EUR">5</value>'), attrs='default-currency="XDR"').transactions
    assert (t.currency, t.value_date) == ("EUR", None)
    (t,) = norm(tx(), attrs='default-currency="XDR"').transactions
    assert t.currency == "XDR"


@pytest.mark.parametrize(
    ("body", "attrs", "field", "match"),
    [
        (tx(when=""), 'default-currency="USD"', "transaction-date", "without a date"),
        (
            tx(when='<transaction-date iso-date=""/>'),
            'default-currency="USD"',
            "transaction-date",
            "without a date",
        ),
        (
            tx(when='<transaction-date iso-date="2018"/>'),
            'default-currency="USD"',
            "transaction-date",
            "ISO date",
        ),
        (tx(value=""), 'default-currency="USD"', "transaction/value", "without a value"),
        (tx(value="<value/>"), 'default-currency="USD"', "transaction/value", "without a value"),
        (tx(value="<value>1,000</value>"), 'default-currency="USD"', "transaction/value", "decimal"),
        (
            tx(value='<value currency="usd">1</value>'),
            'default-currency="USD"',
            "transaction/value",
            "currency",
        ),
        (
            tx(value='<value value-date="x">1</value>'),
            'default-currency="USD"',
            "transaction/value",
            "ISO date",
        ),
        (tx(), "", "transaction/value", "no default currency"),
        ("", 'default-currency="US"', "default-currency", "currency"),
    ],
)
def test_malformed_transactions_are_refused(body: str, attrs: str, field: str, match: str) -> None:
    fails(body, field, match, attrs=attrs)


# ------------------------------------------------------------------------------------------------ identity


def test_an_activity_without_an_identifier_is_refused() -> None:
    with pytest.raises(NormaliseError, match="iati-identifier") as info:
        iati.normalise_activity(
            ET.fromstring("<iati-activity><iati-identifier> </iati-identifier></iati-activity>"), "adb"
        )
    assert info.value.record_id == "<unknown>"


@pytest.mark.parametrize("org", ["", "<reporting-org/>", '<reporting-org ref=" "/>'])
def test_an_activity_without_a_reporting_org_ref_is_refused(org: str) -> None:
    el = ET.fromstring(f"<iati-activity><iati-identifier>X-1</iati-identifier>{org}</iati-activity>")
    with pytest.raises(NormaliseError, match="reporting-org"):
        iati.normalise_activity(el, "gcf")


@pytest.mark.parametrize(
    ("identifier", "project"),
    [
        ("XM-DAC-46004-35242-013-LN2188", "35242-013"),
        ("XM-DAC-46004-44167-014-GRNT0396", "44167-014"),
        ("XM-DAC-46004-35242-013-LN2188-ADF", "35242-013"),
        ("46002-P-ET-A00-001", None),  # AfDB
        ("XM-DAC-41317-FP049", None),  # GCF
        ("XX-XM-DAC-46004-35242-013-LN1", None),  # the pattern is anchored at the start
    ],
)
def test_adb_activities_carry_their_project_number(identifier: str, project: str | None) -> None:
    assert norm("", identifier=identifier).parent_project == project


# ------------------------------------------------------------------------------------------------ files


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "file.xml"
    path.write_text(text, encoding="utf-8")
    return path


ONE = (
    '<iati-activity default-currency="USD"><iati-identifier>{}</iati-identifier>'
    '<reporting-org ref="R"/>{}</iati-activity>'
)


def test_a_file_is_read_activity_by_activity_with_errors_collected(tmp_path: Path) -> None:
    body = ONE.format("A-1", "") + ONE.format("A-2", '<sector code="x"/>') + ONE.format("A-3", "")
    path = write(tmp_path, f'<?xml version="1.0"?><iati-activities version="2.03">{body}</iati-activities>')
    activities, errors = iati.read_file(path, "ebrd")
    assert [a.identifier for a in activities] == ["A-1", "A-3"]
    assert [(e.record_id, e.field) for e in errors] == [("A-2", "sector")]
    assert all(a.source == "ebrd" for a in activities)


def test_streamed_elements_are_freed_from_the_tree(tmp_path: Path) -> None:
    # A 31 MB AfDB file must not be held in memory whole: once the caller lets an activity go, it is freed.
    body = "".join(ONE.format(f"A-{i}", "") for i in range(3))
    path = write(tmp_path, f"<iati-activities>{body}</iati-activities>")
    refs: list[weakref.ref[ET.Element]] = []
    for element in iati.iter_activity_elements(path):
        gc.collect()
        assert [ref() for ref in refs] == [None] * len(refs)  # every earlier activity is gone already
        assert len(list(element)) == 2  # and this one arrives complete
        refs.append(weakref.ref(element))
    assert len(refs) == 3


def test_a_doctype_is_refused_before_parsing(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><iati-activities>&e;</iati-activities>',
    )
    with pytest.raises(ValueError, match="DOCTYPE"):
        list(iati.iter_activity_elements(path))


def test_a_file_that_is_not_iati_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="iati-activities"):
        list(iati.iter_activity_elements(write(tmp_path, "<html><body/></html>")))


# ------------------------------------------------------------------------------------------------ scope

SCOPE = load_scope()


def scoped(source: str, body: str) -> iati.IatiActivity:
    return iati.normalise_activity(activity(body), source)


IN = '<recipient-country code="KE"/><sector code="23630"/><activity-date type="2" iso-date="2015-01-01"/>'


@pytest.mark.parametrize(
    ("source", "body", "reason"),
    [
        ("afdb", IN, None),
        ("gcf", IN, None),
        ("adb", IN, "no recipient country in scope"),  # ADB covers South and Central Asia only
        ("ebrd", IN.replace("KE", "UZ"), None),
        ("ebrd", IN.replace("KE", "BD"), "no recipient country in scope"),
        (
            "afdb",
            IN.replace('<recipient-country code="KE"/>', '<recipient-region code="298"/>'),
            "no recipient country (region only)",
        ),
        ("afdb", IN.replace("23630", "11110"), "no sector in scope"),  # education
        ("afdb", IN.replace("23630", "14021"), None),  # water
        ("afdb", IN.replace("23630", "21020"), None),  # transport
        (
            "afdb",
            IN.replace('type="2" iso-date="2015-01-01"', 'type="3" iso-date="2015-01-01"'),
            "no start date",
        ),
        ("afdb", IN.replace("2015-01-01", "1999-12-31"), "started before 2000"),
        ("afdb", IN.replace("2015-01-01", "2000-01-01"), None),
        ("nowhere", IN, "source 'nowhere' covers no region"),
    ],
)
def test_scope_exclusion(source: str, body: str, reason: str | None) -> None:
    assert iati.scope_exclusion(scoped(source, body), SCOPE) == reason


def test_one_in_scope_country_among_several_is_enough() -> None:
    body = IN.replace(
        '<recipient-country code="KE"/>',
        '<recipient-country code="FR" percentage="90"/><recipient-country code="KE" percentage="10"/>',
    )
    assert iati.scope_exclusion(scoped("afdb", body), SCOPE) is None


# ------------------------------------------------------------------------------------------------ people


def test_sentences_naming_people_are_dropped_from_text() -> None:
    # EBRD: "The Borrowers are owned by Mr <name> (the Sponsor)" in a project description
    a = norm(
        "<title><narrative>Dr. Alder Quill Solar Park</narrative></title>"
        "<description><narrative>A solar plant. The Borrowers are owned by Mr Alder Quill. It sells power."
        "</narrative></description>"
        '<participating-org role="4"><narrative>Mr. Alder Quill</narrative></participating-org>'
        '<participating-org role="4" ref="XI-1"><narrative>Ms. Bree Tamsin</narrative></participating-org>'
    )
    assert a.title is None
    assert a.descriptions == (("1", "A solar plant. It sells power."),)
    assert a.orgs == (iati.OrgMention("implementing", None, "XI-1", None),)
    assert "Quill" not in repr(a) and "Tamsin" not in repr(a)


# ------------------------------------------------------------------------------------------------ providers


def provided(kind: str, provider: str) -> str:
    return (
        f'<transaction><transaction-type code="{kind}"/><transaction-date iso-date="2018-01-01"/>'
        f"<value>10</value>{provider}</transaction>"
    )


ADB_PROVIDER = (
    '<provider-org ref="XM-DAC-46004" type="40"><narrative>Asian Development Bank</narrative></provider-org>'
)


def test_commitment_providers_are_kept_once_each() -> None:
    a = norm(provided("2", ADB_PROVIDER) * 3 + provided("2", '<provider-org ref="XI-2"/>'))
    assert a.commitment_providers == (
        iati.OrgMention("funding", "Asian Development Bank", "XM-DAC-46004", "40"),
        iati.OrgMention("funding", None, "XI-2", None),
    )


@pytest.mark.parametrize(
    "body",
    [
        provided("3", ADB_PROVIDER),  # the provider of a disbursement is not read as a funder
        provided("2", ""),
        provided("2", '<provider-org type="40"/>'),  # names nobody
        provided("2", '<provider-org ref=" "><narrative> </narrative></provider-org>'),
        provided("2", "<provider-org><narrative>Mr. Alder Quill</narrative></provider-org>"),  # a person
        '<transaction><value>10</value><provider-org ref="XI-3"/></transaction>',  # no type at all
    ],
)
def test_providers_that_are_not_kept(body: str) -> None:
    assert norm(body).commitment_providers == ()


def test_a_person_named_beside_a_provider_reference_is_dropped() -> None:
    a = norm(provided("2", '<provider-org ref="XI-4"><narrative>Ms. Bree Tamsin</narrative></provider-org>'))
    assert a.commitment_providers == (iati.OrgMention("funding", None, "XI-4", None),)


def test_other_identifiers_keep_ref_type_and_owner_reference_but_never_the_owner_name() -> None:
    el = activity(
        '<other-identifier ref=" 46004 " type="B1"/>'
        '<other-identifier ref="FP012" type="A1"><owner-org ref="XM-DAC-47045">'
        "<narrative>Green Climate Fund</narrative></owner-org></other-identifier>"
        '<other-identifier ref="46004" type="B1"/>'  # a repeat is kept once
        '<other-identifier ref=" " type="B1"/>'  # a blank reference is not an identifier
        '<other-identifier ref="X"/>'
    )
    got = iati.normalise_activity(el, "gcf").other_identifiers
    assert got == (
        iati.OtherIdentifier("46004", "B1", None),
        iati.OtherIdentifier("FP012", "A1", "XM-DAC-47045"),
        iati.OtherIdentifier("X", None, None),
    )
    assert "Green Climate Fund" not in repr(got)
