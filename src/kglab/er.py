"""Organisation entity resolution (decisions D-007 and D-010): name records, a model, the gold-set sample.

The unit of resolution is a **name record**: one distinct (publisher, name, IATI reference, country) among the
organisation mentions that the exact rules of D-009 left unresolved, plus one record per label of each
registry organisation, so a cluster that reaches a registry record resolves to that organisation. A record
keeps how many mentions it stands for and up to three of their project titles, as context for labelling.

Resolution has two steps:

1. **exact names** (``exact-name-1``): two records with the same normalised name are the same organisation,
   unless the cannot-link rule forbids it; the labels of one registry organisation are one organisation;
2. **Splink** (``splink-1``) scores every other pair the blocking rules generate.

Clusters are the connected components of the pairs at match probability 0.95 or more, fixed before any label.

Everything here except :func:`train` is plain Python; :func:`train` imports Splink lazily (the ``er``
dependency group), so ``kglab all`` never needs it. The gold-set sample, its labelling file and the
evaluation are in this module and :mod:`kglab.er_eval`; the method is fixed in D-010.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from itertools import combinations, pairwise
from pathlib import Path
from typing import Any, Literal

import pyoxigraph as ox

from kglab import paths
from kglab.namespaces import KGL
from kglab.organisations import Registry

ER_DIR = paths.REPO / "data" / "er"
REGISTRY = "registry"
MULTI = "multi"  # the country of a record whose projects lie in several countries
ANY = "any"  # the country of a registry record: an institution, not tied to one country
NONE = "none"  # the country of a record whose projects name no country
SEED = 20261214
SAMPLE_ID = f"er-gold-{SEED}"  # names the labelled sample; a top-up keeps it, so labels carry over
CLUSTER_THRESHOLD = 0.95  # match probability, fixed before any label is seen (D-010)
THRESHOLD_WEIGHT = math.log2(CLUSTER_THRESHOLD / (1 - CLUSTER_THRESHOLD))  # 4.25 bits
EXACT_METHOD = "exact-name-1"
SPLINK_METHOD = "splink-1"
MIN_M = 1e-6  # a model with a smaller m probability is degenerate and refused

# Strata of the sampling frame and how many pairs each gives the first draw (D-010).
WEIGHT_STRATA = (
    ("w<-5", -math.inf, -5.0),
    ("w-5..0", -5.0, 0.0),
    ("w0..t", 0.0, THRESHOLD_WEIGHT),  # t: the cluster threshold as a match weight
    ("wt..10", THRESHOLD_WEIGHT, 10.0),
    ("w>=10", 10.0, math.inf),
)
EXACT_STRATUM = "exact-name"
UNSCORED_SIMILAR = "unscored-similar"  # never scored, comparable, word Jaccard >= 0.5
UNSCORED_CANNOT_LINK = "unscored-cannot-link"  # never scored because of the cannot-link rule, Jaccard >= 0.5
UNSCORED_OTHER = "unscored-other"  # never scored, sharing at least one word
UNSCORED = (UNSCORED_SIMILAR, UNSCORED_CANNOT_LINK, UNSCORED_OTHER)
SAMPLE_SIZES: dict[str, int] = {
    **{name: 40 for name, _, _ in WEIGHT_STRATA},
    EXACT_STRATUM: 20,
    UNSCORED_SIMILAR: 40,
    UNSCORED_CANNOT_LINK: 20,
    UNSCORED_OTHER: 20,
}
TOPUP_SIZES: dict[str, int] = dict.fromkeys(SAMPLE_SIZES, 20)
SIMILAR_JACCARD = 0.5
REPEATS = 30  # pairs shown twice, blind, for intra-rater agreement
REPEAT_GAP = 100  # a repeat comes at least this many pairs after its original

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
STOPWORDS = frozenset({"of", "and", "the", "for", "in", "on", "de", "la", "le", "du", "des", "et", "d", "l"})
# "Germany: ", "Uk: ", "Ec: ": the World Bank prefixes a donor's country to its co-financier lines.
_DONOR_PREFIX = re.compile(r"^[A-Z][A-Za-z]*(?: [A-Z][A-Za-z]*)?:\s+")
_PARENS = re.compile(r"\(([^()]*)\)")
_LETTERS = re.compile(r"[^A-Za-z]")


# ------------------------------------------------------------------------------------------------ names


def normalise_name(name: str) -> str:
    """Case-folded, accents removed, ``&`` read as ``and``, punctuation to spaces, a leading "the" dropped."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[\W_]+", " ", text.replace("&", " and ")).strip()
    return text.removeprefix("the ")


