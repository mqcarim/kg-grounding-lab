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
SAMPLE_ID = f"er-gold-{SEED}"  # version 1's labelled sample (D-010, D-012), now development data (D-013)
CLUSTER_THRESHOLD = 0.95  # match probability, fixed before any label is seen (D-010)
THRESHOLD_WEIGHT = math.log2(CLUSTER_THRESHOLD / (1 - CLUSTER_THRESHOLD))  # 4.25 bits
EXACT_METHOD = "exact-name-2"  # the same normalised name
CANONICAL_METHOD = "canonical-name-2"  # the same canonical name, written differently (D-013)
SHORT_FORM_METHOD = "short-form-2"  # a bare short form and the one name in its country that declares it
PORTFOLIO_METHOD = "portfolio-2"  # a ministry and its renamed successor, by portfolio (guide rule 5)
RULE_METHODS = (EXACT_METHOD, CANONICAL_METHOD, SHORT_FORM_METHOD, PORTFOLIO_METHOD)  # no match weight
SPLINK_METHOD = "splink-2"
MIN_M = 1e-6  # a model with a smaller m probability is degenerate and refused
SUBSET_LABEL = "every word of the shorter name, two or more, in the longer"  # a level of the name comparison

# Strata of the sampling frame and how many pairs each gives the first draw (D-010).
WEIGHT_STRATA = (
    ("w<-5", -math.inf, -5.0),
    ("w-5..0", -5.0, 0.0),
    ("w0..t", 0.0, THRESHOLD_WEIGHT),  # t: the cluster threshold as a match weight
    ("wt..10", THRESHOLD_WEIGHT, 10.0),
    ("w>=10", 10.0, math.inf),
)
EXACT_STRATUM = "exact-name"
RULE_STRATUM = "rule"  # canonical-name and short-form pairs: decided by rule, names written differently
UNSCORED_SIMILAR = "unscored-similar"  # never scored, comparable, word Jaccard >= 0.5
UNSCORED_CANNOT_LINK = "unscored-cannot-link"  # never scored because of the cannot-link rule, Jaccard >= 0.5
UNSCORED_OTHER = "unscored-other"  # never scored, sharing at least one word
UNSCORED = (UNSCORED_SIMILAR, UNSCORED_CANNOT_LINK, UNSCORED_OTHER)
SAMPLE_SIZES: dict[str, int] = {  # version 1's first draw (D-010)
    **{name: 40 for name, _, _ in WEIGHT_STRATA},
    EXACT_STRATUM: 20,
    UNSCORED_SIMILAR: 40,
    UNSCORED_CANNOT_LINK: 20,
    UNSCORED_OTHER: 20,
}
HOLDOUT_SIZES: dict[str, int] = {  # version 2's holdout draw, fixed before it (D-013)
    "w<-5": 80,
    "w-5..0": 60,
    "w0..t": 40,
    "wt..10": 60,
    "w>=10": 20,
    EXACT_STRATUM: 20,
    RULE_STRATUM: 60,
    UNSCORED_SIMILAR: 60,
    UNSCORED_CANNOT_LINK: 30,
    UNSCORED_OTHER: 30,
}
TOPUP_SIZES: dict[str, int] = dict.fromkeys(HOLDOUT_SIZES, 20)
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
    out = declared_short_forms(name)
    bare = bare_short_form(name)
    if bare is not None:
        out.append(bare)
    if len(initials) >= 3:
        out.append(initials)
    return list(dict.fromkeys(out))


def declared_short_forms(name: str) -> list[str]:
    """The short forms a name declares in parentheses (the first rule of :func:`abbreviations`)."""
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
    return list(dict.fromkeys(out))


def bare_short_form(name: str) -> str | None:
    """The name, if it is only a short form: one word with two or more capitals ("TANESCO", "KfW")."""
    core = core_name(name)
    letters = _LETTERS.sub("", core)
    if len(core.split()) == 1 and sum(c.isupper() for c in core) >= 2 and 2 <= len(letters) <= 10:
        return letters.upper()
    return None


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


