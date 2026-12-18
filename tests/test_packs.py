"""The owner's verification packs (D-020; docs/PACKS.md): what they hold, what they hide, the decoys' rules,
the page that opens them, and the ingest that turns an export into ``gold-links``."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from kglab import census, enrich, packs, paths
from tests.test_labelling_tool import NODE

PAGE = (paths.REPO / "tools" / "labelling" / "pack.html").read_text(encoding="utf-8")
SCRIPT = re.search(r"<script>(.*)</script>", PAGE, re.DOTALL)
assert SCRIPT is not None
JS = SCRIPT.group(1)
TEXT = {p: (packs.PACKS_DIR / f"{p}.json").read_text(encoding="utf-8") for p in packs.PACKS}
PACK = {p: json.loads(t) for p, t in TEXT.items()}
KEY = packs.read_key()
ITEMS = {p: [i for s in PACK[p]["sittings"] for i in s["items"]] for p in packs.PACKS}
TODAY = "2026-12-20"


def entries(p: str) -> dict[str, Any]:
    out: dict[str, Any] = KEY["packs"][p]["items"]
    return out


# ------------------------------------------------------------------------------------------------- the build


def test_the_committed_packs_are_what_the_build_writes() -> None:
    assert packs.differences(packs.build()) == []


def test_the_counts_of_the_plan() -> None:
    a, b = ITEMS["pack-a"], ITEMS["pack-b"]
    assert len(a) == 115 + 15 + 7 + 7 + 10
    assert {i["kind"] for i in a[:14]} == {"pair"}  # the 14 D-019 pairs come first (F6)
    assert all(entries("pack-a")[i["id"]]["what"].startswith("D-019") for i in a[:14])
    assert len(b) == 30
    rows = sum(len(i["rows"]) + 1 for i in b)
    assert (
        rows == json.loads((packs.Sources().feasibility_dir / "anchors.json").read_text())["pack_b"]["rows"]
    )
    assert rows <= packs.ROW_CAP
    white, rest = PACK["enrichment"]["sittings"]
    assert (white["name"], rest["name"]) == ("whitelist", "random-40")
    assert len(white["items"]) == 81 + 10 and len(rest["items"]) == 40
    assert len(ITEMS["enrichment"]) <= packs.ENRICHMENT_CAP
    assert len(ITEMS["census"]) == 34 + 24 + 30 + 10
    decoys = {p: sum(e["decoy"] for e in entries(p).values()) for p in packs.PACKS}
    assert decoys == {"pack-a": 10, "enrichment": 10, "pack-b": 0, "census": 10}
    assert [(s["pack"], s["sitting"]) for s in KEY["sittings"]] == list(packs.SITTINGS)


def test_every_item_of_the_key_is_in_its_pack_and_the_pack_hashes_hold() -> None:
    for p in packs.PACKS:
        assert set(entries(p)) == {i["id"] for i in ITEMS[p]}
        assert packs.sha256(TEXT[p]) == KEY["packs"][p]["sha256"]


def test_the_stand_in_items_are_those_the_census_counts() -> None:
    standins = [e["standin"] for p in packs.PACKS for e in entries(p).values() if e.get("standin")]
    assert len(standins) == len(set(standins))
    layers = {s.split(":", 1)[0] for s in standins}
    assert layers == {"er", "anchor", "enrich", "census"}
    assert sum(s.startswith("er:") for s in standins) == 114  # 115 groups; one is two registry records alone
    assert sum(s.startswith("enrich:") for s in standins) == 121
    assert sum(s.startswith("census:") for s in standins) == 88


# ---------------------------------------------------------------------------------------------- blinding

SHOWN_FIELDS = {
    "pack",
    "version",
    "title",
    "instructions",
    "verdicts",
    "sittings",
    "name",
    "items",
    "id",
    "kind",
    "a",
    "b",
    "names",
    "reference",
    "rows",
    "ref",
    "publisher",
    "country",
    "roles",
    "mentions",
    "projects",
    "concept",
    "proposal",
    "broader",
    "projects_using_it",
    "example_projects",
    "code",
    "relation",
    "category",
    "codes_under",
    *packs.VERDICTS,
}
CENSUS_FIELDS = {
    "source",
    "project",
    "title",
    "countries",
    "approved",
    "closing",
    "status",
    "World Bank commitment",
    "sectors",
    "financing plan",
    "borrower",
    "implementing agency",
    "description",
    "operations",
    "identifier",
    "first commitment or start",
    "end (actual, else planned)",
    "commitments",
    "organisations",
}


def _keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


@pytest.mark.parametrize("pack", packs.PACKS)
def test_a_pack_shows_no_cluster_score_rater_or_decoy(pack: str) -> None:
    """D-020's blinding: no cluster id, record id, score, basis, round, confidence or reason; nothing says
    which item is a decoy or what it stands for."""
    assert set(_keys(PACK[pack])) <= SHOWN_FIELDS | CENSUS_FIELDS
    text = TEXT[pack]
    assert not re.search(r"\br-[0-9a-f]{16}\b", text), "a record id (a cluster's id is one) is shown"
    for word in (
        "decoy",
        "standin",
        "cluster",
        "match_weight",
        "probability",
        "confidence",
        "round_1",
        "basis",
    ):
        assert f'"{word}"' not in text
    ids = [i["id"] for i in ITEMS[pack]]
    assert all(re.fullmatch(rf"{packs.PREFIX[pack]}-[0-9a-f]{{10}}", i) for i in ids)


@pytest.mark.parametrize("pack", ["pack-a", "enrichment", "census"])
def test_a_decoy_has_the_fields_of_a_real_item_of_its_kind(pack: str) -> None:
    fields: dict[tuple[str, bool], set[frozenset[str]]] = {}
    for i in ITEMS[pack]:
        fields.setdefault((i["kind"], entries(pack)[i["id"]]["decoy"]), set()).add(frozenset(_keys(i)))
    for (kind, decoy), shapes in fields.items():
        if decoy:
            real = set().union(*fields[kind, False])
            assert all(s <= real for s in shapes), kind


def test_pack_b_rows_are_shuffled_and_the_reference_is_not_a_row() -> None:
    k = entries("pack-b")
    for item in ITEMS["pack-b"]:
        e = k[item["id"]]
        assert e["reference"] not in e["rows"].values()
    members_first = sum(
        1 for item in ITEMS["pack-b"] if item["rows"] and k[item["id"]]["ai"][item["rows"][0]["id"]]
    )
    assert members_first < len([i for i in ITEMS["pack-b"] if i["rows"]])  # the cluster does not lead


# ------------------------------------------------------------------------------------------------- decoys


def test_pack_a_decoys_join_two_certainly_distinct_registry_organisations_by_full_names() -> None:
    er = packs.load_er(packs.Sources())
    org_of = {
        r: er.organisation_of[c] for c, rs in er.clusters.items() for r in rs if c in er.organisation_of
    }
    for e in entries("pack-a").values():
        if not e["decoy"]:
            continue
        orgs = {org_of[r] for r in e["names"].values()}
        assert len(orgs) == 2 and frozenset(orgs) not in packs.NOT_CERTAINLY_DISTINCT
        assert all(
            any(er.records[r]["organisation"] for r in er.clusters[c])
            for c in {er.cluster_of[r] for r in e["names"].values()}
        )
        assert all(len(str(er.records[r]["name"]).split()) >= 2 for r in e["names"].values())


def test_enrichment_decoys_are_sectors_with_a_code_of_another_family_away_from_their_twin() -> None:
    tgts = enrich.read_targets(enrich.ENRICH_DIR / "targets.jsonl")
    links = {r["concept"]: r for r in enrich.read_jsonl(enrich.ENRICH_DIR / "links.jsonl")}
    order = [i["id"] for i in PACK["enrichment"]["sittings"][0]["items"]]
    for item_id, e in entries("enrichment").items():
        if not e["decoy"]:
            continue
        concept = e["what"].split()[1]
        assert concept.startswith("wb-sector-") and e["part"] == "whitelist"
        row = links[concept]
        shown = enrich.category(e["label"], tgts)
        reached = {
            enrich.category(row[k], tgts)[0]
            for k in ("label", "round_1", "round_2")
            if row[k] not in (enrich.NONE, enrich.UNSURE)
        }
        assert shown[0] in packs.DECOY_FAMILIES and shown[0] not in reached
        assert (
            e["label"].partition(":")[0] == row["label"].partition(":")[0]
        )  # same level, same relation shown
        twin = packs.opaque("enrichment", f"decision|{concept}")
        assert abs(order.index(item_id) - order.index(twin)) > packs.TWIN_GAP


def test_census_decoys_are_a_decade_apart_on_every_date_shown_and_never_candidates() -> None:
    candidates = {r["pair"] for r in packs._rows(census.CENSUS_DIR / "candidates.jsonl")}
    by_id = {i["id"]: i for i in ITEMS["census"]}
    for item_id, e in entries("census").items():
        if not e["decoy"]:
            continue
        a, b = by_id[item_id]["a"], by_id[item_id]["b"]
        assert a["source"] != b["source"]
        assert set(a["countries"]) & set(b["countries"])
        assert packs._apart(packs._dates(a), packs._dates(b))
        left, right = sorted(e["units"])
        assert census.pair_id(left, right) not in candidates


def test_ten_years_is_read_on_the_calendar() -> None:
    assert packs._decade_after(date(2012, 2, 29)) == date(2022, 2, 28)
    assert not packs._apart([date(2000, 1, 1)], [date(2010, 1, 1)])  # exactly ten years: not more
    assert packs._apart([date(2000, 1, 1)], [date(2010, 1, 2)])
    assert not packs._apart([date(2000, 1, 1), date(2009, 6, 1)], [date(2015, 1, 1)])  # an end date counts
    assert not packs._apart([], [date(2015, 1, 1)])


# ------------------------------------------------------------------------------------------------- ingest


def _line(pack: str, item: dict[str, Any], **fields: Any) -> dict[str, Any]:
    return {
        "pack": pack,
        "pack_sha256": KEY["packs"][pack]["sha256"],
        "item": item["id"],
        "note": "",
        "date": TODAY,
        "seconds": 30,
        **fields,
    }


def _first(pack: str, test: Callable[[dict[str, Any], dict[str, Any]], bool]) -> dict[str, Any]:
    return next(i for i in ITEMS[pack] if test(i, entries(pack)[i["id"]]))


def _read(tmp_path: Path, name: str) -> list[dict[str, Any]]:
    return packs._rows(tmp_path / "gold-links" / f"{name}.jsonl")


def _text(lines: list[dict[str, Any]]) -> str:
    return "".join(json.dumps(x) + "\n" for x in lines)


def _ingest(tmp_path: Path, lines: list[dict[str, Any]], **kw: Any) -> dict[str, Any]:
    return packs.ingest(_text(lines), today=TODAY, out=tmp_path / "gold-links", **kw)


def _group() -> dict[str, Any]:
    return _first("pack-a", lambda i, e: i["kind"] == "group" and not e["decoy"] and e["standin"] is not None)


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda x: {**x, "pack_sha256": "0" * 64}, "another version"),
        (lambda x: {**x, "item": "A-0000000000"}, "is not an item"),
        (lambda x: {**x, "verdict": "maybe"}, "is not a verdict"),
        (lambda x: {**x, "date": "yesterday"}, "no date"),
        (lambda x: {**x, "date": "2026-02-30"}, "no date"),
        (lambda x: {**x, "seconds": -1}, "whole number"),
        (lambda x: {**x, "verdict": "one", "ticked": ["A-0.x"]}, "are not names"),
    ],
)
def test_a_bad_line_refuses_the_whole_file(tmp_path: Path, change: Any, error: str) -> None:
    g = _group()
    good = _line("pack-a", g, verdict="one", ticked=[])
    with pytest.raises(packs.PackError, match=error):
        _ingest(
            tmp_path,
            [good, change(_line("pack-a", ITEMS["pack-a"][0], verdict="same"))]
            if error in ("another version", "is not an item", "no date", "whole number")
            else [change(good)],
        )
    assert not (tmp_path / "gold-links").exists()


def test_an_unfinished_not_one_is_kept_and_counted_unanswered(tmp_path: Path) -> None:
    """The audit's M1: the page exports a group called not one before a name is ticked (or with every name
    ticked); the ingest keeps it as the owner gave it, and it counts as unanswered: no statement, no state."""
    g, h = [i for i in ITEMS["pack-a"] if i["kind"] == "group" and not entries("pack-a")[i["id"]]["decoy"]][
        :2
    ]
    log = _ingest(
        tmp_path,
        [
            _line("pack-a", g, verdict="not-one", ticked=[]),
            _line("pack-a", h, verdict="not-one", ticked=[n["id"] for n in h["names"]]),
        ],
    )
    assert (log["answered"], log["unfinished"], log["ai"]["compared"]) == (0, 2, 0)
    kept = _read(tmp_path, "pack-a")
    assert [x["verdict"] for x in kept] == [packs.UNFINISHED] * 2
    assert sorted(len(x["ticked"]) for x in kept) == sorted([0, len(h["names"])])
    assert _read(tmp_path, "verified") == []
    assert packs.statements("pack-a", [packs.Verdict.from_row(x) for x in kept], entries("pack-a")) == []


def test_a_twice_given_item_is_refused(tmp_path: Path) -> None:
    g = _group()
    with pytest.raises(packs.PackError, match="twice"):
        _ingest(tmp_path, [_line("pack-a", g, verdict="one"), _line("pack-a", g, verdict="one")])


def test_an_anchor_needs_its_rows_or_seen(tmp_path: Path) -> None:
    full = _first("pack-b", lambda i, _e: bool(i["rows"]))
    empty = _first("pack-b", lambda i, _e: not i["rows"])
    with pytest.raises(packs.PackError, match="its verdict is 'seen'"):
        _ingest(tmp_path, [_line("pack-b", empty, rows={})])
    with pytest.raises(packs.PackError, match="needs its rows"):
        _ingest(tmp_path, [_line("pack-b", full, verdict="seen")])
    with pytest.raises(packs.PackError, match="are not rows"):
        _ingest(tmp_path, [_line("pack-b", full, rows={"B-x.y": "yes"})])


def test_the_log_counts_what_d020_and_the_trigger_need(tmp_path: Path) -> None:
    k = entries("pack-a")
    decoy = _first("pack-a", lambda _i, e: e["decoy"])
    groups = [i for i in ITEMS["pack-a"] if i["kind"] == "group" and not k[i["id"]]["decoy"]][:3]
    lines = [_line("pack-a", g, verdict="one") for g in groups]
    lines.append(_line("pack-a", decoy, verdict="not-one", ticked=[decoy["names"][0]["id"]]))
    log = _ingest(tmp_path, lines)
    assert log["answered"] == 4 and log["items"] == len(ITEMS["pack-a"])
    assert log["decoys"] == {"shown": 10, "answered": 1, "caught": 1}
    assert log["minutes"] == 2.0
    verified = [x for x in _read(tmp_path, "verified") if x["state"] == "verified"]
    assert log["trigger"]["organisation_pairs_verified"] == sum(
        len(x["records"]) * (len(x["records"]) - 1) // 2 for x in verified
    )
    assert log["ai"] == {"compared": 3, "disagree": 0}
    census_items = [
        _first("census", lambda _i, e: e["ai"] == "same"),
        _first("census", lambda _i, e: e["decoy"]),
    ]
    apart = _first("census", lambda _i, e: e["ai"] == "different" and not e["decoy"])
    log = _ingest(
        tmp_path,
        [_line("census", i, verdict="same") for i in census_items]
        + [_line("census", apart, verdict="different")],
    )
    states = {x["pack_item"]: x for x in _read(tmp_path, "verified") if x["pack"] == "census"}
    assert states[apart["id"]]["state"] == "verified"  # verified, but not a pair of the same operation
    assert log["trigger"]["project_pairs_same"] == 1 and log["decoys"]["caught"] == 0
    assert log["trigger"]["operations_formed"] == 1
    assert [
        json.loads(x)["pack"] for x in (tmp_path / "gold-links" / "log.jsonl").read_text().splitlines()
    ] == ["pack-a", "census"]


def test_verdicts_settle_as_verified_refuted_or_unverified(tmp_path: Path) -> None:
    k = entries("enrichment")
    right = _first("enrichment", lambda _i, e: not e["decoy"])
    wrong = next(i for i in ITEMS["enrichment"] if not k[i["id"]]["decoy"] and i["id"] != right["id"])
    unsure = next(
        i
        for i in ITEMS["enrichment"]
        if not k[i["id"]]["decoy"] and i["id"] not in (right["id"], wrong["id"])
    )
    _ingest(
        tmp_path,
        [
            _line("enrichment", right, verdict="correct"),
            _line("enrichment", wrong, verdict="wrong"),
            _line("enrichment", unsure, verdict="unsure"),
        ],
    )
    settled = {r["item"]: r for r in packs._rows(tmp_path / "gold-links" / "verified.jsonl")}
    assert settled[k[right["id"]]["standin"]]["state"] == "verified"
    assert settled[k[wrong["id"]]["standin"]]["state"] == "refuted"
    assert k[unsure["id"]]["standin"] not in settled  # unsure: no line, unverified (D-020)


def test_a_confirmed_miss_leaves_the_groups_it_joins_unverified(tmp_path: Path) -> None:
    """The chair's B3: a merge group the owner calls one organisation is not verified when the owner also says
    one of its records is the same as a record outside it; its mention set would be incomplete."""
    er = packs.load_er(packs.Sources())
    k = entries("pack-a")
    groups = {
        c: i
        for i in ITEMS["pack-a"]
        if i["kind"] == "group" and not k[i["id"]]["decoy"]
        for c in [er.cluster_of[next(iter(k[i["id"]]["names"].values()))]]
    }
    miss = next(
        i
        for i in ITEMS["pack-a"]
        if k[i["id"]]["what"].startswith("D-013 miss") and er.cluster_of[k[i["id"]]["records"][0]] in groups
    )
    group = groups[er.cluster_of[k[miss["id"]]["records"][0]]]
    others = [_line("pack-a", i, verdict="different") for i in _touching(group) if i["id"] != miss["id"]]
    standin = k[group["id"]]["standin"]

    def state(verdict: str | None) -> dict[str, Any]:
        lines = [_line("pack-a", group, verdict="one"), *others]
        lines += [_line("pack-a", miss, verdict=verdict)] if verdict else []
        log = _ingest(tmp_path, lines, allow_drop=True)
        line = {r["item"]: r for r in _read(tmp_path, "verified")}[standin]
        return {**line, "pairs": log["trigger"]["organisation_pairs_verified"]}

    n = len(group["names"])
    assert state("different")["state"] == "verified" and state("different")["pairs"] == n * (n - 1) // 2
    joined = state("same")
    assert joined["state"] == "unverified" and "join it to" in joined["reason"]
    assert joined["pairs"] == 0  # the audit's M2: the trigger counts only what is verified, from all packs
    for left in ("unsure", None):  # the chair's B3 and the audit's M3: a question left open, answered or not
        got = state(left)
        assert got["state"] == "unverified" and miss["id"] in got["reason"] and got["pairs"] == 0


def _touching(group: dict[str, Any]) -> list[dict[str, Any]]:
    """The pack A pairs that hold a record of ``group``."""
    k = entries("pack-a")
    mine = set(k[group["id"]]["names"].values())
    return [i for i in ITEMS["pack-a"] if i["kind"] == "pair" and set(k[i["id"]].get("records", ())) & mine]


def _anchors() -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, Any]]]:
    """Pack A's and pack B's key entries, and pack A's merge groups by record."""
    ka, kb = entries("pack-a"), entries("pack-b")
    owner = {
        r: i
        for i in ITEMS["pack-a"]
        if i["kind"] == "group" and not ka[i["id"]]["decoy"]
        for r in ka[i["id"]]["names"].values()
    }
    return ka, kb, owner