def core_name(name: str) -> str:
    """The name without a donor-country prefix or parenthesised text: what the words are compared on."""
    return re.sub(r"\s+", " ", _PARENS.sub(" ", _DONOR_PREFIX.sub("", name))).strip()


def tokens(normalised: str) -> list[str]:
    """The significant words of a normalised name, in order, without repeats."""
    return list(dict.fromkeys(t for t in normalised.split() if t not in STOPWORDS))


def _subsequence(short: str, long: str) -> bool:
    it = iter(long)
    return all(c in it for c in short)


def abbreviations(name: str) -> list[str]:
    """Upper-case short forms a name carries or implies, for blocking and comparison.

    * the first word of a parenthesis, if it spells the initials of the core name, is three or more of those
      initials in order, or is written with two or more capitals ("Nordic Development Fund (Ndf)": NDF;
      "British Department For International Development (Dfid)": DFID; "(KfW - German Development Bank)": KFW;
      "Thika Power Company (Pvt)": nothing);
    * a core name of one word with two or more capitals ("KfW", "NEPRA");
    * the initials of a core name of three or more significant words ("Kenya Power and Lighting Company":
      KPLC).
    """
    core = core_name(name)
    initials = "".join(t[0] for t in tokens(normalise_name(core))).upper()
    every_word = "".join(t[0] for t in normalise_name(core).split()).upper()  # "For" counts in DFID
    out: list[str] = []
    for inner in _PARENS.findall(_DONOR_PREFIX.sub("", name)):
        first = re.split(r"[\s\-\u2013\u2014/,]+", inner.strip(), maxsplit=1)[0]  # en and em dashes too
        letters = _LETTERS.sub("", first).upper()
        if not 2 <= len(letters) <= 10:
            continue
        capitals = sum(c.isupper() for c in first) >= 2
        spelt = letters in (initials, every_word)
        if spelt or (len(letters) >= 3 and _subsequence(letters, every_word)) or capitals:
            out.append(letters)
    if (
        len(core.split()) == 1
        and sum(c.isupper() for c in core) >= 2
        and 2 <= len(_LETTERS.sub("", core)) <= 10
    ):
        out.append(_LETTERS.sub("", core).upper())
    if len(initials) >= 3:
        out.append(initials)
    return list(dict.fromkeys(out))


# Words that make a comma-separated part of a name a body in its own right (rule 4 of the labelling guide).
BODY_WORDS = frozenset(
    {
        "ministry", "department", "dept", "division", "directorate", "authority", "agency", "commission",
        "committee", "council", "office", "secretariat", "bureau", "board", "company", "corporation", "bank",
        "fund", "unit", "centre", "center", "organization", "organisation", "institute", "treasury", "cell",
        "pool", "programme", "program", "administration", "utility", "enterprise", "foundation",
        "association",
    }
)  # fmt: skip
LEGAL_FORMS = frozenset({"limited", "ltd", "llc", "jsc", "ojsc", "ojshc", "oshpc", "inc", "plc", "co"})
STATE_WORDS = frozenset({"government", "govt", "gov", "republic", "kingdom", "state"})


def _names_a_body(part: str) -> bool:
    words = set(normalise_name(_PARENS.sub(" ", part)).split())
    rest = words - LEGAL_FORMS
    if not rest:
        return False  # "Ltd", or nothing
    if rest & BODY_WORDS or words & LEGAL_FORMS:
        return True  # "Ministry of Water", "Kabeli Energy Limited"
    if words & STATE_WORDS:
        return False  # "Government of Sindh", "Republic of Rwanda": the state qualifies the body before it
    single = part.strip().split()
    return len(single) == 1 and sum(c.isupper() for c in single[0]) >= 2  # "TANESCO", "MoPM"


def lists_bodies(name: str) -> bool:
    """Whether a name lists two or more bodies, as World Bank implementing-agency fields often do.

    Parts are split on commas and semicolons outside parentheses. A part that names only the state, a
    government or a place qualifies the body before it ("Transport Department, Government of Balochistan" is
    one department), and a comma inside a ministry's portfolio does not split it ("Ministry of Transport,
    Highways and Urban Development" is one ministry). Guide rule 4 says such a name is the same only as a name
    listing exactly the same bodies; clustering joins a list only to its exact-name twins.
    """
    flat = _PARENS.sub(lambda m: m.group(0).replace(",", " ").replace(";", " "), name)
    return sum(_names_a_body(part) for part in re.split(r"[,;]", flat)) >= 2


