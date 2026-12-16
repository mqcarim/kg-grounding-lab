"""The knowledge graph, built from the normalised tables: one named graph per raw file, with provenance.

Every triple sits in a named graph that says where it came from (decision D-001):

* ``graph:src-<file>``: what one raw file says (a World Bank API page or an IATI activity file): projects,
  their qualified nodes (participations, classifications, financings, milestones) and organisation mentions.
  World Bank sector, theme and instrument concepts live in the first page that uses them;
* ``graph:codelist-<name>``: concepts from one source code list (IATI code lists, World Bank countries);
* ``graph:er``: canonical organisations and the mentions resolved to them, by exact rules (decision D-009)
  and by resolver version 2's committed clusters, each link with its method and probability (decision D-017);
* documents (decision D-015): a World Bank project document (local-use tier: metadata, checksum and type, no
  text and no chunks) in the graph of the project's document list; an open text field (a World Bank abstract
  or development objective, an IATI description) as an open-tier document with its chunks and their text, in
  the graph of the record it came from;
* ``graph:prov``: the description of every other graph: the raw file it was derived from (URL, licence,
  SHA-256, size, retrieval time, all from the committed raw manifest) and the activity that produced it.

The build is deterministic: the same tables, manifest, scope and organisation registry give byte-identical
N-Quads (sorted lines, no blank nodes, no timestamps of its own).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

import rdflib
from rdflib import RDF, SKOS, XSD, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, ORG, OWL, PROV

from kglab import chunks, enrich, paths
from kglab.config import load_scope
from kglab.documents import DocumentRecord, OpenText
from kglab.er.apply import Applied
from kglab.er.records import MULTI, NONE, record_id
from kglab.fetch import documents as wds
from kglab.namespaces import (
    ACTIVITY,
    CHUNK,
    DOCUMENT,
    ENRICH_GRAPH,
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
    SRCFILE,
)
from kglab.normalise import iati, worldbank
from kglab.organisations import Registry
from kglab.tables import CodeRow, Tables

BUILD_DIR = paths.REPO / "data" / "build"
RAW_MANIFEST = paths.REPO / "data" / "manifests" / "raw.jsonl"
BUILDER_VERSION = "build-2"  # 0.5.0: IRIs under w3id.org, graph:er applies resolver version 2 (D-017)

EN = "en"
UNDETERMINED = "und"  # BCP 47: the language of a name as a source writes it is not recorded
ONE = Decimal("1.0")
_HUNDRED = Decimal(100)
IATI_REF_METHOD = "iati-ref-crosswalk-1"
SOURCE_METHOD = "source-crosswalk-1"

_WB_STATUS = {"Active": "2", "Closed": "4", "Pipeline": "1", "Dropped": "5"}  # schemes.ttl closeMatch
_EA = {"A": "ea-A", "B": "ea-B", "C": "ea-C", "F": "ea-FI"}  # the API writes FI as "F"
_ESF = {"High": "esf-high", "Substantial": "esf-substantial", "Moderate": "esf-moderate", "Low": "esf-low"}
_IATI_DATES = {
    "planned_start": "milestone-start-planned",
    "actual_start": "milestone-start-actual",
    "planned_end": "milestone-end-planned",
    "actual_end": "milestone-end-actual",
}
_ROLE = {
    "lender": KGV["role-lender"],
    "cofinancier": KGV["role-cofinancier"],
    "borrower": KGV["role-borrower"],
    "implementing": KGV["role-implementing"],
    "accountable": KGV["role-accountable"],
}
_GOVERNMENT = "10"  # IATI OrganisationType


# ------------------------------------------------------------------------------------------------ IRIs


def slug(text: str) -> str:
    """A string as an IRI path segment: unreserved characters kept, everything else percent-encoded."""
    return quote(text, safe="-._~")


def file_slug(key: str) -> str:
    """A raw-cache key as one path segment (``iati/adb/asdb-bd.xml`` -> ``iati--adb--asdb-bd.xml``)."""
    return slug(key.replace("/", "--"))


def wb_project(pid: str) -> URIRef:
    return PROJECT[f"wb-{slug(pid)}"]


def iati_project(identifier: str) -> URIRef:
    return PROJECT[f"iati-{slug(identifier)}"]


def document_iri(doc_id: str) -> URIRef:
    return DOCUMENT[slug(doc_id)]


def chunk_iri(doc_id: str, chunk_id: str) -> URIRef:
    """A chunk of one document. Its id alone names a span of some bytes, and two documents can hold the same
    bytes (an IATI description repeated across activities), so the document is part of the IRI."""
    return CHUNK[f"{slug(doc_id)}-{chunk_id}"]


def source_graph(key: str) -> URIRef:
    return GRAPH[f"src-{file_slug(key)}"]


def codelist_graph(key: str) -> URIRef:
    return GRAPH[f"codelist-{file_slug(key)}"]


# ------------------------------------------------------------------------------------------------ state


@dataclass
class BuildStats:
    projects: Counter[str] = field(default_factory=Counter)
    skipped: Counter[str] = field(default_factory=Counter)
    rules: Counter[str] = field(default_factory=Counter)  # how often a documented mapping rule applied
    resolved_mentions: Counter[str] = field(default_factory=Counter)
    links: Counter[str] = field(default_factory=Counter)  # enrichment links written, by kind (D-014)
    documents: Counter[str] = field(default_factory=Counter)  # documents written, by type (D-015)
    chunks: int = 0  # chunks written (open-tier documents only)
    mentions: int = 0


@dataclass(frozen=True)
class ConceptSpec:
    iri: URIRef
    types: tuple[URIRef, ...]
    scheme: URIRef
    label: str
    notation: str | None = None
    broader: URIRef | None = None


@dataclass
class _ProjectWriter:
    """Writes one project's qualified nodes into its graph, numbering each kind of node from 1."""

    g: rdflib.Graph
    iri: URIRef
    counts: Counter[str] = field(default_factory=Counter)

    def _node(self, kind: str) -> tuple[URIRef, int]:
        self.counts[kind] += 1
        n = self.counts[kind]
        return NODE[f"{self.iri.rsplit('/', 1)[1]}-{kind}-{n}"], n

    def add(self, predicate: URIRef, value: rdflib.term.Node) -> None:
        self.g.add((self.iri, predicate, value))

    def classification(
        self, concept: URIRef, *, share: Decimal | None = None, significance: str | None = None
    ) -> None:
        node, _ = self._node("classification")
        self.add(KGL.hasClassification, node)
        self.g.add((node, RDF.type, KGL.Classification))
        self.g.add((node, KGL.classifiedAs, concept))
        if share is not None:
            self.g.add((node, KGL.sharePercent, Literal(share, datatype=XSD.decimal)))
        if significance is not None:
            self.g.add((node, KGL.significance, KGV[f"significance-{significance}"]))

    def participation(self, role: str, name: str | None, ref: str | None) -> URIRef:
        node, n = self._node("participation")
        mention = MENTION[f"{self.iri.rsplit('/', 1)[1]}-{n}"]
        self.add(KGL.hasParticipation, node)
        self.g.add((node, RDF.type, KGL.Participation))
        self.g.add((node, KGL.participationRole, _ROLE[role]))
        self.g.add((node, KGL.orgMention, mention))
        self.g.add((mention, RDF.type, KGL.OrgMention))
        if name is not None:
            self.g.add((mention, KGL.mentionName, Literal(name)))
        if ref is not None:
            self.g.add((mention, KGL.mentionRef, Literal(ref)))
        return mention

    def financing(
        self,
        amount: Decimal,
        currency: str,
        flow: str,
        *,
        instrument: URIRef | None = None,
        provider: str | None = None,
    ) -> None:
        node, _ = self._node("financing")
        self.add(KGL.hasFinancing, node)
        self.g.add((node, RDF.type, KGL.Financing))
        self.g.add((node, KGL.amount, Literal(amount, datatype=XSD.decimal)))
        self.g.add((node, KGL.currency, KGV[f"currency-{currency}"]))
        self.g.add((node, KGL.flowType, KGV[f"flow-{flow}"]))
        if instrument is not None:
            self.g.add((node, KGL.instrument, instrument))
        if provider is not None:
            self.g.add((node, KGL.provider, ORGANISATION[provider]))

    def milestone(self, kind: str, when: date) -> None:
        node = NODE[f"{self.iri.rsplit('/', 1)[1]}-milestone-{kind.removeprefix('milestone-')}"]
        self.add(KGL.hasMilestone, node)
        self.g.add((node, RDF.type, KGL.Milestone))
        self.g.add((node, KGL.milestoneType, KGV[kind]))
        self.g.add((node, KGL.milestoneDate, Literal(when, datatype=XSD.date)))


