"""The figures the README and CITATION.cff quote are the build's and the package's own (D-016, stage 0).

A rebuild that changes a count fails here until the README says the new number, so the front page cannot drift
from `data/build/build-report.json` or the document index (`data/documents/worldbank.jsonl`)."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import Counter

import pytest

from tests._paths import REPO

REPORT = json.loads((REPO / "data" / "build" / "build-report.json").read_text(encoding="utf-8"))
DOCUMENTS = [
    json.loads(line)
    for line in (REPO / "data" / "documents" / "worldbank.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
DISTINCT = {d["id"]: d for d in DOCUMENTS}
README = (REPO / "README.md").read_text(encoding="utf-8")
FLAT = re.sub(r"\s+", " ", README)  # a figure may wrap onto the next line


@pytest.mark.parametrize(
    ("phrase", "value"),
    [
        ("{:,} quads in", REPORT["quads"]),
        ("the whole store, {:,} quads", REPORT["store_quads"]),
        ("the {:,} quads the rules infer", REPORT["inferred_quads"]),
        ("World Bank {:,}", REPORT["projects"]["worldbank"]),
        ("ADB {:,} activities", REPORT["projects"]["adb"]),
        ("AfDB {:,}", REPORT["projects"]["afdb"]),
        ("EBRD {:,}", REPORT["projects"]["ebrd"]),
        ("GCF {:,}", REPORT["projects"]["gcf"]),
        ("**{:,} projects**", sum(REPORT["projects"].values())),
        ("{:,} quads in", REPORT["quads"]),
        ("in {:,} named graphs", REPORT["named_graphs"]),
        ("documents done: {:,} World Bank project documents", len(DISTINCT)),
        ("| {:,} for", len(DISTINCT)),
        ("for {:,} projects (39 serve more than one)", len({d["project"] for d in DOCUMENTS})),
        ("| {:,}, median", sum(d["chunks"] for d in DISTINCT.values())),
        ("({:,} serve more than one)", sum(n > 1 for n in Counter(d["id"] for d in DOCUMENTS).values())),
    ],
)
def test_the_readme_quotes_the_build_report(phrase: str, value: int) -> None:
    assert phrase.format(value) in FLAT


def test_the_citation_names_the_package_version() -> None:
    version = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert f"\nversion: {version}\n" in (REPO / "CITATION.cff").read_text(encoding="utf-8")


def test_the_readme_counts_the_logic_mutants_and_each_snippet_occurs_once() -> None:
    import importlib.util  # noqa: PLC0415 (a script, not a package)

    spec = importlib.util.spec_from_file_location("logic_mutation", REPO / "scripts" / "logic_mutation.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up by name
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    assert f"| {len(module.MUTANTS)} hand-written mutants" in README
    # A snippet that no longer occurs exactly once is reported as an error, not a kill, and is easily missed
    # in a long run: hold every one to its file here, where a refactor breaks the build.
    stale = [
        (m.path, m.old[:60])
        for m in module.MUTANTS
        if (REPO / m.path).read_text(encoding="utf-8").count(m.old) != 1
        or not all((REPO / t).exists() for t in m.tests)
    ]
    assert stale == []
