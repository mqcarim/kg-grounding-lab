"""Organisation entity resolution (decisions D-007 and D-010): name records, a Splink model, gold candidates.

The unit of resolution is a **name record**: one distinct (publisher, name, IATI reference, country) among the
organisation mentions that the exact rules of D-009 left unresolved, plus one record per label of each
registry organisation, so a cluster that reaches a registry record resolves to that organisation. A record
keeps how many mentions it stands for and up to three of their project titles, as context for labelling.

Everything here except :func:`train` is plain Python and needs no Splink; :func:`train` imports Splink
lazily (the ``er`` dependency group), so ``kglab all`` never needs it.

The gold-set candidates are sampled from the model's scored pairs by match-weight stratum, plus pairs the
blocking rules never compared but that share a word, so recall is not judged only where the model looked.
The labeller sees the pairs in a random order, with left and right shuffled and **no score**: each pair's
stratum and inclusion probability are written to a separate design file, used only to weight the evaluation.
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
CLUSTER_THRESHOLD = 0.95  # match probability, fixed before any label is seen (D-010)
# Match-weight strata for sampling candidates (log2 Bayes factor); the last is open-ended.
STRATA = (-math.inf, -5.0, 0.0, 5.0, 10.0, math.inf)
PER_STRATUM = 64
OUTSIDE_BLOCKING = 40

# A domestic public body: named only in domestic roles, with one of these words. Two such records tied to
# different countries cannot be the same organisation ("Ministry of Finance and Planning" in Rwanda and in
# Tanzania), whatever their names (D-010). International bodies recur across countries and are not affected.
DOMESTIC_ROLES = frozenset({"borrower", "implementing", "accountable"})
PUBLIC_BODY_WORDS = frozenset(
    {
        "ministry", "ministere", "government", "gouvernement", "republic", "republique", "municipality",
        "municipal", "city", "county", "district", "province", "provincial", "state", "national",
        "department",
        "directorate", "authority", "agency", "commission", "council", "office", "secretariat", "bureau",
    }
)  # fmt: skip
STOPWORDS = frozenset({"of", "and", "the", "for", "in", "on", "de", "la", "le", "du", "des", "et", "d", "l"})
_PAREN = re.compile(r"\(([^()]{2,12})\)")
_LETTERS = re.compile(r"[^A-Za-z]")


# ------------------------------------------------------------------------------------------------ names


def normalise_name(name: str) -> str:
    """Case-folded, accents removed, ``&`` read as ``and``, punctuation to spaces, a leading "the" dropped."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[\W_]+", " ", text.replace("&", " and ")).strip()
    return text.removeprefix("the ")


def tokens(normalised: str) -> list[str]:
    """The significant words of a normalised name, in order, without repeats."""
    return list(dict.fromkeys(t for t in normalised.split() if t not in STOPWORDS))


def abbreviations(name: str) -> list[str]:
    """Upper-case short forms a name carries or implies, for blocking and comparison.

    * a parenthesised short form, if it spells the initials of the words before it or is written in capitals
      in the source ("Nordic Development Fund (Ndf)" gives NDF; "Company (Pvt)" gives nothing);
    * a name that is one word with two or more capitals ("KfW", "NEPRA");
    * the initials of a name of three or more significant words ("Kenya Power and Lighting Company":
      KPLC).
    """
    out: list[str] = []
    match = _PAREN.search(name)
    head = name[: match.start()] if match else name
    initials = "".join(t[0] for t in tokens(normalise_name(head))).upper()
    if match:
        inner = match.group(1).strip()
        letters = _LETTERS.sub("", inner).upper()
        if 2 <= len(letters) <= 10 and (letters == initials or inner == inner.upper()):
            out.append(letters)
    words = name.split()
    if len(words) == 1 and sum(c.isupper() for c in name) >= 2 and 2 <= len(_LETTERS.sub("", name)) <= 10:
        out.append(_LETTERS.sub("", name).upper())
    if len(initials) >= 3:
        out.append(initials)
    return list(dict.fromkeys(out))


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

    def features(self) -> dict[str, Any]:
        """The record as one row of the Splink input table."""
        norm = self.name_norm
        toks = tokens(norm) if norm else []
        return {
            "unique_id": self.record_id,
            "source": self.source,
            "name_norm": norm,
            "first_token": toks[0] if toks else None,
            "tokens": toks,
            "abbrevs": abbreviations(self.name) if self.name else [],
            "ref": self.ref,
            "country": self.country,
            "domestic": self.domestic,
        }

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
        role = _local(row["role"])
        g["roles"].add((role or "").removeprefix("role-"))
        mention = str(row["m"])
        g["mentions"].add(mention)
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


# ------------------------------------------------------------------------------------------------ model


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


@dataclass(frozen=True)
class ScoredPair:
    left: str
    right: str
    match_weight: float
    match_probability: float


