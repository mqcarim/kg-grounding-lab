"""The rules: when two records are comparable, which pairs the blocking rules compare, and the pairs
decided by rule before the model (the same canonical name, a declared short form, a ministry's portfolio).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import combinations
from typing import Any

from kglab.er.names import bare_short_form, declared_short_forms, lists_bodies, tokens
from kglab.er.records import (
    CANONICAL_METHOD,
    EXACT_METHOD,
    PORTFOLIO_METHOD,
    REGISTRY,
    SHORT_FORM_METHOD,
    NameRecord,
    ScoredPair,
    _specific,
)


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
