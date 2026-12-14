"""World Bank Projects API records (as cached by :mod:`kglab.fetch.worldbank`) to typed project records.

Every format rule here was measured on the cached pages for the 13 study countries (RESEARCH_NOTES F3, F5):

* amounts are strings with thousands separators (``"280,000,000"``, ``"53,000,000.00"``, and ``".00"``);
  project-level amounts are in US dollars, but financing-plan lines are in the currency named beside them,
  despite the field name ``fincr_usd_amt`` (874 projects have a line in another currency, mostly XDR);
* ``boardapprovaldate`` is ISO 8601 at UTC midnight; ``closingdate`` is US ``M/D/YYYY 12:00:00 AM``;
* ``themedata`` is one string of comma-separated, ``$``-delimited records that can repeat over a thousand
  times, and theme names can contain commas, so records are split only before a six-digit theme code. Each
  record names the theme's level-1 and level-2 ancestors; ``NA`` marks a level the theme does not have;
* sector shares come from two places that disagree in form: ``sectordata`` (coded, but sometimes all zero,
  incomplete, or with a zero row beside the real row) and ``sector1`` .. ``sector5`` (named, top five only,
  sometimes with older labels). :func:`sector_shares` sets the precedence (decision D-008).

Personal-data fields are never read: the normaliser reads only the fields named below. Sentences of free text
that name people are dropped (:mod:`kglab.normalise.privacy`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from kglab.config import Scope
from kglab.normalise.errors import NormaliseError
from kglab.normalise.privacy import drop_named_people

Record = Mapping[str, Any]

# ------------------------------------------------------------------------------------------------ values

_AMOUNT = re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+")  # ".00" occurs: zero, no leading digit
_ISO_MIDNIGHT = re.compile(r"(\d{4}-\d{2}-\d{2})T00:00:00Z")
_US_MIDNIGHT = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4}) 12:00:00 AM")


def parse_amount(text: str) -> Decimal:
    """A non-negative amount written with optional thousands separators and decimals."""
    if not _AMOUNT.fullmatch(text):
        msg = f"not an amount: {text!r}"
        raise ValueError(msg)
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation as e:  # pragma: no cover - the pattern admits only valid decimals
        msg = f"not an amount: {text!r}"
        raise ValueError(msg) from e


def parse_date(text: str) -> date:
    """A date in either of the API's two forms, both at midnight (a non-midnight time is refused)."""
    try:
        if m := _ISO_MIDNIGHT.fullmatch(text):
            return date.fromisoformat(m.group(1))
        if m := _US_MIDNIGHT.fullmatch(text):
            month, day, year = (int(g) for g in m.groups())
            return date(year, month, day)
    except ValueError as e:
        msg = f"not a valid date: {text!r} ({e})"
        raise ValueError(msg) from e
    msg = f"not a date in a known API form: {text!r}"
    raise ValueError(msg)


def _clean_text(value: object) -> str | None:
    """Collapse whitespace runs to one space; blank means absent."""
    if value is None:
        return None
    if not isinstance(value, str):
        msg = f"expected text, got {type(value).__name__}"
        raise TypeError(msg)
    cleaned = " ".join(value.split())
    return cleaned or None


# ------------------------------------------------------------------------------------------------ themes


@dataclass(frozen=True)
class ThemeShare:
    """A theme and its share. ``level1_*`` and ``level2_*`` name its ancestors; None for a level it lacks."""

    code: str
    name: str | None
    percent: Decimal
    level1_code: str | None
    level1_name: str | None
    level2_code: str | None
    level2_name: str | None


_THEME_SPLIT = re.compile(r",(?=\d{6}\$)")
_THEME_CODE = re.compile(r"\d{6}")


def _theme_code(text: str) -> str:
    if not _THEME_CODE.fullmatch(text):
        msg = f"theme code is not six digits: {text!r}"
        raise ValueError(msg)
    return str(int(text))


def _ancestor(code: str, name: str) -> tuple[str | None, str | None]:
    """An ancestor level: ("NA", "NA") means the theme has no such level; code and name are NA together."""
    if (code == "NA") != (name == "NA"):
        msg = f"theme ancestor code and name disagree on NA: {code!r}, {name!r}"
        raise ValueError(msg)
    if code == "NA":
        return None, None
    return _theme_code(code), name or None