def _shown(e: dict[str, Any]) -> set[str]:
    return {e["reference"], *e["rows"].values()}


def _clean(anchor: dict[str, Any]) -> bool:
    """No pack A pair touches the anchor's records, and none of its rows is in another anchor's cluster."""
    ka, kb, _ = _anchors()
    pairs = [set(e["records"]) for e in ka.values() if "records" in e and not e["decoy"]]
    others = [packs._cluster(e) for i, e in kb.items() if i != anchor["id"]]
    shown = _shown(kb[anchor["id"]])
    return not any(p & shown for p in pairs) and not any(c & shown for c in others)


def _as_ai(anchor: dict[str, Any]) -> dict[str, str]:
    ai = entries("pack-b")[anchor["id"]]["ai"]
    return {r["id"]: "yes" if ai[r["id"]] else "no" for r in anchor["rows"]}


def _anchor_state(out: Path, anchor: dict[str, Any], rows: dict[str, str], *pack_a: dict[str, Any]) -> Any:
    if pack_a:
        packs.ingest(_text(list(pack_a)), today=TODAY, out=out)
    packs.ingest(_text([_line("pack-b", anchor, rows=rows)]), today=TODAY, out=out)
    return {r["item"]: r for r in packs._rows(out / "verified.jsonl")}[
        entries("pack-b")[anchor["id"]]["standin"]
    ]


