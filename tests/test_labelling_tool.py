"""The labelling tool's contract: offline by construction, reading exactly what the sampler writes, and
exporting exactly what the evaluator reads. Its pure functions run under Node when Node is installed."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from kglab import er, er_eval, paths

TOOL = paths.REPO / "tools" / "labelling" / "label.html"
HTML = TOOL.read_text(encoding="utf-8")
SCRIPT = re.search(r"<script>(.*)</script>", HTML, re.DOTALL)
assert SCRIPT is not None
JS = SCRIPT.group(1)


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
    for api in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "import("):
        assert api not in JS


def _rows(n: int = 3) -> tuple[list[dict[str, Any]], list[er.Candidate]]:
    recs = [
        er.NameRecord(
            f"r-{i}", "afdb", f"Water Board {i}", "XI-1", "KEN", ("implementing",), 2, ("A project",), None
        )
        for i in range(2 * n)
    ]
    cands = [er.Candidate(f"p-{i}", f"r-{2 * i}", f"r-{2 * i + 1}", "w<-5", n, -9.0) for i in range(n)]
    return er.labelling_file(cands, recs), cands


def test_the_tool_reads_the_fields_the_sampler_writes() -> None:
    rows, _ = _rows(1)
    for side_field in rows[0]["a"]:
        assert f"r.{side_field}" in JS, side_field
    for top in ("sample_id", "pair_id", "repeat", "a", "b"):
        assert f"r.{top}" in JS, top


def test_the_tool_shows_pairs_in_file_order_and_hides_nothing_it_was_not_given() -> None:
    assert "Math.random" not in JS and "mulberry" not in JS  # repeats and order come from the file
    assert 'storageKey = () => "kglab-labels-" + sampleId' in JS  # labels follow the sample, not the bytes
    assert "e.repeat" in JS  # a held key labels nothing
    assert ".slice(0, 10)" in JS  # a date, never a time of day
    assert 'setAttribute("aria-pressed"' in JS and 'aria-live="polite"' in HTML
    assert 'addEventListener("input"' in JS  # notes are kept as they are typed


def test_the_export_carries_what_the_evaluation_needs() -> None:
    export = re.search(r"JSON\.stringify\(\{ (sample_id.*?)\}\)", JS, re.DOTALL)
    assert export is not None
    fields = set(re.findall(r"(\w+):", export.group(1)))
    assert {"sample_id", "pair_id", "repeat", "label", "note", "labelled_at", "guide_version"} <= fields
    assert set(re.findall(r'data-label="(\w+)"', HTML)) == set(er_eval.LABELS)
    assert re.search(r"const LABELS = \[(.*?)\]", JS) is not None


def test_every_country_and_publisher_in_the_records_has_a_name_in_the_tool() -> None:
    countries = re.search(r"const COUNTRIES = \{(.*?)\};", JS, re.DOTALL)
    publishers = re.search(r"const PUBLISHERS = \{(.*?)\};", JS, re.DOTALL)
    assert countries is not None and publishers is not None
    named = set(re.findall(r"\b([A-Za-z]+):", countries.group(1)))
    records = er.read_jsonl(er.ER_DIR / "records.jsonl")
    assert {r["country"] for r in records} <= named
    assert {r["source"] for r in records} <= set(re.findall(r'"?([\w-]+)"?:', publishers.group(1)))


def test_the_guide_shows_no_name_the_labeller_will_judge() -> None:
    """Guide examples are invented: an example that is a sampled pair would be labelled by the guide, not the
    labeller (Fable review S2). Phrases the guide defines (the World Bank Group) are not examples."""
    guide = (paths.REPO / "docs" / "LABELLING_GUIDE.md").read_text(encoding="utf-8")
    quoted = {er.normalise_name(q) for q in re.findall(r'"([^"]+)"', guide)}
    records = er.read_jsonl(er.ER_DIR / "records.jsonl")
    names = {er.normalise_name(r["name"]) for r in records if r["name"]}
    assert quoted & names <= {"world bank"}


# ------------------------------------------------------------------------------------------------ under Node

NODE = shutil.which("node")
HARNESS = """
const vm = require("vm"), fs = require("fs");
const [script, input] = process.argv.slice(2).map((p) => fs.readFileSync(p, "utf8"));
const stub = { addEventListener() {} };
const ctx = { document: { getElementById: () => stub, querySelectorAll: () => [], addEventListener() {} },
              window: { addEventListener() {} }, console };
