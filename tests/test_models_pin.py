"""The local models of EVAL_DESIGN section 1 are pinned by Ollama digest (eval/models.json)."""

from __future__ import annotations

import json
import re

from tests._paths import REPO


def test_the_primary_and_continuity_models_are_pinned_by_digest() -> None:
    pin = json.loads((REPO / "eval" / "models.json").read_text(encoding="utf-8"))
    design = (REPO / "docs" / "EVAL_DESIGN.md").read_text(encoding="utf-8")
    names = [m["name"] for m in pin["models"]]
    assert names == ["qwen3:8b", "qwen2.5:3b"]
    for m in pin["models"]:
        assert re.fullmatch(r"[0-9a-f]{64}", m["digest"]), m["name"]
        assert m["quantisation"] == "Q4_K_M"
        assert f"`{m['name']}`" in design
    assert pin["models"][0]["digest"][:8] in design
    assert "modified_at" not in json.dumps(pin)  # no local times