def test_a_row_from_an_unsettled_group_leaves_its_anchor_unverified(tmp_path: Path) -> None:
    """The chair's B3: an anchor that takes one record of a pack A group, without the group's other names,
    stays unverified while that group is unanswered or unsure; settled either way, the anchor verifies."""
    ka, kb, owner = _anchors()
    anchor, row, group = next(
        (a, r, owner[kb[a["id"]]["rows"][r["id"]]])
        for a in ITEMS["pack-b"]
        if not kb[a["id"]]["several"] and _clean(a)
        for r in a["rows"]
        if kb[a["id"]]["rows"][r["id"]] in owner and len(owner[kb[a["id"]]["rows"][r["id"]]]["names"]) > 1
    )
    record = kb[anchor["id"]]["rows"][row["id"]]
    rows = {x["id"]: "yes" if x["id"] == row["id"] else "no" for x in anchor["rows"]}
    rest = [n["id"] for n in group["names"] if ka[group["id"]]["names"][n["id"]] != record]

    def state(verdict: str | None) -> Any:
        given = [_line("pack-a", group, verdict=verdict, ticked=rest if verdict == "not-one" else [])]
        return _anchor_state(tmp_path / str(verdict), anchor, rows, *(given if verdict else []))

    for unsettled in (None, "unsure"):
        got = state(unsettled)
        assert got["state"] == "unverified" and group["id"] in got["reason"], got
    assert state("not-one")["state"] == "verified"  # the owner split the row from the rest: no question open
    assert state("one")["state"] == "unverified"  # the rest of the group joins it


