"""The Python twins of the gold queries, by the name a template gives in ``python`` (FEASIBILITY.md 2).

A twin reads the graph's facts through the :class:`~kglab.feasibility.links.Links` accessor only, so every
lookup of an unverified layer is logged and becomes a tag and a required item. It returns a
:class:`~kglab.feasibility.answers.TwinAnswer`. Twins are written with their templates (D-022 step 4); a
template whose twin is missing is refused when its candidates are checked.
"""

from __future__ import annotations

from kglab.feasibility.instances import Twin

TWINS: dict[str, Twin] = {}