def train(records: Sequence[NameRecord], model_path: Path) -> list[ScoredPair]:
    """Fit the Splink model (written to ``model_path``) and score every pair the blocking rules generate."""
    import splink.comparison_library as cl  # noqa: PLC0415 - the er dependency group only
    from splink import DuckDBAPI, Linker, SettingsCreator, block_on  # noqa: PLC0415

    rows = [r.features() for r in records]
    db = DuckDBAPI()
    settings = SettingsCreator(
        link_type="dedupe_only",
        unique_id_column_name="unique_id",
        comparisons=[
            cl.JaroWinklerAtThresholds("name_norm", [0.95, 0.88, 0.75]),
            cl.ArrayIntersectAtSizes("tokens", [3, 2, 1]),
            cl.ArrayIntersectAtSizes("abbrevs", [1]),
            cl.ExactMatch("ref"),
            cl.ExactMatch("country"),
        ],
        blocking_rules_to_generate_predictions=blocking_rules(block_on),
        retain_intermediate_calculation_columns=False,
    )
    linker = Linker(db.register(rows), settings)
    linker.training.estimate_probability_two_random_records_match([block_on("name_norm")], recall=0.6)
    linker.training.estimate_u_using_random_sampling(max_pairs=2_000_000, seed=SEED)
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("country"))
    linker.training.estimate_parameters_using_expectation_maximisation(block_on("first_token"))
    linker.misc.save_model_to_json(str(model_path), overwrite=True)
    stabilise_model(model_path)
    predictions = linker.inference.predict()
    features = {r.record_id: r.features() for r in records}
    pairs = []
    for p in predictions.as_record_list():
        left, right = sorted((str(p["unique_id_l"]), str(p["unique_id_r"])))
        if not comparable(features[left], features[right]):
            continue
        weight, probability = round(float(p["match_weight"]), 6), round(float(p["match_probability"]), 6)
        pairs.append(ScoredPair(left, right, weight, probability))
    return sorted(pairs, key=lambda s: (s.left, s.right))


def blocking_rules(block_on: Any) -> list[Any]:
    """Pairs compared by the model: same country and first word; a shared short form; same name; same ref."""
    return [
        block_on("country", "first_token"),
        block_on("abbrevs", arrays_to_explode=["abbrevs"]),
        block_on("name_norm"),
        block_on("ref"),
    ]


def _specific(country: str) -> bool:
    return country not in (MULTI, NONE, ANY)