def parse_themes(text: str | None) -> tuple[ThemeShare, ...]:
    """The distinct theme records of a ``themedata`` string, ordered by code."""
    if not text:
        return ()
    by_code: dict[str, ThemeShare] = {}
    for record in dict.fromkeys(_THEME_SPLIT.split(text)):
        fields = record.split("$")
        if len(fields) != 7:
            msg = f"theme record has {len(fields)} fields, not 7: {record[:80]!r}"
            raise ValueError(msg)
        code, name, percent, l1_code, l1_name, l2_code, l2_name = fields
        if not percent.isdigit():
            msg = f"theme percent is not a whole number: {percent!r}"
            raise ValueError(msg)
        level1, level2 = _ancestor(l1_code, l1_name), _ancestor(l2_code, l2_name)
        if level1 == (None, None) and level2 != (None, None):
            msg = f"theme {code} has a level-2 ancestor but no level-1 ancestor"
            raise ValueError(msg)
        share = ThemeShare(
            code=_theme_code(code),
            name=name or None,
            percent=Decimal(percent),
            level1_code=level1[0],
            level1_name=level1[1],
            level2_code=level2[0],
            level2_name=level2[1],
        )
        previous = by_code.setdefault(share.code, share)
        if previous != share:
            msg = f"theme {share.code} is reported twice with different values"
            raise ValueError(msg)
    return tuple(by_code[c] for c in sorted(by_code, key=int))


# ------------------------------------------------------------------------------------------------ sectors


@dataclass(frozen=True)
class SectorShare:
    code: str | None
    name: str | None
    percent: Decimal

    def sort_key(self) -> tuple[str, str]:
        return (self.code or "￿", self.name or "")


SectorBasis = Literal["sectordata", "sector-fields", "partial", "none"]


@dataclass(frozen=True)
class SectorAssignment:
    """A project's sector shares, and which part of the record they came from."""

    shares: tuple[SectorShare, ...]
    basis: SectorBasis


class SectorFieldError(ValueError):
    """A malformed sector value, naming the field it came from."""

    def __init__(self, field: str, problem: str) -> None:
        super().__init__(problem)
        self.field = field


_SECTOR_SPLIT = re.compile(r",(?=[A-Z][A-Z0-9]\$)")
_SECTOR_CODE = re.compile(r"[A-Z][A-Z0-9]")
_UNLABELLED = {"", "null"}
_COMPLETE = Decimal(100)


def _sectordata(text: str | None) -> dict[str, SectorShare]:
    """Coded shares from ``sectordata``; a code's zero row beside its real row is dropped."""
    if not text:
        return {}
    by_code: dict[str, SectorShare] = {}
    for record in dict.fromkeys(_SECTOR_SPLIT.split(text.strip('"'))):
        fields = record.split("$")
        if len(fields) != 3 or not _SECTOR_CODE.fullmatch(fields[0]) or not fields[2].isdigit():
            raise SectorFieldError("sectordata", f"malformed sector record: {record[:80]!r}")
        code, name, percent = fields
        share = SectorShare(code, None if name in _UNLABELLED else name, Decimal(percent))
        previous = by_code.get(code)
        if previous is None or previous.percent == 0:
            by_code[code] = share
        elif share.percent not in (0, previous.percent):
            problem = f"sector {code} is reported with two shares: {previous.percent} and {share.percent}"
            raise SectorFieldError("sectordata", problem)
    return by_code


def _sector_fields(record: Record) -> list[tuple[str, Decimal, str | None]]:
    """(name, percent, code if given) from ``sector1`` .. ``sector5``; empty entries are skipped."""
    out: list[tuple[str, Decimal, str | None]] = []
    for i in range(1, 6):
        value = record.get(f"sector{i}")
        if value is None:
            continue
        if isinstance(value, str):  # sector5 is "Name!$!Percent!$!Code"
            parts = value.split("!$!")
            if len(parts) != 3 or not parts[1].isdigit() or not _SECTOR_CODE.fullmatch(parts[2]):
                raise SectorFieldError(f"sector{i}", f"malformed sector{i}: {value[:80]!r}")
            name, percent, code = parts[0], Decimal(parts[1]), parts[2]
        elif isinstance(value, Mapping):
            name, percent, code = str(value.get("Name") or ""), Decimal(int(value.get("Percent") or 0)), None
        else:
            raise SectorFieldError(f"sector{i}", f"malformed sector{i}: {type(value).__name__}")
        if name:
            out.append((name, percent, code))
    return out