# ------------------------------------------------------------------------------------------------ records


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

    def features(self) -> dict[str, Any]:
        """The record as one row of the Splink input table."""
        core = normalise_name(core_name(self.name)) if self.name else None
        toks = tokens(core) if core else []
        abbrevs = abbreviations(self.name) if self.name else []
        return {
            "unique_id": self.record_id,
            "source": self.source,
            "name_norm": self.name_norm,
            "core_norm": core or None,
            "first_token": toks[0] if toks else None,
            "tokens": toks,
            "abbrevs": abbrevs,
            "abbrev_key": abbrevs[0] if abbrevs else None,  # EM cannot block on an exploded array
            "ref": self.ref,
            "country": self.country,
            "domestic": self.domestic,
        }


def record_id(source: str, name: str | None, ref: str | None, country: str) -> str:
    key = json.dumps([source, name, ref, country], ensure_ascii=False)
    return "r-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


_MENTIONS = f"""
PREFIX kgl: <{KGL}>
PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT ?m ?p ?pub ?role ?name ?ref ?title (GROUP_CONCAT(DISTINCT ?a3; separator=" ") AS ?countries) WHERE {{
  ?p kgl:reportedBy ?pub ; kgl:hasParticipation ?x .
  ?x kgl:participationRole ?role ; kgl:orgMention ?m .
  FILTER NOT EXISTS {{ ?m kgl:resolvedTo ?o }}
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
    """One record per label of each registry organisation."""
    out = []
    for org in registry.organisations:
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


# ------------------------------------------------------------------------------------------------ rules


def _specific(country: str) -> bool:
    return country not in (MULTI, NONE, ANY)


def comparable(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """False for two domestic public bodies of different countries: they are never the same organisation."""
    return not (
        a["domestic"] and b["domestic"] and _specific(a["country"]) and _specific(b["country"])
        and a["country"] != b["country"]
    )  # fmt: skip


def in_frame(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether a pair is one the resolution decides: two registry records never are (they are known)."""
    return not (a["source"] == REGISTRY and b["source"] == REGISTRY)


def same_name(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["name_norm"] is not None and a["name_norm"] == b["name_norm"]


def blocked(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether the blocking rules compare two records (the plain-Python twin of :func:`blocking_rules`)."""
    if a["country"] == b["country"] and a["first_token"] is not None and a["first_token"] == b["first_token"]:
        return True
    if set(a["abbrevs"]) & set(b["abbrevs"]):
        return True
    return a["ref"] is not None and a["ref"] == b["ref"]


def scored_by_model(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether Splink scores a pair: in the frame, comparable, blocked, and not already an exact-name pair."""
    return in_frame(a, b) and comparable(a, b) and blocked(a, b) and not same_name(a, b)


def blocking_rules(block_on: Any) -> list[Any]:
    """Pairs compared by the model: same country and first word; a shared short form; the same reference."""
    return [
        block_on("country", "first_token"),
        block_on("abbrevs", arrays_to_explode=["abbrevs"]),
        block_on("ref"),
    ]


# ------------------------------------------------------------------------------------------------ model


@dataclass(frozen=True)
class ScoredPair:
    left: str
    right: str
    method: str  # EXACT_METHOD or SPLINK_METHOD
    match_weight: float | None  # None for an exact-name pair
    match_probability: float


class ModelCheckError(RuntimeError):
    """The fitted model is degenerate: it must not be used to score or to draw a sample."""


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.12g}")
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items() if k != "linker_uid"}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value


