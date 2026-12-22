"""The shared context budget: whole items in rank order, a first item cut only when it alone is too long."""

from __future__ import annotations

import pytest

from kglab.eval import context


def test_fit_keeps_the_longest_prefix_that_fits() -> None:
    items = ["aaaa", "bbbb", "cccc"]
    assert context.fit(items, budget=9) == ("aaaa", "bbbb")  # 4 + 1 + 4
    assert context.fit(items, budget=8) == ("aaaa",)
    assert context.fit(items, budget=14) == ("aaaa", "bbbb", "cccc")
    assert context.size(context.fit(items, budget=14)) == 14


def test_fit_never_skips_an_item_to_fit_a_later_one() -> None:
    assert context.fit(["aaaa", "bbbbbbbb", "c"], budget=7) == ("aaaa",)


def test_a_first_item_longer_than_the_budget_is_cut_to_it() -> None:
    (only,) = context.fit(["x" * 50, "y"], budget=10)
    assert len(only) == 10 and only.endswith(context.ELLIPSIS)


def test_nothing_in_nothing_out_and_a_budget_is_positive() -> None:
    assert context.fit([]) == ()
    with pytest.raises(ValueError, match="at least 1"):
        context.fit(["a"], budget=0)
