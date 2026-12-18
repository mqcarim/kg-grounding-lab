"""The census's world (kglab.feasibility.world): an instance's lane, source and flags; its inputs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import build, cli, feasibility, paths
from kglab.documents import DocumentRecord
from kglab.feasibility import run as rn
from kglab.feasibility import world as fw
from kglab.feasibility.instances import Outcome
from kglab.feasibility.split import concept_side
from kglab.feasibility.templates import Slot, Template

MAPS = fw.Maps(
    record_countries={
        "wb-P1": frozenset({"KEN"}),
        "iati-A1": frozenset({"UGA", "KEN"}),
        "iati-A2": frozenset(),
    },
    record_source={"wb-P1": "worldbank", "iati-A1": "adb", "iati-A2": "adb"},
    adb_projects={"adb-123": frozenset({"iati-A1", "iati-A2"})},
    documents={"wds-1": frozenset({"wb-P1"})},
    organisations={"er/r-1": frozenset({"wb-P1", "iati-A1"}), "er/r-2": frozenset({"iati-A2"})},
)
NAME = (
    "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>\n"
    "SELECT ?answer WHERE { ?m kgl:mentionName ?answer }"
)
PLAIN = "SELECT ?answer WHERE { ?p ?q ?answer }"


def tmpl(*slots: tuple[str, str], answer: str = "set", gold: str = PLAIN) -> Template:
    return Template(
        "t", "f", "b", "", "", "", "", False, "", answer, "", "", "", 3, True, "x",
        tuple(Slot(n, k, "id") for n, k in slots), "", gold, Path("t.toml"),
    )  # fmt: skip


def facts(
    t: Template, *values: str, touches: bool = False, full: str = ""
) -> tuple[str, frozenset[str], bool, bool, str]:
    slots = tuple((s.name, v) for s, v in zip(t.slots, values, strict=True))
    f = fw.facts(t, Outcome(t.id, slots, None, touches_dev=touches, full_graph=full), MAPS)
    return f.country, f.sources, f.printed_name, f.touches_dev, f.full_graph


@pytest.mark.parametrize(
    ("slots", "values", "lane", "sources"),
    [
        ([("p", "project")], ["wb-P1"], "KEN", {"worldbank"}),
        ([("p", "project")], ["iati-A1"], "KEN", {"adb"}),  # several countries: the first in code order
        (
            [("p", "project"), ("c", "country")],
            ["iati-A1", "country-UGA"],
            "UGA",
            {"adb"},
        ),  # a country slot decides
        ([("a", "adb-project")], ["adb-123"], "KEN", {"adb"}),
        ([("d", "document")], ["wds-1"], "KEN", {"worldbank"}),
        ([("o", "organisation")], ["er/r-1"], "KEN", {"adb", "worldbank"}),  # R11: every publisher
        ([("o", "organisation")], ["er/r-2"], "none", {"adb"}),  # its record names no study country
        ([("k", "concept:sector")], ["wb-sector-AB"], "none", set()),
        ([("o", "organisation")], ["er/r-unknown"], "none", set()),
    ],
)
def test_an_instances_lane_and_publishers_come_from_the_records_its_slots_stand_on(
    slots: list[tuple[str, str]], values: list[str], lane: str, sources: set[str]
) -> None:
    assert facts(tmpl(*slots), *values)[:2] == (lane, frozenset(sources))


def test_the_flags_are_the_outcomes_and_a_printed_name_is_a_value_read_through_mention_name() -> None:
    assert facts(tmpl(("p", "project"), answer="value", gold=NAME), "wb-P1")[2]
    assert not facts(tmpl(("p", "project"), answer="set", gold=NAME), "wb-P1")[2]
    assert not facts(tmpl(("p", "project"), answer="value"), "wb-P1")[2]
    assert facts(tmpl(("p", "project")), "wb-P1", touches=True, full="equal")[3:] == (True, "equal")


def test_the_competency_questions_are_read_from_their_query_files(tmp_path: Path) -> None:
    for name in ("cq02-two.rq", "cq01-one.rq", "notes.md"):
        (tmp_path / name).write_text("", encoding="utf-8")
    assert fw.competency_questions(tmp_path) == ("CQ01", "CQ02")
    assert len(fw.competency_questions()) == 17


def test_the_full_graph_path_says_nothing_equal_or_different_and_never_the_answer() -> None:
    store = ox.Store()
    p = ox.NamedNode("https://example.org/p")
    store.add(
        ox.Quad(
            p, ox.NamedNode("https://example.org/q"), ox.Literal("x"), ox.NamedNode("https://example.org/g")
        )
    )
    path = fw.full_graph_path(store)
    query = (
        "SELECT ?s ?answer WHERE { ?s <https://example.org/q> ?answer }"  # a slot is projected, as in gold
    )
    bound = {ox.Variable("s"): p}
    assert path(query, bound, frozenset({"x"})) == "equal"  # found in a named graph: the union is read
    assert path(query, bound, frozenset({"y"})) == "different"
    assert (
        path(query, {ox.Variable("s"): ox.NamedNode("https://example.org/other")}, frozenset()) == "nothing"
    )


def test_the_concept_split_crosses_f2s_digest_with_d014s_own_split() -> None:
    concepts = [
        {"kind": "sector", "code": "AB", "split": "test"},
        {"kind": "theme", "code": "1", "split": "dev"},
    ]
    got = fw.concept_split(concepts)
    assert sum(n for by in got.values() for n in by.values()) == 2
    assert got[concept_side("wb-sector", "AB")].get("d014-test") == 1
    assert got[concept_side("wb-theme", "1")].get("d014-dev") == 1


def test_the_inputs_are_hashed_by_repository_path_and_the_country_draw_is_not_one() -> None:
    files = fw.input_files([])
    names = {p.relative_to(paths.REPO).as_posix() for p in files}
    assert {"data/enrich/links.jsonl", "data/enrich/concepts.jsonl", "data/er/clusters.jsonl"} <= names
    assert "data/feasibility/v1/document-check.json" in names  # D-027, A2.3
    assert "data/feasibility/v1/headings.json" in names  # D-027, A1.4
    for later in ("e-replacements.jsonl", "f-audit-pack.json", "f-audit-verdicts.json"):  # D-027, A1.6, A2.4
        assert f"data/feasibility/v1/{later}" in names  # hashed once written
    assert "data/feasibility/v1/countries.json" not in names
    hashed = fw.hashes([*files, paths.REPO / "no-such-file"])
    assert len(hashed) == sum(p.is_file() for p in files)  # a file not yet written is not hashed
    assert all(len(h) == 64 for h in hashed.values())


def test_the_census_needs_the_build(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(feasibility, "FEASIBILITY_DIR", tmp_path / "v1")

    def missing(_pool: object) -> object:
        raise FileNotFoundError(str(build.BUILD_DIR / "kg.nq"))

    monkeypatch.setattr(fw, "load", missing)
    assert cli.main(["feasibility", "--write", "--census"]) == 2
    assert "run `kglab all` first" in capsys.readouterr().err


@pytest.mark.skipif(
    not (build.BUILD_DIR / "kg.nq").is_file(), reason="the build is local or CI's graph job only"
)
def test_the_committed_census_reproduces(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["feasibility", "--check", "--census"]) == 0
    assert "unchanged: TABLE.md, anchors.json" in capsys.readouterr().out


def test_write_never_redraws_the_countries_nor_changes_the_frame_kinds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "v1"
    monkeypatch.setattr(feasibility, "FEASIBILITY_DIR", folder)
    assert cli.main(["feasibility", "--write"]) == 0
    draw = (folder / "countries.json").read_text(encoding="utf-8")
    (folder / "countries.json").write_text(draw.replace('"RW-PK-KZ"', '"RW-NP-KZ"'), encoding="utf-8")
    capsys.readouterr()
    assert cli.main(["feasibility", "--write"]) == 2
    assert "never redone" in capsys.readouterr().err
    (folder / "countries.json").write_text(draw, encoding="utf-8")
    design = json.loads((folder / "design.json").read_text(encoding="utf-8"))
    kinds = design["e_frame_kinds"]
    design["e_frame_kinds"] = {**kinds, "kinds": []}
    design["planned"] = {}
    (folder / "design.json").write_text(json.dumps(design), encoding="utf-8")
    assert cli.main(["feasibility", "--write"]) == 2
    assert "logged deviation (D-025)" in capsys.readouterr().err
    design["e_frame_kinds"] = kinds
    (folder / "design.json").write_text(json.dumps(design), encoding="utf-8")
    assert cli.main(["feasibility", "--write"]) == 0  # the rest of design.json is rewritten
    assert json.loads((folder / "design.json").read_text(encoding="utf-8"))["planned"]["test"]["a"] == 40


def test_e_replacements_are_read_with_their_stratum_and_checked_against_the_rules(tmp_path: Path) -> None:
    """D-027, A1.6: one committed line per replacement; none before gold-writing."""
    path = tmp_path / "e-replacements.jsonl"
    index = [DocumentRecord("wds-1", "P1", "pad", "", "2010-01-01", "", "", "", "k", "0" * 64, 1, 0, "")]
    assert fw.replacements(index, {"P1": "IPF"}, path) == ()
    row = {"document": "wds-1", "kind": "design-lessons", "reason": "section not found", "justification": "x"}
    path.write_text(json.dumps(row) + "\n", encoding="utf-8", newline="\n")
    assert fw.replacements(index, {"P1": "IPF"}, path) == (
        rn.Replacement("wds-1", "design-lessons", "pad/investment", "section not found", "x"),
    )
    for bad in ({"document": "wds-2"}, {"kind": "components"}, {"reason": "too long"}):
        path.write_text(json.dumps(row | bad) + "\n", encoding="utf-8", newline="\n")
        with pytest.raises(ValueError, match="not a document, kind and reason"):
            fw.replacements(index, {"P1": "IPF"}, path)
    for gap in ({"justification": ""}, {"justification": "  "}, {"justification": None}):
        path.write_text(json.dumps(row | gap) + "\n", encoding="utf-8", newline="\n")
        with pytest.raises(ValueError, match="no one-line justification"):
            fw.replacements(index, {"P1": "IPF"}, path)
    path.write_text(
        json.dumps({k: v for k, v in row.items() if k != "justification"}) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(ValueError, match="no one-line justification"):
        fw.replacements(index, {"P1": "IPF"}, path)
    other = row | {"kind": "appraisal-risks"}
    path.write_text("".join(json.dumps(r) + "\n" for r in (row, other)), encoding="utf-8", newline="\n")
    assert len(fw.replacements(index, {"P1": "IPF"}, path)) == 2  # one document, two kinds
    path.write_text("".join(json.dumps(r) + "\n" for r in (row, other, row)), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="replaced twice"):
        fw.replacements(index, {"P1": "IPF"}, path)
    shared = [*index, replace(index[0], project="P2")]  # one document of two projects
    path.write_text(json.dumps(row) + "\n", encoding="utf-8", newline="\n")
    assert fw.replacements(shared, {"P1": "IPF", "P2": "IPF"}, path)[0].stratum == "pad/investment"
    with pytest.raises(ValueError, match="different strata"):
        fw.replacements(shared, {"P1": "IPF", "P2": "DPF"}, path)
    path.write_bytes((json.dumps(row) + "\r\n").encode())  # a hand-written line saved with CRLF
    with pytest.raises(ValueError, match="carriage return"):
        fw.replacements(index, {"P1": "IPF"}, path)
    path.write_text("[1]\n", encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="not a line of the rules"):
        fw.replacements(index, {"P1": "IPF"}, path)


def test_an_input_holding_a_carriage_return_is_refused_not_hashed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paths, "REPO", tmp_path)
    good, bad = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    good.write_bytes(b"{}\n")
    assert fw.hashes([good]) == {"a.jsonl": hashlib.sha256(b"{}\n").hexdigest()}
    bad.write_bytes(b"{}\r\n")
    with pytest.raises(ValueError, match=r"b\.jsonl holds a carriage return"):
        fw.hashes([good, bad])
