"""IATI activity XML (as cached by :mod:`kglab.fetch.iati`) to typed activity records.

Every format rule here was measured on the cached files of the four IATI publishers (RESEARCH_NOTES F6):

* each activity is one ``<iati-activity>``; ADB publishes one activity per loan or grant, so one ADB project
  (``XM-DAC-46004-35242-013-LN2188`` is project ``35242-013``) has several activities, and
  :attr:`IatiActivity.parent_project` keeps the project number so they can be grouped;
* text is double-escaped by some publishers (EBRD and GCF titles carry ``&amp;amp;``, ADB ``&amp;apos;``),
  so narratives are decoded **once** more, for a short allow-list of entities only (:func:`decode_entities`);
* AfDB titles come in English and French; English is preferred (:func:`narrative`);
* sector percentages are optional: a single sector without one has the whole activity (100); several
  sectors must all carry one, or the activity is refused rather than guessed;
* the IATI default sector and policy-marker vocabulary is ``1`` (OECD DAC); other vocabularies (ADB's
  free-text policy markers, vocabulary ``99``) are skipped, not mapped;
* transaction values are in the transaction's own currency, else the activity's default currency (AfDB
  reports in XDR, EBRD in EUR); ADB has negative values (reversals), which are kept;
* ADB names no funding organisation: it names itself as accountable (role 2) and as the ``provider-org`` of
  every commitment transaction. The distinct providers of commitments are kept
  (:attr:`IatiActivity.commitment_providers`), so the funder can be taken from them where an activity names
  no funding organisation (decision D-009);
* ``other-identifier`` is kept with its type and owner reference (not the owner's name). In the cached files
  it holds only publisher codes (B1, the publisher's previous identifier, at ADB and the AfDB; A1, GCF's
  internal number), never another source's project number (D-018);
* AfDB multinational activities name only a region (``298``, Africa), never a country, so they cannot be
  placed in a study country and fall out of scope (:func:`scope_exclusion`).

Personal data is never read. Elements such as ``contact-info`` (names, emails and telephone numbers of
staff), ``location`` and ``result`` are not touched: the normaliser reads only the elements named below.
Sentences of free text that name people are dropped (:mod:`kglab.normalise.privacy`).

XML safety: documents with a ``<!DOCTYPE`` are refused before parsing, so no entity, internal or external,
is ever expanded (the bundled expat also limits entity amplification).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

from kglab.config import Scope
from kglab.normalise.errors import NormaliseError
from kglab.normalise.privacy import drop_named_people

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

OrgRole = Literal["funding", "accountable", "extending", "implementing"]
TransactionKind = Literal["commitment", "disbursement"]

_ROLES: dict[str, OrgRole] = {"1": "funding", "2": "accountable", "3": "extending", "4": "implementing"}
_TRANSACTIONS: dict[str, TransactionKind] = {"2": "commitment", "3": "disbursement"}
_COMMITMENT = "2"  # IATI TransactionType
_DATE_FIELDS = {"1": "planned_start", "2": "actual_start", "3": "planned_end", "4": "actual_end"}
_DAC_VOCABULARY = "1"  # the IATI default for sector and policy-marker vocabularies
_PERCENT_TOLERANCE = Decimal("0.5")  # rounding in published shares (three thirds published as 33.33)

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_VALUE = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)")
_CURRENCY = re.compile(r"[A-Z]{3}")
_COUNTRY = re.compile(r"[A-Z]{2}")
_DAC5 = re.compile(r"\d{5}")
_ADB_PROJECT = re.compile(r"XM-DAC-46004-(\d{5}-\d{3})-")
_DOCTYPE = re.compile(rb"<!DOCTYPE", re.IGNORECASE)

# One more decoding pass for text that was escaped twice. Only these entities are decoded; anything else
# that looks like an entity (ADB has "R&DD;" in a title) is left as written.
_ENTITY = re.compile(r"&(amp|apos|quot|lt|gt|nbsp|#\d{1,7}|#x[0-9A-Fa-f]{1,6});")
_NAMED = {"amp": "&", "apos": "'", "quot": '"', "lt": "<", "gt": ">", "nbsp": " "}

# ------------------------------------------------------------------------------------------------ values


def decode_entities(text: str) -> str:
    """Decode one level of the allow-listed entities, in a single pass (``&amp;amp;`` becomes ``&amp;``)."""

    def one(m: re.Match[str]) -> str:
        name = m.group(1)
        if name in _NAMED:
            return _NAMED[name]
        point = int(name[2:], 16) if name[1] in "xX" else int(name[1:])
        if not 0 < point <= 0x10FFFF or 0xD800 <= point <= 0xDFFF:
            return m.group(0)  # not a character: keep the text as published
        return chr(point)

    return _ENTITY.sub(one, text)


def clean_text(text: str | None) -> str | None:
    """Decode double escaping, then collapse whitespace runs to one space; blank means absent."""
    if text is None:
        return None
    cleaned = " ".join(decode_entities(text).split())
    return cleaned or None


def parse_iso_date(text: str) -> date:
    """An IATI ``iso-date`` attribute: a plain calendar date, ``YYYY-MM-DD``."""
    if not _ISO_DATE.fullmatch(text):
        msg = f"not an ISO date (YYYY-MM-DD): {text!r}"
        raise ValueError(msg)
    try:
        return date.fromisoformat(text)
    except ValueError as e:
        msg = f"not a valid date: {text!r} ({e})"
        raise ValueError(msg) from e


def parse_value(text: str) -> Decimal:
    """A transaction value: a plain decimal, possibly negative, without separators or exponent."""
    stripped = text.strip()
    if not _VALUE.fullmatch(stripped):
        msg = f"not a decimal value: {text!r}"
        raise ValueError(msg)
    try:
        return Decimal(stripped)
    except InvalidOperation as e:  # pragma: no cover - the pattern admits only valid decimals
        msg = f"not a decimal value: {text!r}"
        raise ValueError(msg) from e


def parse_percent(text: str) -> Decimal:
    """A share between 0 and 100 inclusive."""
    value = parse_value(text)
    if not Decimal(0) <= value <= Decimal(100):
        msg = f"percentage out of range: {text!r}"
        raise ValueError(msg)
    return value


def narrative_with_lang(
    element: ET.Element | None, activity_lang: str | None
) -> tuple[str, str | None] | None:
    """The English narrative of an element and its language: ``xml:lang="en"``, else unmarked text of an
    English activity, else the first narrative with text (so a French-only title is still a title).

    The language is the narrative's own, else the activity's; None when neither says.
    """
    if element is None:
        return None
    texts = [(n.get(XML_LANG), clean_text(n.text)) for n in element.findall("narrative")]
    found = [(lang, text) for lang, text in texts if text]
    for lang, text in found:
        if lang == "en":
            return text, "en"
    if activity_lang in (None, "en"):
        for lang, text in found:
            if lang is None:
                return text, activity_lang
    if not found:
        return None
    lang, text = found[0]
    return text, lang or activity_lang


def narrative(element: ET.Element | None, activity_lang: str | None) -> str | None:
    """The text of :func:`narrative_with_lang`."""
    picked = narrative_with_lang(element, activity_lang)
    return picked[0] if picked else None


# ------------------------------------------------------------------------------------------------ records


@dataclass(frozen=True)
class OrgMention:
    """An organisation named in an activity, as published: resolution to an organisation comes later."""

    role: OrgRole
    name: str | None
    ref: str | None
    type: str | None


@dataclass(frozen=True)
class CountryShare:
    code: str  # ISO 3166-1 alpha-2
    percent: Decimal | None


@dataclass(frozen=True)
class Dac5Share:
    code: str  # OECD DAC 5-digit purpose code
    percent: Decimal


@dataclass(frozen=True)
class PolicyMarker:
    code: str  # OECD DAC policy marker (6 = climate mitigation, 7 = climate adaptation)
    significance: str  # IATI PolicySignificance, 0..4


@dataclass(frozen=True)
class Transaction:
    kind: TransactionKind
    transaction_date: date
    value: Decimal
    currency: str
    value_date: date | None


@dataclass(frozen=True)
class OtherIdentifier:
    """Another identifier the publisher gives the activity (IATI OtherIdentifierType: A1 the reporting
    organisation's internal number, A2 a CRS number, A3 another activity identifier, B1 a previous reporting
    organisation identifier, B9 another organisation identifier). Kept as published; the owner is by reference
    only, never by name."""

    ref: str
    type: str | None
    owner_ref: str | None


@dataclass(frozen=True)
class DocumentLink:
    url: str
    format: str | None
    title: str | None
    categories: tuple[str, ...]
    document_date: date | None


@dataclass(frozen=True)
class IatiActivity:
    source: str  # the scope's source id: adb, afdb, ebrd or gcf
    identifier: str
    reporting_org: str
    parent_project: str | None  # ADB project number; None for other publishers
    title: str | None
    title_lang: str | None  # BCP 47 tag of the title: the narrative's xml:lang, else the activity's
    descriptions: tuple[tuple[str, str], ...]  # (IATI DescriptionType, text), in document order
    status: str | None  # IATI ActivityStatus code
    planned_start: date | None
    actual_start: date | None
    planned_end: date | None
    actual_end: date | None
    default_currency: str | None
    orgs: tuple[OrgMention, ...]
    countries: tuple[CountryShare, ...]
    regions: tuple[str, ...]
    sectors: tuple[Dac5Share, ...]
    policy_markers: tuple[PolicyMarker, ...]
    transactions: tuple[Transaction, ...]
    commitment_providers: tuple[OrgMention, ...]  # provider-org of commitments, as published (role "funding")
    documents: tuple[DocumentLink, ...]
    last_updated: str | None
    other_identifiers: tuple[OtherIdentifier, ...] = ()  # D-016: read for the cross-source census (D-018)

    @property
    def start(self) -> date | None:
        """The actual start date if published, else the planned one."""
        return self.actual_start or self.planned_start


# ------------------------------------------------------------------------------------------------ reading


class _Reader:
    """Reads one activity element, turning every parse failure into a NormaliseError naming the element."""

    def __init__(self, element: ET.Element) -> None:
        self.el = element
        identifier = clean_text(element.findtext("iati-identifier"))
        if identifier is None:
            raise NormaliseError("<unknown>", "iati-identifier", "missing")
        self.id = identifier
        self.lang = element.get(XML_LANG)

    def fail(self, field: str, problem: object) -> NormaliseError:
        return NormaliseError(self.id, field, str(problem))

    def date_attr(self, element: ET.Element, attr: str, field: str) -> date | None:
        value = element.get(attr)
        if value is None or not value.strip():
            return None
        try:
            return parse_iso_date(value.strip())
        except ValueError as e:
            raise self.fail(field, e) from e

    def currency(self, value: str | None, field: str) -> str | None:
        if value is None or not value.strip():
            return None
        if not _CURRENCY.fullmatch(value.strip()):
            raise self.fail(field, f"not a three-letter currency code: {value!r}")
        return value.strip()

    def reporting_org(self) -> str:
        org = self.el.find("reporting-org")
        ref = clean_text(org.get("ref")) if org is not None else None
        if ref is None:
            raise self.fail("reporting-org", "missing or without ref")
        return ref

    def descriptions(self) -> tuple[tuple[str, str], ...]:
        seen: list[tuple[str, str]] = []
        for d in self.el.findall("description"):
            text = drop_named_people(narrative(d, self.lang))[0]
            kind = d.get("type") or "1"
            if text is not None and (kind, text) not in seen:
                seen.append((kind, text))
        return tuple(seen)

    def status(self) -> str | None:
        s = self.el.find("activity-status")
        if s is None:
            return None
        code = s.get("code")
        if code not in {"1", "2", "3", "4", "5", "6"}:
            raise self.fail("activity-status", f"not an ActivityStatus code: {code!r}")
        return code

    def dates(self) -> dict[str, date | None]:
        found: dict[str, date | None] = dict.fromkeys(_DATE_FIELDS.values())
        for d in self.el.findall("activity-date"):
            kind = d.get("type")
            if kind not in _DATE_FIELDS:
                raise self.fail("activity-date", f"not an ActivityDateType code: {kind!r}")
            value = self.date_attr(d, "iso-date", "activity-date")
            name = _DATE_FIELDS[kind]
            if value is None:
                continue
            if found[name] is not None and found[name] != value:
                raise self.fail(
                    "activity-date", f"two different dates of type {kind}: {found[name]}, {value}"
                )
            found[name] = value
        return found

    def org(self, el: ET.Element, role: OrgRole, where: str) -> OrgMention | None:
        """An organisation element as a mention; None if it names only a person (personal data, not kept)."""
        name, dropped = drop_named_people(narrative(el, self.lang))
        ref = clean_text(el.get("ref"))
        if name is None and ref is None and dropped:
            return None
        if name is None and ref is None:
            raise self.fail(where, f"a {role} organisation with neither name nor ref")
        return OrgMention(role=role, name=name, ref=ref, type=clean_text(el.get("type")))

    def orgs(self) -> tuple[OrgMention, ...]:
        out: list[OrgMention] = []
        for p in self.el.findall("participating-org"):
            role = _ROLES.get(p.get("role") or "")
            if role is None:
                raise self.fail("participating-org", f"not an OrganisationRole code: {p.get('role')!r}")
            mention = self.org(p, role, "participating-org")
            if mention is not None and mention not in out:
                out.append(mention)
        return tuple(out)

    def commitment_providers(self) -> tuple[OrgMention, ...]:
        """The distinct provider organisations of commitment transactions; unnamed providers are skipped."""
        out: list[OrgMention] = []
        for t in self.el.findall("transaction"):
            kind_el = t.find("transaction-type")
            provider = t.find("provider-org")
            if kind_el is None or kind_el.get("code") != _COMMITMENT or provider is None:
                continue
            if clean_text(provider.get("ref")) is None and narrative(provider, self.lang) is None:
                continue  # an empty provider element names nobody
            mention = self.org(provider, "funding", "transaction/provider-org")
            if mention is not None and mention not in out:
                out.append(mention)
        return tuple(out)

    def countries(self) -> tuple[CountryShare, ...]:
        out: dict[str, CountryShare] = {}
        for c in self.el.findall("recipient-country"):
            code = (c.get("code") or "").strip().upper()
            if not _COUNTRY.fullmatch(code):
                raise self.fail("recipient-country", f"not an ISO 3166-1 alpha-2 code: {c.get('code')!r}")
            pct = c.get("percentage")
            try:
                share = CountryShare(code, parse_percent(pct) if pct and pct.strip() else None)
            except ValueError as e:
                raise self.fail("recipient-country", e) from e
            if code in out and out[code] != share:
                raise self.fail("recipient-country", f"{code} listed twice with different percentages")
            out[code] = share
        return tuple(out.values())

    def other_identifiers(self) -> tuple[OtherIdentifier, ...]:
        out: list[OtherIdentifier] = []
        for o in self.el.findall("other-identifier"):
            ref = (o.get("ref") or "").strip()
            if not ref:
                continue
            owner = o.find("owner-org")
            owner_ref = ((owner.get("ref") or "").strip() or None) if owner is not None else None
            item = OtherIdentifier(ref, (o.get("type") or "").strip() or None, owner_ref)
            if item not in out:
                out.append(item)
        return tuple(out)

    def regions(self) -> tuple[str, ...]:
        codes = (
            (r.get("code") or "").strip()
            for r in self.el.findall("recipient-region")
            if (r.get("vocabulary") or _DAC_VOCABULARY) == _DAC_VOCABULARY
        )
        return tuple(dict.fromkeys(c for c in codes if c))

    def sectors(self) -> tuple[Dac5Share, ...]:
        rows: dict[str, list[Decimal | None]] = {}
        for s in self.el.findall("sector"):
            if (s.get("vocabulary") or _DAC_VOCABULARY) != _DAC_VOCABULARY:
                continue
            code = (s.get("code") or "").strip()
            if not _DAC5.fullmatch(code):
                raise self.fail("sector", f"not a DAC 5-digit purpose code: {s.get('code')!r}")
            pct_text = s.get("percentage")
            try:
                rows.setdefault(code, []).append(
                    parse_percent(pct_text) if pct_text and pct_text.strip() else None
                )
            except ValueError as e:
                raise self.fail("sector", e) from e
        shares: dict[str, Decimal | None] = {}
        for code, pcts in rows.items():
            # A publisher's own finer sectors can map to one DAC5 code (ADB lists 43060 at 33% and 34%):
            # the shares of a repeated code are added. A repeat without percentages is the same row twice.
            if all(p is None for p in pcts):
                shares[code] = None
            elif any(p is None for p in pcts):
                raise self.fail("sector", f"{code} listed twice, once without a percentage")
            else:
                shares[code] = sum((p for p in pcts if p is not None), Decimal(0))
        if not shares:
            return ()
        if len(shares) == 1:
            ((code, pct),) = shares.items()
            return (Dac5Share(code, Decimal(100) if pct is None else pct),)
        missing = sorted(c for c, p in shares.items() if p is None)
        if missing:
            raise self.fail("sector", f"several sectors, but no percentage for {', '.join(missing)}")
        total = sum((p for p in shares.values() if p is not None), Decimal(0))
        if total > Decimal(100) + _PERCENT_TOLERANCE:
            raise self.fail("sector", f"sector percentages add up to {total}, over 100")
        return tuple(Dac5Share(c, p) for c, p in shares.items() if p is not None)

    def policy_markers(self) -> tuple[PolicyMarker, ...]:
        out: dict[str, PolicyMarker] = {}
        for m in self.el.findall("policy-marker"):
            if (m.get("vocabulary") or _DAC_VOCABULARY) != _DAC_VOCABULARY:
                continue
            code = (m.get("code") or "").strip()
            significance = (m.get("significance") or "").strip()
            if not code.isdigit() or not 1 <= int(code) <= 12:
                raise self.fail("policy-marker", f"not an OECD DAC policy marker code: {m.get('code')!r}")
            if significance not in {"0", "1", "2", "3", "4"}:
                raise self.fail("policy-marker", f"not a PolicySignificance code: {m.get('significance')!r}")
            marker = PolicyMarker(code, significance)
            if code in out and out[code] != marker:
                raise self.fail("policy-marker", f"marker {code} given two significances")
            out[code] = marker
        return tuple(out.values())

    def transactions(self, default_currency: str | None) -> tuple[Transaction, ...]:
        out: list[Transaction] = []
        for t in self.el.findall("transaction"):
            kind_el = t.find("transaction-type")
            kind = _TRANSACTIONS.get(kind_el.get("code") or "") if kind_el is not None else None
            if kind is None:
                continue  # only commitments and disbursements are modelled
            date_el = t.find("transaction-date")
            when = self.date_attr(date_el, "iso-date", "transaction-date") if date_el is not None else None
            if when is None:
                raise self.fail("transaction-date", f"a {kind} without a date")
            value_el = t.find("value")
            if value_el is None or value_el.text is None:
                raise self.fail("transaction/value", f"a {kind} without a value")
            try:
                value = parse_value(value_el.text)
            except ValueError as e:
                raise self.fail("transaction/value", e) from e
            currency = self.currency(value_el.get("currency"), "transaction/value") or default_currency
            if currency is None:
                raise self.fail("transaction/value", "no currency on the value and no default currency")
            value_date = self.date_attr(value_el, "value-date", "transaction/value")
            out.append(Transaction(kind, when, value, currency, value_date))
        return tuple(out)

    def documents(self) -> tuple[DocumentLink, ...]:
        out: list[DocumentLink] = []
        for d in self.el.findall("document-link"):
            url = clean_text(d.get("url"))
            if url is None:
                raise self.fail("document-link", "a document link without a url")
            if not url.startswith(("https://", "http://")):
                raise self.fail("document-link", f"not an http(s) url: {url!r}")
            date_el = d.find("document-date")
            link = DocumentLink(
                url=url,
                format=clean_text(d.get("format")),
                title=narrative(d.find("title"), self.lang),
                categories=tuple(
                    dict.fromkeys(c.get("code", "").strip() for c in d.findall("category") if c.get("code"))
                ),
                document_date=self.date_attr(date_el, "iso-date", "document-link")
                if date_el is not None
                else None,
            )
            if link not in out:
                out.append(link)
        return tuple(out)


def normalise_activity(element: ET.Element, source: str) -> IatiActivity:
    """One ``<iati-activity>`` element as an :class:`IatiActivity`; :class:`NormaliseError` if malformed."""
    r = _Reader(element)
    default_currency = r.currency(element.get("default-currency"), "default-currency")
    dates = r.dates()
    project = _ADB_PROJECT.match(r.id)
    picked = narrative_with_lang(element.find("title"), r.lang)
    title, title_lang = (drop_named_people(picked[0])[0], picked[1]) if picked else (None, None)
    return IatiActivity(
        source=source,
        identifier=r.id,
        reporting_org=r.reporting_org(),
        parent_project=project.group(1) if project else None,
        title=title,
        title_lang=title_lang if title is not None else None,
        descriptions=r.descriptions(),
        status=r.status(),
        planned_start=dates["planned_start"],
        actual_start=dates["actual_start"],
        planned_end=dates["planned_end"],
        actual_end=dates["actual_end"],
        default_currency=default_currency,
        orgs=r.orgs(),
        countries=r.countries(),
        regions=r.regions(),
        sectors=r.sectors(),
        policy_markers=r.policy_markers(),
        transactions=r.transactions(default_currency),
        commitment_providers=r.commitment_providers(),
        documents=r.documents(),
        last_updated=clean_text(element.get("last-updated-datetime")),
        other_identifiers=r.other_identifiers(),
    )


# ------------------------------------------------------------------------------------------------ files


def iter_activity_elements(path: Path) -> Iterator[ET.Element]:
    """Stream the ``<iati-activity>`` elements of a file, freeing each one after it is used.

    Raises ValueError for a document with a DOCTYPE (no entity is ever expanded) or a root that is not
    ``<iati-activities>``.
    """
    with path.open("rb") as fh:
        head = fh.read(4096)
    if _DOCTYPE.search(head):
        msg = f"{path.name}: a DOCTYPE declaration is not accepted in IATI data"
        raise ValueError(msg)
    root: ET.Element | None = None
    for event, element in ET.iterparse(path, events=("start", "end")):
        if root is None:
            root = element
            if root.tag != "iati-activities":
                msg = f"{path.name}: root element is {root.tag!r}, not 'iati-activities'"
                raise ValueError(msg)
            continue
        if event == "end" and element.tag == "iati-activity":
            yield element
            root.remove(element)


def read_file(path: Path, source: str) -> tuple[list[IatiActivity], list[NormaliseError]]:
    """Every activity of one file, with the errors of those that could not be normalised."""
    activities: list[IatiActivity] = []
    errors: list[NormaliseError] = []
    for element in iter_activity_elements(path):
        try:
            activities.append(normalise_activity(element, source))
        except NormaliseError as e:
            errors.append(e)
    return activities, errors


# ------------------------------------------------------------------------------------------------ scope


def scope_exclusion(activity: IatiActivity, scope: Scope) -> str | None:
    """Why an activity is outside the study scope, or None if it is inside.

    In scope means: a recipient country of one of the regions this source covers, a DAC5 sector in one of
    the sector groups, and a start (actual, else planned) in or after the scope's first year.
    """
    countries = {c for r in scope.regions if activity.source in r.sources for c in r.countries}
    if not countries:
        return f"source {activity.source!r} covers no region"
    if not {c.code for c in activity.countries} & countries:
        return "no recipient country in scope" if activity.countries else "no recipient country (region only)"
    if not scope.sector_groups_for_dac5({s.code for s in activity.sectors}):
        return "no sector in scope"
    start = activity.start
    if start is None:
        return "no start date"
    if start.year < scope.approved_from_year:
        return f"started before {scope.approved_from_year}"
    return None