# -------------------------------------------------------------------------------------------- canonical names

# Version 2 (D-013). The canonical name folds the ways of writing one organisation that labelling guide
# rules 1 and 3 say do not matter: legal forms, a short form or an aside in parentheses, "formerly ...",
# "represented by ...", and the many names of a state ("Government of the Republic of Kenya", "Kenya").
# A part that only names the state qualifies the body beside it and is dropped (rule 3). A state is recognised
# only by the names below: "Government of Sindh" is a province's government and stays as it is, and so does
# "Bank of Tanzania", whose "of Tanzania" is not a state form.
COUNTRY_NAMES: dict[str, str] = {
    "nepal": "NPL", "kenya": "KEN", "uganda": "UGA", "pakistan": "PAK", "bangladesh": "BGD",
    "ethiopia": "ETH", "tanzania": "TZA", "rwanda": "RWA", "kazakhstan": "KAZ", "uzbekistan": "UZB",
    "tajikistan": "TJK", "sri lanka": "LKA", "kyrgyz": "KGZ", "kyrgyzstan": "KGZ",
    # donor states named on co-financier lines
    "netherlands": "NLD", "united kingdom": "GBR", "uk": "GBR", "germany": "DEU", "japan": "JPN",
    "korea": "KOR", "france": "FRA", "norway": "NOR", "sweden": "SWE", "denmark": "DNK", "finland": "FIN",
    "switzerland": "CHE", "canada": "CAN", "united states": "USA", "usa": "USA", "australia": "AUS",
    "italy": "ITA", "spain": "ESP", "austria": "AUT", "belgium": "BEL", "ireland": "IRL", "china": "CHN",
    "india": "IND", "saudi arabia": "SAU", "kuwait": "KWT", "united arab emirates": "ARE", "qatar": "QAT",
    "luxembourg": "LUX", "new zealand": "NZL", "iceland": "ISL",
}  # fmt: skip
_COUNTRY_SHORT = {code: name for name, code in reversed(COUNTRY_NAMES.items())}  # the first name of each code
# Words that wrap a state's name. A prefix ends in "of"; a suffix follows the name ("Kyrgyz Republic
# Sovereign", "Tanzania, United Republic of", "Kenya Government").
STATE_PREFIXES = (
    "the", "government of", "govt of", "gov of", "federal democratic republic of",
    "democratic socialist republic of", "islamic republic of", "united republic of", "people s republic of",
    "peoples republic of", "federal republic of", "republic of", "kingdom of",
)  # fmt: skip
STATE_SUFFIXES = (
    "sovereign", "government", "republic", "republic of", "united republic of", "islamic republic of",
    "government of",
)  # fmt: skip
STATE_FORM_WORDS = frozenset({"government", "govt", "gov", "republic", "kingdom", "federal", "sovereign"})
LEGAL_PHRASES = (
    "limited liability partnership", "limited liability company", "public joint stock company",
    "open joint stock company", "closed joint stock company", "joint stock company",
    "public limited company", "private limited company", "private limited", "private ltd", "pvt ltd",
)  # fmt: skip
LEGAL_WORDS = frozenset(
    {"ltd", "limited", "llc", "llp", "jsc", "ojsc", "pjsc", "cjsc", "ojshc", "oshpc", "plc", "inc", "pvt"}
)
SPELLINGS = {
    "co": "company", "corp": "corporation", "dept": "department", "govt": "government", "gov": "government",
    "natl": "national", "intl": "international", "rep": "republic",
}  # fmt: skip
# Trailing words naming a financing instrument on a co-financier line: "Strategic Climate Fund Grant" and
# "Strategic Climate Fund Credit" are one fund; "International Finance Corporation - Syndicated Loan-Private"
# is the IFC.
INSTRUMENT_WORDS = frozenset(
    {"grant", "grants", "credit", "credits", "loan", "loans", "syndicated", "private", "parallel"}
)
_ASIDE = re.compile(
    r"^(formerly|former|previously|now|ex|acting through|represented by|under)\b", re.IGNORECASE
)
_REPRESENTED = re.compile(r"\s+(represented by|acting through)\b.*$", re.IGNORECASE)
_DONOR_LINE = re.compile(r"^([^:()]{2,40}):\s+(.+)$")
# "Switzerland, Govt. Of", "Korea, Rep Of": a state's name written inverted, read the usual way round.
_INVERTED = re.compile(
    r"^([^,:()]+),\s*((?:govt|gov|government|rep|republic|united republic|islamic republic)\.?\s+of)\b\.?"
    r"(?=\s*(?:$|[:(]))",  # only where "of" ends the state's name
    re.IGNORECASE,
)
_PART_SPLIT = re.compile(r"\s*[,;]\s*|\s+[-\u2013\u2014]\s+")  # commas, semicolons, spaced dashes
_BRACKETS = re.compile(r"[\(\[]([^()\[\]]*)[\)\]]")


