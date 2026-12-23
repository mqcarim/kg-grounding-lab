"""The person-name scan (D-001 item 8): its rules, the known-contact list, and a run's report."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kglab.eval import names
from tests._paths import REPO


@pytest.mark.parametrize(
    ("text", "rules"),
    [
        ("Write to someone@example.org for details.", ["email"]),
        ("Tel: +1 202 555 0100", ["phone"]),
        ("call +44 (0)20 7946 0000", ["phone"]),
        ("Mr. Quistgaard approved it", ["honorific"]),
        ("Dr Zebedee led the review", ["honorific"]),
        ("Task Team Leader: Zebedee Quistgaard", ["role"]),
        ("prepared by Ann Example", ["role"]),
    ],
)
def test_each_rule_finds_its_pattern(text: str, rules: list[str]) -> None:
    assert names.rules_hit(text) == rules


@pytest.mark.parametrize(
    "text",
    [
        "5000000",
        "2019-06-30",
        "USD 12,500,000",
        "wb-P162671",
        "Alma Transmission Project",
        "Ministry of Finance",
        "the team leader reviewed the design",  # a role with no name after it
        "Dr.",  # no name after the honorific
        "Kazakhstan",
    ],
)
def test_values_and_titles_are_not_names(text: str) -> None:
    assert names.rules_hit(text) == []


def test_a_known_contact_matches_as_whole_words_only() -> None:
    known = frozenset({"zebedee quistgaard"})
    assert names.rules_hit("Signed, ZEBEDEE  Quistgaard.", known) == ["known"]
    assert names.rules_hit("zebedee quistgaards", known) == []


def test_known_names_read_iati_person_names(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f.xml").write_text(
        "<iati-activities><iati-activity><contact-info>"
        "<person-name><narrative>Zebedee Quistgaard</narrative></person-name>"
        "<person-name><narrative>Al</narrative></person-name>"
        "</contact-info></iati-activity></iati-activities>",
        encoding="utf-8",
    )
    assert names.known_names(tmp_path) == frozenset({"zebedee quistgaard"})
    assert names.known_names(tmp_path / "missing") == frozenset()


def _record(path: Path, answer: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"answer": answer}), encoding="utf-8")


def test_a_run_report_names_files_fields_and_rules_but_not_the_text(tmp_path: Path) -> None:
    clean = {"answer": ["wb-P162671"], "abstain": False, "citations": ["Dr X"], "quotes": []}
    dirty = {
        "answer": ["someone@example.org"],
        "abstain": False,
        "citations": [],
        "quotes": ["Mr. Quistgaard"],
    }
    _record(tmp_path / "cache" / "aa" / "aa1.json", clean)  # a citation is an id: not scanned
    _record(tmp_path / "items" / "bb" / "bb1.json", dirty)
    hits = names.scan(tmp_path)
    assert hits == [
        names.Hit("items/bb/bb1.json", "answer", "email"),
        names.Hit("items/bb/bb1.json", "quotes", "honorific"),
    ]
    assert all("Quistgaard" not in str(h) and "example.org" not in str(h) for h in hits)


def test_every_committed_run_passes_the_rules() -> None:
    """CI's half of the gate: the patterns (the listed contacts live in data/raw, which only a local
    checkout has; `kglab eval names` checks them before a run is committed)."""
    runs = sorted(p for p in (REPO / "data" / "runs").iterdir() if p.is_dir())
    assert runs
    for run in runs:
        assert names.scan(run) == [], run.name
