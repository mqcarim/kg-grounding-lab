"""The labelling tool's contract: offline by construction, and reading exactly what the sampler writes."""

from __future__ import annotations

import re

from kglab import er, paths

TOOL = paths.REPO / "tools" / "labelling" / "label.html"
HTML = TOOL.read_text(encoding="utf-8")
SCRIPT = re.search(r"<script>(.*)</script>", HTML, re.DOTALL)


def test_the_page_cannot_reach_the_network() -> None:
    csp = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', HTML)
    assert csp is not None
    policy = dict(part.strip().split(" ", 1) for part in csp.group(1).split(";"))
    assert policy["default-src"] == "'none'"
    assert policy["connect-src"] == "'none'"
    assert policy["img-src"] == "'none'"
    assert policy["form-action"] == "'none'"
    assert "http" not in policy["script-src"] and "http" not in policy["style-src"]
    assert not re.search(r"https?://", HTML), "no URL of any kind in the page"
    assert not re.search(r"\b(src|href)=", HTML), "no external resource"
    assert SCRIPT is not None
    for api in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "import("):
        assert api not in SCRIPT.group(1)


def test_the_tool_reads_the_fields_the_sampler_writes() -> None:
    assert SCRIPT is not None
    js = SCRIPT.group(1)
    rec = er.NameRecord(
        "r-1", "afdb", "Water Board", "XI-1", "KEN", ("implementing",), 2, ("A project",), None
    )
    cand = er.Candidate("p-1", "r-1", "r-1", "w0..5", 1, 1, 1.0)
    (row,) = er.labelling_file([cand], [rec])
    for side_field in row["a"]:
        assert f"r.{side_field}" in js, side_field
    for top in ("pair_id", "a", "b"):
        assert f"r.{top}" in js


def test_the_export_carries_what_the_evaluation_needs() -> None:
    assert SCRIPT is not None
    export = re.search(r"JSON\.stringify\(\{(.*?)\}\)", SCRIPT.group(1), re.DOTALL)
    assert export is not None
    for name in (
        "pair_id",
        "repeat",
        "label",
        "note",
        "labelled_at",
        "guide_version",
        "candidates_fingerprint",
    ):
        assert name in export.group(1)
    assert set(re.findall(r'data-label="(\w+)"', HTML)) == {"same", "different", "unsure"}


def test_every_country_in_the_records_has_a_name_in_the_tool() -> None:
    assert SCRIPT is not None
    countries = re.search(r"const COUNTRIES = \{(.*?)\};", SCRIPT.group(1), re.DOTALL)
    assert countries is not None
    named = set(re.findall(r"\b([A-Za-z]+):", countries.group(1)))
    in_records = {r["country"] for r in er.read_jsonl(er.ER_DIR / "records.jsonl")}
    assert in_records <= named, in_records - named
