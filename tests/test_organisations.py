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
        ("44000", "world-bank"),
        ("44002", "ida"),  # a window, resolved to itself (D-017)
        ("XM-DAC-44001", "ibrd"),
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


@pytest.mark.parametrize(
    ("name", "window"),
    [
        ("Ida Credit", "ida"),
        ("International Development Association-Gz", "ida"),
        ("Ibrd Guarantee", "ibrd"),
        ("International Bank For Reconstruction And Development", "ibrd"),
        ("Global Environment - Associated Ida Fund", None),
        ("Borrower/Recipient", None),
    ],
)
def test_an_own_financing_line_resolves_to_the_window_it_names(name: str, window: str | None) -> None:
    assert REG.window(name) == window


def test_windows_and_groups_sit_inside_their_group_and_stay_out_of_entity_resolution() -> None:
    by_id = {o.id: o for o in REG.organisations}
    assert {o.id: o.part_of for o in REG.organisations if o.part_of} == {
        "ibrd": "world-bank",
        "ida": "world-bank",
        "afdb": "afdb-group",
        "african-development-fund": "afdb-group",
    }
    # resolver version 2 is frozen (D-013): the organisations D-017 added give it no registry records
    assert {o.id for o in REG.organisations if not o.entity_resolution} == {"ibrd", "ida", "afdb-group"}
    assert by_id["ibrd"].group == by_id["ida"].group == "world-bank"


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
        (
            'names = ["International Development',
            'names = ["Trust Funds", "International Development',
            "both own and generic",
        ),
        (
            'part_of = "afdb-group"\nreports = ["afdb"]',
            'part_of = "nowhere"\nreports = ["afdb"]',
            "not another organisation",
        ),
        (  # the AfDB itself, part of itself
            'part_of = "afdb-group"\nreports = ["afdb"]',
            'part_of = "afdb"\nreports = ["afdb"]',
            "not another organisation",
        ),
        ("[worldbank_financiers.windows.ida]", "[worldbank_financiers.windows.idb]", "not an organisation"),
    ],
)
def test_a_registry_with_clashes_is_refused(tmp_path: Path, old: str, new: str, match: str) -> None:
    text = organisations.ORGANISATIONS_FILE.read_text(encoding="utf-8")
    assert old in text
    bad = tmp_path / "organisations.toml"
    bad.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        organisations.load_registry(bad)
