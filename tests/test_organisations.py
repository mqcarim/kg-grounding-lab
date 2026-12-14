"""The organisation registry: exact references, reporters and the World Bank financier rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from kglab import organisations, tables
from kglab.config import load_scope

REG = organisations.load_registry()


def test_every_scope_source_has_a_reporting_organisation() -> None:
    sources = ["worldbank", *(s.id for s in load_scope().iati)]
    assert {s: REG.reporter(s).id for s in sources} == {
        "worldbank": "world-bank",
        "adb": "adb",
        "afdb": "afdb",
        "ebrd": "ebrd",
        "gcf": "gcf",
    }


def test_an_unknown_source_has_no_reporter() -> None:
    with pytest.raises(LookupError, match="nowhere"):
        REG.reporter("nowhere")


@pytest.mark.parametrize(
    ("ref", "org"),
    [
        ("XM-DAC-46003", "african-development-fund"),
        ("44002", "world-bank"),
        ("XI-IATI-EBRD", "ebrd"),
        ("XM-DAC-IDA", None),
        (None, None),
    ],
)
def test_resolution_by_reference_is_exact(ref: str | None, org: str | None) -> None:
    found = REG.by_ref(ref)
    assert (found.id if found else None) == org


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Ida Credit", "own"),
        ("Ida Grant For Debt Vulnerable", "own"),
        ("Ibrd Guarantee", "own"),
        ("International Bank For Reconstruction And Development", "own"),
        ("Global Environment - Associated Ida Fund", "cofinancier"),  # GEF money, not the Bank's own
        ("Miga Guarantee", "cofinancier"),
        ("Borrower/Recipient", "generic"),
        ("Local Communities", "generic"),
        ("African Development Bank", "cofinancier"),
    ],
)
def test_world_bank_financier_lines(name: str, kind: str) -> None:
    assert REG.financier_kind(name) == kind


def test_every_generic_financier_name_occurs_in_the_data() -> None:
    # The list is measured: a name that never occurs is a typo that would let a category through.
    names = {f.name for w in tables.read_tables().worldbank for f in w.project.financiers}
    assert REG.generic_names <= names
    assert REG.own_names <= names


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [
        ('id = "afdb"', 'id = "adb"', "id listed twice"),
        (
            'iati_refs = ["41317", "XM-DAC-41317"]',
            'iati_refs = ["41317", "XM-DAC-46002"]',
            "IATI reference listed twice",
        ),
        ('reports = ["gcf"]', 'reports = ["adb"]', "reported source listed twice"),
        ('own_names = ["International', 'own_names = ["Trust Funds", "International', "both own and generic"),
    ],
)
def test_a_registry_with_clashes_is_refused(tmp_path: Path, old: str, new: str, match: str) -> None:
    text = organisations.ORGANISATIONS_FILE.read_text(encoding="utf-8")
    assert old in text
    bad = tmp_path / "organisations.toml"
    bad.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        organisations.load_registry(bad)