def build_crosswalk(records: Iterable[Record]) -> dict[str, str]:
    """Sector name -> code, from every coded occurrence in ``records``; names with two codes are left out."""
    seen: dict[str, set[str]] = {}
    for record in records:
        try:
            coded, named = _sectordata(record.get("sectordata")), _sector_fields(record)
        except SectorFieldError:
            continue  # normalise_project reports this record's error; it contributes nothing here
        for share in coded.values():
            if share.name is not None and share.code is not None:
                seen.setdefault(share.name, set()).add(share.code)
        for name, _percent, code in named:
            if code is not None:
                seen.setdefault(name, set()).add(code)
    return {name: next(iter(codes)) for name, codes in sorted(seen.items()) if len(codes) == 1}


def _ordered(shares: Iterable[SectorShare]) -> tuple[SectorShare, ...]:
    return tuple(sorted(shares, key=SectorShare.sort_key))


def sector_shares(record: Record, crosswalk: Mapping[str, str]) -> SectorAssignment:
    """A project's sector shares, by precedence (D-008).

    1. ``sectordata``, if its shares sum to 100: it is coded and complete.
    2. Otherwise ``sector1`` .. ``sector5``, if they sum to 100. A name gets its code from ``sector5``, else
       from this record's own ``sectordata``, else from the crosswalk; a name none of these resolves keeps no
       code.
    3. Otherwise whichever part has shares, marked ``partial``.
    """
    coded = _sectordata(record.get("sectordata"))
    fields = _sector_fields(record)  # parsed even when unused, so a malformed field is never silently passed
    if coded and sum(s.percent for s in coded.values()) == _COMPLETE:
        return SectorAssignment(_ordered(coded.values()), "sectordata")
    own = {s.name: s.code for s in coded.values() if s.name is not None}
    named = [
        SectorShare(code or own.get(name) or crosswalk.get(name), name, percent)
        for name, percent, code in fields
    ]
    if named and sum(s.percent for s in named) == _COMPLETE:
        return SectorAssignment(_ordered(named), "sector-fields")
    if named:
        return SectorAssignment(_ordered(named), "partial")
    nonzero = [s for s in coded.values() if s.percent > 0]
    if nonzero:
        return SectorAssignment(_ordered(nonzero), "partial")
    return SectorAssignment((), "none")


# ------------------------------------------------------------------------------------------------ records


@dataclass(frozen=True)
class Financier:
    """One line of the financing plan: a source of funds and its amount, in the currency reported with it."""

    name: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class WbProject:
    id: str
    title: str | None
    status: str | None
    countries: tuple[str, ...]
    approval_date: date | None
    closing_date: date | None
    approval_fy: int | None
    commitment_usd: Decimal | None
    total_amount_usd: Decimal | None
    ibrd_usd: Decimal | None
    ida_usd: Decimal | None
    grant_usd: Decimal | None
    project_cost_usd: Decimal | None
    instrument_code: str | None
    instrument_name: str | None
    borrower: str | None
    implementing_agency: str | None
    ea_category: str | None
    esf_risk: str | None
    sectors: SectorAssignment
    themes: tuple[ThemeShare, ...]
    financiers: tuple[Financier, ...]
    abstract: str | None
    pdo: str | None
    url: str | None
    parent_ids: tuple[str, ...]
    is_supplement: bool | None
    last_updated: date | None


_FLAGS = {"Y": True, "N": False}
# Three capital letters, kept as reported: the data also holds codes outside ISO 4217 (XXF).
_CURRENCY = re.compile(r"[A-Z]{3}")