def _words(text: str) -> str:
    """Normalised text with legal forms removed and common short spellings written out."""
    text = re.sub(r"\bco (financ|operat)", r"co\1", f" {normalise_name(text)} ")  # "co-financing"
    for phrase in LEGAL_PHRASES:
        text = text.replace(f" {phrase} ", " ")
    words = [SPELLINGS.get(w, w) for w in text.split() if w not in LEGAL_WORDS]
    return " ".join(words)


def _strip_state_forms(text: str) -> str:
    changed = True
    while changed and text:
        changed = False
        for prefix in STATE_PREFIXES:
            if text == prefix or text.startswith(prefix + " "):
                text, changed = text[len(prefix) :].strip(), True
        for suffix in STATE_SUFFIXES:
            if text == suffix or text.endswith(" " + suffix):
                text, changed = text[: -len(suffix)].strip(), True
    return text


def state_of(text: str) -> str | None:
    """The state a normalised name designates ("government of the republic of kenya": KEN), or None."""
    return COUNTRY_NAMES.get(_strip_state_forms(text))


def _without_state_tail(text: str) -> str:
    """A body's name without a trailing "of / under <a state, named with a state form>".

    "ministry of finance of the republic of uzbekistan" becomes "ministry of finance"; "bank of tanzania" is
    kept, because a bare country name may be part of a body's own name.
    """
    words = text.split()
    for i, word in enumerate(words[1:], start=1):
        if word not in ("of", "under"):
            continue
        tail = " ".join(words[i + 1 :])
        if STATE_FORM_WORDS & set(tail.split()) and state_of(tail) is not None:
            return " ".join(words[:i])
    return text


def _keep_aside(inner: str, name: str) -> bool:
    """Whether parenthesised text carries words of the name: not a short form, a legal form or an aside."""
    if _ASIDE.match(inner.strip()):
        return False
    if not set(_words(inner).split()) - {"private"}:
        return False  # "(Pvt.)", "(Ltd)", "(Private)"
    first = re.split(r"[\s\-\u2013\u2014/,]+", inner.strip(), maxsplit=1)[0]  # en and em dashes too
    letters = _LETTERS.sub("", first).upper()
    return not (letters and letters in abbreviations(name))


