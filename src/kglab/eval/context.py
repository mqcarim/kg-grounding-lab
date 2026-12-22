"""The one context budget every grounded arm shares (EVAL_DESIGN section 1, D-033).

A grounded arm shows the model its sources: the ``kg_sparql`` verbaliser a query's result, ``vector`` the
retrieved units, ``hybrid_ppr`` the graph's facts and the retrieved units. All three are held to the same
budget, :data:`SOURCE_CHARS` characters of source text in one prompt, so no arm wins by reading more.

The budget is counted in characters, not tokens: a character count needs no model's tokeniser, so it is the
same for every arm and every model, and it is exact. At about four characters a token, 12,000 characters are
about 3,000 tokens, which leaves room in ``num_ctx`` 8,192 for the instruction, the question and the answer.
The value is a tuning setting, fixed at ``dev-freeze``.

:func:`fit` keeps whole items in rank order: the longest prefix of the items that fits, joined. An item is
never cut, except a first item that alone is longer than the budget, which is cut to it (ending in ``…``), so
an arm with any source always shows something.
"""

from __future__ import annotations

from collections.abc import Sequence

SOURCE_CHARS = 12_000
ELLIPSIS = "…"


def fit(items: Sequence[str], budget: int = SOURCE_CHARS, joiner: str = "\n") -> tuple[str, ...]:
    """The items kept: the longest prefix whose join with ``joiner`` is at most ``budget`` characters, or the
    first item cut to ``budget`` when it alone is longer."""
    if budget < 1:
        msg = f"a budget is at least 1 character, not {budget}"
        raise ValueError(msg)
    kept: list[str] = []
    used = 0
    for item in items:
        extra = len(item) + (len(joiner) if kept else 0)
        if used + extra > budget:
            break
        kept.append(item)
        used += extra
    if not kept and items:
        return (items[0][: budget - len(ELLIPSIS)] + ELLIPSIS,)
    return tuple(kept)


def size(items: Sequence[str], joiner: str = "\n") -> int:
    """The characters ``items`` take when joined."""
    return sum(map(len, items)) + len(joiner) * max(len(items) - 1, 0)