def test_a_group_left_open_blocks_an_anchor_that_showed_it_whole_unless_it_takes_it_whole(
    tmp_path: Path,
) -> None:
    """Unlike a pair (judged once both its records are shown), a pack A group left open counts as answered
    only when the anchor takes every name of it: the chair's B3 names "a pack A group whose other names are
    not ticked", where for a pair it says "not ticked or shown"."""
    ka, kb, owner = _anchors()
    anchor, group = next(
        (a, owner[kb[a["id"]]["rows"][r["id"]]])
        for a in ITEMS["pack-b"]
        if not kb[a["id"]]["several"] and _clean(a)
        for r in a["rows"]
        if kb[a["id"]]["rows"][r["id"]] in owner
        and len(ka[owner[kb[a["id"]]["rows"][r["id"]]]["id"]]["names"]) > 1
        and set(ka[owner[kb[a["id"]]["rows"][r["id"]]]["id"]]["names"].values()) <= _shown(kb[a["id"]])
    )
    names = set(ka[group["id"]]["names"].values())
    of = {x["id"]: kb[anchor["id"]]["rows"][x["id"]] for x in anchor["rows"]}
    first = next(x for x, rec in of.items() if rec in names)
    part = {x: "yes" if x == first else "no" for x in of}
    whole = {x: "yes" if rec in names else "no" for x, rec in of.items()}
    got = _anchor_state(tmp_path / "part", anchor, part)
    assert got["state"] == "unverified" and group["id"] in got["reason"], got
    assert _anchor_state(tmp_path / "whole", anchor, whole)["state"] == "verified"