class _Reader:
    """Reads one record's fields, turning every parse failure into a NormaliseError naming the field."""

    def __init__(self, record: Record) -> None:
        self.record = record
        identifier = record.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise NormaliseError("<unknown>", "id", "missing or not a string")
        self.id = identifier

    def _fail(self, field: str, problem: object) -> NormaliseError:
        return NormaliseError(self.id, field, str(problem))

    def text(self, field: str) -> str | None:
        try:
            return _clean_text(self.record.get(field))
        except TypeError as e:
            raise self._fail(field, e) from e

    def amount(self, field: str) -> Decimal | None:
        value = self.text(field)
        try:
            return None if value is None else parse_amount(value)
        except ValueError as e:
            raise self._fail(field, e) from e

    def date(self, field: str) -> date | None:
        value = self.text(field)
        try:
            return None if value is None else parse_date(value)
        except ValueError as e:
            raise self._fail(field, e) from e

    def year(self, field: str) -> int | None:
        value = self.text(field)
        if value is None:
            return None
        if not (value.isdigit() and len(value) == 4):
            raise self._fail(field, f"not a four-digit year: {value!r}")
        return int(value)

    def flag(self, field: str) -> bool | None:
        value = self.text(field)
        if value is None:
            return None
        if value not in _FLAGS:
            raise self._fail(field, f"not Y or N: {value!r}")
        return _FLAGS[value]

    def strings(self, field: str) -> tuple[str, ...]:
        value = self.record.get(field)
        if value is None:
            return ()
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise self._fail(field, f"expected a list of strings, got {value!r}")
        return tuple(value)

    def abstract(self) -> str | None:
        value = self.record.get("project_abstract")
        if value is None:
            return None
        if not isinstance(value, Mapping):
            raise self._fail("project_abstract", f"expected an object, got {type(value).__name__}")
        try:
            return _clean_text(value.get("cdata!"))
        except TypeError as e:
            raise self._fail("project_abstract", e) from e

    def financiers(self) -> tuple[Financier, ...]:
        names = self.strings("fincrname")
        amounts = self.strings("fincr_usd_amt")
        currencies = self.strings("fincr_curr_id")
        if not len(names) == len(amounts) == len(currencies):
            raise self._fail(
                "fincr_usd_amt",
                f"financier lists differ in length: {len(names)} names, {len(amounts)} amounts, "
                f"{len(currencies)} currencies",
            )
        bad = [c for c in currencies if not _CURRENCY.fullmatch(c)]
        if bad:
            raise self._fail("fincr_curr_id", f"not a three-letter currency code: {bad[0]!r}")
        try:
            return tuple(
                Financier(name=" ".join(n.split()), amount=parse_amount(a), currency=c)
                for n, a, c in zip(names, amounts, currencies, strict=True)
            )
        except ValueError as e:
            raise self._fail("fincr_usd_amt", f"financier amount: {e}") from e

    def themes(self) -> tuple[ThemeShare, ...]:
        try:
            return parse_themes(self.text("themedata"))
        except ValueError as e:
            raise self._fail("themedata", e) from e

    def sectors(self, crosswalk: Mapping[str, str]) -> SectorAssignment:
        try:
            return sector_shares(self.record, crosswalk)
        except SectorFieldError as e:
            raise self._fail(e.field, e) from e


def _without_people(text: str | None) -> str | None:
    return drop_named_people(text)[0]


def normalise_project(record: Record, crosswalk: Mapping[str, str]) -> WbProject:
    """One cached API record as a :class:`WbProject`; :class:`NormaliseError` on any malformed field."""
    r = _Reader(record)
    return WbProject(
        id=r.id,
        title=r.text("project_name"),
        status=r.text("status"),
        countries=r.strings("countrycode"),
        approval_date=r.date("boardapprovaldate"),
        closing_date=r.date("closingdate"),
        approval_fy=r.year("approvalfy"),
        commitment_usd=r.amount("totalcommamt"),
        total_amount_usd=r.amount("totalamt"),
        ibrd_usd=r.amount("ibrdcommamt"),
        ida_usd=r.amount("idacommamt"),
        grant_usd=r.amount("grantamt"),
        project_cost_usd=r.amount("lendprojectcost"),
        instrument_code=r.text("lendinginstrcode"),
        instrument_name=r.text("lendinginstr"),
        borrower=_without_people(r.text("borrower")),
        implementing_agency=_without_people(r.text("impagency")),
        ea_category=r.text("envassesmentcategorycode"),
        esf_risk=r.text("esrc_ovrl_risk_rate"),
        sectors=r.sectors(crosswalk),
        themes=r.themes(),
        financiers=r.financiers(),
        abstract=_without_people(r.abstract()),
        pdo=_without_people(r.text("pdo")),
        url=r.text("url"),
        parent_ids=r.strings("parentprojid"),
        is_supplement=r.flag("supplementprojectflg"),
        last_updated=r.date("proj_last_upd_date"),
    )


def scope_exclusion(project: WbProject, scope: Scope) -> str | None:
    """Why a project is outside the study scope, or None if it is inside (DATA_SOURCES.md section 4).

    In scope means: not in an excluded status, approved in or after the scope's first year, a study country,
    and a coded sector in one of the sector groups.
    """
    if project.status in scope.worldbank_excluded_statuses:
        return f"status {project.status}"
    if project.approval_date is None:
        return "no approval date"
    if project.approval_date.year < scope.approved_from_year:
        return f"approved before {scope.approved_from_year}"
    if not set(project.countries) & set(scope.countries):
        return "no study country"
    codes = {s.code for s in project.sectors.shares if s.code is not None}
    if not scope.sector_groups_for_worldbank(codes):
        return "no sector in scope"
    return None