def canonical_name(name: str, roles: Iterable[str] = ()) -> str:
    """The name as version 2 compares it (D-013); ``state:<ISO3>`` for a name that designates a state.

    ``roles`` are the roles the name appears in: instrument words are dropped from a co-financier's name only.
    """
    text = _INVERTED.sub(
        lambda m: f"{m.group(2)} {m.group(1)}" if state_of(_words(m.group(1))) else m.group(0),
        _REPRESENTED.sub("", name).strip(),
    )
    while _BRACKETS.search(text):  # innermost first: "(acting through Economic Affairs Division [EAD])"
        text = _BRACKETS.sub(lambda m: f" {m.group(1)} " if _keep_aside(m.group(1), name) else " ", text)
    donor = _DONOR_LINE.match(text.strip())
    prefix = ""
    if donor and state_of(_words(donor.group(1))) is not None:
        prefix = _COUNTRY_SHORT[state_of(_words(donor.group(1))) or ""]  # rule 9: the donor stays in the name
        text = donor.group(2)
        if _words(text).startswith(prefix + " "):
            prefix = ""  # "Japan: Japan International Cooperation Agency" names the country once
    parts = [_words(p) for p in _PART_SPLIT.split(text)]
    states = [state_of(p) for p in parts]
    bodies = [
        _without_state_tail(p)
        for p, s in zip(parts, states, strict=True)
        if p and s is None and _strip_state_forms(p)
    ]
    if not bodies:
        found = {s for s in states if s is not None}
        if len(found) == 1 and not prefix:
            return f"state:{found.pop()}"
        bodies = [p for p in parts if p]
    key = " ".join(bodies).removeprefix("the ")
    # "Federal Ministry of Finance" is the country's Ministry of Finance
    if key.startswith("federal ministry "):
        key = key.removeprefix("federal ")
    if set(roles) == {"cofinancier"}:
        words = key.split()
        while len(words) > 1 and words[-1] in INSTRUMENT_WORDS:
            words.pop()
        key = " ".join(words)
    return f"{prefix} {key}".strip() if prefix else key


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


def _jaro_winkler(s1: str, s2: str) -> float:
    """Jaro-Winkler similarity, the textbook definition (prefix scale 0.1, up to four characters)."""
    if s1 == s2:
        return 1.0
    window = max(0, max(len(s1), len(s2)) // 2 - 1)
    used = [False] * len(s2)
    first: list[str] = []
    for i, c in enumerate(s1):
        for j in range(max(0, i - window), min(len(s2), i + window + 1)):
            if not used[j] and s2[j] == c:
                used[j] = True
                first.append(c)
                break
    if not first:
        return 0.0
    second = [c for j, c in enumerate(s2) if used[j]]
    transpositions = sum(x != y for x, y in zip(first, second, strict=True)) / 2
    m = len(first)
    jaro = (m / len(s1) + m / len(s2) + (m - transpositions) / m) / 3
    prefix = 0
    for x, y in zip(s1[:4], s2[:4], strict=False):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)


SIBLING_JW = 0.8  # two words this far apart are different words, not two spellings of one