def test_an_anchor_of_several_records_answers_to_its_own_cluster(tmp_path: Path) -> None:
    """The chair's B3: an anchor of several records stays unverified when the owner marks a record of its own
    cluster *is not* it, or calls its pack A group *not one*. Its group left unanswered holds no record the
    anchor lacks, so the anchor verifies."""
    _, kb, owner = _anchors()
    anchor = next(
        a
        for a in ITEMS["pack-b"]
        if kb[a["id"]]["several"]
        and len(a["rows"]) > 1
        and _clean(a)
        and {owner[r]["id"] for r in _shown(kb[a["id"]]) if r in owner}
        == {owner[kb[a["id"]]["reference"]]["id"]}
    )
    group = owner[kb[anchor["id"]]["reference"]]
    as_ai = _as_ai(anchor)
    member = next(r for r, x in as_ai.items() if x == "yes")
    odd = [group["names"][0]["id"]]
    assert _anchor_state(tmp_path / "a", anchor, as_ai)["state"] == "verified"
    assert (
        _anchor_state(tmp_path / "b", anchor, as_ai, _line("pack-a", group, verdict="one"))["state"]
        == "verified"
    )
    got = _anchor_state(tmp_path / "c", anchor, {**as_ai, member: "no"})
    assert got["state"] == "unverified" and "its own cluster" in got["reason"]
    got = _anchor_state(tmp_path / "d", anchor, as_ai, _line("pack-a", group, verdict="not-one", ticked=odd))
    assert got["state"] == "unverified" and "called not one" in got["reason"]


def test_an_anchor_that_takes_a_record_of_another_anchors_cluster_is_unverified(tmp_path: Path) -> None:
    """The chair's B3: a row ticked that sits in another anchor's cluster."""
    _, kb, _ = _anchors()
    anchor, row = next(
        (a, r)
        for a in ITEMS["pack-b"]
        for r in a["rows"]
        if any(kb[a["id"]]["rows"][r["id"]] in packs._cluster(e) for i, e in kb.items() if i != a["id"])
    )
    got = _anchor_state(tmp_path, anchor, {**_as_ai(anchor), row["id"]: "yes"})
    assert got["state"] == "unverified" and "the cluster of" in got["reason"]


def test_a_pair_left_open_does_not_block_an_anchor_that_judged_both_its_records(tmp_path: Path) -> None:
    """A pack A pair left open joins one of an anchor's records to one the anchor showed and the owner marked
    *is not*: the owner has answered that question there, so the anchor verifies (the chair's B3: "when the
    other record is not ticked or shown")."""
    ka, kb, owner = _anchors()
    pairs = {i: set(e["records"]) for i, e in ka.items() if "records" in e and not e["decoy"]}
    others = {i: packs._cluster(e) for i, e in kb.items()}

    def fits(a: dict[str, Any]) -> bool:
        e, mine = kb[a["id"]], packs._cluster(kb[a["id"]])
        touching = [p for p in pairs.values() if p & _shown(e)]
        return (
            bool(touching)
            and all(p <= _shown(e) for p in touching)
            and any(len(p & mine) == 1 for p in touching)
            and not any(c & _shown(e) for i, c in others.items() if i != a["id"])
            and all(owner[r]["id"] == owner[e["reference"]]["id"] for r in _shown(e) & mine if r in owner)
            and all(
                set(ka[owner[r]["id"]]["names"].values()) <= _shown(e) for r in _shown(e) - mine if r in owner
            )
        )

    anchor = next(a for a in ITEMS["pack-b"] if fits(a))
    group = owner[kb[anchor["id"]]["reference"]]
    got = _anchor_state(tmp_path, anchor, _as_ai(anchor), _line("pack-a", group, verdict="one"))
    assert got["state"] == "verified", got


def test_an_unsure_row_leaves_the_group_it_touches_unverified(tmp_path: Path) -> None:
    """A pack B row marked unsure joins a pack A group's record to a record outside it: the owner has left
    open whether the group's mention set is whole."""
    ka, kb = entries("pack-a"), entries("pack-b")
    owner = {
        r: i for i in ITEMS["pack-a"] if i["kind"] == "group" for r in ka[i["id"]].get("names", {}).values()
    }
    anchor, row = next(
        (a, r)
        for a in ITEMS["pack-b"]
        for r in a["rows"]
        if kb[a["id"]]["rows"][r["id"]] in owner
        and kb[a["id"]]["reference"] not in ka[owner[kb[a["id"]]["rows"][r["id"]]]["id"]]["names"].values()
        and not ka[owner[kb[a["id"]]["rows"][r["id"]]]["id"]]["decoy"]
        and not _touching(owner[kb[a["id"]]["rows"][r["id"]]])
    )
    group = owner[kb[anchor["id"]]["rows"][row["id"]]]
    standin = ka[group["id"]]["standin"]
    _ingest(tmp_path, [_line("pack-a", group, verdict="one")])
    assert {r["item"]: r for r in _read(tmp_path, "verified")}[standin]["state"] == "verified"
    log = _ingest(tmp_path, [_line("pack-b", anchor, rows={row["id"]: "unsure"})])
    got = {r["item"]: r for r in _read(tmp_path, "verified")}[standin]
    assert got["state"] == "unverified" and anchor["id"] in got["reason"]
    assert log["trigger"]["organisation_pairs_verified"] == 0  # the pack B ingest lowered pack A's count
    assert (log["answered"], log["unfinished"], log["rows"]) == (0, 1, {"marked": 1, "unsure": 1})