def stabilise_model(path: Path) -> None:
    """Make a saved Splink model byte-stable: drop the random linker id, round floats to 12 digits.

    EM is deterministic here up to the last bits of a float (about 1e-15), which a committed file should not
    show as a change.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(
        json.dumps(_rounded(data), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )


def check_model(model: dict[str, Any]) -> None:
    """Refuse a degenerate model (D-010).

    Every level must be trained, with an m probability of at least ``MIN_M`` (a smaller one is a veto no
    evidence can overturn). The name comparison must rank its levels: the Bayes factors fall strictly from the
    first level (above 1) until the first level that counts against a match, and every level after that counts
    against a match too. The order among those last levels is free: an acronym and its full name share no
    word, so "no shared word" may count less against a match than "one shared word". An EM fit that learnt
    "shares words" rather than "same organisation" fails this, as the first fit did (D-010).
    """
    for comparison in model["comparisons"]:
        levels = [lv for lv in comparison["comparison_levels"] if not lv.get("is_null_level")]
        name = comparison["output_column_name"]
        for lv in levels:
            if "m_probability" not in lv:  # EM never saw the level: it has no evidence to weigh
                msg = f"{name}: no m probability for '{lv['label_for_charts']}' (the level was never trained)"
                raise ModelCheckError(msg)
            if lv["m_probability"] < MIN_M:
                msg = f"{name}: m = {lv['m_probability']:.3g} for '{lv['label_for_charts']}' (below {MIN_M})"
                raise ModelCheckError(msg)
        if name == "name":
            factors = [lv["m_probability"] / lv["u_probability"] for lv in levels]
            shown = [f"{f:.3g}" for f in factors]
            against = next((i for i, f in enumerate(factors) if f < 1), None)
            if factors[0] <= 1 or against is None:
                msg = f"name: the first level must favour a match and the last oppose it: {shown}"
                raise ModelCheckError(msg)
            if any(b >= a for a, b in pairwise(factors[: against + 1])) or any(
                f >= 1 for f in factors[against:]
            ):
                msg = f"name: Bayes factors are not ranked: {shown}"
                raise ModelCheckError(msg)


def exact_name_pairs(records: Sequence[NameRecord]) -> list[ScoredPair]:
    """The deterministic step: same normalised name and comparable, or labels of one registry organisation."""
    features = [r.features() for r in records]
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in features:
        if f["name_norm"] is not None:
            by_name[f["name_norm"]].append(f)
    out = []
    for group in by_name.values():
        for a, b in combinations(group, 2):
            if in_frame(a, b) and comparable(a, b):
                left, right = sorted((a["unique_id"], b["unique_id"]))
                out.append(ScoredPair(left, right, EXACT_METHOD, None, 1.0))
    return sorted(out, key=lambda s: (s.left, s.right))


def train(records: Sequence[NameRecord], model_path: Path) -> list[ScoredPair]:
    """Fit the Splink model (written to ``model_path``, checked) and score the pairs it is responsible for."""
    import splink.comparison_level_library as cll  # noqa: PLC0415 - the er dependency group only
    import splink.comparison_library as cl  # noqa: PLC0415
    from splink import DuckDBAPI, Linker, SettingsCreator, block_on  # noqa: PLC0415

    name = cl.CustomComparison(
        output_column_name="name",
        comparison_description="the core name: identical, spelt alike, or sharing words",
        comparison_levels=[
            cll.NullLevel("core_norm"),
            cll.ExactMatchLevel("core_norm"),
            cll.JaroWinklerLevel("core_norm", 0.95),
            cll.Or(cll.JaroWinklerLevel("core_norm", 0.88), cll.ArrayIntersectLevel("tokens", 3)),
            cll.ArrayIntersectLevel("tokens", 2),
            cll.ArrayIntersectLevel("tokens", 1),
            cll.ElseLevel(),
        ],
    )
    settings = SettingsCreator(
        link_type="dedupe_only",
        unique_id_column_name="unique_id",
        comparisons=[name, cl.ArrayIntersectAtSizes("abbrevs", [1]), cl.ExactMatch("ref")],
        blocking_rules_to_generate_predictions=blocking_rules(block_on),
        retain_intermediate_calculation_columns=False,
    )
    rows = [r.features() for r in records]
    linker = Linker(DuckDBAPI().register(rows), settings)
    linker.training.estimate_probability_two_random_records_match([block_on("name_norm")], recall=0.6)
    linker.training.estimate_u_using_random_sampling(max_pairs=2_000_000, seed=SEED)
    # EM only where true matches are common, or its "match" class learns "shares words", not identity (D-010):
    # pairs sharing a short form train the name and the reference; pairs sharing a reference train the rest.
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("abbrev_key"))
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("ref"))
    linker.misc.save_model_to_json(str(model_path), overwrite=True)
    stabilise_model(model_path)
    check_model(json.loads(model_path.read_text(encoding="utf-8")))
    features = {r["unique_id"]: r for r in rows}
    pairs = []
    for p in linker.inference.predict().as_record_list():
        left, right = sorted((str(p["unique_id_l"]), str(p["unique_id_r"])))
        if not scored_by_model(features[left], features[right]):
            continue
        weight, probability = round(float(p["match_weight"]), 6), round(float(p["match_probability"]), 6)
        pairs.append(ScoredPair(left, right, SPLINK_METHOD, weight, probability))
    return sorted(pairs, key=lambda s: (s.left, s.right))


# ------------------------------------------------------------------------------------------------ clusters


def clusters(
    records: Sequence[NameRecord], pairs: Iterable[ScoredPair], threshold: float = CLUSTER_THRESHOLD
) -> dict[str, str]:
    """Clusters of the pairs at or above ``threshold``, each named by its least record id.

    Each registry organisation's labels start as one cluster. Pairs are then joined strongest first, and a
    join is refused if the merged cluster would hold two registry organisations (the registry says they
    differ) or domestic public bodies of two countries (the cannot-link rule, applied to whole clusters so
    that a chain of pairs cannot break it). Without the first check, "African Development Bank", whose
    initials are ADB, chains the African and Asian banks together. A name that lists several bodies
    (:func:`lists_bodies`) joins only records of exactly its name, or it would chain the bodies it lists.
    """
    parent = {r.record_id: r.record_id for r in records}
    orgs = {r.record_id: frozenset({r.organisation} if r.organisation is not None else ()) for r in records}
    countries = {
        r.record_id: frozenset({r.country} if r.domestic and _specific(r.country) else ()) for r in records
    }
    norm = {r.record_id: r.name_norm for r in records}
    listing = {r.record_id for r in records if r.name and lists_bodies(r.name)}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        a, b = find(x), find(y)
        if a == b or len(orgs[a] | orgs[b]) > 1 or len(countries[a] | countries[b]) > 1:
            return
        root, child = min(a, b), max(a, b)
        parent[child] = root
        orgs[root] |= orgs[child]
        countries[root] |= countries[child]

    by_org: dict[str, list[str]] = defaultdict(list)
    for r in records:
        if r.organisation is not None:
            by_org[r.organisation].append(r.record_id)
    for ids in by_org.values():
        for other in ids[1:]:
            union(ids[0], other)
    strong = [p for p in pairs if p.match_probability >= threshold]
    for p in sorted(strong, key=lambda p: (-p.match_probability, p.left, p.right)):
        if (p.left in listing or p.right in listing) and norm[p.left] != norm[p.right]:
            continue  # a list of bodies is one organisation with no single body (guide rule 4)
        union(p.left, p.right)
    return {r: find(r) for r in sorted(parent)}


# ------------------------------------------------------------------------------------------------ the sample


@dataclass(frozen=True)
class Candidate:
    pair_id: str
    left: str
    right: str
    stratum: str
    stratum_size: int  # pairs in the stratum of the frame
    match_weight: float | None  # None for exact-name and unscored pairs


def weight_stratum(weight: float) -> str:
    for name, lo, hi in WEIGHT_STRATA:
        if lo <= weight < hi:
            return name
    raise AssertionError(weight)  # pragma: no cover - the strata cover every float


def pair_id(left: str, right: str) -> str:
    return "p-" + hashlib.sha256(f"{left}|{right}".encode()).hexdigest()[:12]


def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa | sb else 0.0


def frame(
    records: Sequence[NameRecord], pairs: Sequence[ScoredPair]
) -> dict[str, list[tuple[str, str, float | None]]]:
    """Every pair the evaluation can see, by stratum: (left, right, match weight).

    Scored pairs by match weight; exact-name pairs; and pairs never scored that share a word, split by rules
    that do not depend on the model. Pairs sharing no word are outside the frame: recall is measured among
    pairs that share a word (D-010).
    """
    out: dict[str, list[tuple[str, str, float | None]]] = defaultdict(list)
    seen = set()
    for p in sorted(pairs, key=lambda s: (s.left, s.right)):
        stratum = EXACT_STRATUM if p.method == EXACT_METHOD else weight_stratum(p.match_weight or 0.0)
        out[stratum].append((p.left, p.right, p.match_weight))
        seen.add((p.left, p.right))
    features = {r.record_id: r.features() for r in records}
    for a, b in combinations(sorted(features), 2):
        fa, fb = features[a], features[b]
        if (a, b) in seen or not in_frame(fa, fb) or set(fa["tokens"]).isdisjoint(fb["tokens"]):
            continue
        similar = _jaccard(fa["tokens"], fb["tokens"]) >= SIMILAR_JACCARD
        if similar and not comparable(fa, fb):
            out[UNSCORED_CANNOT_LINK].append((a, b, None))
        elif similar:
            out[UNSCORED_SIMILAR].append((a, b, None))
        else:
            out[UNSCORED_OTHER].append((a, b, None))
    return dict(out)


def sample_candidates(
    records: Sequence[NameRecord],
    pairs: Sequence[ScoredPair],
    *,
    sizes: dict[str, int] | None = None,
    seed: int = SEED,
    exclude: frozenset[str] = frozenset(),
) -> list[Candidate]:
    """A stratified sample of the frame, without replacement, reproducible from the seed.

    ``exclude`` holds pair ids already drawn, for a top-up; a stratum's size is always its size in the frame.
    """
    sizes = SAMPLE_SIZES if sizes is None else sizes
    rng = random.Random(seed)
    out: list[Candidate] = []
    strata = frame(records, pairs)
    for name in sorted(strata):
        members = strata[name]
        eligible = [m for m in members if pair_id(m[0], m[1]) not in exclude]
        drawn = rng.sample(eligible, min(sizes.get(name, 0), len(eligible)))
        out += [Candidate(pair_id(a, b), a, b, name, len(members), w) for a, b, w in drawn]
    return out


def labelling_file(
    candidates: Sequence[Candidate],
    records: Sequence[NameRecord],
    *,
    seed: int = SEED,
    repeats: int = REPEATS,
) -> list[dict[str, Any]]:
    """What the labeller sees, in order: each pair's two records, sides shuffled, with no score.

    ``repeats`` pairs whose names differ come back once more, sides swapped, at least ``REPEAT_GAP`` pairs
    after the first showing, for intra-rater agreement.
    """
    rng = random.Random(seed + 1)
    by_id = {r.record_id: r for r in records}

    def side(rid: str) -> dict[str, Any]:
        r = by_id[rid]
        return {
            "name": r.name,
            "ref": r.ref,
            "publisher": r.source,
            "country": r.country,
            "roles": list(r.roles),
            "mentions": r.mentions,
            "projects": list(r.titles),
        }

    rows: list[dict[str, Any]] = []
    for c in candidates:
        a, b = (c.left, c.right) if rng.random() < 0.5 else (c.right, c.left)
        rows.append(
            {"sample_id": SAMPLE_ID, "pair_id": c.pair_id, "repeat": False, "a": side(a), "b": side(b)}
        )
    rng.shuffle(rows)
    n = len(rows)
    eligible = [
        i for i, row in enumerate(rows[: max(0, n - REPEAT_GAP)])
        if normalise_name(row["a"]["name"] or "") != normalise_name(row["b"]["name"] or "")
    ]  # fmt: skip
    keyed: list[tuple[float, dict[str, Any]]] = [(float(i), row) for i, row in enumerate(rows)]
    for i in sorted(rng.sample(eligible, min(repeats, len(eligible)))):
        again = {**rows[i], "repeat": True, "a": rows[i]["b"], "b": rows[i]["a"]}
        keyed.append((rng.uniform(i + REPEAT_GAP, n), again))
    return [row for _, row in sorted(keyed, key=lambda kr: kr[0])]


# ------------------------------------------------------------------------------------------------ files


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def as_row(obj: NameRecord | ScoredPair | Candidate) -> dict[str, Any]:
    row = asdict(obj)
    return {k: list(v) if isinstance(v, tuple) else v for k, v in row.items()}


def read_records(path: Path) -> list[NameRecord]:
    return [
        NameRecord(**{**r, "roles": tuple(r["roles"]), "titles": tuple(r["titles"])})
        for r in read_jsonl(path)
    ]


def read_pairs(path: Path) -> list[ScoredPair]:
    return [ScoredPair(**r) for r in read_jsonl(path)]


# ------------------------------------------------------------------------------------------------ the run

Trainer = Callable[[Sequence[NameRecord], Path], list[ScoredPair]]
SampleMode = Literal["none", "new", "again", "topup"]
GOLD_DIR = "gold"
CANDIDATES = "candidates.jsonl"  # what the labeller sees
DESIGN = "design.jsonl"  # each drawn pair's stratum and the stratum's size; never shown to the labeller
LABELS = "labels.jsonl"  # the gold labels: the labelling tool's format (D-012: two AI models agreeing)


class FrozenSampleError(RuntimeError):
    """The gold candidates exist (or are labelled) and would be redrawn, or a top-up has nothing to add to."""


def _check_sample_mode(gold: Path, sample: SampleMode) -> None:
    if sample == "new" and (gold / CANDIDATES).exists():
        msg = f"{gold / CANDIDATES} exists: the sample is frozen (resample to draw it again)"
        raise FrozenSampleError(msg)
    if sample == "again" and (gold / LABELS).exists():
        msg = f"{gold / LABELS} exists: a labelled sample is never redrawn (a top-up adds to it)"
        raise FrozenSampleError(msg)
    if sample == "topup" and not (gold / DESIGN).exists():
        msg = f"{gold / DESIGN} does not exist: there is no sample to top up"
        raise FrozenSampleError(msg)


def _design_row(c: Candidate, found: dict[str, str], draw: int) -> dict[str, Any]:
    """A drawn pair as the evaluator needs it: its stratum, and the prediction frozen at draw time."""
    return {**as_row(c), "draw": draw, "same_cluster": found[c.left] == found[c.right]}


def run(
    store: ox.Store,
    registry: Registry,
    out_dir: Path | None = None,
    *,
    sample: SampleMode = "none",
    trainer: Trainer | None = None,
) -> dict[str, Any]:
    """Records, model, pairs and clusters into ``out_dir``; and, by ``sample``, the gold candidates.

    ``"new"`` draws the sample and refuses to replace one; ``"again"`` redraws it, refused once labels exist;
    ``"topup"`` adds ``TOPUP_SIZES`` more pairs per stratum, never one already drawn, with the next seed.
    """
    out_dir = out_dir or ER_DIR
    gold = out_dir / GOLD_DIR
    _check_sample_mode(gold, sample)
    records = records_from_store(store) + registry_records(registry)
    out_dir.mkdir(parents=True, exist_ok=True)
    model_pairs = (trainer or train)(records, out_dir / "model.json")
    pairs = sorted(exact_name_pairs(records) + model_pairs, key=lambda s: (s.left, s.right))
    found = clusters(records, pairs)
    write_jsonl(out_dir / "records.jsonl", (as_row(r) for r in records))
    write_jsonl(out_dir / "pairs.jsonl", (as_row(p) for p in pairs))
    write_jsonl(out_dir / "clusters.jsonl", ({"record_id": r, "cluster": c} for r, c in found.items()))
    sizes = Counter(found.values())
    summary: dict[str, Any] = {
        "records": len(records),
        "mentions": sum(r.mentions for r in records),
        "exact_name_pairs": sum(p.method == EXACT_METHOD for p in pairs),
        "scored_pairs": sum(p.method == SPLINK_METHOD for p in pairs),
        "cluster_threshold": CLUSTER_THRESHOLD,
        "clusters": len(sizes),
        "records_in_clusters_of_two_or_more": sum(n for n in sizes.values() if n > 1),
        "frame": {name: len(m) for name, m in sorted(frame(records, pairs).items())},
    }
    if sample in ("new", "again"):
        candidates = sample_candidates(records, pairs)
        write_jsonl(gold / CANDIDATES, labelling_file(candidates, records))
        write_jsonl(gold / DESIGN, (_design_row(c, found, 1) for c in candidates))
    elif sample == "topup":
        design = read_jsonl(gold / DESIGN)
        draw = max(int(d["draw"]) for d in design) + 1
        candidates = sample_candidates(
            records,
            pairs,
            sizes=TOPUP_SIZES,
            seed=SEED + draw,
            exclude=frozenset(d["pair_id"] for d in design),
        )
        rows = read_jsonl(gold / CANDIDATES) + labelling_file(
            candidates, records, seed=SEED + draw, repeats=0
        )
        write_jsonl(gold / CANDIDATES, rows)
        write_jsonl(gold / DESIGN, [*design, *(_design_row(c, found, draw) for c in candidates)])
    if (
        gold / DESIGN
    ).exists():  # the sample on disk, whichever command drew it: the file never depends on mode
        design = read_jsonl(gold / DESIGN)
        summary["gold_sample"] = {
            "sample_id": SAMPLE_ID,
            "pairs": len(design),
            "draws": max(int(d["draw"]) for d in design),
            "shown": len(read_jsonl(gold / CANDIDATES)),
        }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return {**summary, "drawn": len(candidates)} if sample != "none" else summary
