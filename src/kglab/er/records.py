"""Name records and scored pairs, the data entity resolution works on, and reading records from the store."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import pyoxigraph as ox

from kglab.er.names import abbreviations, canonical_name, core_name, normalise_name, tokens
from kglab.namespaces import KGL
from kglab.organisations import Registry

REGISTRY = "registry"
MULTI = "multi"  # the country of a record whose projects lie in several countries
ANY = "any"  # the country of a registry record: an institution, not tied to one country
NONE = "none"  # the country of a record whose projects name no country
EXACT_METHOD = "exact-name-2"  # the same normalised name
CANONICAL_METHOD = "canonical-name-2"  # the same canonical name, written differently (D-013)
SHORT_FORM_METHOD = "short-form-2"  # a bare short form and the one name in its country that declares it
PORTFOLIO_METHOD = "portfolio-2"  # a ministry and its renamed successor, by portfolio (guide rule 5)
RULE_METHODS = (EXACT_METHOD, CANONICAL_METHOD, SHORT_FORM_METHOD, PORTFOLIO_METHOD)  # no match weight
SPLINK_METHOD = "splink-2"

# A domestic public body: named only in domestic roles, with one of these words. Two such records tied to
# different countries cannot be the same organisation ("Ministry of Finance and Planning" in Rwanda and in
# Tanzania), whatever their names (D-010). International bodies recur across countries and are not affected.
DOMESTIC_ROLES = frozenset({"borrower", "implementing", "accountable"})
PUBLIC_BODY_WORDS = frozenset(
    {
        "ministry", "ministere", "government", "gouvernement", "republic", "republique", "municipality",
        "municipal", "city", "county", "district", "province", "provincial", "state", "national",
        "department", "directorate", "authority", "agency", "commission", "council", "office", "secretariat",
        "bureau",
    }
)  # fmt: skip


def _specific(country: str) -> bool:
    return country not in (MULTI, NONE, ANY)


@dataclass(frozen=True)
class NameRecord:
    record_id: str
    source: str  # the reporting publisher's organisation id, or "registry"
    name: str | None
    ref: str | None
    country: str  # ISO alpha-3 code, "multi", "none" or "any"
    roles: tuple[str, ...]  # participation roles the name appears in, sorted
    mentions: int
    titles: tuple[str, ...]  # up to three project titles, for the labeller
    organisation: str | None  # the registry organisation id, for registry records only

    @property
    def name_norm(self) -> str | None:
        return normalise_name(self.name) if self.name else None

    @property
    def domestic(self) -> bool:
        """Named only in domestic roles, as a public body (see PUBLIC_BODY_WORDS)."""
        norm = self.name_norm
        return (
            bool(self.roles)
            and set(self.roles) <= DOMESTIC_ROLES
            and norm is not None
            and not PUBLIC_BODY_WORDS.isdisjoint(norm.split())
        )

    @property
    def canonical(self) -> str | None:
        return canonical_name(self.name, self.roles) if self.name else None

    def features(self) -> dict[str, Any]:
        """The record as one row of the Splink input table.

        The model compares canonical names (D-013); ``frame_tokens`` are the words of version 1's core name,
        which define the evaluation frame and so must not move with the model.
        """
        canon = self.canonical
        toks = tokens(canon) if canon else []
        v1_core = normalise_name(core_name(self.name)) if self.name else None
        abbrevs = abbreviations(self.name) if self.name else []
        return {
            "unique_id": self.record_id,
            "source": self.source,
            "name_norm": self.name_norm,
            "canonical": canon,
            "core_norm": canon or None,
            "first_token": toks[0] if toks else None,
            "tokens": toks,
            "frame_tokens": tokens(v1_core) if v1_core else [],
            "abbrevs": abbrevs or None,  # none is no evidence, not evidence against a match
            "abbrev_key": abbrevs[0] if abbrevs else None,  # EM cannot block on an exploded array
            "ref": self.ref,
            "country": self.country,
            "country_key": self.country if _specific(self.country) else None,  # unknown: no evidence
            "domestic": self.domestic,
        }


def record_id(source: str, name: str | None, ref: str | None, country: str) -> str:
    key = json.dumps([source, name, ref, country], ensure_ascii=False)
    return "r-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


# The builder's exact crosswalk methods (kglab.build). Only these settle a mention before resolution. A
# mention resolved by applying clusters (graph:er, D-017) stays a record, or clusters would feed back.
CROSSWALK_METHODS = ("iati-ref-crosswalk-1", "source-crosswalk-1")

_MENTIONS = f"""
PREFIX kgl: <{KGL}>
PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT ?m ?p ?pub ?role ?name ?ref ?title (GROUP_CONCAT(DISTINCT ?a3; separator=" ") AS ?countries) WHERE {{
  ?p kgl:reportedBy ?pub ; kgl:hasParticipation ?x .
  ?x kgl:participationRole ?role ; kgl:orgMention ?m .
  FILTER NOT EXISTS {{
    ?m kgl:resolvedTo ?o ; kgl:matchMethod ?method .
    FILTER(?method IN ({", ".join(f'"{m}"' for m in CROSSWALK_METHODS)}))
  }}
  OPTIONAL {{ ?m kgl:mentionName ?name }}
  OPTIONAL {{ ?m kgl:mentionRef ?ref }}
  OPTIONAL {{ ?p dcterms:title ?title }}
  OPTIONAL {{ ?p kgl:locatedIn ?c . ?c kgl:iso3166Alpha3 ?a3 }}
}} GROUP BY ?m ?p ?pub ?role ?name ?ref ?title
"""


def _local(term: ox.NamedNode | ox.Literal | ox.BlankNode | None) -> str | None:
    if term is None:
        return None
    return term.value.rsplit("/", 1)[-1] if isinstance(term, ox.NamedNode) else term.value


def records_from_store(store: ox.Store) -> list[NameRecord]:
    """One record per distinct unresolved (publisher, name, reference, country), sorted by id."""
    groups: dict[tuple[str, str | None, str | None, str], dict[str, Any]] = {}
    result = store.query(_MENTIONS, use_default_graph_as_union=True)
    assert isinstance(result, ox.QuerySolutions)
    for row in sorted(result, key=lambda r: (str(r["m"]), str(r["title"]))):
        countries = sorted(str(_local(row["countries"]) or "").split())
        country = countries[0] if len(countries) == 1 else (MULTI if countries else NONE)
        pub = _local(row["pub"])
        assert pub is not None
        key = (pub, _local(row["name"]), _local(row["ref"]), country)
        g = groups.setdefault(key, {"roles": set(), "mentions": set(), "titles": []})
        g["roles"].add((_local(row["role"]) or "").removeprefix("role-"))
        g["mentions"].add(str(row["m"]))
        title = _local(row["title"])
        if title and title not in g["titles"] and len(g["titles"]) < 3:
            g["titles"].append(title)
    records = [
        NameRecord(
            record_id=record_id(*key),
            source=key[0],
            name=key[1],
            ref=key[2],
            country=key[3],
            roles=tuple(sorted(g["roles"])),
            mentions=len(g["mentions"]),
            titles=tuple(g["titles"]),
            organisation=None,
        )
        for key, g in groups.items()
    ]
    return sorted(records, key=lambda r: r.record_id)


def registry_records(registry: Registry) -> list[NameRecord]:
    """One record per label of each registry organisation the resolver knows (D-017: a lending window or a
    group named only by exact rules adds none, so the frozen version 2 records do not change)."""
    out = []
    for org in (o for o in registry.organisations if o.entity_resolution):
        for label in dict.fromkeys((org.label, *org.alt_labels)):
            out.append(
                NameRecord(
                    record_id=record_id(REGISTRY, label, None, ANY),
                    source=REGISTRY,
                    name=label,
                    ref=None,
                    country=ANY,
                    roles=(),
                    mentions=0,
                    titles=(),
                    organisation=org.id,
                )
            )
    return sorted(out, key=lambda r: r.record_id)


@dataclass(frozen=True)
class ScoredPair:
    left: str
    right: str
    method: str  # one of RULE_METHODS, or SPLINK_METHOD
    match_weight: float | None  # None for an exact-name pair
    match_probability: float