def test_a_later_export_may_not_drop_verdicts_without_saying_so(tmp_path: Path) -> None:
    a, b = ITEMS["census"][:2]
    _ingest(tmp_path, [_line("census", a, verdict="same"), _line("census", b, verdict="different")])
    with pytest.raises(packs.PackError, match="lacks 1 verdicts"):
        _ingest(tmp_path, [_line("census", a, verdict="same")])
    log = _ingest(tmp_path, [_line("census", a, verdict="different")], allow_drop=True)
    assert log["changes"] == {"added": 0, "dropped": 1, "changed": 1}


def test_only_the_packs_module_and_its_command_name_gold_links() -> None:
    """D-020: gold answers read only ``gold-links``, and no arm's dataset holds it. Until the gold step
    exists, nothing else in the code may name the folder; the gold step changes this test on purpose."""
    named = sorted(
        p.relative_to(paths.REPO).as_posix()
        for p in (paths.REPO / "src").rglob("*.py")
        if re.search(r"gold-links\b|GOLD_LINKS", p.read_text(encoding="utf-8"))
    )
    assert named == ["src/kglab/cli.py", "src/kglab/gold_dataset.py", "src/kglab/packs.py"]
    gold = (paths.REPO / "src" / "kglab" / "gold_dataset.py").read_text(encoding="utf-8")
    assert "GOLD_LINKS_DIR" not in gold and "data/gold-links" not in gold  # it names only its own graphs


# ---------------------------------------------------------------------------------------------- the page


def test_the_page_cannot_reach_the_network() -> None:
    csp = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', PAGE)
    assert csp is not None
    policy = dict(part.strip().split(" ", 1) for part in csp.group(1).split(";"))
    assert policy["default-src"] == "'none'" and policy["connect-src"] == "'none'"
    assert policy["img-src"] == "'none'" and policy["form-action"] == "'none'"
    assert not re.search(r"https?://", PAGE) and not re.search(r"\b(src|href)=", PAGE)
    for api in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "import("):
        assert api not in JS
    assert "innerHTML" not in JS  # every value goes in as text


HARNESS = """
const vm = require("vm"), fs = require("fs");
const [script, input] = process.argv.slice(2).map((p) => fs.readFileSync(p, "utf8"));
const store = {};
const ctx = { console, TextEncoder,
  localStorage: { getItem: (k) => (k in store ? store[k] : null),
                  setItem: (k, v) => { store[k] = String(v); } },
  document: { getElementById: () => ({ addEventListener() {} }), querySelectorAll: () => [],
              addEventListener() {} },
  window: { addEventListener() {} } };
vm.createContext(ctx);
vm.runInContext(script, ctx);
const out = [];
for (const call of JSON.parse(input)) {
  try { out.push({ ok: vm.runInContext(call, ctx) }); } catch (e) { out.push({ error: e.message }); }
}
process.stdout.write(JSON.stringify(out));
"""


def run_js(tmp_path: Path, *calls: str) -> list[dict[str, Any]]:
    if NODE is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the page's own code: install Node")
        pytest.skip("Node is not installed")
    (tmp_path / "page.js").write_text(JS, encoding="utf-8")
    (tmp_path / "harness.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "calls.json").write_text(json.dumps(list(calls)), encoding="utf-8")
    done = subprocess.run(  # Node, on files this test wrote
        [NODE, str(tmp_path / "harness.js"), str(tmp_path / "page.js"), str(tmp_path / "calls.json")],
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    result: list[dict[str, Any]] = json.loads(done.stdout)
    return result


def test_the_page_hashes_a_pack_as_the_key_does(tmp_path: Path) -> None:
    samples = ["", "abc", "\u00e9 \u2013 \u00fc " * 40, TEXT["enrichment"]]
    got = run_js(tmp_path, *(f"sha256Hex({json.dumps(s)})" for s in samples))
    assert [g["ok"] for g in got] == [packs.sha256(s) for s in samples]


def test_the_page_offers_the_verdicts_the_ingest_reads(tmp_path: Path) -> None:
    (got,) = run_js(
        tmp_path,
        "JSON.stringify(Object.fromEntries([...Object.entries(CHOICES), ['row', ROW_MARKS]]"
        ".map(([k, v]) => [k, v.map((c) => c[0])])))",
    )
    assert json.loads(got["ok"]) == {k: list(v) for k, v in packs.VERDICTS.items()}


def test_the_page_opens_every_committed_pack(tmp_path: Path) -> None:
    got = run_js(tmp_path, *(f"allItems(parsePack({json.dumps(TEXT[p])})).length" for p in packs.PACKS))
    assert [g.get("ok") for g in got] == [len(ITEMS[p]) for p in packs.PACKS]


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("[", "not JSON"),
        ("{}", "it needs pack"),
        (
            json.dumps(
                {
                    "pack": "x",
                    "version": "1",
                    "sittings": [{"name": "s", "items": [{"id": "a", "kind": "z"}]}],
                }
            ),
            "unknown kind",
        ),
        (
            json.dumps(
                {
                    "pack": "x",
                    "version": "1",
                    "sittings": [{"name": "s", "items": [{"id": "a", "kind": "pair"}] * 2}],
                }
            ),
            "twice",
        ),
    ],
)
def test_the_page_refuses_a_file_that_is_no_pack(tmp_path: Path, text: str, error: str) -> None:
    (got,) = run_js(tmp_path, f"parsePack({json.dumps(text)})")
    assert error in got["error"]


