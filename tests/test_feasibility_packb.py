"""Pack B's anchor draw (D-022 F2; D-024 Q2): the frame, the rounds, a passed turn and the row cap."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab.feasibility import packb as pb
from kglab.feasibility.draw import digest


def cluster(
    org: str, country: str, records: int = 1, mentions: int = 3, registry: bool = False
) -> pb.Cluster:
    recs = tuple(f"{org}-{i}" for i in range(records))
    return pb.Cluster(f"er/{org}", recs, frozenset({country}), mentions, registry)


def test_the_frame_is_one_study_country_three_mentions_and_no_registry_record() -> None:
    assert pb.in_frame(cluster("r-a", "KEN"))
    assert not pb.in_frame(cluster("r-b", "KEN", mentions=2))
    assert not pb.in_frame(cluster("r-c", "KEN", registry=True))
    assert not pb.in_frame(cluster("r-d", "multi"))
    assert not pb.in_frame(pb.Cluster("er/r-e", ("x", "y"), frozenset({"KEN", "UGA"}), 9, False))
    assert cluster("r-a", "KEN", records=2).several and not cluster("r-a", "KEN").several
    assert cluster("r-a", "KEN").representative == "r-a"


def _pool() -> list[pb.Cluster]:
    return [
        *(cluster(f"r-ken-s{i}", "KEN", records=2) for i in range(3)),
        *(cluster(f"r-ken-o{i}", "KEN") for i in range(2)),
        cluster("r-uga-s0", "UGA", records=3),
        *(cluster(f"r-uga-o{i}", "UGA") for i in range(3)),  # UGA: 1 several, 3 one-record
        *(cluster(f"r-kaz-o{i}", "KAZ") for i in range(2)),  # KAZ (dev) has no several-record cluster
        cluster("r-eth-s0", "ETH", records=2),
    ]


def _draw(eligible: list[str] | None = None, cap: int = 600, rows: int = 10) -> pb.PackB:
    pool = _pool()
    return pb.draw(
        pool,
        eligible=[c.organisation for c in pool] if eligible is None else eligible,
        dev_countries=["KAZ"],
        test_countries=["UGA", "KEN", "ETH"],
        rows={c.organisation: rows for c in pool},
        cap=cap,
        extra_countries=2,
    )


def test_rounds_take_dev_countries_first_and_pass_a_missing_strata_turn() -> None:
    p = _draw()
    order = [(a.round, a.country, a.several) for a in p.anchors]
    assert order[:4] == [(1, "KAZ", False), (1, "ETH", True), (1, "KEN", True), (1, "UGA", True)]
    assert order[4:] == [
        (2, "KAZ", False),
        (2, "KEN", False),
        (2, "UGA", False),
        (3, "KEN", True),
        (3, "UGA", False),
    ]
    assert (2, "ETH", True) not in order  # ETH has no cluster left in either stratum

    def first(country: str, several: bool, names: list[str], k: int) -> None:
        drawn = [a.organisation for a in p.anchors if a.country == country and a.several == several]
        assert drawn == [f"er/{r}" for r in sorted(names, key=lambda r: digest("packB", r))[:k]]

    first("KEN", True, ["r-ken-s0", "r-ken-s1", "r-ken-s2"], 2)  # by the representative record's digest
    first("KEN", False, ["r-ken-o0", "r-ken-o1"], 1)
    first("UGA", False, ["r-uga-o0", "r-uga-o1", "r-uga-o2"], 2)


def test_round_three_goes_to_the_test_countries_with_most_eligible_clusters() -> None:
    p = _draw()
    third = [(a.country, a.several) for a in p.anchors if a.round == 3]
    assert third == [("KEN", True), ("UGA", False)]  # KEN 5 and UGA 4 eligible; UGA's several are gone
    assert p.frame == len(_pool())
    assert p.frame_several == 5


def test_ineligible_clusters_are_never_drawn() -> None:
    eligible = [c.organisation for c in _pool() if not c.organisation.startswith("er/r-ken")]
    p = _draw(eligible)
    assert not [a for a in p.anchors if a.country == "KEN"]


def test_anchors_are_cut_from_the_end_until_the_rows_fit() -> None:
    whole = _draw()
    p = _draw(cap=45, rows=10)
    assert len(p.anchors) == 4
    assert p.rows == 40
    assert p.anchors + p.cut == whole.anchors
    assert _draw(cap=40, rows=10).rows == 40  # at the cap is within it


def test_load_reads_clusters_their_mentions_and_the_rows_an_owner_would_see(tmp_path: Path) -> None:
    er, labelled = tmp_path / "er", tmp_path / "gold-v2"
    er.mkdir()
    labelled.mkdir()

    def write(path: Path, rows: list[dict[str, object]]) -> None:
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    write(er / "records.jsonl", [
        {"record_id": "r-1", "country": "KEN", "mentions": 2, "organisation": None},
        {"record_id": "r-2", "country": "KEN", "mentions": 1, "organisation": None},
        {"record_id": "r-3", "country": "KEN", "mentions": 4, "organisation": None},
        {"record_id": "r-reg", "country": "any", "mentions": 0, "organisation": "afdb"},
    ])  # fmt: skip
    pairs = [("c1", "r-1"), ("c1", "r-2"), ("c3", "r-3"), ("c4", "r-reg")]
    write(er / "clusters.jsonl", [{"cluster": c, "record_id": r} for c, r in pairs])
    write(er / "pairs.jsonl", [{"left": "r-1", "right": "r-3"}])
    write(labelled / "design.jsonl", [{"pair_id": "p1", "left": "r-2", "right": "r-9"},
                                      {"pair_id": "p2", "left": "r-3", "right": "r-8"}])  # fmt: skip
    write(labelled / "labels.jsonl", [{"pair_id": "p1"}])  # p2 was drawn but never labelled
    clusters, rows = pb.load({"r-1": "er/r-1", "r-2": "er/r-1", "r-3": "er/r-3"}, pb.Sources(er, labelled))
    assert [(c.organisation, c.records, c.mentions) for c in clusters] == [
        ("er/r-1", ("r-1", "r-2"), 3),
        ("er/r-3", ("r-3",), 4),
    ]
    assert rows == {"er/r-1": 4, "er/r-3": 2}  # r-1 r-2 + r-3 (blocking) + r-9 (labelled); r-3 + r-1
    with pytest.raises(pb.PackBError, match="not one organisation"):
        pb.load({"r-1": "er/r-1", "r-2": "er/r-2", "r-3": "er/r-3"}, pb.Sources(er, labelled))
