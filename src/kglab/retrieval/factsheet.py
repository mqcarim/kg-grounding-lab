"""One fact sheet per project: the facts the graph holds about it, as text (EVAL_DESIGN section 1).

The ``vector`` arm reads text, so without these single-fact, multi-hop, aggregation and taxonomy questions
would be out of its reach by construction. A fact sheet is rendered from the committed, open tables (CC BY
4.0, CC0, ODC-BY) and the document index, through the same reading of them the Python twins use
(:mod:`kglab.feasibility.facts`), the builder's own organisation mentions (:func:`kglab.build.mention_rows`),
the frozen enrichment links (D-014) and the vocabulary labels (``ontology/vocab``). It holds no document text
(a document is listed by id, type and date only), so fact sheets are open data and a sample is committed as a
test fixture.

**Template** (:data:`TEMPLATE`, ``factsheet-2``). One line per field, in this order, a field with no value
left out, which the sheet's second line states without naming any field; a list's items are separated by
``"; "`` and keep the record's order (documents: by id). Every
concept is written as its English label with its graph id in brackets, so a question can match either.

    Project fact sheet: <local id>
    Fields with no recorded value are left out.
    Identifier: <the source's identifier>
    Title: <title>
    Publisher: <organisation label> (<organisation id>)
    Source project: <the ADB project the activity belongs to>
    Status: <label> (status-N)
    Countries: <label> (country-XXX); ...
    Regions: <label> (iati-region-N); ...
    Study regions: <label> (region-X); ...             (the study region of each country, kgl:inRegion)
    Dates: <milestone label> <YYYY-MM-DD>; ...        (approval, planned and actual start and end, closing)
    Financing: <flow> <amount> <currency code>[, instrument <label> (<id>)]; ...
    Organisations: <role label>: <name as published>[ [<IATI ref>]][ = <registry label>]; ...
    Documents: <document id> (<type label>[, <YYYY-MM-DD>]); ...
    Safeguards: <label> (<id>); ...
    DAC purpose codes: <label> (dac5-N, category <label> (dac3-N)) <share>%; ...
    Policy markers: <label> (iati-policy-marker-N): <significance label> (significance-N); ...
    World Bank sectors: <label> (wb-sector-X) <share>%[, the crosswalk's DAC close|broad match
        for this sector: <label> (<dac id>)]; ...
    World Bank themes: <label> (wb-theme-N[ under wb-theme-M]) <share>%[, the crosswalk's DAC ...
        for this theme: ...]; ...

The long lists come last: the embedding model and the reranker read at most 512 tokens of a unit (BM25 reads
all of it), and about a quarter of the fact sheets are longer, so what is cut is the end of the theme list,
whose levels repeat one another (each theme's broader themes are classifications of the project too).

Amounts and shares are written in full, with no thousands separator and no trailing zeros (``150000000``,
``33.3``).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from functools import cache

import rdflib
from rdflib.namespace import SKOS

from kglab import build, enrich, paths
from kglab.documents import DocumentRecord
from kglab.feasibility import facts
from kglab.namespaces import KGV
from kglab.organisations import Registry, load_registry
from kglab.tables import Tables

TEMPLATE = "factsheet-2"  # 2: study regions; the left-out line; the crosswalk worded as the concept's
LEFT_OUT = "Fields with no recorded value are left out."  # the same in every sheet; it names no field
DATE_ORDER = ("approval", "start-planned", "start-actual", "end-planned", "end-actual", "closing")
_MATCH = {"dac5": "close", "dac3": "broad"}  # D-014: a purpose code is a closeMatch, a category a broadMatch


@cache
def vocab_labels() -> Mapping[str, str]:
    """Every vocabulary concept's English ``skos:prefLabel`` by local id (``status-2``, ``doctype-pad``)."""
    g = rdflib.Graph()
    for path in paths.vocab_files():
        g.parse(path, format="turtle")
    out: dict[str, str] = {}
    for s, label in g.subject_objects(SKOS.prefLabel):
        if isinstance(label, rdflib.Literal) and label.language == "en" and str(s).startswith(str(KGV)):
            out[str(s)[len(str(KGV)) :]] = str(label)
    return out


