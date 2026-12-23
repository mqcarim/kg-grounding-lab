"""One fact sheet per project, rendered from the open tables (kglab.retrieval.factsheet).

The committed sample (``tests/fixtures/retrieval/factsheets-sample.jsonl``: one World Bank project and one
activity of each IATI publisher) is open data; the renderer must reproduce it byte for byte from the committed
tables."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from functools import cache

import pytest

from kglab import documents, tables
from kglab.retrieval import factsheet
from tests._paths import REPO

SAMPLE = REPO / "tests" / "fixtures" / "retrieval" / "factsheets-sample.jsonl"
ORDER = [
    "Identifier",
    "Title",
    "Publisher",
    "Source project",
    "Status",
    "Countries",
    "Study regions",
    "Regions",
    "Dates",
    "Financing",
    "Organisations",
    "Documents",
    "Safeguards",
    "DAC purpose codes",
    "DAC categories of these purpose codes",
    "Policy markers",
    "World Bank sectors",
    "World Bank themes",
]


@cache
def _context() -> tuple[factsheet.Context, tables.Tables, tuple[documents.DocumentRecord, ...]]:
    t = tables.read_tables()
    index = tuple(documents.read_index())
    return factsheet.context(t, index), t, index


def _sample() -> list[dict[str, str]]:
    return [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_the_committed_sample_is_reproduced_from_the_committed_tables() -> None:
    ctx = _context()[0]
    rows = _sample()
    assert {r["id"].split(":", 1)[1].split("-")[0] for r in rows} == {"wb", "iati"}
    assert {ctx.facts.records[r["id"].removeprefix("factsheet:")].publisher for r in rows} == {
        "world-bank",
        "adb",
        "afdb",
        "ebrd",
        "gcf",
    }
    sheets = factsheet.factsheets(ctx, [r["id"].removeprefix("factsheet:") for r in rows])
    for row, sheet in zip(rows, sheets, strict=True):
        assert row["template"] == factsheet.TEMPLATE
        assert sheet.id == row["id"]
        assert sheet.text == row["text"]
        assert sheet.text_sha256 == row["text_sha256"]


def test_every_project_has_one_fact_sheet_with_its_fields_in_the_template_order() -> None:
    ctx, t, _ = _context()
    sheets = factsheet.factsheets(ctx)
    assert len(sheets) == len(t.worldbank) + len(t.iati) == len({s.id for s in sheets})
    for s in sheets:
        lines = s.text.split("\n")
        assert lines[0] == f"Project fact sheet: {s.project}"
        names = [line.split(": ", 1)[0] for line in lines[1:]]
        assert names == [n for n in ORDER if n in names], s.id
        assert names[:2] == ["Identifier", "Title"] or names[0] == "Identifier"


def test_a_world_bank_fact_sheet_holds_the_graphs_facts() -> None:
    ctx = _context()[0]
    text = factsheet.render(ctx.facts.records["wb-P116919"], ctx)
    assert "Identifier: P116919" in text
    assert "Status: Closed (status-4)" in text
    # the country alone, and its study region (kgl:inRegion) on a line of its own (template 4)
    assert (
        "\nCountries: Kazakhstan (country-KAZ)\nStudy regions: Central Asia (region-central-asia)\n" in text
    )
    assert "Board approval 2010-11-16" in text
    assert "commitment 78000000 USD, instrument Investment Project Financing (wb-instrument-IPF)" in text
    # D-014's link, worded as the sector's: the record has no purpose code of its own
    assert "(wb-sector-LT) 100%, the sector's DAC close match " in text
    assert "(dac5-23630)" in text and "DAC purpose codes:" not in text
    assert "wds-13093989 (Project Information Document, 2010-11-09)" in text
    assert "Category B (ea-B)" in text


def test_fact_sheets_hold_no_document_titles_only_ids_types_and_dates() -> None:
    ctx, _, index = _context()
    by_project = {f"wb-{r.project}": r for r in index if len(r.title) > 30}
    pid, record = sorted(by_project.items())[0]
    text = factsheet.render(ctx.facts.records[pid], ctx)
    assert record.id in text
    assert record.title not in text


def test_numbers_are_written_in_full() -> None:
    assert factsheet.number(Decimal("150000000")) == "150000000"
    assert factsheet.number(Decimal("1.5E+8")) == "150000000"
    assert factsheet.number(Decimal("33.300")) == "33.3"
    assert factsheet.number(Decimal("100.00")) == "100"
    assert factsheet.number(Decimal("0.5")) == "0.5"


def test_labels_come_from_the_vocabulary_and_a_concept_without_one_is_named_by_its_id() -> None:
    labels = factsheet.vocab_labels()
    assert labels["status-2"] == "Implementation"
    assert labels["milestone-approval"] == "Board approval"
    ctx = _context()[0]
    assert ctx.named("status-2") == "Implementation (status-2)"
    assert ctx.named("no-such-concept") == "no-such-concept"
    assert ctx.label("no-such-concept") == "no-such-concept"


def test_an_iati_fact_sheet_names_its_dac_codes_with_their_category_and_its_organisations_with_refs() -> None:
    ctx = _context()[0]
    rows = {r["id"]: r["text"] for r in _sample()}
    adb = next(text for rid, text in rows.items() if "XM-DAC-46004" in rid)
    # each purpose code alone, and the categories over them on their own line, each once (template 4)
    assert re.search(r"\nDAC purpose codes: [^\n(]+ \(dac5-\d{5}\) \d+%", adb)
    assert "category" not in adb.split("\nDAC purpose codes: ", 1)[1].split("\n", 1)[0]
    line = re.search(r"\nDAC categories of these purpose codes: (.+)", adb)
    assert line and re.fullmatch(r"[^;]+ \(dac3-\d{3}\)(; [^;]+ \(dac3-\d{3}\))*", line.group(1))
    assert len(set(line.group(1).split("; "))) == len(line.group(1).split("; "))
    assert "Source project: adb-" in adb
    assert "[XM-DAC-46004]" in adb
    gcf = next(text for rid, text in rows.items() if "41317" in rid)
    assert "(iati-policy-marker-7): Principal objective (significance-2)" in gcf
    assert ctx.facts.records  # the context is the committed one


@pytest.mark.parametrize("project", ["wb-P116919"])
def test_rendering_is_deterministic(project: str) -> None:
    ctx = _context()[0]
    assert factsheet.render(ctx.facts.records[project], ctx) == factsheet.render(
        ctx.facts.records[project], ctx
    )