def comparable(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """False for two domestic public bodies of different countries: they are never the same organisation."""
    return not (
        a["domestic"] and b["domestic"] and _specific(a["country"]) and _specific(b["country"])
        and a["country"] != b["country"]
    )  # fmt: skip


def compared(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether the model scores a pair: the blocking rules generate it and it is comparable."""
    return blocked(a, b) and comparable(a, b)


def blocked(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether the blocking rules compare two records (the plain-Python twin of :func:`blocking_rules`)."""
    if a["country"] == b["country"] and a["first_token"] is not None and a["first_token"] == b["first_token"]:
        return True
    if set(a["abbrevs"]) & set(b["abbrevs"]):
        return True
    if a["name_norm"] is not None and a["name_norm"] == b["name_norm"]:
        return True
    return a["ref"] is not None and a["ref"] == b["ref"]


# ------------------------------------------------------------------------------------------------ clusters


def clusters(record_ids: Iterable[str], pairs: Iterable[ScoredPair], threshold: float) -> dict[str, str]:
    """Connected components of the pairs at or above ``threshold``; each cluster is named by its least id."""
    parent = {r: r for r in record_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        if p.match_probability >= threshold:
            a, b = find(p.left), find(p.right)
            if a != b:
                parent[max(a, b)] = min(a, b)
    return {r: find(r) for r in sorted(parent)}


# ------------------------------------------------------------------------------------------------ candidates


@dataclass(frozen=True)
class Candidate:
    pair_id: str
    left: str
    right: str
    stratum: str  # "w<lo>..<hi>" for a match-weight stratum, or "outside-blocking"
    stratum_size: int  # pairs in the stratum
    sampled: int  # pairs drawn from it
    match_weight: float | None  # None for pairs outside blocking

    @property
    def inclusion_probability(self) -> float:
        return self.sampled / self.stratum_size


def _stratum(weight: float) -> str:
    for lo, hi in pairwise(STRATA):
        if lo <= weight < hi:
            return f"w{lo:g}..{hi:g}"
    raise AssertionError(weight)  # pragma: no cover - the strata cover every float


def _pair_id(left: str, right: str) -> str:
    return "p-" + hashlib.sha256(f"{left}|{right}".encode()).hexdigest()[:12]


def sample_candidates(
    records: Sequence[NameRecord],
    pairs: Sequence[ScoredPair],
    *,
    per_stratum: int = PER_STRATUM,
    outside: int = OUTSIDE_BLOCKING,
    seed: int = SEED,
) -> list[Candidate]:
    """A stratified sample of record pairs to label, reproducible from the seed."""
    rng = random.Random(seed)
    by_stratum: dict[str, list[ScoredPair]] = defaultdict(list)
    for p in sorted(pairs, key=lambda s: (s.left, s.right)):
        by_stratum[_stratum(p.match_weight)].append(p)
    out: list[Candidate] = []
    for name in sorted(by_stratum):
        members = by_stratum[name]
        drawn = rng.sample(members, min(per_stratum, len(members)))
        out += [
            Candidate(
                _pair_id(p.left, p.right), p.left, p.right, name, len(members), len(drawn), p.match_weight
            )
            for p in drawn
        ]
    features = {r.record_id: r.features() for r in records}
    scored = {(p.left, p.right) for p in pairs}
    unblocked = [
        (a, b)
        for a, b in combinations(sorted(features), 2)
        if (a, b) not in scored
        and not compared(features[a], features[b])
        and set(features[a]["tokens"]) & set(features[b]["tokens"])
    ]
    drawn_out = rng.sample(unblocked, min(outside, len(unblocked)))
    out += [
        Candidate(_pair_id(a, b), a, b, "outside-blocking", len(unblocked), len(drawn_out), None)
        for a, b in drawn_out
    ]
    return out


def labelling_file(
    candidates: Sequence[Candidate], records: Sequence[NameRecord], seed: int = SEED
) -> list[dict[str, Any]]:
    """What the labeller sees: each pair's two records, in a random order, sides shuffled, with no score."""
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

    rows = []
    for c in candidates:
        a, b = (c.left, c.right) if rng.random() < 0.5 else (c.right, c.left)
        rows.append({"pair_id": c.pair_id, "a": side(a), "b": side(b)})
    rng.shuffle(rows)
    return rows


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


# ------------------------------------------------------------------------------------------------ the run

Trainer = Callable[[Sequence[NameRecord], Path], list[ScoredPair]]
SampleMode = Literal["none", "new", "again"]
GOLD_DIR = "gold"
CANDIDATES = "candidates.jsonl"  # what the labeller sees
DESIGN = "design.jsonl"  # each pair's stratum and inclusion probability; never shown to the labeller
LABELS = "labels.jsonl"  # the owner's labels, exported by the labelling tool


class FrozenSampleError(RuntimeError):
    """The gold candidates exist (or are labelled) and would be redrawn."""


def run(
    store: ox.Store,
    registry: Registry,
    out_dir: Path | None = None,
    *,
    sample: SampleMode = "none",
    trainer: Trainer | None = None,
) -> dict[str, Any]:
    """Records, model, scored pairs and clusters into ``out_dir``; with ``sample``, the gold candidates too.

    The candidates are frozen once drawn: ``sample="new"`` refuses to replace them, ``sample="again"`` draws
    them again, and both are refused once labels exist.
    """
    out_dir = out_dir or ER_DIR
    gold = out_dir / GOLD_DIR
    if sample == "new" and (gold / CANDIDATES).exists():
        msg = f"{gold / CANDIDATES} exists: the sample is frozen (resample to draw it again)"
        raise FrozenSampleError(msg)
    if sample != "none" and (gold / LABELS).exists():
        msg = f"{gold / LABELS} exists: a labelled sample is never redrawn"
        raise FrozenSampleError(msg)
    records = records_from_store(store) + registry_records(registry)
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = (trainer or train)(records, out_dir / "model.json")
    found = clusters((r.record_id for r in records), pairs, CLUSTER_THRESHOLD)
    write_jsonl(out_dir / "records.jsonl", (as_row(r) for r in records))
    write_jsonl(out_dir / "pairs.jsonl", (as_row(p) for p in pairs))
    write_jsonl(out_dir / "clusters.jsonl", ({"record_id": r, "cluster": c} for r, c in found.items()))
    sizes = Counter(found.values())
    summary: dict[str, Any] = {
        "records": len(records),
        "mentions": sum(r.mentions for r in records),
        "scored_pairs": len(pairs),
        "cluster_threshold": CLUSTER_THRESHOLD,
        "clusters": len(sizes),
        "records_in_clusters_of_two_or_more": sum(n for n in sizes.values() if n > 1),
    }
    if sample != "none":
        candidates = sample_candidates(records, pairs)
        write_jsonl(gold / CANDIDATES, labelling_file(candidates, records))
        write_jsonl(
            gold / DESIGN,
            ({**as_row(c), "inclusion_probability": c.inclusion_probability} for c in candidates),
        )
        summary["candidates"] = len(candidates)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return summary