def test_what_the_page_exports_the_ingest_accepts_and_an_import_is_all_or_nothing(tmp_path: Path) -> None:
    sha = KEY["packs"]["pack-a"]["sha256"]
    g = _group()
    pair = ITEMS["pack-a"][0]
    done = {
        g["id"]: {
            "verdict": "not-one",
            "ticked": [g["names"][0]["id"]],
            "rows": {},
            "note": "n",
            "date": TODAY,
            "seconds": 12,
        },
        pair["id"]: {"verdict": "same", "ticked": [], "rows": {}, "note": "", "date": TODAY, "seconds": 3},
    }
    p = f"parsePack({json.dumps(TEXT['pack-a'])})"
    lines_js = f"JSON.stringify(exportLines({p}, {json.dumps(sha)}, {json.dumps(done)}))"
    bad = [{**_line("pack-a", pair, verdict="same")}, {**_line("pack-a", g, verdict="perhaps")}]
    later = [{**_line("pack-a", pair, verdict="different"), "date": "2026-12-21"}]
    exported, refused, merged = run_js(
        tmp_path,
        lines_js,
        f"mergeVerdicts({json.dumps(done)}, {json.dumps(bad)}, {p}, {json.dumps(sha)})",
        f"JSON.stringify(mergeVerdicts({json.dumps(done)}, {json.dumps(later)}, {p}, {json.dumps(sha)}))",
    )
    text = "".join(line + "\n" for line in json.loads(exported["ok"]))
    log = packs.ingest(text, today=TODAY, out=tmp_path / "gold-links")
    assert log["answered"] == 2 and log["minutes"] == 0.2
    assert "line 2: unknown verdict" in refused["error"]
    result = json.loads(merged["ok"])
    assert (result["added"], result["replaced"]) == (0, 1)
    assert result["verdicts"][pair["id"]]["verdict"] == "different"


def test_an_anchor_is_done_only_when_every_row_is_marked(tmp_path: Path) -> None:
    full = _first("pack-b", lambda i, _e: len(i["rows"]) > 1)
    empty = _first("pack-b", lambda i, _e: not i["rows"])
    ids = [r["id"] for r in full["rows"]]
    some = {"rows": {ids[0]: "yes"}}
    every = {"rows": dict.fromkeys(ids, "no")}
    got = run_js(
        tmp_path,
        *(
            f"isDone({json.dumps(it)}, {json.dumps(v)})"
            for it, v in [(full, some), (full, every), (empty, {"verdict": "seen"}), (empty, {"verdict": ""})]
        ),
    )
    assert [g["ok"] for g in got] == [False, True, True, False]


# -------------------------------------------------------------------------------- in a real browser (Chrome)

BROWSER = paths.REPO / "tools" / "labelling" / "tests" / "pack-browser.mjs"