@dataclass
class _Builder:
    tables: Tables
    registry: Registry
    manifest: dict[str, dict[str, object]]
    ds: rdflib.Dataset = field(default_factory=lambda: rdflib.Dataset(default_union=False))
    stats: BuildStats = field(default_factory=BuildStats)
    used_files: set[str] = field(default_factory=set)
    defined: set[URIRef] = field(default_factory=set)
    resolutions: dict[URIRef, tuple[str, str]] = field(default_factory=dict)  # mention -> (org id, method)
    mentions: dict[URIRef, tuple[rdflib.Graph, URIRef, str | None, str | None]] = field(default_factory=dict)

    def _graph_for(self, key: str, iri: URIRef) -> rdflib.Graph:
        if key not in self.manifest:
            msg = f"{key} is not in the raw manifest"
            raise LookupError(msg)
        self.used_files.add(key)
        return self.ds.graph(iri)

    def source(self, key: str) -> rdflib.Graph:
        return self._graph_for(key, source_graph(key))

    def codelist(self, key: str) -> rdflib.Graph:
        return self._graph_for(key, codelist_graph(key))

    # ------------------------------------------------------------------ shared pieces

    def concept(self, g: rdflib.Graph, c: ConceptSpec, *, top: bool = True) -> bool:
        """Define a concept once; returns False if it was already defined."""
        if c.iri in self.defined:
            return False
        self.defined.add(c.iri)
        for t in (SKOS.Concept, *c.types):
            g.add((c.iri, RDF.type, t))
        g.add((c.iri, SKOS.inScheme, c.scheme))
        g.add((c.iri, SKOS.prefLabel, Literal(c.label, lang=EN)))
        if c.notation is not None:
            g.add((c.iri, SKOS.notation, Literal(c.notation)))
        if c.broader is not None:
            g.add((c.iri, SKOS.broader, c.broader))
        elif top:
            g.add((c.iri, SKOS.topConceptOf, c.scheme))
        return True

    def scheme(self, g: rdflib.Graph, iri: URIRef, label: str) -> None:
        if iri in self.defined:
            return
        self.defined.add(iri)
        g.add((iri, RDF.type, SKOS.ConceptScheme))
        g.add((iri, SKOS.prefLabel, Literal(label, lang=EN)))

    def mention(self, w: _ProjectWriter, role: str, name: str | None, ref: str | None) -> URIRef:
        mention = w.participation(role, name, ref)
        self.mentions[mention] = (w.g, w.iri, name, ref)
        self.stats.mentions += 1
        org = self.registry.by_ref(ref)
        if org is not None:
            self.resolutions[mention] = (org.id, IATI_REF_METHOD)
        return mention

    def country(self, alpha2: str) -> URIRef:
        row = self.tables.codes_of("worldbank-countries").get(alpha2)
        if row is None or row.parent is None:
            msg = f"no alpha-3 code for country {alpha2!r} in the tables"
            raise LookupError(msg)
        return KGV[f"country-{row.parent}"]

    def project(
        self, key: str, iri: URIRef, identifier: str, title: tuple[str, str | None] | None
    ) -> _ProjectWriter:
        w = _ProjectWriter(self.source(key), iri)
        w.add(RDF.type, KGL.Project)
        w.add(DCTERMS.identifier, Literal(identifier))
        if title is not None:
            text, lang = title
            if lang is None:
                msg = f"{identifier}: a title without a language"
                raise ValueError(msg)
            w.add(DCTERMS.title, Literal(text, lang=lang))
        return w

    # ------------------------------------------------------------------ World Bank concepts

    def _wb_first_use(self) -> dict[URIRef, str]:
        """Each World Bank concept's first page (in key order), where it is defined."""
        first: dict[URIRef, str] = {}
        for row in sorted(self.tables.worldbank, key=lambda r: r.source_file):
            p = row.project
            codes = [f"wb-sector-{s.code}" for s in p.sectors.shares if s.code is not None]
            codes += [f"wb-theme-{c}" for t in p.themes for c in (t.level1_code, t.level2_code, t.code) if c]
            codes += [f"wb-instrument-{p.instrument_code}"] if p.instrument_code else []
            for code in codes:
                first.setdefault(KGV[code], row.source_file)
        return first

    def worldbank_concepts(self) -> None:
        """Sector, theme and instrument concepts, each defined once, in the first page graph that uses it."""
        first = self._wb_first_use()
        if not first:
            return
        schemes = self.source(min(first.values()))
        self.scheme(schemes, KGV["wb-sector"], "World Bank sectors")
        self.scheme(schemes, KGV["wb-theme"], "World Bank themes")
        self.scheme(schemes, KGV["wb-instrument"], "World Bank lending instruments")
        self._wb_sectors(first)
        self._wb_themes_and_instruments(first)

    def _wb_sectors(self, first: dict[URIRef, str]) -> None:
        names: dict[str, Counter[str]] = defaultdict(Counter)
        codes: set[str] = set()
        for row in self.tables.worldbank:
            for s in row.project.sectors.shares:
                if s.code is not None:
                    codes.add(s.code)
                    if s.name is not None:
                        names[s.code][s.name] += 1
        for code in sorted(codes):
            if code not in names:  # a code only ever published without a name: no label, no concept
                self.stats.skipped["World Bank sector code without a name (no concept label)"] += 1
                continue
            iri = KGV[f"wb-sector-{code}"]
            ranked = sorted(names[code].items(), key=lambda kv: (-kv[1], kv[0]))
            g = self.source(first[iri])
            self.concept(g, ConceptSpec(iri, (KGL.Sector,), KGV["wb-sector"], ranked[0][0], code))
            for other, _ in ranked[1:]:
                g.add((iri, SKOS.altLabel, Literal(other, lang=EN)))

    def _wb_themes_and_instruments(self, first: dict[URIRef, str]) -> None:
        for row in self.tables.worldbank:
            for t in row.project.themes:
                chain = [(t.level1_code, t.level1_name), (t.level2_code, t.level2_name), (t.code, t.name)]
                parent: URIRef | None = None
                for code, name in chain:
                    if code is None:
                        continue
                    iri = KGV[f"wb-theme-{code}"]
                    if name is not None:
                        spec = ConceptSpec(iri, (KGL.Theme,), KGV["wb-theme"], name, code, parent)
                        self.concept(self.source(first[iri]), spec)
                    parent = iri
            p = row.project
            if p.instrument_code is not None and p.instrument_name is not None:
                iri = KGV[f"wb-instrument-{p.instrument_code}"]
                spec = ConceptSpec(
                    iri,
                    (KGL.FinancingInstrument,),
                    KGV["wb-instrument"],
                    p.instrument_name,
                    p.instrument_code,
                )
                self.concept(self.source(first[iri]), spec)

    # ------------------------------------------------------------------ World Bank projects

    def worldbank_project(self, key: str, p: worldbank.WbProject) -> None:
        w = self.project(key, wb_project(p.id), p.id, (p.title, EN) if p.title is not None else None)
        reporter = self.registry.reporter("worldbank")
        w.add(KGL.reportedBy, ORGANISATION[reporter.id])
        if p.status is not None:
            w.add(KGL.hasStatus, KGV[f"status-{_WB_STATUS[p.status]}"])
            w.add(KGL.sourceStatus, KGV[f"wb-status-{p.status.lower()}"])
        for c in p.countries:
            w.add(KGL.locatedIn, self.country(c))
        self._wb_safeguards(w, p)
        self._wb_classifications(w, p)
        self._wb_participations(w, p, reporter.id)
        if p.commitment_usd is not None:
            instrument = KGV[f"wb-instrument-{p.instrument_code}"] if p.instrument_code else None
            w.financing(
                p.commitment_usd,
                "USD",
                "commitment",
                instrument=instrument if instrument in self.defined else None,
                provider=reporter.id,
            )
        if p.approval_date is not None:
            w.milestone("milestone-approval", p.approval_date)
        if p.closing_date is not None:
            w.milestone("milestone-closing", p.closing_date)
        self.stats.projects["worldbank"] += 1

    def _wb_safeguards(self, w: _ProjectWriter, p: worldbank.WbProject) -> None:
        if p.ea_category is not None:
            if p.ea_category in _EA:
                w.add(KGL.hasSafeguardCategory, KGV[_EA[p.ea_category]])
            else:
                self.stats.skipped[f"World Bank EA category {p.ea_category!r} (undocumented)"] += 1
        if p.esf_risk is not None:
            w.add(KGL.hasSafeguardCategory, KGV[_ESF[p.esf_risk]])

    def _wb_classifications(self, w: _ProjectWriter, p: worldbank.WbProject) -> None:
        for s in p.sectors.shares:
            if s.code is None or KGV[f"wb-sector-{s.code}"] not in self.defined:
                self.stats.skipped["World Bank sector share without a code"] += 1
                continue
            w.classification(KGV[f"wb-sector-{s.code}"], share=s.percent)
        for t in p.themes:
            share: Decimal | None = t.percent
            if t.percent > _HUNDRED:  # P177140 gives a theme 101%: a source error, reported, not stored
                self.stats.skipped["World Bank theme percentage over 100 (share not stored)"] += 1
                share = None
            w.classification(KGV[f"wb-theme-{t.code}"], share=share)

    def _wb_participations(self, w: _ProjectWriter, p: worldbank.WbProject, reporter: str) -> None:
        kinds = {f.name: self.registry.financier_kind(f.name) for f in p.financiers}
        self.stats.skipped["World Bank financing lines of a generic category"] += sum(
            1 for f in p.financiers if kinds[f.name] == "generic"
        )
        for name in sorted(n for n, k in kinds.items() if k == "own"):  # resolved to the window it names
            window = self.registry.window(name) or reporter
            self.resolutions[self.mention(w, "lender", name, None)] = (window, SOURCE_METHOD)
        for name in sorted(n for n, k in kinds.items() if k == "cofinancier"):
            self.mention(w, "cofinancier", name, None)
        if p.borrower is not None:
            self.mention(w, "borrower", p.borrower, None)
        if p.implementing_agency is not None:
            self.mention(w, "implementing", p.implementing_agency, None)

    # ------------------------------------------------------------------ IATI

    def iati_activity(self, key: str, a: iati.IatiActivity) -> None:
        title = (a.title, a.title_lang) if a.title is not None else None
        w = self.project(key, iati_project(a.identifier), a.identifier, title)
        reporter = self.registry.reporter(a.source)
        w.add(KGL.reportedBy, ORGANISATION[reporter.id])
        if a.status is not None:
            w.add(KGL.hasStatus, KGV[f"status-{a.status}"])
        for c in a.countries:
            w.add(KGL.locatedIn, self.country(c.code))
        for r in a.regions:
            w.add(KGL.locatedIn, KGV[f"iati-region-{r}"])
        for s in a.sectors:
            w.classification(KGV[f"dac5-{s.code}"], share=s.percent)
        for m in a.policy_markers:
            w.classification(KGV[f"iati-policy-marker-{m.code}"], significance=m.significance)
        self._iati_participations(w, a, reporter.group)
        if a.parent_project is not None:  # D-017: an ADB activity is one operation of an ADB project
            group = SOURCE_PROJECT[f"{a.source}-{slug(a.parent_project)}"]
            w.add(KGL.partOfSourceProject, group)
            w.g.add((group, RDF.type, KGL.SourceProject))
            w.g.add((group, DCTERMS.identifier, Literal(a.parent_project)))
        nets: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
        for t in a.transactions:
            nets[(t.kind, t.currency)] += t.value
        for (kind, currency), net in sorted(nets.items()):
            if net < 0:
                self.stats.skipped["IATI net flow below zero (reported, not stored)"] += 1
                continue
            w.financing(net, currency, kind)
        for attr, kind in _IATI_DATES.items():
            when = getattr(a, attr)
            if when is not None:
                w.milestone(kind, when)
        self.stats.projects[a.source] += 1

    def _iati_participations(self, w: _ProjectWriter, a: iati.IatiActivity, reporter_group: str) -> None:
        orgs = a.orgs
        if a.commitment_providers and not any(o.role == "funding" for o in orgs):
            # ADB names no funding organisation, only the provider of each commitment (decision D-009)
            self.stats.rules["IATI funder from commitment providers (no funding organisation named)"] += 1
            orgs += a.commitment_providers
        for o in orgs:
            role = self._iati_role(reporter_group, o)
            if role is None:
                self.stats.skipped[f"IATI {o.role} organisation of type {o.type} (no lab role)"] += 1
                continue
            self.mention(w, role, o.name, o.ref)

    def _iati_role(self, reporter_group: str, o: iati.OrgMention) -> str | None:
        if o.role == "funding":
            org = self.registry.by_ref(o.ref)
            return "lender" if org is not None and org.group == reporter_group else "cofinancier"
        if o.role == "extending":
            # AfDB names the borrowing government as the extending organisation (87 of 87 in scope)
            return "borrower" if o.type == _GOVERNMENT else None
        return o.role  # accountable, implementing

    # ------------------------------------------------------------------ code lists

    def code_lists(self) -> None:
        by_list: dict[str, list[CodeRow]] = defaultdict(list)
        for row in self.tables.codes:
            by_list[row.list].append(row)
        lists = [
            (
                "SectorCategory",
                "dac3",
                "OECD DAC 3-digit sector categories (IATI SectorCategory)",
                KGL.Sector,
            ),
            ("Sector", "dac5", "OECD DAC 5-digit purpose codes (IATI Sector)", KGL.Sector),
            ("PolicyMarker", "iati-policy-marker", "IATI PolicyMarker", KGL.Theme),
            ("Currency", "currency", "Currencies (ISO 4217, via IATI Currency)", KGL.Currency),
            ("Region", "iati-region", "IATI Region", KGL.Region),
        ]
        for name, prefix, label, kind in lists:
            for c in by_list[name]:
                g = self.codelist(c.source_file)
                self.scheme(g, KGV[prefix], label)
                broader = KGV[f"dac3-{c.parent}"] if name == "Sector" and c.parent else None
                self._code(
                    g,
                    ConceptSpec(KGV[f"{prefix}-{c.code}"], (kind,), KGV[prefix], c.name, c.code, broader),
                    c,
                )
        alpha3 = {c.code: c for c in by_list["worldbank-countries"]}
        study = set(load_scope().countries)
        for c in by_list["Country"]:
            if c.code in study:
                continue  # the 13 study countries are curated in vocab/geography.ttl
            wb = alpha3.get(c.code)
            if wb is None or wb.parent is None:
                msg = f"no alpha-3 code for country {c.code!r} in the tables"
                raise LookupError(msg)
            iri = KGV[f"country-{wb.parent}"]
            g = self.codelist(c.source_file)
            self._code(g, ConceptSpec(iri, (KGL.Country,), KGV["country"], c.name), c, top=False)
            g.add((iri, KGL.iso3166Alpha2, Literal(c.code)))
            self.codelist(wb.source_file).add((iri, KGL.iso3166Alpha3, Literal(wb.parent)))

    def _code(self, g: rdflib.Graph, spec: ConceptSpec, c: CodeRow, *, top: bool = True) -> None:
        if self.concept(g, spec, top=top) and c.withdrawn:
            g.add((spec.iri, OWL.deprecated, Literal(True)))

    # ------------------------------------------------------------------ enrichment (D-014)

    def enrichment(
        self, links: Mapping[str, str], targets: Mapping[str, enrich.Target], activity: URIRef
    ) -> None:
        """The frozen links of World Bank sectors and themes to DAC codes, in their own derived graph.

        A purpose code is a ``skos:closeMatch``; a category or group, which is broader than the World Bank
        concept, a ``skos:broadMatch``. A linked DAC concept that no record uses is defined in the graph of
        its code list, as the records' codes are; a category is put under its group (121 under 120 Health)
        when a link reaches that group. Links of concepts not in the graph are skipped."""
        g = self.ds.graph(URIRef(str(ENRICH_GRAPH)))
        groups: set[str] = set()
        written = [(cid, label) for cid, label in sorted(links.items())
                   if label != enrich.NONE and KGV[cid] in self.defined]  # fmt: skip
        if not written:
            return  # no graph, so nothing for the provenance graph to describe
        for cid, label in written:
            level, _, code = label.partition(":")
            target = targets[f"{level}-{code}"]
            self._dac_concept(target, targets)
            g.add((KGV[cid], SKOS.closeMatch if target.level == 5 else SKOS.broadMatch, KGV[target.id]))
            self.stats.links[f"{cid.split('-')[1]} to {level}"] += 1
            if target.level == 3 and enrich.group(target.code, targets) == target.code:
                groups.add(target.code)
        for t in sorted(targets.values(), key=lambda t: t.id):
            if t.level == 3 and KGV[t.id] in self.defined and t.code not in groups:
                head = enrich.group(t.code, targets)
                if head != t.code and head in groups:
                    g.add((KGV[t.id], SKOS.broader, KGV[f"dac3-{head}"]))
        prov = self.ds.graph(URIRef(str(PROV_GRAPH)))
        prov.add((URIRef(str(ENRICH_GRAPH)), RDF.type, KGL.DerivedGraph))
        prov.add((URIRef(str(ENRICH_GRAPH)), PROV.wasGeneratedBy, activity))
        prov.add((activity, RDF.type, KGL.EnrichmentActivity))

    def _dac_concept(self, t: enrich.Target, targets: Mapping[str, enrich.Target]) -> None:
        if KGV[t.id] in self.defined:
            return
        name, prefix = ("Sector", "dac5") if t.level == 5 else ("SectorCategory", "dac3")
        g = self.codelist(f"iati/codelists/{name}.json")
        label = (
            "OECD DAC 5-digit purpose codes (IATI Sector)"
            if t.level == 5
            else ("OECD DAC 3-digit sector categories (IATI SectorCategory)")
        )
        self.scheme(g, KGV[prefix], label)
        broader = KGV[f"dac3-{t.category}"] if t.level == 5 else None
        if broader is not None:
            self._dac_concept(targets[f"dac3-{t.category}"], targets)
        self.concept(g, ConceptSpec(KGV[t.id], (KGL.Sector,), KGV[prefix], t.name, t.code, broader))

    # ------------------------------------------------------------------ documents (D-015)

    def _document(self, g: rdflib.Graph, project: URIRef, doc: URIRef, doc_type: str, tier: str) -> None:
        g.add((doc, RDF.type, KGL.Document))
        g.add((doc, KGL.documentType, KGV[f"doctype-{doc_type}"]))
        g.add((doc, KGL.accessTier, KGV[f"tier-{tier}"]))
        g.add((project, KGL.hasDocument, doc))
        if doc not in self.defined:  # a document shared by two projects is counted once
            self.defined.add(doc)
            self.stats.documents[doc_type] += 1

    def worldbank_document(self, r: DocumentRecord, projects: set[URIRef]) -> None:
        """A World Bank project document: local-use tier, so its metadata and checksum, never its text."""
        project = wb_project(r.project)
        if project not in projects:
            self.stats.skipped["document of a project not in the tables"] += 1
            return
        g, doc = self.source(r.source_file), document_iri(r.id)
        self._document(g, project, doc, r.doc_type, "local-use")
        if r.title:
            g.add((doc, DCTERMS.title, Literal(r.title, lang=EN)))
        g.add((doc, DCTERMS.identifier, Literal(r.id)))
        if r.date:
            g.add((doc, DCTERMS.issued, Literal(r.date, datatype=XSD.date)))
        g.add((doc, DCTERMS.source, URIRef(r.url)))
        g.add((doc, DCTERMS.license, URIRef(wds.TERMS)))
        g.add((doc, KGL.sha256, Literal(r.sha256)))

    def open_document(self, o: OpenText) -> None:
        """An open text field as an open-tier document, with its chunks and their text."""
        project = wb_project(o.project) if o.project_source == "worldbank" else iati_project(o.project)
        g, doc, entry = self.source(o.source_file), document_iri(o.id), self.manifest[o.source_file]
        self._document(g, project, doc, o.doc_type, "open")
        g.add((doc, DCTERMS.identifier, Literal(o.id)))
        g.add((doc, DCTERMS.source, URIRef(str(entry["url"]))))
        g.add((doc, DCTERMS.license, URIRef(str(entry["licence"]))))
        raw = o.raw
        g.add((doc, KGL.sha256, Literal(chunks.doc_id(raw))))
        text = chunks.canonical(raw)
        for c in chunks.chunk(raw, open_text=True):
            node = chunk_iri(o.id, c.id)
            g.add((node, RDF.type, KGL.Chunk))
            g.add((node, KGL.chunkOf, doc))
            g.add((node, KGL.charStart, Literal(c.start, datatype=XSD.integer)))
            g.add((node, KGL.charEnd, Literal(c.end, datatype=XSD.integer)))
            g.add((node, KGL.normaliserVersion, Literal(chunks.NORMALISER)))
            g.add((node, KGL.chunkerVersion, Literal(chunks.CHUNKER)))
            g.add((node, KGL.textSha256, Literal(c.text_sha256)))
            section = o.section if c.section is None else f"{o.section} > {c.section}"
            g.add((node, KGL.section, Literal(section)))
            if c.page is not None:
                g.add((node, KGL.page, Literal(c.page, datatype=XSD.integer)))
            g.add((node, KGL.chunkText, Literal(text[c.start : c.end])))
            self.stats.chunks += 1

    # ------------------------------------------------------------------ entity resolution and provenance

    def entity_resolution(self, activity: URIRef, applied: Applied | None = None) -> None:
        """The registry, the exact resolutions and, with ``applied``, resolver version 2's (D-017)."""
        g = self.ds.graph(URIRef(str(ER_GRAPH)))
        for o in self.registry.organisations:
            org = ORGANISATION[o.id]
            g.add((org, RDF.type, KGL.Organisation))
            g.add((org, SKOS.prefLabel, Literal(o.label, lang=EN)))
            for alt in o.alt_labels:
                g.add((org, SKOS.altLabel, Literal(alt, lang=EN)))
            if o.part_of is not None:
                g.add((org, ORG.subOrganizationOf, ORGANISATION[o.part_of]))
        links = {m: (org_id, method, ONE) for m, (org_id, method) in self.resolutions.items()}
        if applied is not None:
            links |= self._applied(g, applied)
        for mention, (org_id, method, probability) in sorted(links.items()):
            g.add((mention, KGL.resolvedTo, ORGANISATION[org_id]))
            g.add((mention, KGL.matchProbability, Literal(probability, datatype=XSD.decimal)))
            g.add((mention, KGL.matchMethod, Literal(method)))
            self.stats.resolved_mentions[method] += 1
        prov = self.ds.graph(URIRef(str(PROV_GRAPH)))
        prov.add((URIRef(str(ER_GRAPH)), RDF.type, KGL.DerivedGraph))
        prov.add((URIRef(str(ER_GRAPH)), PROV.wasGeneratedBy, activity))
        prov.add((activity, RDF.type, KGL.EntityResolutionActivity))

    def name_record(self, mention: URIRef) -> str:
        """The id of the resolver's name record that stands for a mention (as :mod:`kglab.er.records` reads
        it from the store: publisher, name, reference, and the project's one country, or multi or none)."""
        g, project, name, ref = self.mentions[mention]
        prefix = str(KGV["country-"])
        countries = sorted(
            str(c)[len(prefix) :] for c in g.objects(project, KGL.locatedIn) if str(c).startswith(prefix)
        )
        country = countries[0] if len(countries) == 1 else (MULTI if countries else NONE)
        publisher = str(g.value(project, KGL.reportedBy)).rsplit("/", 1)[1]
        return record_id(publisher, name, ref, country)

    def _applied(self, g: rdflib.Graph, applied: Applied) -> dict[URIRef, tuple[str, str, Decimal]]:
        """Resolver version 2's links for every mention no exact rule resolved, and the organisations it
        mints. A mention whose record the resolver never saw (the tables changed since) stays unresolved."""
        for o in applied.organisations:
            org = ORGANISATION[o.id]
            g.add((org, RDF.type, KGL.Organisation))
            g.add((org, SKOS.prefLabel, Literal(o.label, lang=UNDETERMINED)))
            for alt in o.alt_labels:
                g.add((org, SKOS.altLabel, Literal(alt, lang=UNDETERMINED)))
        out: dict[URIRef, tuple[str, str, Decimal]] = {}
        for mention in sorted(self.mentions.keys() - self.resolutions.keys()):
            r = applied.resolutions.get(self.name_record(mention))
            if r is None:
                self.stats.skipped["mention whose name record the resolver has not seen (unresolved)"] += 1
                continue
            out[mention] = (r.organisation, r.method, r.probability)
        return out

    def provenance(self, ingest: URIRef) -> None:
        prov = self.ds.graph(URIRef(str(PROV_GRAPH)))
        prov.add((ingest, RDF.type, KGL.IngestActivity))
        for key in sorted(self.used_files):
            entry = self.manifest[key]
            src = SRCFILE[file_slug(key)]
            prov.add((src, RDF.type, KGL.SourceFile))
            prov.add((src, DCAT.downloadURL, URIRef(str(entry["url"]))))
            prov.add((src, DCTERMS.license, URIRef(str(entry["licence"]))))
            prov.add((src, KGL.sha256, Literal(str(entry["sha256"]))))
            prov.add((src, DCAT.byteSize, Literal(int(str(entry["bytes"])), datatype=XSD.integer)))
            prov.add((src, PROV.generatedAtTime, Literal(str(entry["retrieved_at"]), datatype=XSD.dateTime)))
            for graph in (source_graph(key), codelist_graph(key)):
                if len(self.ds.graph(graph)) == 0:
                    self.ds.remove_graph(self.ds.graph(graph))
                    continue
                prov.add((graph, RDF.type, KGL.AssertionGraph))
                prov.add((graph, PROV.wasDerivedFrom, src))
                prov.add((graph, PROV.wasGeneratedBy, ingest))


