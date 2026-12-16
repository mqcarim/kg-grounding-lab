"""The feasibility census of D-022: the dev and test split, the anchors, the packs' items and the table.

Every draw orders its candidates by the SHA-256 of ``20261216|<purpose>|<stable id>`` and takes the smallest
(:mod:`kglab.feasibility.draw`), so a draw survives a change of language or library. The tool writes counts
and ids to ``data/feasibility/v1/``, never an answer.
"""

from __future__ import annotations

from kglab import paths

FEASIBILITY_DIR = paths.REPO / "data" / "feasibility" / "v1"
