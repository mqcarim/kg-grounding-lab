"""The merges page: what it groups, what evidence it shows, and that it says no merge is verified by hand."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from kglab import er, er_page


def _record(
    rid: str, name: str, *, source: str = "world-bank", mentions: int = 1, org: str | None = None
) -> dict[str, object]:
    return {
        "country": "KEN" if org is None else "any",
        "mentions": 0 if org else mentions,
        "name": name,
        "organisation": org,
        "record_id": rid,
        "ref": None,
        "roles": [] if org else ["implementing"],
        "source": "registry" if org else source,
        "titles": [],
    }


RECORDS = [
    _record("r-1", "Ministry of <Water>", mentions=5),
    _record("r-2", "Ministry of Water & Sanitation", source="afdb", mentions=2),
    _record("r-3", "Alone Agency", mentions=9),
    _record("r-4", "IDA", org="world-bank"),
    _record("r-5", "IBRD", org="world-bank"),
    _record("r-6", "A World Bank Group", mentions=1),  # sorts first by name, last by mentions
]
CLUSTERS = {"r-1": "r-1", "r-2": "r-1", "r-3": "r-3", "r-4": "r-4", "r-5": "r-4", "r-6": "r-4"}
PAIRS = [
    {"left": "r-1", "right": "r-2", "match_probability": 0.991, "match_weight": 6.8, "method": "splink-2"},
    {"left": "r-4", "right": "r-6", "match_probability": 1.0, "match_weight": None, "method": "exact-name-2"},
    {"left": "r-5", "right": "r-6", "match_probability": 0.4, "match_weight": -1.0, "method": "splink-2"},
    {"left": "r-1", "right": "r-3", "match_probability": 0.99, "match_weight": 6.0, "method": "splink-2"},
]
SUMMARY = {
    "cluster_threshold": 0.95,
    "records": len(RECORDS),
    "gold_sample": {"pairs": 225},
    "gold_sample_gold": {"pairs": 360},  # version 1's sample, kept beside the holdout
}


def _write(
    folder: Path, records: list[dict[str, object]] = RECORDS, clusters: dict[str, str] = CLUSTERS
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    rows = [{"cluster": c, "record_id": r} for r, c in clusters.items()]
    (folder / "clusters.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (folder / "pairs.jsonl").write_text("".join(json.dumps(p) + "\n" for p in PAIRS), encoding="utf-8")
    (folder / "summary.json").write_text(json.dumps(SUMMARY), encoding="utf-8")
    return folder


def test_only_groups_of_two_or_more_are_listed_largest_first(tmp_path: Path) -> None:
    groups, _ = er_page.read_groups(_write(tmp_path))
    assert [g.id for g in groups] == ["r-1", "r-4"]  # 7 mentions, then 1; the lone record is no group
    assert groups[0].title == "Ministry of <Water>"  # the name most mentions use
    assert groups[1].organisation == "world-bank"


def test_a_group_keeps_only_the_links_inside_it_at_or_above_the_threshold(tmp_path: Path) -> None:
    groups, _ = er_page.read_groups(_write(tmp_path))
    links = {g.id: [(p["left"], p["right"]) for p in g.links] for g in groups}
    # r-1/r-3 crosses groups; r-5/r-6 is below the threshold
    assert links == {"r-1": [("r-1", "r-2")], "r-4": [("r-4", "r-6")]}


def test_the_page_says_what_is_applied_before_any_group(tmp_path: Path) -> None:
    page = er_page.render(_write(tmp_path))
    banner = page.index("Applied, not verified by hand.")
    assert banner < page.index('<section class="term group"')
    assert "not yet known: it is measured on 225 labelled pairs it was not built on" in page
    assert "0.95 or more" in page and "Version 1 found" not in page  # no version 1 figures on disk
    # scripts only from the site's own files: the theme and the find box, nothing inline
    assert re.findall(r"<script[^>]*>", page) == [
        '<script src="../theme.js">',
        '<script src="../filter.js" defer>',
    ]
    assert "script-src 'self';" in page and "unsafe-inline" not in page


def _evaluation(  # noqa: PLR0913, PLR0917 - one knob for each figure the banner states
    folder: Path,
    labelled: int = 225,
    fp: float = 0.0,
    sample: er.Sample = er.CURRENT,
    recall: float = 0.4,
    unsure: int = 0,
    recall_if_same: float | None = None,
) -> None:
    head = {
        "precision": 1.0 if fp == 0 else 0.9,
        "recall": recall,
        "fp": fp,
        "precision_floor_rule_of_three": 0.93,
        "recall_floor_rule_of_three": 0.031,
        "ci95": {"precision": [0.8, 1.0], "recall": [recall - 0.15, recall + 0.2]},
        "unsure_as_same": {"recall": recall if recall_if_same is None else recall_if_same},
    }
    drawn = 225 if sample == er.CURRENT else 360
    report = {
        "pairs_drawn": drawn,
        "pairs_labelled": labelled,
        "labels": {"same": 100, "different": 116, "unsure": unsure},
        "headline_without_exact_names": head,
        "scored_strata_only": {"recall": 0.86},
    }
    (folder / sample.folder).mkdir(exist_ok=True)
    (folder / sample.folder / "evaluation.json").write_text(json.dumps(report), encoding="utf-8")


def test_the_page_states_the_measured_figures_and_who_labelled(tmp_path: Path) -> None:
    folder = _write(tmp_path)
    _evaluation(folder)
    page = er_page.render(folder)
    banner = page[page.index("Applied, not verified by hand.") : page.index('<section class="term group"')]
    assert "pairs it was not built on, labelled by two AI models, not by hand" in banner and "D-013" in banner
    assert "no merge it proposes was labelled wrong" in banner
    assert 'a heuristic floor of <span class="num">0.93</span> by the rule of three' in banner
    # D-019: scored and similar-name pairs first, then the frame with its floor, and no 95% interval
    assert 'Among the scored and similar-name pairs it finds <span class="num">86%</span>' in banner
    assert 'the point estimate is <span class="num">40%</span>' in banner
    assert 'floor of <span class="num">0.031</span>' in banner
    assert "not established at 95%" in banner
    assert "95% interval" not in banner and "D-019" not in banner
    assert "not yet known" not in banner and "Version 1" not in banner
    assert "disagreed" not in banner  # no unsure label, no bound to state
    _evaluation(folder, unsure=9, recall_if_same=0.58)
    banner = er_page.render(folder)
    disagreed = (
        'If the <span class="num">9</span> pairs the two models disagreed on are all the same organisation'
    )
    assert f'{disagreed}, it finds <span class="num">58%</span> over the frame.' in banner
    path = folder / er.CURRENT.folder / "evaluation.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    for counts in ({"same": 100}, None):  # a report written before labels were counted states no bound
        path.write_text(json.dumps({**report, "labels": counts}), encoding="utf-8")
        assert "disagreed" not in er_page.render(folder)
    _evaluation(folder, labelled=360, sample=er.V1, recall=0.23)
    banner = er_page.render(folder)
    assert 'Version 1 found <span class="num">23%</span> of the true matches' in banner
    assert banner.index('<span class="num">40%</span>') < banner.index("Version 1 found")
    assert 'Version 1 found <span class="num">23%</span> of the true matches on its own sample' in banner
    _evaluation(folder, fp=3.0)
    banner = er_page.render(folder)
    interval = '(95% interval <span class="num">0.80</span> to <span class="num">1.00</span>)'
    assert f'<span class="num">0.90</span> {interval}' in banner


def _addendum(folder: Path, **extra: object) -> None:
    report = {
        "decision": "D-019",
        "post_hoc": True,
        "pairs": 4613,
        "headline_without_exact_names": {
            "recall": 0.729,
            "clustered_ci95": {"recall": [0.604, 0.885]},
            "exact_bound": {"recall_floor": 0.62},
        },
        **extra,
    }
    (folder / er_page.ADDENDUM).mkdir(exist_ok=True)
    (folder / er_page.ADDENDUM / "evaluation.json").write_text(json.dumps(report), encoding="utf-8")


def test_the_addendum_s_figures_follow_the_frame_s(tmp_path: Path) -> None:
    folder = _write(tmp_path)
    _evaluation(folder)
    _addendum(folder)
    page = er_page.render(folder)
    banner = page[page.index("Applied, not verified by hand.") : page.index('<section class="term group"')]
    said = (
        'label <span class="num">4,613</span> more pairs: frame-wide recall is then'
        ' <span class="num">73%</span> (<span class="num">60%</span> to <span class="num">88%</span>,'
        " a bootstrap over organisations), and"
        ' at least <span class="num">62%</span> at 95%.'
    )
    assert said in banner and "D-019" in banner
    assert banner.index("not established at 95%") < banner.index("D-019")
    _evaluation(folder, unsure=9, recall_if_same=0.58)
    banner = er_page.render(folder)
    assert banner.index("not established at 95%") < banner.index("disagreed on") < banner.index("D-019")
    _addendum(folder, post_hoc=False)
    with pytest.raises(er_page.ErPageError, match="not the post-hoc addendum"):
        er_page.render(folder)


def test_figures_of_another_sample_are_refused(tmp_path: Path) -> None:
    folder = _write(tmp_path)
    _evaluation(folder, labelled=200)  # a top-up drawn, not yet labelled and scored
    with pytest.raises(er_page.ErPageError, match="label the new pairs"):
        er_page.render(folder)
    _evaluation(folder)
    _evaluation(folder, labelled=300, sample=er.V1)  # version 1's figures are checked the same way
    with pytest.raises(er_page.ErPageError, match="300 of 360"):
        er_page.render(folder)
    _evaluation(folder, labelled=360, sample=er.V1)
    path = folder / er.CURRENT.folder / "evaluation.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**report, "pairs_drawn": 200}), encoding="utf-8")  # every pair labelled, but
    with pytest.raises(er_page.ErPageError, match="225 of 200"):  # of a sample drawn before a top-up
        er_page.render(folder)


def test_each_rule_is_explained_in_words(tmp_path: Path) -> None:
    folder = _write(tmp_path)
    rules = [
        {**PAIRS[0], "match_probability": 1.0, "match_weight": None, "method": method}
        for method in (er.CANONICAL_METHOD, er.SHORT_FORM_METHOD, er.PORTFOLIO_METHOD)
    ]
    rows = [*rules, *PAIRS[1:]]
    (folder / "pairs.jsonl").write_text("".join(json.dumps(p) + "\n" for p in rows), encoding="utf-8")
    page = er_page.render(folder)
    assert "the same name once legal forms, short forms, asides and the state&#x27;s name" not in page
    for words in er_page.RULES.values():
        if words != er_page.RULES[er.EXACT_METHOD]:
            assert words in page
    assert "splink" not in page.split('id="r-1"')[1].split("</section>")[0]  # no model score in that group


def test_the_page_shows_names_as_written_and_the_evidence(tmp_path: Path) -> None:
    page = er_page.render(_write(tmp_path))
    assert re.findall(r'<section class="term group" id="([^"]+)"', page) == ["r-1", "r-4"]
    assert '<td data-label="Name as written">Ministry of &lt;Water&gt;</td>' in page
    assert '<td data-label="Name as written">Ministry of Water &amp; Sanitation</td>' in page
    assert "AfDB via IATI" in page
    assert '<span class="num">0.991</span>' in page and "(splink-2)" in page
    assert "the same name once normalised" in page
    assert "The registry lists these labels as one organisation." in page
    world_bank = "../#describe=" + "%2F".join(
        ["https%3A", "", "w3id.org", "kg-grounding-lab", "id", "organisation", "world-bank"]
    )
    assert f'reaches <a href="{world_bank}">world-bank</a>' in page
    assert "Alone Agency" not in page


def test_a_group_counts_records_and_distinct_names_apart(tmp_path: Path) -> None:
    """Two publishers writing one name are two records but one distinct name."""
    records = [*RECORDS[:2], _record("r-7", "Ministry of <Water>", source="afdb", mentions=1)]
    clusters = {"r-1": "r-1", "r-2": "r-1", "r-7": "r-1"}
    page = er_page.render(_write(tmp_path, records=records, clusters=clusters))
    assert '<p class="group-meta">3 records · 2 distinct names · 8 mentions</p>' in page
    assert "<summary>Show the 3 records</summary>" in page
    assert "3</strong> of 6 records.\n    A record is one name as one publisher" in page


def test_registry_labels_are_counted_apart_from_published_records(tmp_path: Path) -> None:
    """The registry's labels name the organisation; no publisher wrote them, so they are not records."""
    page = er_page.render(_write(tmp_path))
    assert "1 record · 2 registry labels · 3 distinct names · 1 mention ·" in page
    assert "<summary>Show all 3 names</summary>" in page


def test_missing_files_are_refused(tmp_path: Path) -> None:
    folder = _write(tmp_path / "er")
    (folder / "pairs.jsonl").unlink()
    with pytest.raises(er_page.ErPageError, match=r"pairs\.jsonl is missing"):
        er_page.render(folder)
    with pytest.raises(er_page.ErPageError, match=r"summary\.json is missing"):
        er_page.render(tmp_path / "nowhere")


def test_a_cluster_of_an_unknown_record_is_refused(tmp_path: Path) -> None:
    folder = _write(tmp_path, clusters={**CLUSTERS, "r-9": "r-1"})
    with pytest.raises(er_page.ErPageError, match="r-9"):
        er_page.read_groups(folder)


def test_the_committed_resolver_output_renders() -> None:
    """The page the site publishes, from data/er/ as committed: every group of the run is on it."""
    folder = Path(__file__).resolve().parent.parent / "data" / "er"
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    page = er_page.render(folder)
    groups, _ = er_page.read_groups(folder)
    assert page.count('<section class="term group"') == len(groups)
    assert sum(len(g.members) for g in groups) == summary["records_in_clusters_of_two_or_more"]