@dataclass(frozen=True)
class Context:
    """Everything a fact sheet reads besides its record."""

    facts: facts.Facts
    labels: Mapping[str, str]  # a concept's local id -> its label
    organisations: Mapping[str, str]  # an organisation id -> its registry label
    mentions: Mapping[str, Sequence[build.MentionRow]]  # a project's local id -> its mentions, in build order
    links: Mapping[str, str]  # a World Bank concept id -> its frozen DAC label (dac5:<code>, dac3:<code>)

    def label(self, cid: str) -> str:
        return self.labels.get(cid, cid)

    def named(self, cid: str) -> str:
        """A concept as ``label (id)``, or its id alone when it has no label."""
        return f"{self.labels[cid]} ({cid})" if cid in self.labels else cid


def _labels(tables: Tables, fx: facts.Facts, targets: Mapping[str, enrich.Target]) -> dict[str, str]:
    """Code-list names, the enrichment targets' and instruments' names, then the twins' concept labels, then
    the vocabulary's, each overriding the one before."""
    out: dict[str, str] = {}
    for row in tables.codes_of("worldbank-countries").values():
        if row.parent:
            out[f"country-{row.parent}"] = row.name
    for name, prefix in (("Region", "iati-region"), ("PolicyMarker", "iati-policy-marker")):
        out |= {f"{prefix}-{code}": row.name for code, row in tables.codes_of(name).items()}
    out |= {t.id: t.name for t in targets.values()}  # DAC codes the links name that no record uses
    out |= {
        f"wb-instrument-{r.project.instrument_code}": r.project.instrument_name
        for r in tables.worldbank
        if r.project.instrument_code and r.project.instrument_name
    }
    out |= dict(fx.concepts)
    out |= dict(vocab_labels())
    return out


def context(  # noqa: PLR0913 - the committed inputs are keyword-only
    tables: Tables,
    index: tuple[DocumentRecord, ...],
    *,
    registry: Registry | None = None,
    manifest: Mapping[str, dict[str, object]] | None = None,
    links: Mapping[str, str] | None = None,
    targets: Mapping[str, enrich.Target] | None = None,
) -> Context:
    """The context of the committed inputs: the registry, the raw manifest and the frozen enrichment links
    and their targets unless given."""
    registry = registry or load_registry()
    fx = facts.of(tables, index)
    rows = build.mention_rows(
        tables, registry, dict(manifest if manifest is not None else build.read_manifest())
    )
    mentions: dict[str, list[build.MentionRow]] = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r.project, int(r.mention.rsplit("-", 1)[1]))):
        mentions[r.project].append(r)
    if links is None:
        links, targets = enrich.frozen_links(enrich.ENRICH_DIR)
    return Context(
        facts=fx,
        labels=_labels(tables, fx, targets or {}),
        organisations={o.id: o.label for o in registry.organisations},
        mentions=dict(mentions),
        links={k: v for k, v in links.items() if v != enrich.NONE},
    )


def number(value: Decimal) -> str:
    """A decimal in full: no exponent, no thousands separator, no trailing zeros."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _dac_link(cid: str, ctx: Context, kind: str) -> str:
    """A sector's or theme's crosswalk match, worded as the concept's and not the project's.

    The graph keeps a concept's match (``skos:closeMatch``) apart from the project's own purpose codes, so the
    line does too: ``factsheet-1`` wrote "DAC close match <code>" after the sector, which reads as the
    project's code (dev tuning, EVAL_DESIGN section 1).
    """
    label = ctx.links.get(cid)
    if label is None or cid not in ctx.labels:  # a concept the graph does not define gets no link (D-014)
        return ""
    level, _, code = label.partition(":")
    return f", the crosswalk's DAC {_MATCH[level]} match for this {kind}: {ctx.named(f'{level}-{code}')}"


def _theme(cid: str, ctx: Context) -> str:
    """A theme with its broader theme's id (the broader theme is a classification of its own)."""
    parent = ctx.facts.broader.get(cid)
    under = f" under {parent}" if parent else ""
    return f"{ctx.label(cid)} ({cid}{under})" if cid in ctx.labels else f"{cid}{under}"


def _share(share: Decimal | None) -> str:
    return f" {number(share)}%" if share is not None else ""