def siblings(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Two names alike but for one word in the same place, and not spellings of one word: sibling bodies
    ("NUR Sherabad Solar PV" and "NUR Samarkand Solar PV"; "Roads and Highways Department" and "Roads and
    Highways Division"). They are never the same organisation (D-013)."""
    ta, tb = a["tokens"], b["tokens"]
    if len(ta) != len(tb) or len(ta) < 2:
        return False
    differ = [(x, y) for x, y in zip(ta, tb, strict=True) if x != y]
    return len(differ) == 1 and _jaro_winkler(*differ[0]) < SIBLING_JW


def comparable(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """False for two domestic public bodies of different countries, and for siblings: never the same."""
    return not (
        a["domestic"] and b["domestic"] and _specific(a["country"]) and _specific(b["country"])
        and a["country"] != b["country"]
    ) and not siblings(a, b)  # fmt: skip


def in_frame(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether a pair is one the resolution decides: two registry records never are (they are known)."""
    return not (a["source"] == REGISTRY and b["source"] == REGISTRY)


def same_name(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["name_norm"] is not None and a["name_norm"] == b["name_norm"]


def same_canonical(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["canonical"] is not None and a["canonical"] == b["canonical"]


def blocked(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether the blocking rules compare two records (the plain-Python twin of :func:`blocking_rules`)."""
    if a["country"] == b["country"] and a["first_token"] is not None and a["first_token"] == b["first_token"]:
        return True
    if set(a["abbrevs"] or ()) & set(b["abbrevs"] or ()):
        return True
    return a["ref"] is not None and a["ref"] == b["ref"]


def scored_by_model(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether Splink scores a pair: in the frame, comparable, blocked, and not decided by a name rule."""
    return in_frame(a, b) and comparable(a, b) and blocked(a, b) and not same_canonical(a, b)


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
    method: str  # one of RULE_METHODS, or SPLINK_METHOD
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

    The word-subset level (``SUBSET_LABEL``, D-013) is another kind of evidence, not a step on the similarity
    scale, so it is left out of the ranking and must only favour a match. (Its pairs are never identical: the
    same canonical name is decided by rule, before the model.)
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
            subset = [
                lv["m_probability"] / lv["u_probability"]
                for lv in levels
                if lv["label_for_charts"] == SUBSET_LABEL
            ]
            levels = [lv for lv in levels if lv["label_for_charts"] != SUBSET_LABEL]
            factors = [lv["m_probability"] / lv["u_probability"] for lv in levels]
            shown = [f"{f:.3g}" for f in factors]
            if any(f <= 1 for f in subset):
                msg = f"name: the word-subset level must favour a match: {subset}"
                raise ModelCheckError(msg)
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
    """The deterministic step: the same canonical name and comparable (D-013).

    A pair is ``exact-name-2`` when the normalised names are equal too, and ``canonical-name-2`` when only the
    canonical names are. Then :func:`short_form_pairs`.
    """
    features = [r.features() for r in records]
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in features:
        if f["canonical"] is not None:
            by_name[f["canonical"]].append(f)
    out = []
    for group in by_name.values():
        for a, b in combinations(group, 2):
            if in_frame(a, b) and comparable(a, b):
                left, right = sorted((a["unique_id"], b["unique_id"]))
                method = EXACT_METHOD if same_name(a, b) else CANONICAL_METHOD
                out.append(ScoredPair(left, right, method, None, 1.0))
    for extra in (short_form_pairs(records), portfolio_pairs(records)):
        done = {(p.left, p.right) for p in out}
        out += [p for p in extra if (p.left, p.right) not in done]
    return sorted(out, key=lambda s: (s.left, s.right))


# The words a ministry's portfolio is made of. A ministry whose name has any other word ("of the Revolutionary
# Government of Zanzibar", "Barqi Tojik") is left to the model: the rule below only reads portfolios.
PORTFOLIO_WORDS = frozenset(
    {
        "administration", "affairs", "agriculture", "architecture", "aviation", "bridges", "change",
        "child", "civil", "climate", "communal", "communication", "construction", "cooperation",
        "councils", "cultural", "culture", "development", "devolution", "ecology", "economic", "economy",
        "emergency", "energy", "environment", "environmental", "finance", "fisheries", "foreign",
        "forests", "health", "highways", "home", "housing", "industry", "infrastructure", "initiatives",
        "investment", "irrigation", "lands", "livestock", "local", "management", "mineral", "mines",
        "natural", "petroleum", "physical", "planning", "policies", "policy", "ports", "power",
        "protection", "provincial", "public", "railways", "regional", "resource", "revenue", "road",
        "rural", "sanitation", "services", "shipping", "situations", "social", "special", "stabilization",
        "supervision", "supply", "technical", "tourism", "trade", "transport", "urban", "water", "works",
        "youth",
    }
)  # fmt: skip


def portfolio(record: NameRecord) -> frozenset[str] | None:
    """The portfolio of a domestic "Ministry of ..." of one country, as a set of portfolio words, or None."""
    if not record.name or lists_bodies(record.name) or not record.domestic or not _specific(record.country):
        return None
    words = (record.canonical or "").split()
    rest = " ".join(words[2:])
    if words[:2] != ["ministry", "of"] or " of " in f" {rest} ":
        return None
    found = frozenset(
        t[:-1] if t.endswith("s") and t[:-1] in PORTFOLIO_WORDS else t for t in tokens(rest)
    )  # "communications" is "communication"
    return found if found and found <= PORTFOLIO_WORDS else None


def portfolio_pairs(records: Sequence[NameRecord]) -> list[ScoredPair]:
    """Two ministries of one country whose portfolios nest: a renamed ministry that kept its core portfolio
    (guide rule 5: "Ministry of Water" and "Ministry of Water, Irrigation and Energy").

    The nesting must be unambiguous on both sides: the larger portfolios that contain the smaller one must
    nest among themselves, and so must the smaller ones the larger one contains. Otherwise two ministries that
    stood side by side could be chained into one (Sri Lanka's "Ministry of Ports and Aviation" and
    "Ministry of Transport and Highways" both sit inside its "Ministry of Transport, Highways, Ports and
    Civil Aviation"),
    and the pair is left to the model.
    """
    by_country: dict[str, list[tuple[NameRecord, frozenset[str]]]] = defaultdict(list)
    for r in records:
        found = portfolio(r)
        if found is not None:
            by_country[r.country].append((r, found))

    def chain(sets: Iterable[frozenset[str]]) -> bool:
        return all(a <= b or b <= a for a, b in combinations(set(sets), 2))

    out = []
    for members in by_country.values():
        sets = {p for _, p in members}
        for (a, pa), (b, pb) in combinations(members, 2):
            small, large = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
            if not small <= large:
                continue
            if small != large and not (
                chain(s for s in sets if small < s) and chain(s for s in sets if s < large)
            ):
                continue
            left, right = sorted((a.record_id, b.record_id))
            out.append(ScoredPair(left, right, PORTFOLIO_METHOD, None, 1.0))
    return sorted(out, key=lambda s: (s.left, s.right))


def short_form_pairs(records: Sequence[NameRecord]) -> list[ScoredPair]:
    """A bare short form ("TANESCO") and each record of its country that declares it in parentheses
    ("Tanzania Electric Supply Company Limited (TANESCO)"), when those records share one canonical name:
    a short form two bodies of one country declare is ambiguous and links nothing (guide rule 1)."""
    features = {r.record_id: r.features() for r in records}
    declaring: dict[tuple[str, str], list[NameRecord]] = defaultdict(list)
    for r in records:
        if r.name and _specific(r.country) and not lists_bodies(r.name):  # a list declares no one body
            for form in declared_short_forms(r.name):
                declaring[(r.country, form)].append(r)
    out = []
    for r in records:
        bare = bare_short_form(r.name) if r.name and _specific(r.country) else None
        found = declaring.get((r.country, bare), []) if bare else []
        if len({d.canonical for d in found}) != 1:
            continue
        for d in found:
            a, b = features[r.record_id], features[d.record_id]
            if d.record_id != r.record_id and in_frame(a, b) and comparable(a, b):
                left, right = sorted((r.record_id, d.record_id))
                out.append(ScoredPair(left, right, SHORT_FORM_METHOD, None, 1.0))
    return sorted(set(out), key=lambda s: (s.left, s.right))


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
            cll.CustomLevel(
                "len(list_intersect(tokens_l, tokens_r)) = least(len(tokens_l), len(tokens_r))"
                " AND least(len(tokens_l), len(tokens_r)) >= 2",
                label_for_charts=SUBSET_LABEL,
            ),
            cll.Or(cll.JaroWinklerLevel("core_norm", 0.88), cll.ArrayIntersectLevel("tokens", 3)),
            cll.ArrayIntersectLevel("tokens", 2),
            cll.ArrayIntersectLevel("tokens", 1),
            cll.ElseLevel(),
        ],
    )
    settings = SettingsCreator(
        link_type="dedupe_only",
        unique_id_column_name="unique_id",
        comparisons=[
            name,
            cl.ArrayIntersectAtSizes("abbrevs", [1]),
            cl.ExactMatch("ref"),
            cl.ExactMatch("country_key"),
        ],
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
    And a pair joins no two clusters that hold siblings (:func:`siblings`), so no chain can join them.
    """
    parent = {r.record_id: r.record_id for r in records}
    orgs = {r.record_id: frozenset({r.organisation} if r.organisation is not None else ()) for r in records}
    countries = {
        r.record_id: frozenset({r.country} if r.domestic and _specific(r.country) else ()) for r in records
    }
    norm = {r.record_id: r.canonical for r in records}
    listing = {r.record_id for r in records if r.name and lists_bodies(r.name)}
    features = {r.record_id: r.features() for r in records}
    members = {r.record_id: [r.record_id] for r in records}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str, *, check_siblings: bool = True) -> None:
        a, b = find(x), find(y)
        if a == b or len(orgs[a] | orgs[b]) > 1 or len(countries[a] | countries[b]) > 1:
            return
        if check_siblings and any(siblings(features[i], features[j]) for i in members[a] for j in members[b]):
            return
        root, child = min(a, b), max(a, b)
        parent[child] = root
        orgs[root] |= orgs[child]
        countries[root] |= countries[child]
        members[root] += members.pop(child)

    by_org: dict[str, list[str]] = defaultdict(list)
    for r in records:
        if r.organisation is not None:
            by_org[r.organisation].append(r.record_id)
    for ids in by_org.values():
        for other in ids[1:]:
            union(ids[0], other, check_siblings=False)  # the registry says these labels are one organisation
    strong = [p for p in pairs if p.match_probability >= threshold]
    for p in sorted(strong, key=lambda p: (-p.match_probability, p.left, p.right)):
        if (p.left in listing or p.right in listing) and norm[p.left] != norm[p.right]:  # canonical names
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
        if p.method in RULE_METHODS:
            stratum = EXACT_STRATUM if p.method == EXACT_METHOD else RULE_STRATUM
        else:
            stratum = weight_stratum(p.match_weight or 0.0)
        out[stratum].append((p.left, p.right, p.match_weight))
        seen.add((p.left, p.right))
    features = {r.record_id: r.features() for r in records}
    for a, b in combinations(sorted(features), 2):
        fa, fb = features[a], features[b]
        if (a, b) in seen or not in_frame(fa, fb) or set(fa["frame_tokens"]).isdisjoint(fb["frame_tokens"]):
            continue
        similar = _jaccard(fa["frame_tokens"], fb["frame_tokens"]) >= SIMILAR_JACCARD
        if similar and not comparable(fa, fb):
            out[UNSCORED_CANNOT_LINK].append((a, b, None))
        elif similar:
            out[UNSCORED_SIMILAR].append((a, b, None))
        else:
            out[UNSCORED_OTHER].append((a, b, None))
    return dict(out)


def sample_candidates(  # noqa: PLR0913 - every option is keyword-only
    records: Sequence[NameRecord],
    pairs: Sequence[ScoredPair],
    *,
    sizes: dict[str, int] | None = None,
    seed: int = SEED,
    exclude: frozenset[str] = frozenset(),
    outside: frozenset[str] = frozenset(),
) -> list[Candidate]:
    """A stratified sample of the frame, without replacement, reproducible from the seed.

    ``exclude`` holds pair ids already drawn, for a top-up: they stay in the population but cannot be drawn
    again. ``outside`` holds pair ids that are not in the population at all: a holdout sample leaves out the
    development pairs (D-013). A stratum's size is its size in the population.
    """
    sizes = SAMPLE_SIZES if sizes is None else sizes
    rng = random.Random(seed)
    out: list[Candidate] = []
    strata = frame(records, pairs)
    for name in sorted(strata):
        members = [m for m in strata[name] if pair_id(m[0], m[1]) not in outside]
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
    sample_id: str = SAMPLE_ID,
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
            {"sample_id": sample_id, "pair_id": c.pair_id, "repeat": False, "a": side(a), "b": side(b)}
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


@dataclass(frozen=True)
class Sample:
    """A gold sample: its folder under ``data/er``, its id, its seed and its first draw's sizes."""

    folder: str
    sample_id: str
    seed: int
    sizes: dict[str, int]
    development: str | None  # the folder of the sample whose pairs this one leaves out of its population


V1 = Sample("gold", SAMPLE_ID, SEED, SAMPLE_SIZES, None)  # version 1's sample, development data from D-013
V2_SEED = 20261215
V2 = Sample("gold-v2", f"er-gold-v2-{V2_SEED}", V2_SEED, HOLDOUT_SIZES, V1.folder)  # the holdout (D-013)
SAMPLES = (V1, V2)
CURRENT = V2  # the sample the sampling commands draw, and the one the explorer reports
GOLD_DIR = CURRENT.folder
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
    rule_pairs = exact_name_pairs(records)
    decided = {(p.left, p.right) for p in rule_pairs}
    model_pairs = [p for p in model_pairs if (p.left, p.right) not in decided]  # a rule decided it already
    pairs = sorted(rule_pairs + model_pairs, key=lambda s: (s.left, s.right))
    found = clusters(records, pairs)
    write_jsonl(out_dir / "records.jsonl", (as_row(r) for r in records))
    write_jsonl(out_dir / "pairs.jsonl", (as_row(p) for p in pairs))
    write_jsonl(out_dir / "clusters.jsonl", ({"record_id": r, "cluster": c} for r, c in found.items()))
    sizes = Counter(found.values())
    summary: dict[str, Any] = {
        "records": len(records),
        "mentions": sum(r.mentions for r in records),
        "exact_name_pairs": sum(p.method == EXACT_METHOD for p in pairs),
        "rule_pairs": sum(p.method in RULE_METHODS and p.method != EXACT_METHOD for p in pairs),
        "scored_pairs": sum(p.method == SPLINK_METHOD for p in pairs),
        "cluster_threshold": CLUSTER_THRESHOLD,
        "clusters": len(sizes),
        "records_in_clusters_of_two_or_more": sum(n for n in sizes.values() if n > 1),
        "frame": {name: len(m) for name, m in sorted(frame(records, pairs).items())},
    }
    development = (
        frozenset(d["pair_id"] for d in read_jsonl(out_dir / CURRENT.development / DESIGN))
        if CURRENT.development and (out_dir / CURRENT.development / DESIGN).exists()
        else frozenset()
    )
    if sample in ("new", "again"):
        candidates = sample_candidates(
            records, pairs, sizes=CURRENT.sizes, seed=CURRENT.seed, outside=development
        )
        write_jsonl(
            gold / CANDIDATES,
            labelling_file(candidates, records, seed=CURRENT.seed, sample_id=CURRENT.sample_id),
        )
        write_jsonl(gold / DESIGN, (_design_row(c, found, 1) for c in candidates))
    elif sample == "topup":
        design = read_jsonl(gold / DESIGN)
        draw = max(int(d["draw"]) for d in design) + 1
        candidates = sample_candidates(
            records,
            pairs,
            sizes=TOPUP_SIZES,
            seed=CURRENT.seed + draw,
            exclude=frozenset(d["pair_id"] for d in design),
            outside=development,
        )
        rows = read_jsonl(gold / CANDIDATES) + labelling_file(
            candidates, records, seed=CURRENT.seed + draw, repeats=0, sample_id=CURRENT.sample_id
        )
        write_jsonl(gold / CANDIDATES, rows)
        write_jsonl(gold / DESIGN, [*design, *(_design_row(c, found, draw) for c in candidates)])
    for kept in SAMPLES:  # each sample on disk, whichever command drew it: the file never depends on mode
        folder = out_dir / kept.folder
        if (folder / DESIGN).exists():
            design = read_jsonl(folder / DESIGN)
            key = "gold_sample" if kept == CURRENT else f"gold_sample_{kept.folder.replace('-', '_')}"
            summary[key] = {
                "sample_id": kept.sample_id,
                "pairs": len(design),
                "draws": max(int(d["draw"]) for d in design),
                "shown": len(read_jsonl(folder / CANDIDATES)),
            }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return {**summary, "drawn": len(candidates)} if sample != "none" else summary