def read_manifest(path: Path = RAW_MANIFEST) -> dict[str, dict[str, object]]:
    """The committed raw manifest, by cache key."""
    out: dict[str, dict[str, object]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            out[str(entry["key"])] = entry
    return out


def _projects(tables: Tables, registry: Registry, manifest: dict[str, dict[str, object]]) -> _Builder:
    """A builder that has written the code lists, the World Bank concepts and every project."""
    b = _Builder(tables, registry, manifest)
    b.code_lists()
    b.worldbank_concepts()
    for row in tables.worldbank:
        b.worldbank_project(row.source_file, row.project)
    for irow in tables.iati:
        b.iati_activity(irow.source_file, irow.activity)
    return b


@dataclass(frozen=True)
class MentionRow:
    """One organisation mention as the builder writes it, for readers that may not query the graph."""

    mention: str  # the mention's local id
    project: str  # the project's local id
    role: str  # lender, cofinancier, borrower, implementing or accountable
    name: str | None
    ref: str | None
    exact: tuple[str, str] | None  # (organisation id, method) when an exact rule resolves it
    record: str  # the resolver's name record that stands for it


def mention_rows(
    tables: Tables, registry: Registry, manifest: dict[str, dict[str, object]]
) -> list[MentionRow]:
    """Every mention the build writes, by the builder's own rules, sorted by mention id."""
    b = _projects(tables, registry, manifest)
    role_prefix = str(KGV["role-"])
    out = []
    for mention, (g, project, name, ref) in b.mentions.items():
        node = next(g.subjects(KGL.orgMention, mention))
        role = str(g.value(node, KGL.participationRole))
        out.append(
            MentionRow(
                mention=mention.rsplit("/", 1)[1],
                project=project.rsplit("/", 1)[1],
                role=role.removeprefix(role_prefix),
                name=name,
                ref=ref,
                exact=b.resolutions.get(mention),
                record=b.name_record(mention),
            )
        )
    return sorted(out, key=lambda r: r.mention)


def build(  # noqa: PLR0913 - the document inputs are keyword-only
    tables: Tables,
    registry: Registry,
    manifest: dict[str, dict[str, object]],
    links: Mapping[str, str] | None = None,
    targets: Mapping[str, enrich.Target] | None = None,
    *,
    documents: Iterable[DocumentRecord] = (),
    open_text: Iterable[OpenText] = (),
    resolved: Applied | None = None,
) -> tuple[rdflib.Dataset, BuildStats]:
    """The knowledge graph of the normalised tables, with provenance for every named graph; with ``links``
    (concept id to frozen label, D-014), the enrichment graph too; with ``documents`` (the committed index of
    World Bank project documents, whose document lists must be in ``manifest``) and ``open_text``, the
    documents of D-015; with ``resolved`` (resolver version 2's committed clusters), its links in ``graph:er``
    (D-017)."""
    b = _projects(tables, registry, manifest)
    projects = {wb_project(r.project.id) for r in tables.worldbank}
    for r in sorted(documents, key=lambda r: r.id):
        b.worldbank_document(r, projects)
    for o in sorted(open_text, key=lambda o: o.id):
        b.open_document(o)
    inputs = hashlib.sha256(
        json.dumps(
            {"tables": tables.scope_sha256, "builder": BUILDER_VERSION, "files": sorted(b.used_files)},
            sort_keys=True,
        ).encode()
    ).hexdigest()
    if resolved is None:
        b.entity_resolution(ACTIVITY[f"er-exact-{inputs[:16]}"])
    else:
        digest = hashlib.sha256(f"{inputs}\0{resolved.sha256}".encode()).hexdigest()
        b.entity_resolution(ACTIVITY[f"er-2-{digest[:16]}"], resolved)
    if links:
        if targets is None:
            msg = "enrichment links need the DAC targets they name"
            raise ValueError(msg)
        digest = hashlib.sha256(json.dumps(sorted(links.items())).encode()).hexdigest()
        b.enrichment(links, targets, ACTIVITY[f"enrich-{digest[:16]}"])
    b.provenance(ACTIVITY[f"ingest-{inputs[:16]}"])
    return b.ds, b.stats


def to_nquads(ds: rdflib.Dataset) -> str:
    """Sorted N-Quads: the same dataset always gives the same bytes."""
    text = ds.serialize(format="nquads")
    lines = sorted({line for line in text.splitlines() if line.strip()})
    return "".join(line + "\n" for line in lines)