def _classifications(record: facts.Record, ctx: Context) -> list[tuple[str, list[str]]]:
    sectors, themes, dac, markers = [], [], [], []
    for c in record.classifications:
        cid = c.concept
        if cid.startswith("wb-sector-"):
            sectors.append(f"{ctx.named(cid)}{_share(c.share)}{_dac_link(cid, ctx, 'sector')}")
        elif cid.startswith("wb-theme-"):
            themes.append(f"{_theme(cid, ctx)}{_share(c.share)}{_dac_link(cid, ctx, 'theme')}")
        elif cid.startswith("dac5-"):
            parent = ctx.facts.broader.get(cid)
            category = f", category {ctx.named(parent)}" if parent else ""
            dac.append(f"{ctx.label(cid)} ({cid}{category}){_share(c.share)}")
        elif c.significance is not None:
            markers.append(f"{ctx.named(cid)}: {ctx.named(c.significance)}")
        else:  # pragma: no cover - every classification the twins read is one of the four
            markers.append(ctx.named(cid))
    return [
        ("DAC purpose codes", dac),
        ("Policy markers", markers),
        ("World Bank sectors", sectors),
        ("World Bank themes", themes),
    ]


def _organisation(m: build.MentionRow, ctx: Context) -> str:
    text = f"{ctx.label(f'role-{m.role}')}: {m.name or m.ref or 'unnamed'}"
    if m.ref and m.name:
        text += f" [{m.ref}]"
    if m.exact is not None:
        label = ctx.organisations.get(m.exact[0], m.exact[0])
        if label.casefold() != (m.name or "").casefold():
            text += f" = {label}"
    return text


def render(record: facts.Record, ctx: Context) -> str:
    """The fact sheet of one record (template :data:`TEMPLATE`)."""
    fields: list[tuple[str, list[str]]] = [
        ("Identifier", [record.identifier]),
        ("Title", [record.title] if record.title else []),
        ("Publisher", [f"{ctx.organisations.get(record.publisher, record.publisher)} ({record.publisher})"]),
        ("Source project", [record.source_project] if record.source_project else []),
        ("Status", [ctx.named(record.status)] if record.status else []),
        ("Countries", [ctx.named(c) for c in record.countries]),
        ("Regions", [ctx.named(r) for r in record.regions]),
        (
            "Study regions",
            list(
                dict.fromkeys(
                    ctx.named(ctx.facts.regions[c]) for c in record.countries if c in ctx.facts.regions
                )
            ),
        ),
        (
            "Dates",
            [
                f"{ctx.label(f'milestone-{k}')} {record.dates[k].isoformat()}"
                for k in DATE_ORDER
                if k in record.dates
            ],
        ),
        (
            "Financing",
            [
                f"{ctx.label(f.flow).lower()} {number(f.amount)} {f.currency.removeprefix('currency-')}"
                + (f", instrument {ctx.named(f.instrument)}" if f.instrument else "")
                for f in record.financings
            ],
        ),
        ("Organisations", [_organisation(m, ctx) for m in ctx.mentions.get(record.id, ())]),
        (
            "Documents",
            [
                f"{d.id} ({ctx.label(d.type)}" + (f", {d.issued.isoformat()})" if d.issued else ")")
                for d in sorted(record.documents, key=lambda d: d.id)
            ],
        ),
        ("Safeguards", [ctx.named(s) for s in record.safeguards]),
        *_classifications(record, ctx),
    ]
    lines = [f"Project fact sheet: {record.id}", LEFT_OUT]
    lines += [f"{name}: {'; '.join(values)}" for name, values in fields if values]
    return "\n".join(lines)


@dataclass(frozen=True)
class FactSheet:
    project: str  # the project's local id (wb-P116919, iati-<identifier>)
    text: str

    @property
    def id(self) -> str:
        return f"factsheet:{self.project}"

    @property
    def text_sha256(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


def factsheets(ctx: Context, projects: Iterable[str] | None = None) -> list[FactSheet]:
    """The fact sheets of every record (or of ``projects``), sorted by project id."""
    chosen = sorted(ctx.facts.records) if projects is None else sorted(projects)
    return [FactSheet(p, render(ctx.facts.records[p], ctx)) for p in chosen]
