"""The records as the Python twins read them: the tables and the document index, with no SPARQL and no link.

This is the second implementation's own reading of the normalised tables (D-022 F1): it does not call the
builder, so a gold query and its twin agree only if both read the data the same way. It restates the few
mappings the builder applies to source values (a World Bank status to the IATI activity status, a safeguard
category, a milestone kind); a test holds each equal to the builder's. Every id is the local id the answer
normalisation gives (``wb-P181434``, ``country-UZB``, ``status-2``, ``dac5-74020``).

A record's organisations are not here: a twin reads them through :class:`~kglab.feasibility.links.Links`, so
every link it reads is logged.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from kglab import build, documents
from kglab.config import load_scope
from kglab.documents import DocumentRecord
from kglab.normalise.iati import IatiActivity
from kglab.normalise.worldbank import WbProject
from kglab.tables import Tables

WB_STATUS = {"Active": "2", "Closed": "4", "Pipeline": "1", "Dropped": "5"}
EA = {"A": "ea-A", "B": "ea-B", "C": "ea-C", "F": "ea-FI"}
ESF = {"High": "esf-high", "Substantial": "esf-substantial", "Moderate": "esf-moderate", "Low": "esf-low"}
IATI_DATES = {
    "planned_start": "start-planned",
    "actual_start": "start-actual",
    "planned_end": "end-planned",
    "actual_end": "end-actual",
}
DATE_PREDICATES = {
    "approval": "approvalDate",
    "closing": "closingDate",
    "start-planned": "plannedStartDate",
    "start-actual": "actualStartDate",
    "end-planned": "plannedEndDate",
    "end-actual": "actualEndDate",
}
WORLD_BANK = "world-bank"
SECTOR_SCHEMES = ("wb-sector-", "dac5-")  # kgl:hasSector: the World Bank's sectors and DAC purpose codes
ROLE_SHORTCUTS = {  # the role a shortcut property reads (one rule builds them from kgl:shortcutProperty)
    "financedBy": "lender",
    "implementedBy": "implementing",
    "hasBorrower": "borrower",
    "coFinancedBy": "cofinancier",
    "accountableOrganisation": "accountable",
}
_HUNDRED = Decimal(100)


@dataclass(frozen=True)
class Financing:
    amount: Decimal
    currency: str  # currency-USD
    flow: str  # flow-commitment, flow-disbursement
    instrument: str | None = None  # wb-instrument-IPF


@dataclass(frozen=True)
class Classification:
    concept: str  # wb-sector-LU, wb-theme-811, dac5-21023, iati-policy-marker-6
    share: Decimal | None = None
    significance: str | None = None  # significance-2


@dataclass(frozen=True)
class Document:
    id: str  # wds-40143076, wb-P181434-pdo
    type: str  # doctype-PAD
    title: str | None
    issued: date | None
    local: bool = False  # a World Bank project document (local-use tier), not an open text field


@dataclass(frozen=True)
class Record:
    id: str  # the local id
    identifier: str
    title: str | None
    publisher: str  # the reporting organisation's id
    status: str | None  # status-2
    countries: tuple[str, ...]  # country-UZB, in record order
    regions: tuple[str, ...]  # iati-region-298
    dates: Mapping[str, date]  # by milestone kind: approval, closing, start-planned, ...
    financings: tuple[Financing, ...]
    classifications: tuple[Classification, ...]
    safeguards: tuple[str, ...]  # ea-B, esf-moderate
    source_project: str | None  # adb-60122-001
    documents: tuple[Document, ...]

    @property
    def located(self) -> frozenset[str]:
        """Every place the record is located in (``kgl:locatedIn``): its countries and its regions."""
        return frozenset(self.countries) | frozenset(self.regions)


@dataclass(frozen=True)
class Facts:
    records: Mapping[str, Record]
    concepts: Mapping[str, str]  # a defined concept's scheme-qualified id to its label
    broader: Mapping[str, str]  # a concept to its parent (a theme's, a DAC5 code's)
    adb_projects: Mapping[str, tuple[str, ...]]  # an ADB project to its activities' record ids
    regions: Mapping[str, str] = field(default_factory=dict)  # a study country to its study region

    def sectors(self, record: Record) -> frozenset[str]:
        """The concepts a record is classified under in a sector scheme (``kgl:hasSector``)."""
        return frozenset(c.concept for c in record.classifications if c.concept.startswith(SECTOR_SCHEMES))

    def located(self, record_id: str, country: str) -> bool:
        return country in self.records[record_id].countries

    def record(self, local_id: str) -> Record:
        return self.records[local_id]

    def document(self, doc_id: str) -> list[tuple[Record, Document]]:
        """Every record that holds a document, with the document as that record's index lists it (a World
        Bank document can belong to several projects)."""
        return [(r, d) for r in self.records.values() for d in r.documents if d.id == doc_id]


def _alpha3(tables: Tables) -> dict[str, str]:
    return {code: c.parent for code, c in tables.codes_of("worldbank-countries").items() if c.parent}


def _wb_defined(tables: Tables) -> tuple[set[str], set[str]]:
    """The World Bank sector codes that carry a name somewhere, and the instrument codes with a name."""
    sectors = {s.code for r in tables.worldbank for s in r.project.sectors.shares if s.code and s.name}
    instruments = {
        r.project.instrument_code
        for r in tables.worldbank
        if r.project.instrument_code and r.project.instrument_name
    }
    return sectors, instruments


def _worldbank(
    p: WbProject,
    alpha3: Mapping[str, str],
    sectors: set[str],
    instruments: set[str],
    docs: tuple[Document, ...],
) -> Record:
    financings: tuple[Financing, ...] = ()
    if p.commitment_usd is not None:
        instrument = p.instrument_code if p.instrument_code in instruments else None
        financings = (
            Financing(
                p.commitment_usd,
                "currency-USD",
                "flow-commitment",
                f"wb-instrument-{instrument}" if instrument else None,
            ),
        )
    classes = [
        Classification(f"wb-sector-{s.code}", share=s.percent)
        for s in p.sectors.shares
        if s.code is not None and s.code in sectors
    ]
    # a share over 100 is a source error the builder reports and does not store (P177140)
    classes += [
        Classification(f"wb-theme-{t.code}", share=t.percent if t.percent <= _HUNDRED else None)
        for t in p.themes
    ]
    safeguards = [EA[p.ea_category]] if p.ea_category in EA else []
    safeguards += [ESF[p.esf_risk]] if p.esf_risk is not None else []
    dates = {k: v for k, v in (("approval", p.approval_date), ("closing", p.closing_date)) if v is not None}
    return Record(
        id=f"wb-{p.id}",
        identifier=p.id,
        title=p.title,
        publisher=WORLD_BANK,
        status=f"status-{WB_STATUS[p.status]}" if p.status is not None else None,
        countries=tuple(f"country-{alpha3[c]}" for c in p.countries),
        regions=(),
        dates=dates,
        financings=financings,
        classifications=tuple(classes),
        safeguards=tuple(safeguards),
        source_project=None,
        documents=docs,
    )


def _iati(a: IatiActivity, alpha3: Mapping[str, str], publisher: str, docs: tuple[Document, ...]) -> Record:
    nets: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for t in a.transactions:
        nets[(t.kind, t.currency)] += t.value
    financings = tuple(
        Financing(net, f"currency-{currency}", f"flow-{kind}")
        for (kind, currency), net in sorted(nets.items())
        if net >= 0
    )
    classes = [Classification(f"dac5-{s.code}", share=s.percent) for s in a.sectors]
    classes += [
        Classification(f"iati-policy-marker-{m.code}", significance=f"significance-{m.significance}")
        for m in a.policy_markers
    ]
    dates = {kind: getattr(a, attr) for attr, kind in IATI_DATES.items() if getattr(a, attr) is not None}
    return Record(
        id=f"iati-{build.slug(a.identifier)}",
        identifier=a.identifier,
        title=a.title,
        publisher=publisher,
        status=f"status-{a.status}" if a.status is not None else None,
        countries=tuple(f"country-{alpha3[c.code]}" for c in a.countries),
        regions=tuple(f"iati-region-{r}" for r in a.regions),
        dates=dates,
        financings=financings,
        classifications=tuple(classes),
        safeguards=(),
        source_project=f"{a.source}-{build.slug(a.parent_project)}" if a.parent_project is not None else None,
        documents=docs,
    )


def _documents(tables: Tables, index: tuple[DocumentRecord, ...]) -> dict[str, list[Document]]:
    out: dict[str, list[Document]] = defaultdict(list)
    for o in documents.open_texts(tables.worldbank, tables.iati):
        owner = f"wb-{o.project}" if o.project_source == "worldbank" else f"iati-{build.slug(o.project)}"
        out[owner].append(Document(o.id, f"doctype-{o.doc_type}", None, None))
    for d in index:
        issued = date.fromisoformat(d.date) if d.date else None
        out[f"wb-{d.project}"].append(
            Document(d.id, f"doctype-{d.doc_type}", d.title or None, issued, local=True)
        )
    return out


def _sector_labels(tables: Tables) -> dict[str, str]:
    """A World Bank sector's label: its most common name, ties by name, as the builder ranks them."""
    names: dict[str, Counter[str]] = defaultdict(Counter)
    for r in tables.worldbank:
        for s in r.project.sectors.shares:
            if s.code is not None and s.name is not None:
                names[s.code][s.name] += 1
    return {
        f"wb-sector-{code}": min(counted.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        for code, counted in names.items()
    }


def _concepts(tables: Tables) -> tuple[dict[str, str], dict[str, str]]:
    """Labels and parents of the concepts the twins name: World Bank sectors and themes, and DAC codes."""
    labels: dict[str, str] = {}
    broader: dict[str, str] = {}
    for r in tables.worldbank:
        for t in r.project.themes:
            parent = None
            chain = ((t.level1_code, t.level1_name), (t.level2_code, t.level2_name), (t.code, t.name))
            for code, name in chain:
                if code is None:
                    continue
                if name is not None:
                    labels.setdefault(f"wb-theme-{code}", name)
                    if parent is not None:
                        broader.setdefault(f"wb-theme-{code}", parent)
                parent = f"wb-theme-{code}"
    labels |= _sector_labels(tables)
    for code, row in tables.codes_of("Sector").items():
        labels[f"dac5-{code}"] = row.name
        if row.parent:
            broader[f"dac5-{code}"] = f"dac3-{row.parent}"
    for code, row in tables.codes_of("SectorCategory").items():
        labels[f"dac3-{code}"] = row.name
    return labels, broader


_CACHE: dict[int, tuple[Tables, tuple[DocumentRecord, ...], Facts]] = {}


def of(tables: Tables, index: tuple[DocumentRecord, ...] = ()) -> Facts:
    """The facts of these tables and this document index (read once per pair of objects)."""
    key = id(tables) ^ id(index)
    hit = _CACHE.get(key)
    if hit is not None and hit[0] is tables and hit[1] is index:
        return hit[2]
    alpha3 = _alpha3(tables)
    sectors, instruments = _wb_defined(tables)
    docs = _documents(tables, index)
    records: dict[str, Record] = {}
    for wb in tables.worldbank:
        rid = f"wb-{wb.project.id}"
        records[rid] = _worldbank(wb.project, alpha3, sectors, instruments, tuple(docs.get(rid, ())))
    for iati in tables.iati:
        a = iati.activity
        rid = f"iati-{build.slug(a.identifier)}"
        # an IATI publisher's organisation id is its source id (a test holds it to the registry)
        records[rid] = _iati(a, alpha3, a.source, tuple(docs.get(rid, ())))
    adb: dict[str, list[str]] = defaultdict(list)
    for r in records.values():
        if r.source_project is not None:
            adb[r.source_project].append(r.id)
    labels, broader = _concepts(tables)
    regions = {
        f"country-{alpha3[c]}": f"region-{r.id}"
        for r in load_scope().regions
        for c in r.countries
        if c in alpha3
    }
    facts = Facts(records, labels, broader, {k: tuple(sorted(v)) for k, v in adb.items()}, regions)
    _CACHE.clear()
    _CACHE[key] = (tables, index, facts)
    return facts