vm.createContext(ctx);
vm.runInContext(script, ctx);
const out = [];
for (const call of JSON.parse(input)) {
  try { out.push({ ok: vm.runInContext(call, ctx) }); } catch (e) { out.push({ error: e.message }); }
}
process.stdout.write(JSON.stringify(out));
"""


def run_js(tmp_path: Path, *calls: str) -> list[dict[str, Any]]:
    """Run the page's script in a bare context, then each expression after it, in the same context."""
    if NODE is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the tool's own code: install Node")
        pytest.skip("Node is not installed")
    (tmp_path / "page.js").write_text(JS, encoding="utf-8")
    (tmp_path / "harness.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "calls.json").write_text(json.dumps(list(calls)), encoding="utf-8")
    done = subprocess.run(  # Node, on files this test wrote
        [NODE, str(tmp_path / "harness.js"), str(tmp_path / "page.js"), str(tmp_path / "calls.json")],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    result: list[dict[str, Any]] = json.loads(done.stdout)
    return result


def test_the_candidates_file_is_read_in_order(tmp_path: Path) -> None:
    rows, _ = _rows()
    text = "\n".join(json.dumps(r) for r in rows) + "\n"
    (got,) = run_js(tmp_path, f"JSON.stringify(parseCandidates({json.dumps(text)}))")
    parsed = json.loads(got["ok"])
    assert parsed["sampleId"] == er.SAMPLE_ID
    assert [r["pair_id"] for r in parsed["items"]] == [r["pair_id"] for r in rows]


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda rows: [*rows[:1], {**rows[1], "sample_id": "er-gold-other"}], "a second sample"),
        (lambda rows: rows + rows[:1], "the same pair twice"),
        (lambda rows: [{k: v for k, v in rows[0].items() if k != "repeat"}], "not a candidates row"),
        (lambda _rows: [], "empty"),
    ],
)
def test_a_bad_candidates_file_is_refused(tmp_path: Path, change: Any, error: str) -> None:
    rows, _ = _rows()
    text = "\n".join(json.dumps(r) for r in change(rows))
    (got,) = run_js(tmp_path, f"parseCandidates({json.dumps(text)})")
    assert error in got["error"]


def _label(pid: str, value: str, day: str, note: str = "", sample: str = er.SAMPLE_ID) -> dict[str, Any]:
    return {
        "sample_id": sample,
        "pair_id": pid,
        "repeat": False,
        "label": value,
        "note": note,
        "labelled_at": day,
    }


def test_an_import_is_all_or_nothing_and_the_later_label_wins(tmp_path: Path) -> None:
    here = {"p-0": {"label": "same", "note": "", "labelled_at": "2026-12-20"},
            "p-1": {"label": "same", "note": "", "labelled_at": "2026-12-20"}}  # fmt: skip
    known = 'new Set(["p-0", "p-1", "p-2"])'

    def merge(rows: list[dict[str, Any]]) -> str:
        args = f"{json.dumps(here)}, {json.dumps(rows)}, {json.dumps(er.SAMPLE_ID)}, {known}"
        return f"JSON.stringify(mergeLabels({args}))"

    good = [
        _label("p-0", "different", "2026-12-21T09:30:00Z"),  # later: replaces, and keeps only the date
        _label("p-1", "different", "2026-12-20"),  # the same day: the label here stays
        _label("p-2", "unsure", "2026-12-19", note="two ministries?"),  # new
    ]
    ok, *bad = run_js(
        tmp_path,
        merge(good),
        merge([*good, _label("p-9", "same", "2026-12-21")]),
        merge([*good, _label("p-0", "maybe", "2026-12-21")]),
        merge([*good, _label("p-0", "same", "2026-12-21", sample="er-gold-other")]),
        merge([*good, _label("p-0", "same", "yesterday")]),
    )
    result = json.loads(ok["ok"])
    assert (result["added"], result["replaced"], result["keptHere"]) == (1, 1, 1)
    assert result["labels"]["p-0"] == {"label": "different", "note": "", "labelled_at": "2026-12-21"}
    assert result["labels"]["p-1"]["label"] == "same"
    assert result["labels"]["p-2"]["note"] == "two ministries?"
    assert [b["error"].split(": ", 1)[1] for b in bad] == [
        "not a pair of the open candidates file",
        'unknown label "maybe"',
        f'labels for sample "er-gold-other", not {er.SAMPLE_ID}',
        "no date",
    ]  # each from line 4: the good rows before it were not applied either (``here`` is unchanged)


def test_what_the_tool_exports_the_evaluator_accepts(tmp_path: Path) -> None:
    rows, cands = _rows(4)
    label = {"label": "same", "note": "", "labelled_at": "2026-12-20"}
    done = {r["pair_id"] + ("#repeat" if r["repeat"] else ""): label for r in rows[:3]}
    (got,) = run_js(
        tmp_path,
        f"JSON.stringify(exportRows({json.dumps(rows)}, {json.dumps(done)}, {json.dumps(er.SAMPLE_ID)}))",
    )
    exported = [json.loads(line) for line in json.loads(got["ok"])]
    assert len(exported) == 3 and all(e["guide_version"] == "2" for e in exported)
    design = [{**er.as_row(c), "draw": 1, "same_cluster": False} for c in cands]
    items, _ = er_eval.join(design, exported)
    assert len(items) == 3