def test_each_pack_saves_resumes_exports_part_and_ingests(tmp_path: Path) -> None:
    """Plan step 6: each pack, opened in Chrome from the file system, answered in part with the keyboard,
    exported, reloaded (its answers still there), answered further and exported again; both exports then
    ingested, in order, into a scratch ``gold-links``. CI runs the browser part in the explorer job and passes
    its exports here (``KGLAB_PACK_EXPORTS``)."""
    given = os.environ.get("KGLAB_PACK_EXPORTS")
    exports = Path(given) if given else tmp_path / "exports"
    if not given:
        playwright = paths.REPO / "site" / "node_modules" / "playwright"
        if NODE is None or not playwright.exists():
            pytest.skip("needs Node and the explorer's pinned Playwright (npm ci in site/)")
        run = subprocess.run(  # Node, on the repository's own test script
            [NODE, str(BROWSER), "--out", str(exports)],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if run.returncode == 2 and "no Chrome" in run.stderr:
            pytest.skip("no Chrome on this machine")
        assert run.returncode == 0, run.stdout + run.stderr
    out = tmp_path / "gold-links"
    for p in packs.PACKS:
        first = packs.ingest((exports / f"{p}-first.jsonl").read_text(encoding="utf-8"), today=TODAY, out=out)
        second = packs.ingest(
            (exports / f"{p}-second.jsonl").read_text(encoding="utf-8"), today=TODAY, out=out
        )
        assert second["answered"] == first["answered"] + 1, p
        assert second["changes"]["dropped"] == 0
    assert len((out / "log.jsonl").read_text(encoding="utf-8").splitlines()) == 2 * len(packs.PACKS)
    assert shutil.which("node") or given  # the page's own code ran


def test_an_anchor_is_verified_only_with_every_row_definite(tmp_path: Path) -> None:
    k = entries("pack-b")
    a, b, c = [i for i in ITEMS["pack-b"] if len(i["rows"]) > 1][:3]
    empty = _first("pack-b", lambda i, _e: not i["rows"])
    as_ai = {r["id"]: "yes" if k[a["id"]]["ai"][r["id"]] else "no" for r in a["rows"]}
    flipped = {r["id"]: "no" if k[b["id"]]["ai"][r["id"]] else "yes" for r in b["rows"]}
    some_unsure = {**{r["id"]: "no" for r in c["rows"]}, c["rows"][0]["id"]: "unsure"}
    partial = {c["rows"][0]["id"]: "no"}
    _ingest(
        tmp_path,
        [
            _line("pack-b", a, rows=as_ai),
            _line("pack-b", b, rows=flipped),
            _line("pack-b", c, rows=some_unsure),
            _line("pack-b", empty, verdict="seen"),
        ],
    )
    settled = {r["item"]: r for r in packs._rows(tmp_path / "gold-links" / "verified.jsonl")}
    assert settled[k[a["id"]]["standin"]]["as_proposed"] is True
    assert settled[k[empty["id"]]["standin"]]["records"] == [k[empty["id"]]["reference"]]
    assert k[c["id"]]["standin"] not in settled  # an unsure row: the mention set is not known
    flipped_line = settled[k[b["id"]]["standin"]]
    assert flipped_line["as_proposed"] is False or flipped_line["state"] == "unverified"
    log = _ingest(
        tmp_path,
        [
            _line("pack-b", a, rows=as_ai),
            _line("pack-b", b, rows=flipped),
            _line("pack-b", c, rows=partial),
            _line("pack-b", empty, verdict="seen"),
        ],
    )
    assert k[c["id"]]["standin"] not in {
        r["item"] for r in packs._rows(tmp_path / "gold-links" / "verified.jsonl")
    }
    assert set(log["ai_by_stratum"]) == {"several records", "one record"}


def test_a_decoy_called_one_organisation_verifies_no_pair(tmp_path: Path) -> None:
    decoy = _first("pack-a", lambda _i, e: e["decoy"])
    log = _ingest(tmp_path, [_line("pack-a", decoy, verdict="one")])
    assert log["trigger"]["organisation_pairs_verified"] == 0
    assert log["decoys"] == {"shown": 10, "answered": 1, "caught": 0}


def test_a_pack_file_that_differs_from_its_key_is_refused(tmp_path: Path) -> None:
    copy = tmp_path / "packs"
    shutil.copytree(packs.PACKS_DIR, copy)
    (copy / "census.json").write_text(
        TEXT["census"].replace('"different"', '"diferent"', 1), encoding="utf-8"
    )
    with pytest.raises(packs.PackError, match="differs from the key"):
        packs.ingest(
            _text([_line("census", ITEMS["census"][0], verdict="same")]),
            today=TODAY,
            packs_dir=copy,
            out=tmp_path / "gold-links",
        )


def test_same_statements_join_transitively() -> None:
    joined = packs._Joined([("a", "b", True), ("a", "c", True), ("d", "c", True), ("x", "y", False)])
    assert len({joined.find(r) for r in "abcd"}) == 1
    assert joined.find("x") != joined.find("y")
    assert joined.members()[joined.find("a")] == set("abcd")


def test_census_decoys_skip_candidate_pairs_and_use_no_unit_twice() -> None:
    def unit(publisher: str, n: int) -> census.Unit:
        words = frozenset({"water"})
        none: frozenset[str] = frozenset()
        return census.Unit(
            f"{publisher}:{n}", publisher, (), frozenset({"KE"}), None, "", words, none, "", none
        )

    old = [unit("worldbank", n) for n in range(22)]
    new = [unit("afdb", n) for n in range(22)]
    shown = {u.id: {"approved": "1990-01-01"} for u in old} | {u.id: {"approved": "2015-01-01"} for u in new}
    taken = {u.id for u in old[:11]}
    candidates = {census.pair_id(*sorted((a.id, b.id))) for a in old[:11] for b in new}
    decoys = packs._census_decoys([*old, *new], candidates, shown)
    used = [u.id for pair in decoys for u in pair]
    assert len(decoys) == 10 and len(used) == len(set(used))
    assert not taken & set(used)


def test_the_guide_named_items_are_the_guides_own_quotes_and_are_reported_apart(tmp_path: Path) -> None:
    """The audit's minor 2: the frozen enrichment guide gives the code for some concepts the pack judges. The
    set is what the guide quotes and the pack shows; the log reports those items on their own."""
    guide = (paths.REPO / "docs" / "ENRICHMENT_GUIDE.md").read_text(encoding="utf-8")
    quoted = set(re.findall(r'"([^"]+)"', guide))
    shown = {i["concept"]["name"] for i in ITEMS["enrichment"]}
    assert quoted & shown == packs.GUIDE_NAMED
    named = packs.guide_named(json.loads(TEXT["enrichment"]))
    k = entries("enrichment")
    assert len(named) == 11 and sum(1 for i in named if k[i]["decoy"]) == 2
    inside = next(i for i in ITEMS["enrichment"] if i["id"] in named and not k[i["id"]]["decoy"])
    outside = next(i for i in ITEMS["enrichment"] if i["id"] not in named and not k[i["id"]]["decoy"])
    log = _ingest(tmp_path, [_line("enrichment", x, verdict="correct") for x in (inside, outside)])
    assert log["ai"]["compared"] == 1 and log["named_in_guide"]["ai"]["compared"] == 1
    assert log["named_in_guide"]["items"] == 11 and log["decoys"]["shown"] == 8


@pytest.mark.parametrize(
    "text",
    [
        "not json\n",
        '{"pack": "census", "item": ["a"]}\n',
        "[1]\n",
        json.dumps({**_line("census", ITEMS["census"][0]), "item": [ITEMS["census"][0]["id"]]}) + "\n",
    ],
)
def test_a_file_that_is_not_an_export_is_refused_not_crashed_on(tmp_path: Path, text: str) -> None:
    with pytest.raises(packs.PackError):
        packs.ingest(text, today=TODAY, out=tmp_path / "gold-links")
    assert not (tmp_path / "gold-links").exists()


def test_project_pairs_that_contradict_each_other_are_left_unverified(tmp_path: Path) -> None:
    """The re-audit's N4, by the chair's B3: a project pair called *different* whose two projects the owner's
    *same* pairs join into one operation stays unverified, and so does every *same* pair of that operation;
    the trigger counts neither. The committed census pack holds such a triangle."""
    k = entries("census")
    real = [i for i in ITEMS["census"] if not k[i["id"]]["decoy"]]
    odd = next(
        i
        for i in real
        if (
            j := packs._Joined(
                (k[x["id"]]["units"][0], k[x["id"]]["units"][1], True) for x in real if x is not i
            )
        )
        and j.find(k[i["id"]]["units"][0]) == j.find(k[i["id"]]["units"][1])
    )
    rest = [i for i in real if i is not odd]
    log = _ingest(tmp_path, [_line("census", odd, verdict="different")])
    assert {x["pack_item"]: x["state"] for x in _read(tmp_path, "verified")} == {odd["id"]: "verified"}
    log = _ingest(  # an export holds every verdict given so far
        tmp_path,
        [_line("census", odd, verdict="different")] + [_line("census", i, verdict="same") for i in rest],
    )
    state = {x["pack_item"]: x for x in _read(tmp_path, "verified") if x["pack"] == "census"}
    assert state[odd["id"]]["state"] == "unverified" and "join its two projects" in state[odd["id"]]["reason"]
    joined = packs._Joined((k[i["id"]]["units"][0], k[i["id"]]["units"][1], True) for i in rest)
    root = joined.find(k[odd["id"]]["units"][0])
    inside = {i["id"] for i in rest if joined.find(k[i["id"]]["units"][0]) == root}
    assert inside and all(
        state[i]["state"] == "unverified" and odd["id"] in state[i]["reason"] for i in inside
    )
    assert all(state[i["id"]]["state"] == "verified" for i in rest if i["id"] not in inside)
    assert log["trigger"]["project_pairs_same"] == len(rest) - len(inside)
