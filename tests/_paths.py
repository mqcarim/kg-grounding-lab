"""Paths shared by the tests and the mutation scripts (importable without pytest's conftest machinery)."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "mini.trig"
CQ_DIR = REPO / "tests" / "cq"
