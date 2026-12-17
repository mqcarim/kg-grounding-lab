"""The enrichment whitelist (D-022 F3): the closure, all sectors, the fallbacks and the cap."""

from __future__ import annotations

import pytest

from kglab.feasibility import whitelist as wl

SECTORS = [f"wb-sector-{c}" for c in ("AA", "AB", "AC")]
FALLBACK = ["wb-theme-9"]


def crossing(template: str, digest: str, *concepts: str, quantifier: bool = False) -> wl.Crossing:
    return wl.Crossing(template, digest, frozenset(concepts), quantifier)


def test_the_closure_is_what_the_instances_need_and_the_fallbacks() -> None:
    found = wl.whitelist([crossing("t1", "aa", "wb-sector-AA", "wb-theme-1")], SECTORS, FALLBACK)
    assert found.concepts == ("wb-sector-AA", "wb-theme-1", "wb-theme-9")
    assert found.dropped == ()
    assert found.fixed == 1


def test_a_sector_quantifier_brings_every_sector_decision() -> None:
    found = wl.whitelist(
        [crossing("t1", "aa", "wb-theme-1"), crossing("t2", "bb", "wb-sector-AB", quantifier=True)],
        SECTORS,
        [],
    )
    assert found.concepts == (*SECTORS, "wb-theme-1")
    assert found.fixed == 3


def test_above_the_cap_theme_crossing_templates_go_highest_family_digest_first() -> None:
    crossings = [
        crossing("t1", "ff", "wb-theme-1", "wb-theme-2"),
        crossing("t2", "ee", "wb-theme-3"),
        crossing("t3", "aa", "wb-theme-4"),
        crossing("t4", "zz", "wb-sector-AA"),  # crosses no theme: never dropped
    ]
    found = wl.whitelist(crossings, SECTORS, FALLBACK, cap=3)
    assert found.dropped == ("t1", "t2")
    assert found.concepts == ("wb-sector-AA", "wb-theme-4", "wb-theme-9")
    assert not found.over_cap


def test_a_tie_in_family_digest_drops_the_highest_template_digest_and_a_cap_never_met_is_an_error() -> None:
    """D-026 W: t1's digest (c065...) is above t2's (762f...), so t1 goes first, whatever the id order."""
    crossings = [crossing("t1", "aa", "wb-theme-1"), crossing("t2", "aa", "wb-theme-2")]
    assert wl.whitelist(crossings, SECTORS, [], cap=1).dropped == ("t1",)
    with pytest.raises(wl.WhitelistError, match="over the cap of 2"):
        wl.whitelist([crossing("t1", "aa", "wb-sector-AA", quantifier=True)], SECTORS, FALLBACK, cap=2)
    with pytest.raises(wl.WhitelistError):  # a theme-crossing template dropped, and still over the cap
        wl.whitelist([crossing("t1", "aa", "wb-theme-1"), crossing("t2", "bb", *SECTORS)], SECTORS, [], cap=2)
    assert wl.CAP == 110


def test_the_fallbacks_are_the_category_and_group_labels() -> None:
    bases = {
        "wb-sector-AA": "agreed",
        "wb-sector-AF": "category",
        "wb-sector-BZ": "group",
        "wb-theme-1": "split",
    }
    assert wl.fallbacks(bases) == {"wb-sector-AF", "wb-sector-BZ"}
