"""The enrichment spot-check page's contract: offline by construction, reading exactly what
``enrich.spot_sample`` writes, and exporting exactly what ``enrich.spot_score`` reads."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from kglab import enrich, paths
from tests.test_enrich import TGTS, concept
from tests.test_labelling_tool import HARNESS, NODE

TOOL = paths.REPO / "tools" / "labelling" / "spot-check.html"
HTML = TOOL.read_text(encoding="utf-8")
SCRIPT = re.search(r"<script>(.*)</script>", HTML, re.DOTALL)
assert SCRIPT is not None
JS = SCRIPT.group(1)


def _sample() -> list[dict[str, Any]]:
    links = [{"concept": f"wb-theme-{i}", "label": lab, "basis": "agreed"}
             for i, lab in enumerate(["dac5:12110", "dac3:120", "none", "dac5:23630"])]  # fmt: skip
    return enrich.spot_sample(links, {r["concept"]: concept(r["concept"], "x") for r in links}, TGTS)


def test_the_page_cannot_reach_the_network() -> None:
    csp = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', HTML)
    assert csp is not None
    policy = dict(part.strip().split(" ", 1) for part in csp.group(1).split(";"))
    for directive in ("default-src", "connect-src", "img-src", "form-action"):
        assert policy[directive] == "'none'"
    assert not re.search(r"https?://", HTML) and not re.search(r"\b(src|href)=", HTML)
    for api in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "import("):
        assert api not in JS


def test_the_page_reads_the_fields_the_sample_has_and_offers_the_scorers_verdicts() -> None:
    for field in _sample()[0]:
        if field not in ("sample_id", "concept"):
            assert f"it.{field}" in JS or f"r.{field}" in JS, field
    assert set(re.findall(r'data-verdict="(\w+)"', HTML)) == set(enrich.VERDICTS)
    assert "basis" not in JS and "round_1" not in JS  # the page shows no hint of how a link was reached
    assert "e.repeat" in JS and ".slice(0, 10)" in JS and 'aria-live="polite"' in HTML


def run_js(tmp_path: Path, *calls: str) -> list[dict[str, Any]]:
    if NODE is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the tool's own code: install Node")
        pytest.skip("Node is not installed")
    (tmp_path / "page.js").write_text(JS, encoding="utf-8")
    (tmp_path / "harness.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "calls.json").write_text(json.dumps(list(calls)), encoding="utf-8")
    done = subprocess.run(  # Node, on files this test wrote
        [NODE, str(tmp_path / "harness.js"), str(tmp_path / "page.js"), str(tmp_path / "calls.json")],
        capture_output=True, text=True, check=True, timeout=60,
    )  # fmt: skip
    result: list[dict[str, Any]] = json.loads(done.stdout)
    return result


def test_what_the_page_exports_the_scorer_accepts(tmp_path: Path) -> None:
    sample = _sample()
    text = "\n".join(json.dumps(r) for r in sample) + "\n"
    done = {r["concept"]: {"verdict": v, "note": "", "checked_at": "2026-12-20"}
            for r, v in zip(sample, ("correct", "wrong"), strict=False)}  # fmt: skip
    sid = sample[0]["sample_id"]
    parsed, exported = run_js(
        tmp_path,
        f"JSON.stringify(parseSample({json.dumps(text)}))",
        f"JSON.stringify(exportRows({json.dumps(sample)}, {json.dumps(done)}, {json.dumps(sid)}))",
    )
    assert [r["concept"] for r in json.loads(parsed["ok"])["items"]] == [r["concept"] for r in sample]
    rows = [json.loads(line) for line in json.loads(exported["ok"])]
    got = enrich.spot_score(rows, sample)
    assert (got["checked"], got["correct"], got["wrong"], got["complete"]) == (2, 1, 1, False)


def test_a_bad_sample_or_import_changes_nothing(tmp_path: Path) -> None:
    sample = _sample()
    sid = sample[0]["sample_id"]
    links = {r["concept"]: r["link"] for r in sample}
    row = {"sample_id": sid, "concept": sample[0]["concept"], "link": sample[0]["link"], "verdict": "wrong",
           "note": "", "checked_at": "2026-12-21T08:00:00Z"}  # fmt: skip
    here = {sample[0]["concept"]: {"verdict": "correct", "note": "", "checked_at": "2026-12-20"}}

    def merge(rows: list[dict[str, Any]]) -> str:
        args = ", ".join(json.dumps(x) for x in (here, rows, sid, links))
        return f"JSON.stringify(mergeChecks({args}))"

    ok, *bad = run_js(
        tmp_path,
        merge([row]),
        merge([{**row, "checked_at": "2026-12-19"}]),
        merge([row, {**row, "link": "dac5:99999"}]),
        merge([row, {**row, "verdict": "maybe"}]),
        merge([row, {**row, "sample_id": "enrich-spot-other"}]),
        merge([row, {**row, "concept": "wb-theme-99"}]),
        f"parseSample({json.dumps(json.dumps(sample[0]) + chr(10) + json.dumps(sample[0]))})",
        "parseSample('')",
    )
    result, older = json.loads(ok["ok"]), json.loads(bad.pop(0)["ok"])
    assert (older["added"], older["replaced"]) == (0, 0)  # an older verdict does not replace a newer one
    assert older["checks"][sample[0]["concept"]]["verdict"] == "correct"
    assert (result["added"], result["replaced"]) == (0, 1)
    assert result["checks"][sample[0]["concept"]] == {
        "verdict": "wrong",
        "note": "",
        "checked_at": "2026-12-21",
    }
    errors = [b["error"] for b in bad]
    assert "checked a different link" in errors[0] and "unknown verdict" in errors[1]
    assert "checks for sample" in errors[2] and "not a concept of the open sample" in errors[3]
    assert "the same concept twice" in errors[4] and "empty" in errors[5]
