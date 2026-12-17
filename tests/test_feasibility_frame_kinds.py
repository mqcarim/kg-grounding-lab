"""(e)'s frame kinds (D-025): the list, the strata from committed fields, the heading rule and design.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab import paths
from kglab.feasibility import frame_kinds as fk

DESIGN = paths.REPO / "data" / "feasibility" / "v1" / fk.DESIGN
INPUTS = {
    "documents_index": paths.REPO / "data" / "documents" / "worldbank.jsonl",
    "normalised_worldbank": paths.REPO / "data" / "normalised" / "worldbank.jsonl",
}


def test_the_list_is_the_chairs_25_pairs_over_14_kinds() -> None:
    pairs = [(t, g, first, k) for t, g, first, kinds in fk.LIST for k in kinds]
    assert len(pairs) == 25
    assert len(set(pairs)) == 25
    assert {k for *_, k in pairs} == set(fk.KINDS) == set(fk.PATTERNS)
    assert len(fk.KINDS) == 14
    assert not set(fk.REMOVED) & set(fk.KINDS)


def test_instrument_groups() -> None:
    assert fk.group("IPF") == fk.group("SIL") == fk.group("ERL") == "investment"
    assert fk.group("DPL") == fk.group("PRC") == fk.group("SAL") == "development-policy"
    assert fk.group("P4R") is None
    assert fk.group(None) is None
    assert not fk.INVESTMENT & fk.DEVELOPMENT_POLICY


@pytest.mark.parametrize(
    ("doc_type", "date", "code", "kinds"),
    [
        ("pid", "2018-09-30", "IPF", ("context-problem", "implementation-arrangements")),
        ("pid", "2018-10-01", "IPF", ("context-problem", "implementation-arrangements", "safeguards-design")),
        ("pid", "2020-01-01", "DPL", ()),
        ("pid", "2020-01-01", None, ()),
        ("pad", "2010-01-01", "P4R", ()),
        ("pad", "2010-01-01", "SIL", fk.LIST[2][3]),
        ("program-document", "2010-01-01", "PRC", ("context-problem", "appraisal-risks")),
        ("program-document", "2010-01-01", "IPF", ()),
        ("project-paper", "2010-01-01", "IPF", ("change-description", "change-rationale")),
        ("icr", "2010-01-01", "DPL", ()),
        ("icr-review", "2010-01-01", "SAL", ()),
        ("icr-review", "2010-01-01", "IPF", fk.LIST[6][3]),
    ],
)
def test_kinds_come_from_committed_fields_only(
    doc_type: str, date: str, code: str | None, kinds: tuple[str, ...]
) -> None:
    assert fk.kinds_for(doc_type, date, code) == kinds
    assert (fk.stratum(doc_type, date, code) is None) == (not kinds)


def test_stratum_names() -> None:
    assert fk.stratum("pid", "2019-01-01", "IPF") == "pid/investment/esf"
    assert fk.stratum("pid", "2009-01-01", "IPF") == "pid/investment"
    assert fk.stratum("program-document", "2009-01-01", "DPL") == "program-document/development-policy"
    assert fk.stratum("icr", None, "IPF") == "icr/investment"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("IV. KEY RISKS .......................... 23", "KEY RISKS"),
        ("  6.  Implementation        ", "Implementation"),
        ("Section 9: Quality of Monitoring and Evaluation", "Quality of Monitoring and Evaluation"),
        (
            "D. Lessons learned and reflected in the project design",
            "Lessons learned and reflected in the project design",
        ),
        ("C. Sectoral and Institutional Context 4", "Sectoral and Institutional Context"),
        ("Risk to Development Outcome Rating : Moderate", None),
        ("The project was restructured twice because the borrower asked for more time.", None),
        ("implementation of the second component was slow because procurement took longer than", None),
        ("", None),
        ("A B C D E F G H I J K L M N", None),
    ],
)
def test_the_heading_rule(line: str, expected: str | None) -> None:
    assert fk.heading(line) == expected


def test_headings_keeps_only_heading_lines() -> None:
    text = "II. STRATEGIC CONTEXT\nthe country has seen slow growth and the sector lags behind\n3. Rationale"
    assert fk.headings(text) == ["STRATEGIC CONTEXT", "Rationale"]


def test_a_space_matches_none_or_more() -> None:
    assert fk.compiled(r"lessons learned and reflected").match(
        "Lessonslearnedandreflectedinthe projectdesign"
    )
    assert fk.compiled(r"key risks").match("KEY  RISKS")


def test_bare_patterns_are_scoped() -> None:
    assert fk.matching("pid", "implementation-arrangements", ["Implementation"]) == ["Implementation"]
    assert fk.matching("pad", "implementation-arrangements", ["IMPLEMENTATION"]) == []
    assert fk.matching("pad", "implementation-arrangements", ["Implementation Arrangements"]) == [
        "Implementation Arrangements"
    ]
    assert fk.matching("icr", "sustainability-risk", ["Sustainability"]) == ["Sustainability"]
    assert fk.matching("icr-review", "sustainability-risk", ["Sustainability"]) == ["Sustainability"]
    assert fk.matching("icr", "sustainability-risk", ["Risk to Development Outcome"]) == [
        "Risk to Development Outcome"
    ]
    for key, bare in fk.BARE.items():
        doc_type, kind = key.split("|")
        assert bare in fk.patterns_for(doc_type, kind)


def test_removed_kinds_have_no_patterns() -> None:
    assert "components" not in fk.PATTERNS
    assert "policy-actions" not in fk.PATTERNS


def test_instrument_codes_reads_the_nested_project(tmp_path: Path) -> None:
    path = tmp_path / "wb.jsonl"
    rows = [{"project": {"id": "P1", "instrument_code": "IPF"}}, {"project": {"id": "P2"}}]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert fk.instrument_codes(path) == {"P1": "IPF", "P2": None}


def test_design_hashes_freeze_the_patterns(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    index = tmp_path / "index.jsonl"
    index.write_text("x\n", encoding="utf-8")
    before = fk.design({"documents_index": index})
    assert len(before["pairs"]) == 25
    assert len(before["sha256"]["documents_index"]) == 64
    changed = dict(fk.PATTERNS)
    changed["design-lessons"] = ((r"lessons learned", None),)
    monkeypatch.setattr(fk, "PATTERNS", changed)
    after = fk.design({"documents_index": index})
    assert after["sha256"]["patterns"] != before["sha256"]["patterns"]
    assert after["sha256"]["heading_rule"] == before["sha256"]["heading_rule"]
    index.write_text("y\n", encoding="utf-8")
    assert (
        fk.design({"documents_index": index})["sha256"]["documents_index"]
        != before["sha256"]["documents_index"]
    )


def test_the_committed_design_is_current() -> None:
    assert json.loads(DESIGN.read_text(encoding="utf-8"))["e_frame_kinds"] == fk.design(INPUTS)


def test_the_command_fails_when_design_json_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from kglab import cli, feasibility  # noqa: PLC0415

    monkeypatch.setattr(feasibility, "FEASIBILITY_DIR", tmp_path / "v1")
    assert cli.main(["feasibility", "--write"]) == 0
    assert (tmp_path / "v1" / fk.DESIGN).read_text(encoding="utf-8") == DESIGN.read_text(encoding="utf-8")
    capsys.readouterr()
    assert cli.main(["feasibility", "--check"]) == 0
    assert "unchanged: countries.json, design.json" in capsys.readouterr().out
    design = json.loads((tmp_path / "v1" / fk.DESIGN).read_text(encoding="utf-8"))
    design["planned"]["test"]["a"] = 41  # any other change: a plain difference, not D-025's
    (tmp_path / "v1" / fk.DESIGN).write_text(json.dumps(design), encoding="utf-8")
    assert cli.main(["feasibility", "--check"]) == 1
    out = capsys.readouterr().out
    assert "FAIL: design.json differs from a fresh run" in out
    assert "D-025" not in out
    design["e_frame_kinds"]["kinds"] = []
    (tmp_path / "v1" / fk.DESIGN).write_text(json.dumps(design), encoding="utf-8")
    assert cli.main(["feasibility", "--check"]) == 1
    assert "logged deviation (D-025)" in capsys.readouterr().out
    (tmp_path / "v1" / fk.DESIGN).write_text("[]\n", encoding="utf-8")  # not an object
    assert cli.main(["feasibility", "--check"]) == 1
    assert "logged deviation (D-025)" in capsys.readouterr().out
